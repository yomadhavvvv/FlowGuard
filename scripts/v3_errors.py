"""Inspect historical challenge errors before developing replacement policies."""

import json
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
from ml.engine import investigate
from scripts.challenge_evaluate import read
from scripts.challenge_collect import DATA
from scripts.collect import DATA as ORIGINAL


def main():
    groups = defaultdict(list)
    counts = Counter()
    misses = []
    classification = Counter()
    for dataset, path in [("original", ORIGINAL), ("challenge", DATA)]:
        for w in read(path):
            t = w["truth"]
            rows = investigate(w["spans"])
            for r in rows:
                active = t["phase"] == "fault" and r["service"] in (
                    "gateway",
                    t["root"],
                )
                groups[dataset + ("/affected" if active else "/healthy")].append(
                    list(r["normalized"].values())
                )
                if dataset == "challenge":
                    label = (
                        "fp"
                        if r["anomalous"] and not active
                        else "fn"
                        if active and not r["anomalous"]
                        else "correct"
                    )
                    counts[(label, t["phase"], r["service"])] += 1
                    if active and r["service"] == t["root"]:
                        classification[(t["category"], r["category"])] += 1
            if (
                dataset == "challenge"
                and t["index"] == 2
                and rows[0]["service"] != t["root"]
            ):
                target = next((r for r in rows if r["service"] == t["root"]), None)
                misses.append(
                    dict(
                        run=t["run"],
                        truth=t["root"],
                        category=t["category"],
                        leader=rows[0]["service"],
                        leader_score=rows[0]["score"],
                        root_score=target["score"] if target else None,
                        root_errors=target["local_error"] if target else None,
                        leader_exclusive_ratio=rows[0]["normalized"][
                            "exclusive_p95_ms"
                        ],
                    )
                )
    report = dict(
        misses=misses,
        counts={"/".join(k): v for k, v in counts.items()},
        classification={"/".join(k): v for k, v in classification.items()},
        percentiles={
            k: np.percentile(v, [50, 90, 99], axis=0).round(3).tolist()
            for k, v in groups.items()
        },
    )
    Path("artifacts/v3_error_analysis.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(len(misses), misses[:3], report["percentiles"])


if __name__ == "__main__":
    main()
