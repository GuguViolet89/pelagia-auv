"""Discrete-event, packet-level acoustic links. All times here are simulation seconds."""

import csv
import heapq
import io
import json
import math
import random
import struct
from collections import deque

# Shared frequency dictionary. On the LF link, only the selected symbol is sent.
BOOK = {
    "01": (2000, "本组通信正常"),
    "02": (2200, "本组正在航行"),
    "03": (2400, "本组已到达目标"),
    "04": (2600, "请原地等待"),
    "05": (2800, "请恢复航行"),
    "06": (3000, "本组正在等待"),
    "07": (3200, "已收到消息"),
    "08": (3400, "本组探测到障碍"),
}
TONE = {v[0]: k for k, v in BOOK.items()}
HF = struct.Struct("!10fBH")  # xyz, v, yaw, target xyz, held, last control tone
DEFAULTS = dict(
    groups=3, members=3, hf_rate=5, lf_rate=0.5, hf_range=8, lf_range=60, loss=0
)


def settings(data):
    opts = {}
    for name, low, high in [
        ("groups", 1, 4),
        ("members", 1, 5),
        ("hf_rate", 1, 10),
        ("lf_rate", 0.1, 1),
        ("hf_range", 0.1, 500),
        ("lf_range", 0.1, 5000),
        ("loss", 0, 100),
    ]:
        val = float(data.get(name, DEFAULTS[name]))
        integer = name in ("groups", "members", "hf_rate")
        if not low <= val <= high or (integer and not val.is_integer()):
            raise ValueError("编队或链路参数超出范围")
        opts[name] = int(val) if integer else val
    if opts["hf_rate"] <= opts["lf_rate"]:
        raise ValueError("组内发报率须高于组间发报率")
    return opts


