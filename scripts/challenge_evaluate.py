"""Score frozen estimators and frozen rules on later grouped experiments."""

import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
)
from ml.engine import investigate, model, normalize
from ml.features import features, topology
from scripts.collect import DATA as ORIGINAL
from scripts.challenge_collect import DATA
from scripts.train import binary


def read(path):
    with gzip.open(path, "rt") as f:
        return [json.loads(line) for line in f]


def first_crossings(spans, b):
    # Re-evaluate completed request groups in arrival order within the same window.
    traces = defaultdict(list)
    for s in spans:
        traces[s["trace_id"]].append(s)
    observed = []
    first = {}
    for trace in sorted(
        traces.values(), key=lambda r: max(s["ts"] + s["duration_ms"] / 1000 for s in r)
    ):
        observed.extend(trace)
        vals = features(observed)
        if vals:
            scores = -b["detector"].score_samples(
                [normalize(b, n, v) for n, v in vals.items()]
            )
            end = max(s["ts"] + s["duration_ms"] / 1000 for s in trace)
            for n, score in zip(vals, scores):
                if score >= b["threshold"]:
                    first.setdefault(n, end)
    return first


def main():
    b = model()
    classes = b["classes"]
    old = read(ORIGINAL)
    windows = read(DATA)
    healthy = []
    cx = []
    cy = []
    seen = set()
    group_ids = defaultdict(set)
    temporal = defaultdict(list)
    for w in [*old, *windows]:
        current = {s["trace_id"] for s in w["spans"]}
        assert not current.intersection(seen), "A trace occurs in multiple windows"
        seen.update(current)
    for w in old:
        t = w["truth"]
        group_ids[t["run"]].add(
            "training" if t["run"] < 36 else "validation" if t["run"] < 48 else "test"
        )
        temporal[t["run"]].extend(s["ts"] for s in w["spans"])
        if t["run"] >= 36:
            continue
        for n, v in features(w["spans"]).items():
            x = normalize(b, n, v)
            if t["phase"] != "fault" or n not in (t["root"], "gateway"):
                healthy.append(x)
            if t["phase"] == "fault" and n == t["root"]:
                cx.append(x)
                cy.append(t["category"])
    assert all(len(s) == 1 for s in group_ids.values())
    for i in range(59):
        assert max(temporal[i]) < min(temporal[i + 1])
    assert max(temporal[59]) < min(s["ts"] for w in windows for s in w["spans"])
    center = np.median(healthy, axis=0)
    spread = np.maximum(
        np.median(abs(healthy - center), axis=0), [0.05, 0.05, 0.02, 0.02, 0.02]
    )
    logistic = LogisticRegression(max_iter=500).fit(cx, cy)
    y = []
    det = defaultdict(list)
    scores = defaultdict(list)
    ranks = defaultdict(list)
    known = []
    xpred = []
    lpred = []
    unknown = []
    declined = 0
    starts = {}
    hits = defaultdict(dict)
    for w in windows:
        spans = w["spans"]
        t = w["truth"]
        fault = t["phase"] == "fault"
        root = t["root"]
        run = t["run"]
        result = investigate(spans, b)
        edges = topology(spans)
        if fault:
            starts.setdefault(run, min(s["ts"] for s in spans))
        for r in result:
            n = r["service"]
            x = list(r["normalized"].values())
            affected = fault and n in (root, "gateway")
            y.append(affected)
            methods = {
                "forest": (r["anomaly"], r["anomalous"]),
                "static": (max(x[0] / 2, x[2] / 0.15), x[0] > 2 or x[2] > 0.15),
                "robust": (
                    float(np.max((x - center) / spread)),
                    np.max((x - center) / spread) > 6,
                ),
            }
            for m, (score, flag) in methods.items():
                det[m].append(flag)
                scores[m].append(score)
                if affected and flag:
                    hits[m].setdefault(
                        run,
                        max(s["ts"] + s["duration_ms"] / 1000 for s in spans)
                        - starts[run],
                    )
            if fault and n == root:
                if t["category"] in classes:
                    known.append(t["category"])
                    xpred.append(r["leading_class"])
                    lpred.append(logistic.predict([x])[0])
                    declined += r["category"] == "unknown"
                else:
                    unknown.append(r["category"])
        if t["index"] == 2:
            first = first_crossings(spans, b)
            methods = defaultdict(dict)
            for r in result:
                n = r["service"]
                e = r["evidence"]
                x = list(r["normalized"].values())
                sev = np.clip((r["anomaly"] - b["threshold"] + 0.1) / 0.25, 0, 1)
                local_t = np.clip((x[1] - 1) / 4, 0, 1)
                child = max(
                    (e["errors"] / e["calls"] for e in edges if e["caller"] == n),
                    default=0,
                )
                old_error = max(0, x[2] - child)
                for k, v in {
                    "matched_parent": r["score"],
                    "previous": r["score"] + 0.4 * (old_error - r["local_error"]),
                    "omit_local_error": r["score"] - 0.4 * r["local_error"],
                    "omit_exclusive_time": r["score"] - 0.35 * local_t,
                    "omit_anomaly": r["score"] - 0.20 * sev,
                    "anomaly": r["anomaly"],
                    "error_rate": x[2],
                    "relative_latency": x[0],
                }.items():
                    methods[k][n] = v
            methods["first_anomalous"] = {n: -stamp for n, stamp in first.items()}
            for k, values in methods.items():
                ordered = sorted(values, key=lambda n: (-round(values[n], 4), n))
                ranks[k].append(ordered.index(root) + 1 if root in ordered else None)
    out = dict(
        sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
        runs=len(starts),
        windows=len(windows),
        service_windows=len(y),
        spans=sum(len(w["spans"]) for w in windows),
        cutoff=b["threshold"],
        detectors={},
        rankers={},
    )
    for k, p in det.items():
        delays = list(hits[k].values())
        out["detectors"][k] = {
            **binary(y, p),
            "average_precision": average_precision_score(y, scores[k]),
            "event_recall": len(delays) / len(starts),
            "median_time_to_first_flag_seconds": float(np.median(delays))
            if delays
            else None,
        }
    for k, rr in ranks.items():
        out["rankers"][k] = dict(
            top1=sum(r == 1 for r in rr) / len(rr),
            top3=sum(bool(r and r <= 3) for r in rr) / len(rr),
            mrr=sum(1 / r for r in rr if r) / len(rr),
            coverage=sum(r is not None for r in rr) / len(rr),
        )
    out["classification"] = {
        k: dict(
            report=classification_report(
                known, p, labels=classes, output_dict=True, zero_division=0
            ),
            confusion=confusion_matrix(known, p, labels=classes).tolist(),
        )
        for k, p in [("xgboost", xpred), ("logistic", lpred)]
    }
    out.update(
        classes=classes,
        known_windows=len(known),
        known_abstentions=declined,
        novel_windows=len(unknown),
        novel_abstentions=unknown.count("unknown"),
    )
    Path("artifacts/challenge.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out["detectors"], out["rankers"])


if __name__ == "__main__":
    main()
