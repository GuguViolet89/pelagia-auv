import unittest
from scenario import mission, DEFAULT
from radio import Network, HF


def sample(**opts):
    cfg = mission(dict(DEFAULT, **opts))
    return Network(cfg), {
        a["id"]: dict(p=a["start"], v=[0, 0, 0], yaw=0, arrived=False)
        for a in cfg["fleet"]
    }


class Protocol(unittest.TestCase):
    def test_routes_rates_and_delay(self):
        n, f = sample()
        n.tick(0, f, "auto")
        self.assertEqual(len(n.events), 0)
        n.tick(0.05, f, "auto")
        self.assertEqual(len(n.events), 18)
        self.assertEqual(n.stats["LF"]["received"], 0)
        n.tick(1.99, f, "auto")
        self.assertEqual(n.stats["LF"]["received"], 6)
        self.assertEqual(n.stats["HF"]["received"], 180)
        self.assertEqual(n.inbox["A1"]["A2"]["time"], round(1.8, 3))
        for e in n.events:
            a, b = e["src"], e["dst"]
            self.assertNotEqual(a, b)
            if e["band"] == "HF":
                self.assertEqual(a[0], b[0])
                self.assertEqual(e["size"], HF.size)
            else:
                self.assertTrue(a.endswith("1") and b.endswith("1"))
                self.assertEqual(e["code"], "02")
                self.assertNotIn("telemetry", e)
                self.assertAlmostEqual(
                    e["end"] - e["tx"], 0.12 + e["meters"] / 1500, places=5
                )

    def test_relay_and_commands(self):
        n, f = sample()
        for src, dst in [("A2", "B1"), ("A1", "A1"), ("B1", "C3")]:
            with self.assertRaises(ValueError):
                n.enqueue(src, dst, "04")
        n.enqueue("A1", "B1", "04")
        n.enqueue("A1", "B1", "05")
        n.tick(0.15, f, "auto")
        self.assertEqual(n.held, {"B1"})
        n.tick(0.25, f, "auto")
        self.assertEqual(n.held, {"B1", "B2", "B3"})
        n.tick(2.3, f, "auto")
        self.assertFalse(n.held)
        self.assertEqual(n.last_manual["hz"], 2800)

    def test_drop_and_range(self):
        for opts, expected in [
            ({"loss": 100}, set()),
            ({"lf_range": 5}, set()),
            ({"hf_range": 1}, {"C1"}),
        ]:
            n, f = sample(**opts)
            n.enqueue("B1", "C1", "04")
            n.tick(0.5, f, "auto")
            self.assertEqual(n.held, expected)
            self.assertTrue(any(e["result"] != "ok" for e in n.events))

    def test_solo(self):
        n, f = sample(groups=1, members=1)
        n.tick(2, f, "auto")
        self.assertEqual(len(n.events), 0)

    def test_custom_settings(self):
        n, f = sample(groups=2, members=4, hf_rate=10, lf_rate=1)
        n.tick(1.95, f, "auto")
        self.assertEqual(n.stats["HF"]["sent"], 480)
        self.assertEqual(n.stats["LF"]["sent"], 4)
        self.assertIn("telemetry", n.csv().decode())


if __name__ == "__main__":
    unittest.main()