class Network:
    def __init__(self, cfg):
        self.cfg = cfg
        self.maps = {}
        self.rng = random.Random(cfg["seed"] + 1729)
        self.nodes = {a["id"]: a for a in cfg["fleet"]}
        self.leaders = [key for key, a in self.nodes.items() if a["leader"]]
        self.peers = {
            i: [j for j in self.nodes if j[0] == i[0] and i != j] for i in self.nodes
        }
        self.inbox = {i: {} for i in self.nodes}
        self.last_code = {}
        self.last_manual = None
        self.held = set()
        self.relay = {i: 0 for i in self.leaders}
        self.queue = {i: deque() for i in self.leaders}
        self.next_tx = {"HF": 0.0, "LF": 0.0}
        self.stats = {band: dict(sent=0, received=0, lost=0) for band in self.next_tx}
        self.pending = []
        self.events = deque(maxlen=50000)
        self.recent = deque(maxlen=40)
        self.seq = 0
        self.now = 0.0

    def enqueue(self, src, dst, code):
        if (
            src not in self.leaders
            or dst not in self.leaders
            or src == dst
            or code not in BOOK
        ):
            raise ValueError("请选择两个不同组的旗舰和有效短码")
        if len(self.queue[src]) >= 8:
            raise ValueError("该旗舰的发报队列已满")
        self.queue[src].append((dst, code))

    def _send(self, band, src, dst, payload, t, frames, custom=False):
        local = band == "HF"
        r = math.dist(frames[src]["p"], frames[dst]["p"])
        freq = 25000 if local else payload
        size = len(payload) if local else 1
        duration = 8 * size / 16000 if local else 0.12
        eta = round(t + duration + r / 1500, 6)
        self.seq += 1
        reason = (
            "range"
            if r > self.cfg[band.lower() + "_range"]
            else ("loss" if self.rng.random() < self.cfg["loss"] / 100 else "ok")
        )
        record = dict(
            seq=self.seq,
            band=band,
            src=src,
            dst=dst,
            tx=round(t, 6),
            end=eta,
            hz=freq,
            meters=round(r, 3),
            size=size,
            result=reason,
            custom=custom,
        )
        self.stats[band]["sent"] += 1
        heapq.heappush(self.pending, (eta, self.seq, record, payload))

    def _act(self, dst, tone):
        code = TONE.get(tone)
        if code == "04":
            self.held.add(dst)
        elif code == "05":
            self.held.discard(dst)
        if dst in self.relay and code in ("04", "05"):
            self.relay[dst] = tone

    def _deliver(self, t):
        while self.pending and self.pending[0][0] <= t + 1e-8:
            _, _, e, payload = heapq.heappop(self.pending)
            src, dst = e["src"], e["dst"]
            ok = e["result"] == "ok"
            self.stats[e["band"]]["received" if ok else "lost"] += 1
            if e["band"] == "HF":
                fields = HF.unpack_from(payload)
                points = list(struct.iter_unpack("!hhH", payload[HF.size :]))
                decoded = dict(
                    p=fields[:3],
                    v=fields[3:6],
                    yaw=fields[6],
                    target=fields[7:10],
                    held=bool(fields[10]),
                    relay=TONE.get(fields[11]),
                    time=e["tx"],
                    sonar=len(points),
                    size=len(payload),
                )
                e["telemetry"] = decoded
                if ok:
                    if points:
                        self.maps[dst].receive(points)
                    self.inbox[dst][src] = decoded
                    if src in self.leaders:
                        self._act(dst, fields[11])
            else:
                code = TONE[payload]
                e.update(code=code, phrase=BOOK[code][1])
                if ok:
                    self.last_code[dst] = e
                    self._act(dst, payload)
                if e["custom"]:
                    self.last_manual = e
                self.recent.appendleft(e)
            self.events.append(e)

    def tick(self, t, frames, mode):
        # Trigger slots on the simulation clock, independent of browser polling.
        while min(self.next_tx.values()) <= t + 1e-8:
            band = min(self.next_tx, key=self.next_tx.get)
            at = self.next_tx[band]
            self._deliver(at)
            if band == "HF":
                for src, f in frames.items():
                    msg = HF.pack(
                        *f["p"],
                        *f["v"],
                        f["yaw"],
                        *self.nodes[src]["target"],
                        src in self.held,
                        self.relay.get(src, 0),
                    )
                    if src in self.maps:
                        msg += b"".join(
                            struct.pack("!hhH", *p) for p in self.maps[src].packet()
                        )
                    for dst in self.peers[src]:
                        self._send(band, src, dst, msg, at, frames)
            else:
                for src in self.leaders:
                    if self.queue[src]:
                        dst, code = self.queue[src].popleft()
                        self._send(band, src, dst, BOOK[code][0], at, frames, True)
                    else:
                        group = [src] + self.peers[src]
                        code = (
                            "06"
                            if src in self.held
                            else "03"
                            if all(frames[i]["arrived"] for i in group)
                            else "08"
                            if src in self.maps and self.maps[src].alert
                            else "02"
                            if mode in ("auto", "manual")
                            else "01"
                        )
                        for dst in self.leaders:
                            if src != dst:
                                self._send(band, src, dst, BOOK[code][0], at, frames)
            self.next_tx[band] += 1 / self.cfg[band.lower() + "_rate"]
        self._deliver(t)
        self.now = t

    def snapshot(self):
        return dict(
            stats=self.stats,
            held=sorted(self.held),
            book=BOOK,
            events=list(self.recent)[:15],
            inbox=self.inbox,
            last_code=self.last_code,
            last_manual=self.last_manual,
            queued=sum(map(len, self.queue.values())),
            pending=len(self.pending),
            next_lf=max(0, self.next_tx["LF"] - self.now),
            hf_size=HF.size,
        )

    def csv(self):
        out = io.StringIO()
        keys = [
            "seq",
            "band",
            "src",
            "dst",
            "tx",
            "end",
            "hz",
            "meters",
            "size",
            "result",
            "custom",
            "code",
            "phrase",
            "telemetry",
        ]
        writer = csv.DictWriter(out, fieldnames=keys)
        writer.writeheader()
        for e in self.events:
            writer.writerow(
                dict(
                    e, telemetry=json.dumps(e["telemetry"]) if "telemetry" in e else ""
                )
            )
        return out.getvalue().encode("utf-8-sig")
