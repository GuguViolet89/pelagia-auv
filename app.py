"""Loopback-only local console for the Gazebo AUV lab."""

import json
import math
import subprocess
import sys
import threading
import time
import webbrowser
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from scenario import mission, DEFAULT
from radio import Network
from navigation import Navigator

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("AUV_PORT", "8767"))
HOST = f"127.0.0.1:{PORT}"
URL = "http://" + HOST
lock = threading.RLock()


class Lab:
    proc = None
    version = 0
    error = ""

    def send(self, value):
        self.proc.stdin.write(json.dumps(value) + "\n")
        self.proc.stdin.flush()
        for row in self.proc.stdout:
            if row.startswith("@"):
                return json.loads(row[1:])
            print(row, end="", flush=True)
        raise RuntimeError("Gazebo 子进程已退出，请检查终端日志并重置任务")

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def reset(self, data):
        cfg = mission(data)
        self.close()
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(ROOT / "engine.py"), "--pipe"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            cwd=ROOT,
        )
        self.s = self.send(cfg)
        self.network = Network(cfg)
        self.nav = Navigator(cfg, self.network)
        self.nav.scan(0, self.s["frames"])
        self.cfg = cfg
        self.version += 1
        self.mode = "ready"
        self.keys = [0, 0, 0]
        self.key_time = 0
        self.history = [self.s]
        self.error = ""

    def command(self, d):
        cmd = d["cmd"]
        if cmd == "reset":
            self.reset(d)
        elif cmd == "message":
            self.network.enqueue(d["src"], d["dst"], d["code"])
            if self.mode in ("ready", "arrived"):
                self.mode = "radio"
        elif cmd == "radio":
            self.mode = "radio"
        elif cmd == "auto":
            self.mode = "auto"
        elif cmd == "pause":
            self.mode = "paused"
        elif cmd == "manual":
            axes = list(map(float, d["axes"]))
            if len(axes) != 3 or not all(-1 <= a <= 1 for a in axes):
                raise ValueError()
            self.mode = "manual"
            self.keys = axes
            self.key_time = time.monotonic()
        else:
            raise ValueError()

    def run(self):
        while True:
            start = time.monotonic()
            with lock:
                if not self.error and self.mode in ("auto", "manual", "radio"):
                    try:
                        manual = [0, 0, 0] if self.mode == "radio" else None
                        if self.mode == "manual":
                            manual = (
                                self.keys if start - self.key_time < 0.45 else [0, 0, 0]
                            )
                        if self.network.next_tx["HF"] == 0:
                            self.network.tick(0, self.s["frames"], self.mode)
                        self.s = self.send(
                            dict(
                                manual=manual,
                                held=sorted(self.network.held),
                                aims=self.nav.commands(self.s["frames"]),
                            )
                        )
                        t = round(self.s["t"] - 0.01, 4)
                        self.nav.scan(t, self.s["frames"])
                        self.network.tick(t, self.s["frames"], self.mode)
                        if self.mode == "auto" and self.s["arrived"]:
                            self.mode = "arrived"
                        if (
                            any(
                                math.dist(f["p"], self.history[-1]["frames"][k]["p"])
                                > 0.075
                                for k, f in self.s["frames"].items()
                            )
                            or self.mode == "arrived"
                        ):
                            self.history.append(self.s)
                            if len(self.history) > 12000:
                                self.history = self.history[::2]
                                self.version += 1
                    except Exception as exc:
                        self.mode = "paused"
                        self.error = str(exc)
            time.sleep(max(0.001, 0.05 - time.monotonic() + start))

    def snapshot(self):
        return dict(
            state=self.s,
            mission=self.cfg,
            mode=self.mode,
            version=self.version,
            error=self.error,
            trails={
                key: [
                    [round(x, 3) for x in s["frames"][key]["p"]]
                    for s in self.history[:: max(1, len(self.history) // 240)]
                ]
                for key in self.s["frames"]
            },
            navigation=self.nav.summary(),
            radio=self.network.snapshot(),
        )


lab = Lab()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def output(self, data, mime="application/json", status=200):
        if isinstance(data, dict):
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Cache-Control", "no-store" if mime == "application/json" else "no-cache"
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        if self.path == "/state":
            with lock:
                snap = json.dumps(
                    lab.snapshot(), allow_nan=False, separators=(",", ":")
                ).encode()
            return self.output(snap)
        if self.path.startswith("/survey/"):
            key, _, fmt = self.path[8:].partition(".")
            with lock:
                if key == "all" and fmt == "ply":
                    # Offline ground-station export, never used by any vehicle.
                    voxels = set().union(
                        *(m.cloud.keys() for m in lab.nav.maps.values())
                    )
                    cells = []
                else:
                    m = lab.nav.maps.get(key)
                    if m is None:
                        return self.send_error(404)
                    cells = m.rows()
                    voxels = list(m.cloud)
                    snap = dict(
                        version=lab.version,
                        id=key,
                        origin=m.origin,
                        echo=m.latest,
                        cells=cells,
                        voxels=voxels,
                        pings=m.pings,
                    )
            if fmt == "csv":
                rows = ["east_m,north_m,shallowest_depth_m,peer_only"]
                rows.extend(",".join(map(str, row)) for row in cells)
                return self.output(("\n".join(rows) + "\n").encode(), "text/csv")
            if fmt == "ply":
                pts = set(voxels)
                for x, y, z, _ in cells:
                    pts.add((round(2 * x), round(2 * y), round(2 * z)))
                head = f"ply\nformat ascii 1.0\ncomment ENU metres, z upwards\nelement vertex {len(pts)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
                return self.output(
                    (
                        head
                        + "".join(
                            f"{x / 2} {y / 2} {-z / 2}\n" for x, y, z in sorted(pts)
                        )
                    ).encode(),
                    "text/plain",
                )
            return self.output(snap)
        if self.path == "/messages.csv":
            with lock:
                log = lab.network.csv()
            return self.output(log, "text/csv")
        if self.path == "/track.csv":
            with lock:
                rows = [
                    "auv,time_s,east_m,north_m,depth_m,yaw_rad,vx_m_s,vy_m_s,vz_up_m_s"
                ]
                for s in lab.history + (
                    [lab.s] if lab.s is not lab.history[-1] else []
                ):
                    for key, f in s["frames"].items():
                        rows.append(
                            ",".join(
                                map(str, [key, f["t"], *f["p"], f["yaw"], *f["v"]])
                            )
                        )
            return self.output(("\n".join(rows) + "\n").encode(), "text/csv")
        path = {
            "/": "survey.html",
            "/survey.js": "survey.js",
            "/survey.css": "survey.css",
            "/fleet.js": "fleet.js",
            "/fleet.css": "fleet.css",
            "/main.js": "main.js",
            "/style.css": "style.css",
            "/vendor/three.module.js": "vendor/three.module.js",
            "/vendor/OrbitControls.js": "vendor/OrbitControls.js",
        }.get(self.path)
        if not path:
            return self.send_error(404)
        return self.output(
            (ROOT / "web" / path).read_bytes(),
            {"html": "text/html", "js": "text/javascript", "css": "text/css"}[
                path.split(".")[-1]
            ],
        )

    def do_POST(self):
        if (
            self.path != "/command"
            or self.headers.get("Host") != HOST
            or self.headers.get("Origin", URL) != URL
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n < 4096:
                raise ValueError()
            d = json.loads(self.rfile.read(n))
            if not isinstance(d, dict):
                raise ValueError()
            with lock:
                lab.command(d)
            self.output({"ok": True})
        except (ValueError, KeyError, TypeError, OverflowError) as e:
            self.output({"error": str(e) or "请检查任务参数"}, status=400)
        except Exception as e:
            self.output({"error": str(e)}, status=500)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as http:
        try:
            lab.reset(DEFAULT)
            threading.Thread(target=lab.run, daemon=True).start()
            print("Gazebo AUV • " + URL + "   按 Control+C 关闭", flush=True)
            if "--open" in sys.argv:
                webbrowser.open(URL)
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            with lock:
                lab.mode = "paused"
                lab.close()
