"""Evaluate the frozen V3 bundle and the shipped historical policies on identical final windows."""

import json, time
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
)
from ml import v3
from ml import engine
from .v3_train import CLASSES, affected, rank_stats, checksum
from .v3_collect import path, SPLITS
from .challenge_evaluate import first_crossings, read
from .train import binary


def main():
    selection = json.loads(Path("artifacts/v3_selection.json").read_text())
    assert checksum(v3.BUNDLE) == selection["bundle_sha256"]
    ids = set()
    last = -1
    manifest = {}
    for label, p in [
        ("original", Path("data/checkout.jsonl.gz")),
        ("challenge", Path("data/challenge.jsonl.gz")),
        *[(s, path(s)) for s in SPLITS],
    ]:
        windows = read(p)
        timestamps = []
        spans_count = 0
        for w in windows:
            s = w["spans"]
            keys = {r["trace_id"] for r in s}
            assert not ids.intersection(keys)
            ids.update(keys)
            timestamps.extend(r["ts"] for r in s)
            spans_count += len(s)
        assert min(timestamps) > last
        last = max(timestamps)
        manifest[label] = dict(
            sha256=checksum(p),
            runs=len({w["truth"]["run"] for w in windows}),
            windows=len(windows),
            spans=spans_count,
            start=min(timestamps),
            end=last,
        )
    b = v3.bundle()
    m = engine.model()
    signals = defaultdict(list)
    flags = defaultdict(list)
    y = []
    names = [
        "v3",
        "legacy_forest",
        "original_fixed",
        "adaptive",
        "ewma",
        "mad",
        "new_forest",
        "hybrid",
    ]
    delays = {n: {} for n in names}
    starts = {}
    rk = defaultdict(list)
    timings = defaultdict(list)
    categories = []
    outputs = defaultdict(list)
    leading = defaultdict(list)
    slices = defaultdict(list)
    run_default = None
    history = {}
    for w in windows:
        t = w["truth"]
        spans = w["spans"]
        run = t["run"]
        root = t["root"]
        if run != run_default:
            history = {}
            run_default = run
        if t["phase"] == "fault":
            starts.setdefault(run, min(s["ts"] for s in spans))
        rc = {}
        for name, fn in [
            ("legacy", lambda: engine.investigate(spans)),
            ("v3", lambda: v3.investigate(spans, history)),
        ]:
            now = time.perf_counter()
            rc[name] = fn()
            timings[name].append(1000 * (time.perf_counter() - now))
        old = {r["service"]: r for r in rc["legacy"]}
        new = {r["service"]: r for r in rc["v3"]}
        assert set(old) == set(new)
        history = {n: r["history"] for n, r in new.items()}
        services = sorted(new)
        X = np.array([list(new[n]["normalized"].values()) for n in services])
        extra = {n: v3.detector(X, b, n) for n in names[3:]}
        for i, n in enumerate(services):
            active = affected(t, n)
            y.append(active)
            r = new[n]
            o = old[n]
            z = max(X[i, 0] / 2, X[i, 2] / 0.15)
            scores = {
                "v3": (r["anomaly"], r["anomalous"]),
                "legacy_forest": (o["anomaly"], o["anomalous"]),
                "original_fixed": (z, z > 1),
            }
            scores.update(
                {
                    k: (v[i], v[i] >= selection["detectors"][k]["cutoff"])
                    for k, v in extra.items()
                }
            )
            for k, (s, flag) in scores.items():
                signals[k].append(s)
                flags[k].append(flag)
                if flag and active:
                    delays[k].setdefault(
                        run,
                        max(a["ts"] + a["duration_ms"] / 1000 for a in spans)
                        - starts[run],
                    )
            slices[t["phase"]].append((active, r["anomalous"]))
            if t["phase"] == "fault" and n == root:
                categories.append(
                    t["category"] if t["category"] in CLASSES else "unknown"
                )
                for k, item in [("v3", r), ("legacy", o)]:
                    outputs[k].append(item["category"])
                    leading[k].append(item["leading_class"])
        if t["index"] == 2:
            first = first_crossings(spans, m)
            methods = {
                "v3": [r["service"] for r in rc["v3"]],
                "legacy": [r["service"] for r in rc["legacy"]],
                "first_anomalous": sorted(first, key=lambda n: (first[n], n)),
                "highest_anomaly": sorted(old, key=lambda n: (-old[n]["anomaly"], n)),
                "highest_error": sorted(
                    old, key=lambda n: (-old[n]["evidence"]["error_fraction"], n)
                ),
                "relative_latency": sorted(
                    old, key=lambda n: (-old[n]["normalized"]["p95_ms"], n)
                ),
            }
            for k, ordered in methods.items():
                rk[k].append(ordered.index(root) + 1 if root in ordered else None)
    detectors = {
        k: {
            **binary(np.asarray(y), p),
            "average_precision": average_precision_score(y, signals[k]),
            "event_recall": len(delays[k]) / len(starts),
            "median_first_flag_s": np.median(list(delays[k].values()))
            if delays[k]
            else None,
        }
        for k, p in flags.items()
    }
    cls = {}
    known = np.array(categories) != "unknown"
    for n in ("legacy", "v3"):
        yt = np.array(categories)
        yp = np.array(outputs[n])
        raw = np.array(leading[n])
        all_labels = [*CLASSES, "unknown"]
        cls[n] = dict(
            forced_known=classification_report(
                yt[known], raw[known], labels=CLASSES, output_dict=True, zero_division=0
            ),
            selective=classification_report(
                yt, yp, labels=all_labels, output_dict=True, zero_division=0
            ),
            confusion=confusion_matrix(yt, yp, labels=all_labels).tolist(),
            unknown_rejected=int(np.sum((yp == "unknown") & ~known)),
            unknown_count=int(sum(~known)),
            known_abstentions=int(np.sum((yp == "unknown") & known)),
            known_count=int(sum(known)),
        )
    out = dict(
        manifest=manifest,
        seeds=SPLITS,
        selected=selection["selected"],
        bundle_sha256=selection["bundle_sha256"],
        service_windows=len(y),
        detectors=detectors,
        classifiers=cls,
        classes=[*CLASSES, "unknown"],
        rankers={k: rank_stats(v) for k, v in rk.items()},
        investigation_ms={
            k: dict(p50=np.median(v), p95=np.percentile(v, 95))
            for k, v in timings.items()
        },
    )
    Path("artifacts/v3_final.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out["detectors"]["v3"], out["rankers"]["v3"])


if __name__ == "__main__":
    main()
