#!/usr/bin/env python3
"""Fake llama.cpp server for trying the dashboard without a model or a GPU.

Serves monitor.html plus simulated /metrics, /slots and /hw, so you can see
every state of the dashboard (idle, prompt prefill, generating) in a browser.

    python3 mock-server.py                 # http://localhost:8089/monitor.html
    python3 mock-server.py --router        # like llama-server router mode:
                                           # /metrics and /slots need ?model=NAME
    python3 mock-server.py --slots 8 --port 9000

With --router, open monitor.html?model=demo-model
Add &hw=http://localhost:8089 to either URL to show the hardware cards.

Standard library only.
"""
import argparse
import json
import math
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "demo-model"


class Sim:
    """A few slots that loop: idle -> prefill -> generating -> idle."""

    def __init__(self, n_slots, seed):
        self.rng = random.Random(seed)
        self.lock = threading.Lock()
        self.t = time.time()
        self.slots = [self._idle(i, self.rng.uniform(0, 6)) for i in range(n_slots)]
        self.gen_total = 0.0
        self.prompt_total = 0.0
        self.gen_seconds = 0.0
        self.prompt_seconds = 0.0
        self.decodes = 0
        self.busy_sum = 0

    def _idle(self, i, wait):
        return {"id": i, "state": "idle", "left": wait, "decoded": 0.0,
                "target": 0, "speed": 0.0, "prompt": 0}

    def step(self):
        with self.lock:
            now = time.time()
            dt = min(now - self.t, 2.0)
            self.t = now
            busy = 0
            for i, s in enumerate(self.slots):
                if s["state"] == "idle":
                    s["left"] -= dt
                    if s["left"] <= 0:
                        s.update(state="prefill", left=self.rng.uniform(2, 7),
                                 decoded=0.0, target=self.rng.randint(150, 900),
                                 speed=self.rng.uniform(38, 72),
                                 prompt=self.rng.randint(2000, 30000))
                elif s["state"] == "prefill":
                    busy += 1
                    s["left"] -= dt
                    self.prompt_seconds += dt
                    if s["left"] <= 0:
                        self.prompt_total += s["prompt"]
                        s["state"] = "gen"
                else:
                    busy += 1
                    made = s["speed"] * dt * self.rng.uniform(0.85, 1.15)
                    s["decoded"] += made
                    self.gen_total += made
                    self.gen_seconds += dt
                    if s["decoded"] >= s["target"]:
                        self.slots[i] = self._idle(i, self.rng.uniform(1, 8))
            if busy:
                self.decodes += 1
                self.busy_sum += busy

    def slots_json(self):
        out = []
        for s in self.slots:
            active = s["state"] != "idle"
            dec = int(s["decoded"])
            out.append({
                "id": s["id"], "n_ctx": 32768, "is_processing": active,
                "next_token": [{"n_decoded": dec if active else 0,
                                "n_remain": max(s["target"] - dec, 0) if active else 0,
                                "has_next_token": active}],
            })
        return out

    def metrics_text(self):
        gs = self.gen_total / self.gen_seconds if self.gen_seconds else 0
        ps = self.prompt_total / self.prompt_seconds if self.prompt_seconds else 0
        rows = [
            ("llamacpp:prompt_tokens_total", self.prompt_total),
            ("llamacpp:prompt_seconds_total", self.prompt_seconds),
            ("llamacpp:tokens_predicted_total", self.gen_total),
            ("llamacpp:tokens_predicted_seconds_total", self.gen_seconds),
            ("llamacpp:n_decode_total", self.decodes),
            ("llamacpp:n_busy_slots_per_decode", self.busy_sum),
            ("llamacpp:prompt_tokens_seconds", ps),
            ("llamacpp:predicted_tokens_seconds", gs),
            ("llamacpp:requests_processing", sum(s["state"] != "idle" for s in self.slots)),
            ("llamacpp:requests_deferred", 0),
        ]
        return "".join("%s %.3f\n" % r for r in rows)

    def hw_json(self):
        busy = sum(s["state"] != "idle" for s in self.slots) / max(len(self.slots), 1)
        wob = math.sin(time.time() / 3) * 4
        util = max(3, min(99, 12 + busy * 80 + wob))
        used = 11200 + busy * 900
        return {
            "gpu": {"util": "%d" % util, "temp": "%d" % (48 + busy * 22),
                    "power": "%.1f" % (60 + busy * 240), "power_limit": "360.0",
                    "fan": "%d" % (30 + busy * 35), "clock_gpu": "2610", "clock_mem": "15000",
                    "vram_used": "%d" % used, "vram_total": "16303", "vram_free": "%d" % (16303 - used)},
            "cpu": {"percent": round(9 + busy * 22 + wob, 1), "freq": "4200", "cores": "8", "threads": "16"},
            "ram": {"used": "18.6", "total": "64.0", "percent": 29.1},
            "disk": {"percent": 41.7},
        }


def make_handler(sim, router):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path in ("/", "/monitor.html"):
                with open(os.path.join(HERE, "monitor.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if u.path == "/hw":
                return self._send(200, json.dumps(sim.hw_json()), "application/json")
            if u.path in ("/models", "/v1/models"):
                names = [MODEL, "other-model"] if router else [MODEL]
                body = {"object": "list", "data": [{"id": n, "object": "model"} for n in names]}
                return self._send(200, json.dumps(body), "application/json")
            if u.path in ("/metrics", "/slots"):
                if router and q.get("model", [""])[0] != MODEL:
                    err = {"error": {"code": 400, "type": "invalid_request_error",
                                     "message": "model name is missing from the request"}}
                    return self._send(400, json.dumps(err), "application/json")
                sim.step()
                if u.path == "/metrics":
                    return self._send(200, sim.metrics_text(), "text/plain; version=0.0.4")
                return self._send(200, json.dumps(sim.slots_json()), "application/json")
            self._send(404, "not found", "text/plain")

    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8089)
    ap.add_argument("--slots", type=int, default=4)
    ap.add_argument("--router", action="store_true", help="require ?model=%s like router mode" % MODEL)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    sim = Sim(a.slots, a.seed)
    url = "http://localhost:%d/monitor.html" % a.port
    if a.router:
        url += "?model=" + MODEL
    print("Mock llama.cpp server running. Open " + url)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(sim, a.router)).serve_forever()


if __name__ == "__main__":
    main()
