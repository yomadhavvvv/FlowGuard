"""Prospectively specified challenge; preserve the original models and data."""

import gzip
import json
import random
import time
from pathlib import Path
from demo.checkout import Checkout, LEAVES, SCENARIOS

DATA = Path("data/challenge.jsonl.gz")


class ChallengeCheckout(Checkout):
    """Offline experiment only. All destinations remain fixed loopback listeners."""

    def service_delay(self, service):
        return super().service_delay(service) * self.noise

    def dependencies(self):
        return self.route

    def fault_response(self, kind, level):
        if self.random.random() > self.probability:
            return 200
        if kind in ("latency", "deadline"):
            time.sleep(self.delay)
        return {
            "latency": 200,
            "errors": 503,
            "backpressure": 429,
            "deadline": 504,
            "validation": 422,
        }[kind]


def main():
    rng = random.Random(508)
    with gzip.open(DATA, "wt") as out:
        for block in range(10):
            classes = [*SCENARIOS, "validation"]
            rng.shuffle(classes)
            for i, category in enumerate(classes):
                run = block * 5 + i
                root = LEAVES[run % 3]
                with ChallengeCheckout(6000 + run) as lab:
                    lab.route = list(LEAVES)
                    if run % 2:
                        lab.route.remove(next(s for s in LEAVES if s != root))
                    if run % 3 == 1:
                        lab.route.append(next(s for s in LEAVES if s != root))
                    for index, phase in enumerate(
                        ("healthy", "healthy", "fault", "fault", "fault", "recovery")
                    ):
                        lab.noise = 1.7 if index == 1 else rng.uniform(0.7, 1.4)
                        concurrency = 6 if index == 1 else rng.choice([1, 2, 4, 5])
                        lab.probability = 0.18 + 0.18 * max(0, index - 2)
                        lab.delay = 0.002 + 0.003 * max(0, index - 2)
                        lab.fault = (
                            (category, root, 1, time.monotonic() + 5)
                            if phase == "fault"
                            else None
                        )
                        observed = lab.window(concurrency)
                        spans = [
                            s
                            for s in observed
                            if rng.random() > 0.08
                            and not (
                                run % 10 == 0 and s["service"] == root and index == 2
                            )
                        ]
                        truth = dict(
                            run=run,
                            root=root,
                            category=category,
                            phase=phase,
                            index=index,
                            concurrency=concurrency,
                        )
                        out.write(
                            json.dumps(
                                dict(truth=truth, spans=spans), separators=(",", ":")
                            )
                            + "\n"
                        )


if __name__ == "__main__":
    main()
