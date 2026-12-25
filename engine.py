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
        self.link = None
        self.manual = None
        self.depths = [cfg["start"][2]] * 2
        self.state = dict(
            p=cfg["start"], v=[0, 0, 0], yaw=0, rate=0, roll=0, pitch=0, t=0
        )
        self.fixture.on_pre_update(self.before)
        self.fixture.on_post_update(self.after)
        self.fixture.finalize()
        self.server = self.fixture.server()
        self.step([0, 0, 0], 1)
        self.path.unlink(missing_ok=True)

    def before(self, info, ecm):
        if self.link is None:
            w = World(world_entity(ecm))
            m = Model(w.model_by_name(ecm, "auv"))
            self.link = Link(m.link_by_name(ecm, "hull"))
            self.link.enable_velocity_checks(ecm, True)
        f, z, tau = control(self.state, self.cfg["target"], self.manual)
        yaw = self.state["yaw"]
        # Stabilise roll and pitch in a level, yaw-aligned reference frame.
        c, s = math.cos(yaw), math.sin(yaw)
        w = self.link.world_angular_velocity(ecm)
        roll = -85 * self.state["roll"] - 21 * (c * w.x() + s * w.y())
        pitch = -540 * self.state["pitch"] - 210 * (-s * w.x() + c * w.y())
        vx, vy, _ = self.state["v"]
        sway = -170 * (-s * vx + c * vy)
        self.link.add_world_wrench(
            ecm,
            Vector3d(f * c - sway * s, f * s + sway * c, z),
            Vector3d(c * roll - s * pitch, s * roll + c * pitch, tau),
        )

    def after(self, info, ecm):
        pose = self.link.world_pose(ecm)
        v = self.link.world_linear_velocity(ecm)
        p, q = pose.pos(), pose.rot()
        self.depths[0] = min(self.depths[0], -p.z())
        self.depths[1] = max(self.depths[1], -p.z())
        self.state = dict(
            p=[p.x(), p.y(), -p.z()],
            v=[v.x(), v.y(), v.z()],
            yaw=q.yaw(),
            rate=self.link.world_angular_velocity(ecm).z(),
            pitch=q.pitch(),
            roll=q.roll(),
            t=round(info.iterations * DT, 3),
        )

    def step(self, manual=None, n=5):
        self.manual = manual
        prev = self.state
        if not self.server.run(True, n, False) or prev is self.state:
            raise RuntimeError("Gazebo did not advance")
        self.state["arrived"] = reached(self.state, self.cfg["target"])
        return self.state


if __name__ == "__main__":
    if "--pipe" in sys.argv:
        sim = Simulation(json.loads(input()))
        print("@" + json.dumps(sim.state), flush=True)
        for line in sys.stdin:
            print("@" + json.dumps(sim.step(json.loads(line))), flush=True)
    else:
        cfg = mission(json.loads(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
        sim = Simulation(cfg)
        drift = math.dist(sim.step([0, 0, 0], 200)["p"], cfg["start"])
        assert drift < 0.01, "buoyancy"
        for j in range(1200):
            s = sim.step()
            if s["arrived"]:
                break
        print(
            json.dumps(
                dict(
                    target=cfg["target"],
                    seconds=round(s["t"] - 2.01, 2),
                    error_m=math.dist(s["p"], cfg["target"]),
                    depth_range_m=sim.depths,
                    drift_m=drift,
                    arrived=s["arrived"],
                )
            ),
            flush=True,
        )
