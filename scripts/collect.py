"""Collect repeatable experiments. Latencies and random trace IDs vary across captures."""

import gzip
import json
from pathlib import Path
import random
from demo.checkout import Checkout, LEAVES, SCENARIOS

DATA = Path("data/checkout.jsonl.gz")


def collect():
    DATA.parent.mkdir(exist_ok=True)
    with gzip.open(DATA, "wt") as sink, Checkout() as app:
        rng = random.Random(71)
        for block in range(15):
            scenarios = list(SCENARIOS)
            rng.shuffle(scenarios)
            for i, scenario in enumerate(scenarios):
                target = LEAVES[(block + i) % 3]
                level = 1 + block % 3
                concurrency = 1 + block % 3
                for phase in ("healthy", "fault", "fault", "recovery"):
                    if phase == "fault":
                        app.set_fault(scenario, target, level, 10)
                    else:
                        app.fault = None
                    spans = app.window(concurrency)
                    truth = dict(
                        run=4 * block + i,
                        phase=phase,
                        category=scenario,
                        root=target,
                        intensity=level,
                        concurrency=concurrency,
                    )
                    sink.write(
                        json.dumps(
                            dict(truth=truth, spans=spans), separators=(",", ":")
                        )
                        + "\n"
                    )
            print(f"Collected block {block + 1}/15", flush=True)


if __name__ == "__main__":
    collect()
