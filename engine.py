"""Native Gazebo stepper. One process per mission to isolate simulation state."""

import json
import math
import os
import sys
from pathlib import Path
from scenario import world, mission, DEFAULT, DT
from controller import control, reached

ROOT = Path(__file__).resolve().parent
prefix = Path(sys.prefix)
os.environ.update(
    GZ_SIM_SYSTEM_PLUGIN_PATH=str(prefix / "lib/gz-sim-8/plugins"),
    GZ_SIM_PHYSICS_ENGINE_PATH=str(prefix / "lib/gz-physics-7/engine-plugins"),
    GZ_IP="127.0.0.1",
    GZ_PARTITION=f"pelagia_{os.getpid()}",
)
from gz.math7 import Vector3d
from gz.sim8 import TestFixture, World, Model, Link, world_entity


class Simulation:
    def __init__(self, cfg):
        self.cfg = cfg
        self.path = ROOT / ".runtime" / f"mission-{os.getpid()}.sdf"
        self.path.write_text(world(cfg))
        self.fixture = TestFixture(str(self.path))
        self.links = {}
        self.nodes = {a["id"]: a for a in cfg["fleet"]}
        self.states = {
            key: dict(p=a["start"], v=[0, 0, 0], yaw=0, rate=0, roll=0, pitch=0, t=0)
            for key, a in self.nodes.items()
        }
        self.held = set()
        self.manual = None
        self.aims = {}
        self.depths = [cfg["start"][2]] * 2
        self.fixture.on_pre_update(self.before)
        self.fixture.on_post_update(self.after)
        self.fixture.finalize()
        self.server = self.fixture.server()
        self.step([0, 0, 0], 1)
        self.path.unlink(missing_ok=True)

    def before(self, info, ecm):
        if not self.links:
            world = World(world_entity(ecm))
            for key in self.nodes:
                m = Model(world.model_by_name(ecm, key))
                link = Link(m.link_by_name(ecm, "hull"))
                link.enable_velocity_checks(ecm, True)
                self.links[key] = link
        for key, link in self.links.items():
            cmd = [0, 0, 0] if key in self.held else self.manual
            aim = self.aims.get(key, self.nodes[key]["target"])
            if aim is None and cmd is None:
                cmd = [0, 0, 0]
            self.steer(ecm, link, self.states[key], aim, cmd)

    @staticmethod
    def steer(ecm, link, state, target, cmd):
        f, z, tau = control(state, target, cmd)
        yaw = state["yaw"]
        # Stabilise roll and pitch in a level, yaw-aligned reference frame.
        c, s = math.cos(yaw), math.sin(yaw)
        w = link.world_angular_velocity(ecm)
        roll = -85 * state["roll"] - 21 * (c * w.x() + s * w.y())
        pitch = -540 * state["pitch"] - 210 * (-s * w.x() + c * w.y())
        vx, vy, _ = state["v"]
        sway = -170 * (-s * vx + c * vy)
        link.add_world_wrench(
            ecm,
            Vector3d(f * c - sway * s, f * s + sway * c, z),
            Vector3d(c * roll - s * pitch, s * roll + c * pitch, tau),
        )

    def after(self, info, ecm):
        for key, link in self.links.items():
            self.states[key] = self.measure(info, ecm, link)

    def measure(self, info, ecm, link):
        pose = link.world_pose(ecm)
        v = link.world_linear_velocity(ecm)
        p, q = pose.pos(), pose.rot()
        self.depths[0] = min(self.depths[0], -p.z())
        self.depths[1] = max(self.depths[1], -p.z())
        return dict(
            p=[p.x(), p.y(), -p.z()],
            v=[v.x(), v.y(), v.z()],
            yaw=q.yaw(),
            rate=link.world_angular_velocity(ecm).z(),
            pitch=q.pitch(),
            roll=q.roll(),
            t=round(info.iterations * DT, 3),
        )

    def step(self, manual=None, n=5, held=(), aims=None):
        self.aims = aims or {}
        self.manual = manual
        self.held = set(held)
        prev = self.states["A1"]
        if not self.server.run(True, n, False) or prev is self.states["A1"]:
            raise RuntimeError("Gazebo did not advance")
        for key, state in self.states.items():
            state["arrived"] = reached(state, self.nodes[key]["target"])
        self.state = dict(
            self.states["A1"],
            frames=self.states.copy(),
            arrived=all(s["arrived"] for s in self.states.values()),
        )
        return self.state


if __name__ == "__main__":
    if "--pipe" in sys.argv:
        cfg = json.loads(input())
        legacy = "fleet" not in cfg
        if legacy:
            cfg = mission(dict(cfg, groups=1, members=1))
        sim = Simulation(cfg)
        print("@" + json.dumps(sim.state), flush=True)
        for line in sys.stdin:
            d = json.loads(line)
            frame = (
                sim.step(d)
                if legacy
                else sim.step(
                    d.get("manual"), held=d.get("held", []), aims=d.get("aims")
                )
            )
            print("@" + json.dumps(frame), flush=True)
    else:
        cfg = mission(json.loads(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
        sim = Simulation(cfg)
        sim.step([0, 0, 0], 200)
        drift = max(
            math.dist(sim.states[a["id"]]["p"], a["start"]) for a in cfg["fleet"]
        )
        assert drift < 0.01, "buoyancy"
        from navigation import Navigator
        from radio import Network

        net = Network(cfg)
        nav = Navigator(cfg, net)
        clearance = 1000
        separation = 1000
        for j in range(1800):
            nav.scan(j * 0.05, sim.states)
            net.tick(j * 0.05, sim.states, "auto")
            s = sim.step(aims=nav.commands(sim.states))
            pp = [v["p"] for v in sim.states.values()]
            for i, (x, y, z) in enumerate(pp):
                for a, b, r, h in cfg["reefs"]:
                    clearance = min(
                        clearance,
                        math.hypot(
                            max(0, math.hypot(x - a, y - b) - r),
                            max(0, cfg["bottom"] - h - z),
                        ),
                    )
                for other in pp[:i]:
                    separation = min(separation, math.dist((x, y, z), other))
            if s["arrived"]:
                break
        errors = {
            a["id"]: math.dist(sim.states[a["id"]]["p"], a["target"])
            for a in cfg["fleet"]
        }
        print(
            json.dumps(
                dict(
                    target=cfg["target"],
                    seconds=round(s["t"] - 2.01, 2),
                    error_m=max(errors.values()),
                    depth_range_m=sim.depths,
                    drift_m=drift,
                    arrived=s["arrived"],
                    count=len(errors),
                    errors=errors,
                    clearance=clearance,
                    separation=separation,
                    detours={k: r.detours for k, r in nav.routes.items()},
                    blocked=[k for k, r in nav.routes.items() if r.blocked],
                    shared=sum(len(m.remote - m.local) for m in nav.maps.values()),
                )
            ),
            flush=True,
        )
