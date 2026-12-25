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

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("AUV_PORT", "8765"))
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
                if not self.error and self.mode in ("auto", "manual"):
                    try:
                        manual = None
                        if self.mode == "manual":
                            manual = (
                                self.keys if start - self.key_time < 0.45 else [0, 0, 0]
                            )
                        self.s = self.send(manual)
                        if self.mode == "auto" and self.s["arrived"]:
                            self.mode = "arrived"
                        if (
                            math.dist(self.s["p"], self.history[-1]["p"]) > 0.075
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
            trail=[s["p"] for s in self.history],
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
                snap = lab.snapshot()
            return self.output(snap)
        if self.path == "/track.csv":
            with lock:
                rows = ["time_s,east_m,north_m,depth_m,yaw_rad,vx_m_s,vy_m_s,vz_up_m_s"]
                for s in lab.history + (
                    [lab.s] if lab.s is not lab.history[-1] else []
                ):
                    rows.append(
                        ",".join(map(str, [s["t"], *s["p"], s["yaw"], *s["v"]]))
                    )
            return self.output(("\n".join(rows) + "\n").encode(), "text/csv")
        path = {
            "/": "index.html",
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
