"""Deterministic sonar, routing and communication regressions."""

import unittest
import numpy as np
from navigation import Grid, Navigator
from sonar import Sounder, Survey
from scenario import DEFAULT, mission
from radio import Network


class SoundingTests(unittest.TestCase):
    def test_seabed_and_range_limit(self):
        sonar = Sounder(dict(bottom=18, reefs=[], seed=42))

        def ping(d):
            return sonar.scan(dict(p=[0, 0, d], yaw=0.2))

        self.assertEqual(len(ping(1)), 0)
        pts = ping(9)
        self.assertGreater(len(pts), 500)
        self.assertLess(float(np.sqrt(np.mean((pts[:, 2] - 18) ** 2))), 0.03)

    def test_nearest_wall_shadows_far_wall(self):
        scene = dict(bottom=18, reefs=[[5, 0, 1, 16], [9, 0, 1, 16]], seed=42)
        p = Sounder(scene).scan(dict(p=[0, 0, 7], yaw=0))
        mid = p[(abs(p[:, 1]) < 0.001) & (abs(p[:, 2] - 7) < 0.01) & (p[:, 0] > 0)]
        self.assertEqual(len(mid), 1)
        self.assertAlmostEqual(mid[0, 0], 4, delta=0.1)

    def test_reef_lid(self):
        s = Sounder(dict(bottom=18, reefs=[[0, 0, 3, 8]], seed=42))
        pts = s.scan(dict(p=[0, 0, 4], yaw=1))
        self.assertTrue(np.any(abs(pts[:, 2] - 10) < 0.1))
        self.assertTrue(np.all(pts[np.hypot(pts[:, 0], pts[:, 1]) < 2.8, 2] < 10.15))

    def test_unknown_is_not_truth(self):
        p = [0, 0, 6]
        q = [14, 0, 6]
        m = Survey()
        self.assertEqual(Grid(m.cells, 6).search(p, q), [q])
        m.receive([(14, 0, 35)])
        g = Grid(m.cells, 6)
        path = g.search(p, q)
        self.assertGreater(len(path), 1)
        self.assertTrue(all(g.clear(a, b) for a, b in zip([p] + path, path)))

    def test_sharing_depends_on_reception(self):
        for loss, enabled in [(100, True), (0, False), (0, True)]:
            cfg = mission(dict(DEFAULT, loss=loss, share=enabled))
            n = Network(cfg)
            nav = Navigator(cfg, n)
            f = {
                a["id"]: dict(p=a["start"], v=[0, 0, 0], yaw=0, arrived=False)
                for a in cfg["fleet"]
            }
            nav.scan(0, f)
            self.assertGreater(len(nav.routes["B1"].path), 1)
            n.tick(0, f, "auto")
            self.assertFalse(nav.maps["B1"].remote)
            n.tick(0.15, f, "auto")
            self.assertEqual(bool(nav.maps["B1"].remote), loss == 0 and enabled)
            self.assertTrue(all(e["size"] == 1 for e in n.events if e["band"] == "LF"))
            if enabled:
                self.assertTrue(
                    all(e["size"] <= 163 for e in n.events if e["band"] == "HF")
                )


if __name__ == "__main__":
    unittest.main()
