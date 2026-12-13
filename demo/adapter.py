"""Send one measured checkout window to a connected application via the JSON API.
Run with FLOWGUARD_URL and FLOWGUARD_KEY in the environment. The checkout traffic
itself always stays on fixed loopback endpoints inside demo.checkout.
"""

import json
import os
import urllib.request
from .checkout import Checkout


def main():
    base = os.getenv("FLOWGUARD_URL", "http://127.0.0.1:3000").rstrip("/")
    with Checkout() as checkout:
        spans = checkout.window()
    records = {"traces": spans, "metrics": [], "logs": []}
    for s in spans:
        common = dict(service=s["service"], ts=s["ts"], eid=s["span_id"])
        records["metrics"].append(
            common
            | dict(name="http.server.duration", unit="ms", value=s["duration_ms"])
        )
        records["logs"].append(
            common
            | dict(level="INFO", message=f"HTTP {s['status']}", trace_id=s["trace_id"])
        )
    for kind, events in records.items():
        req = urllib.request.Request(
            base + "/api/v1/ingest/" + kind,
            data=json.dumps(events).encode(),
            headers={
                "Authorization": "Bearer " + os.environ["FLOWGUARD_KEY"],
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=10) as res:
            print(kind, json.load(res))


if __name__ == "__main__":
    main()
