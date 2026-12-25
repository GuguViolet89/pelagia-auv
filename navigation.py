"""Per-vehicle 3D planning. Accept only sounding cells and navigation states."""

import heapq
import itertools
import math
import numpy as np
from sonar import Survey, Sounder

STEP = 0.75
MOVES = sorted(
    [
        (math.sqrt(x * x + y * y + z * z), x, y, z)
        for x, y, z in itertools.product((-1, 0, 1), repeat=3)
        if x or y or z
    ]
)
OFFSETS = [(i, j) for i in range(-5, 6) for j in range(-5, 6) if i * i + j * j <= 20]


class Grid:
    def __init__(self, cells, max_depth):
        # Measured height field with horizontal clearance and under-keel margin.
        h = np.full((321, 321), 18.0, dtype=np.float32)
        hits = [
            (x + 160, y + 160, z)
            for (x, y), z in cells.items()
            if z < (max_depth + 2) * 10 and abs(x) <= 154 and abs(y) <= 154
        ]
        if hits:
            x, y, z = np.array(hits).T
            h[x, y] = z * 0.1
        a = h.copy()
        for i, j in OFFSETS:
            np.minimum(
                a[5:-5, 5:-5], h[5 + i : 316 + i, 5 + j : 316 + j], out=a[5:-5, 5:-5]
            )
        self.safe = (a - 1.5).tolist()

    def free(self, p):
        x, y, d = p
        return (
            abs(x) < 77
            and abs(y) < 77
            and 0.95 <= d <= 16
            and self.safe[round(x * 2) + 160][round(y * 2) + 160] >= d
        )

    def clear(self, p, q):
        n = max(1, math.ceil(math.dist(p, q) * 4))
        x, y, z = p
        dx, dy, dz = (q[0] - x) / n, (q[1] - y) / n, (q[2] - z) / n
        return all(
            self.free((x + i * dx, y + i * dy, z + i * dz)) for i in range(1, n + 1)
        )

    def search(self, p, q):
        if not self.free(q):
            return []
        if self.clear(p, q):
            return [q]
        # Weighted A* on a local 26-connected grid in east, north and depth.
        root = (0, 0, 0)
        prev = {root: None}
        cost = {root: 0}
        queue = [(0, 0, root)]

        def xyz(key):
            return [p[k] + STEP * key[k] for k in range(3)]

        dx, dy = q[0] - p[0], q[1] - p[1]
        length = max(1, math.hypot(dx, dy))
        for _ in range(9000):
            if not queue:
                break
            _, g, u = heapq.heappop(queue)
            if cost[u] < g:
                continue
            a = xyz(u)
            if math.dist(a, q) < 1.4 and self.clear(a, q):
                path = [q]
                while u != root:
                    path.append(xyz(u))
                    u = prev[u]
                path.reverse()
                result = []
                i = 0
                anchor = p
                while i < len(path):
                    k = len(path) - 1
                    while k > i and not self.clear(anchor, path[k]):
                        k -= 1
                    result.append(path[k])
                    anchor = path[k]
                    i = k + 1
                return result
            for w, i, j, k in MOVES:
                v = (u[0] + i, u[1] + j, u[2] + k)
                b = [a[0] + i * STEP, a[1] + j * STEP, a[2] + k * STEP]
                lateral = abs(v[0] * dy - v[1] * dx) * STEP / length
                ng = g + STEP * w + 0.13 * lateral
                if ng >= cost.get(v, 1e15) or not self.free(b):
                    continue
                if not self.free([(b[r] + a[r]) * 0.5 for r in range(3)]):
                    continue
                cost[v] = ng
                prev[v] = u
                heapq.heappush(queue, (ng + 1.36 * math.dist(b, q), ng, v))
        return []


class Planner:
    def __init__(self, target):
        self.goal = target
        self.path = []
        self.plans = 0
        self.detours = 0
        self.blocked = False
        self.last_plan = -10

    def refresh(self, p, survey, t):
        if self.blocked and t - self.last_plan < 1:
            return
        grid = Grid(survey.cells, max(p[2], self.goal[2]))
        if self.path and all(
            grid.clear(a, b) for a, b in zip([p] + self.path, self.path)
        ):
            return
        self.path = grid.search(p, self.goal)
        self.last_plan = t
        self.plans += 1
        self.blocked = not self.path
        self.detours += int(len(self.path) > 1)

    def aim(self, p):
        while len(self.path) > 1 and math.dist(p, self.path[0]) < 0.56:
            self.path.pop(0)
        if not self.path:
            return None
        w = self.path[0]
        # Track the segment's depth profile rather than diving to the end depth immediately.
        ratio = min(1.0, 2.8 / max(0.01, math.dist(p, w)))
        return [a + (b - a) * ratio for a, b in zip(p, w)]


class Navigator:
    def __init__(self, cfg, network):
        self.sensor = Sounder(cfg)
        self.network = network
        self.yielding = set()
        self.maps = {a["id"]: Survey() for a in cfg["fleet"]}
        self.routes = {a["id"]: Planner(a["target"]) for a in cfg["fleet"]}
        self.sharing = cfg.get("share", True)
        if self.sharing:
            network.maps = self.maps
        self.next_scan = 0
        self.tick_count = 0

    def scan(self, t, frames):
        if t + 1e-6 < self.next_scan:
            return
        for i, f in frames.items():
            m = self.maps[i]
            m.observe(self.sensor.scan(f), f)
            self.routes[i].refresh(f["p"], m, t)
        self.next_scan = t + 0.4
        self.tick_count += 1

    def commands(self, frames):
        aims = {}
        self.yielding.clear()
        for i, route in self.routes.items():
            f = frames[i]
            p = f["p"]
            aim = route.aim(p)
            # Predict closing distance from recent, successfully received peer reports.
            for src, m in self.network.inbox[i].items():
                age = self.network.now - m["time"]
                if src >= i or age > 0.65 or math.dist(p, m["p"]) > 4 or aim is None:
                    continue
                rel = [p[k] - m["p"][k] for k in range(3)]
                direction = [aim[k] - p[k] for k in range(3)]
                if sum(r * d for r, d in zip(rel, direction)) >= 0:
                    continue
                speed = [f["v"][k] - m["v"][k] for k in range(3)]
                speed[2] *= -1
                if (
                    min(
                        math.hypot(*(r + tau * v for r, v in zip(rel, speed)))
                        for tau in (0, 0.45, 0.9)
                    )
                    < 2.1
                ):
                    aim = None
                    self.yielding.add(i)
                    break
            aims[i] = aim
        return aims

    def summary(self):
        return {
            i: dict(
                yielding=i in self.yielding,
                path=r.path,
                plans=r.plans,
                detours=r.detours,
                blocked=r.blocked,
                local=len(m.local),
                shared=len(m.remote - m.local),
                cells=len(m.cells),
                pings=m.pings,
                hits=len(m.latest),
                voxels=len(m.cloud),
            )
            for i, r in self.routes.items()
            for m in [self.maps[i]]
        }
