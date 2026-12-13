"""One feature contract for offline and online analysis, with no scenario metadata."""

from collections import defaultdict
import numpy as np

FEATURES = [
    "p95_ms",
    "exclusive_p95_ms",
    "error_fraction",
    "throttled_fraction",
    "deadline_fraction",
]


def features(spans):
    # Subtract the union of observed child intervals, clipping to the parent.
    children = defaultdict(list)
    for span in spans:
        children[(span["trace_id"], span.get("parent_id"))].append(span)
    groups = defaultdict(list)
    for s in spans:
        start = s["ts"]
        end = start + s["duration_ms"] / 1000
        merged_end = start
        occupied = 0
        for c in sorted(children[(s["trace_id"], s["span_id"])], key=lambda x: x["ts"]):
            a, b = max(start, c["ts"]), min(end, c["ts"] + c["duration_ms"] / 1000)
            occupied += max(0, b - max(a, merged_end))
            merged_end = max(merged_end, b)
        groups[s["service"]].append(
            [
                s["duration_ms"],
                max(0, s["duration_ms"] - 1000 * occupied),
                s["status"] >= 400,
                s["status"] == 429,
                s["status"] == 504,
            ]
        )
    result = {}
    for name, rows in groups.items():
        if len(rows) >= 4:
            a = np.array(rows)
            result[name] = [
                *np.percentile(a[:, :2], 95, axis=0).tolist(),
                *a[:, 2:].mean(axis=0).tolist(),
            ]
    return result


def topology(spans):
    index = {(s["trace_id"], s["span_id"]): s["service"] for s in spans}
    edges = defaultdict(list)
    for s in spans:
        caller = index.get((s["trace_id"], s.get("parent_id")))
        if caller:
            edges[(caller, s["service"])].append(s)
    return [
        dict(
            caller=a,
            callee=b,
            calls=len(rows),
            errors=sum(s["status"] >= 400 for s in rows),
            p95_ms=float(np.percentile([s["duration_ms"] for s in rows], 95)),
        )
        for (a, b), rows in sorted(edges.items())
    ]
