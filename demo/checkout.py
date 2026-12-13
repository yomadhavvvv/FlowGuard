"""Loopback-only instrumented HTTP checkout. Controls live outside telemetry."""

import concurrent.futures
import http.client
import json
import random
import secrets
import threading
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LEAVES = ("inventory", "payments", "shipping")
SCENARIOS = ("latency", "errors", "backpressure", "deadline")
WINDOW = 8


def request(port, parent):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        client.request("GET", "/checkout", headers={"traceparent": parent})
        response = client.getresponse()
        return response.status, json.loads(response.read())
    finally:
        client.close()


class Checkout:
    def __init__(self, seed=17):
        self.random = random.Random(seed)
        self.fault = None
        self.ports = {}
        self.stack = ExitStack()

    def __enter__(self):
        for name in (*LEAVES, "gateway"):
            server = ThreadingHTTPServer(("127.0.0.1", 0), self.handler(name))
            thread = threading.Thread(
                target=server.serve_forever, args=(0.05,), daemon=True
            )
            thread.start()
            self.ports[name] = server.server_port
            self.stack.callback(server.server_close)
            self.stack.callback(server.shutdown)
        return self

    def __exit__(self, *args):
        self.stack.close()

    def set_fault(self, kind, target, intensity, seconds):
        if (
            kind not in SCENARIOS
            or target not in LEAVES
            or not 1 <= intensity <= 3
            or not 0 < seconds <= 120
        ):
            raise ValueError("Unsupported demo parameters")
        self.fault = (kind, target, intensity, time.monotonic() + seconds)

    def service_delay(self, service):
        return self.random.uniform(0.001, 0.004)

    def dependencies(self):
        return LEAVES

    def fault_response(self, kind, level):
        if self.random.random() >= 0.65 + level * 0.1:
            return 200
        if kind in ("latency", "deadline"):
            time.sleep(0.012 + level * 0.009)
        return {"latency": 200, "errors": 503, "backpressure": 429, "deadline": 504}[
            kind
        ]

    def handler(self, service):
        lab = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != "/checkout":
                    self.send_error(404)
                    return
                _, trace, parent, _ = self.headers["traceparent"].split("-")
                span = secrets.token_hex(8)
                header = f"00-{trace}-{span}-01"
                start = time.time()
                children = []
                status = 200
                time.sleep(lab.service_delay(service))
                fault = lab.fault
                if service == "gateway":
                    for leaf in lab.dependencies():
                        code, records = request(lab.ports[leaf], header)
                        children.extend(records)
                        if code >= 400:
                            status = 502
                elif fault and fault[1] == service and time.monotonic() < fault[3]:
                    kind, _, level, _ = fault
                    status = lab.fault_response(kind, level)
                duration = (time.time() - start) * 1000
                record = dict(
                    service=service,
                    trace_id=trace,
                    span_id=span,
                    parent_id=parent if service != "gateway" else None,
                    ts=start,
                    duration_ms=round(duration, 3),
                    status=status,
                )
                data = json.dumps([record, *children]).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        return Handler

    def window(self, concurrency=2):
        def one(_):
            trace = secrets.token_hex(16)
            header = f"00-{trace}-{secrets.token_hex(8)}-01"
            return request(self.ports["gateway"], header)[1]

        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            return [
                record for trace in pool.map(one, range(WINDOW)) for record in trace
            ]
