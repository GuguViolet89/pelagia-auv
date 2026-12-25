"""A level-stabilised multibeam sensor. Only this class sees collision geometry."""

import numpy as np

LIMIT = 16.0
AZ = 120
ANGLES = np.radians(
    [
        -40,
        -28,
        -18,
        -12,
        -7,
        -3,
        0,
        3,
        7,
        12,
        18,
        25,
        32,
        39,
        46,
        53,
        60,
        67,
        74,
        81,
        87,
    ]
)
AZIMUTHS = np.arange(AZ) * 2 * np.pi / AZ
TAN = np.tan(ANGLES)
COS = np.cos(ANGLES)
CELL = 0.5


class Sounder:
    def __init__(self, scene):
        self.bottom = scene["bottom"]
        self.solids = scene["reefs"]
        self.rng = np.random.default_rng(scene["seed"] + 91007)

    def scan(self, frame):
        x, y, d = frame["p"]
        angles = AZIMUTHS + frame["yaw"]
        ux, uy = np.cos(angles), np.sin(angles)
        # Compute first intersection in horizontal range. The cap and wall
        # of each finite cylinder compete with the seabed for each beam.
        floor = (self.bottom - d) / np.where(TAN > 0, TAN, 1)
        r = np.broadcast_to(
            np.where(TAN > 0, floor, np.inf)[:, None], (len(TAN), AZ)
        ).copy()
        for cx, cy, radius, height in self.solids:
            dx, dy = cx - x, cy - y
            rr = dx * dx + dy * dy
            if rr > (LIMIT + radius) ** 2:
                continue
            proj = ux * dx + uy * dy
            disc = proj * proj - rr + radius * radius
            idx = np.flatnonzero((disc >= 0) & ((proj > 0) | (rr < radius * radius)))
            if not idx.size:
                continue
            span = np.sqrt(disc[idx])
            enter = proj[idx] - span
            end = proj[idx] + span
            top = self.bottom - height
            cap = (top - d) / np.where(TAN != 0, TAN, 1)
            side = np.where(
                (enter >= 0) & (d + TAN[:, None] * enter >= top - 1e-8), enter, np.inf
            )
            lid = np.where(
                (TAN[:, None] > 0)
                & (cap[:, None] >= 0)
                & (enter <= cap[:, None])
                & (end >= cap[:, None]),
                cap[:, None],
                np.inf,
            )
            r[:, idx] = np.minimum(r[:, idx], np.minimum(side, lid))
        ii, jj = np.where((r > 0) & (r <= LIMIT * COS[:, None]))
        distance = r[ii, jj] / COS[ii] + self.rng.normal(0, 0.025, len(ii))
        horiz = distance * COS[ii]
        cloud = np.stack(
            [x + horiz * ux[jj], y + horiz * uy[jj], d + horiz * TAN[ii]], axis=1
        )
        return cloud


def quantize(points):
    # 0.5 m horizontal cells, depth in decimetres. Retain the shallowest hit.
    m = {}
    for x, y, z in np.rint(points * [2, 2, 10]).astype(np.int32).tolist():
        i = (x, y)
        if z < m.get(i, 1000):
            m[i] = z
    return m


class Survey:
    def __init__(self):
        self.cells = {}
        self.local = set()
        self.remote = set()
        self.cloud = {}
        self.pings = 0
        self.share_index = 0
        self.samples = []
        self.latest = []
        self.origin = []
        self.alert = False

    def observe(self, cloud, frame):
        self.pings += 1
        self.origin = frame["p"]
        self.latest = cloud.round(2).tolist()
        for i, j, k in np.rint(cloud * 2).astype(np.int32).tolist():
            self.cloud[i, j, k] = 1
        scan = quantize(cloud)
        for key, z in scan.items():
            self.local.add(key)
            self.cells[key] = min(z, self.cells.get(key, 1000))
        self.samples = sorted(
            [(i, j, z) for (i, j), z in scan.items()], key=lambda a: a[2]
        )
        self.alert = bool(
            self.samples and self.samples[0][2] < max(frame["p"][2] + 1.5, 10) * 10
        )

    def packet(self):
        # Use fixed-size slices of the current scan, favour shallow returns.
        a = self.samples
        if not a:
            return []
        n = min(len(a), 20)
        j = self.share_index
        self.share_index += 1
        head = min(8, n)
        return [a[(j * head + i) % min(64, len(a))] for i in range(head)] + [
            a[(j * 37 + i * 29) % len(a)] for i in range(n - head)
        ]

    def receive(self, points):
        for x, y, z in points:
            self.remote.add((x, y))
            self.cells[x, y] = min(z, self.cells.get((x, y), 1000))

    def rows(self):
        return [
            [i * 0.5, j * 0.5, z / 10, int((i, j) not in self.local)]
            for (i, j), z in self.cells.items()
        ]
