"""Independent measured experiments. Never overwrite an existing split."""

import argparse
import gzip
import json
import random
import time
from pathlib import Path
from demo.checkout import LEAVES, SCENARIOS
from scripts.challenge_collect import ChallengeCheckout

SPLITS = {"development": (91201, 60), "validation": (91202, 30), "final": (91203, 40)}


def path(split):
    return Path("data") / f"v3_{split}.jsonl.gz"


class Workload(ChallengeCheckout):
    def fault_response(self, kind, level):
        status = super().fault_response(kind, level)
        return 409 if self.novel_conflict and status == 422 else status

    def service_delay(self, service):
        delay = super().service_delay(service)
        if service == self.secondary and self.random.random() < 0.35:
            delay += 0.009
        return delay


def collect(split):
    destination = path(split)
    if destination.exists():
        raise SystemExit(f"{destination} already exists")
    seed, runs = SPLITS[split]
    rng = random.Random(seed)
    with gzip.open(destination.with_suffix(".pending"), "wt") as out:
        for block in range(runs // 5):
            categories = [*SCENARIOS, "validation"]
            rng.shuffle(categories)
            for i, kind in enumerate(categories):
                run = block * 5 + i
                root = LEAVES[rng.randrange(3)]
                secondary = (
                    next(s for s in LEAVES if s != root) if run % 5 == 2 else None
                )
                length = rng.choice([2, 3, 4])
                strength = rng.uniform(0.13, 0.75)
                with Workload(seed * 100 + run) as lab:
                    lab.novel_conflict = split == "final"
                    lab.route = list(LEAVES)
                    rng.shuffle(lab.route)
                    if run % 3 == 0:
                        lab.route.remove(
                            next(s for s in lab.route if s not in (root, secondary))
                        )
                    if run % 4 == 1:
                        lab.route.append(lab.route[-1])
                    phases = (
                        ["healthy", "healthy"]
                        + ["fault"] * length
                        + ["recovery", "recovery"]
                    )
                    for index, phase in enumerate(phases):
                        active = phase == "fault"
                        step = max(0, index - 2)
                        lab.secondary = secondary if active else None
                        lab.noise = rng.uniform(0.7, 1.5) * (1.45 if index == 1 else 1)
                        concurrency = (
                            rng.choice([1, 2, 4, 5])
                            if index != 1
                            else (8 if split == "final" else 6)
                        )
                        lab.probability = min(0.95, strength + 0.11 * step)
                        lab.delay = rng.uniform(0.002, 0.019) * (1 + 0.35 * step)
                        lab.fault = (
                            (kind, root, 1, time.monotonic() + 5) if active else None
                        )
                        true_spans = lab.window(concurrency)
                        spans = [
                            s
                            for s in true_spans
                            if rng.random() > 0.08
                            and not (
                                run % 10 == 0 and index == 2 and s["service"] == root
                            )
                        ]
                        out.write(
                            json.dumps(
                                {
                                    "spans": spans,
                                    "truth": dict(
                                        run=run,
                                        phase=phase,
                                        index=index,
                                        root=root,
                                        secondary=lab.secondary,
                                        category=kind,
                                        activation=lab.probability,
                                        delay=lab.delay,
                                        concurrency=concurrency,
                                    ),
                                },
                                separators=(",", ":"),
                            )
                            + "\n"
                        )
    destination.with_suffix(".pending").replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=SPLITS)
    collect(parser.parse_args().split)
