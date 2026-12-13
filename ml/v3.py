"""Shared V3 inference contract. Accept observed spans and prior observed context only."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import joblib
import numpy as np
from .features import FEATURES, features, topology
from .engine import ACTIONS, model as legacy_model, normalize

BUNDLE = Path("artifacts/checkout_v3.joblib")
NAMES = [
    *FEATURES,
    "local_error",
    "direct_error",
    "other_client_error",
    "tail_ratio",
    "peer_ratio",
    "orphan_fraction",
    "log_rate",
    "adjusted_p95",
    "adjusted_exclusive",
    "prev_error",
    "prev_exclusive",
    "ewma_exclusive",
    "dependency_ms",
]
BASE = list(range(5))
FULL = list(range(len(NAMES)))


@lru_cache(maxsize=1)
def bundle():
    return joblib.load(BUNDLE)


def observe(spans):
    raw = features(spans)
    groups = defaultdict(list)
    for s in spans:
        groups[s["service"]].append(s)
    keys = {(s["trace_id"], s["span_id"]) for s in spans}
    failed = {(s["trace_id"], s.get("parent_id")) for s in spans if s["status"] >= 400}
    result = {}
    for name, v in raw.items():
        obs = groups[name]
        n = len(obs)
        local = [
            s
            for s in obs
            if s["status"] >= 400 and (s["trace_id"], s["span_id"]) not in failed
        ]
        elapsed = max(s["ts"] + s["duration_ms"] / 1000 for s in obs) - min(
            s["ts"] for s in obs
        )
        result[name] = dict(
            raw=v,
            local=len(local) / n,
            direct=sum(s["status"] != 502 for s in local) / n,
            other=sum(400 <= s["status"] < 500 and s["status"] != 429 for s in obs) / n,
            tail=v[0] / max(0.1, np.median([s["duration_ms"] for s in obs])),
            orphan=sum(
                bool(s.get("parent_id")) and (s["trace_id"], s["parent_id"]) not in keys
                for s in obs
            )
            / n,
            rate=np.log1p(n / max(0.001, elapsed)),
            n=n,
            trace=max(obs, key=lambda s: (s["status"] >= 400, s["duration_ms"]))[
                "trace_id"
            ],
        )
    return result


def vectorize(obs, b, previous):
    normalized = {
        name: normalize(legacy_model(), name, s["raw"]) for name, s in obs.items()
    }
    result = {}
    for name, s in obs.items():
        v = normalized[name]
        ref = b["references"].get(name, b["references"]["*"])
        base = ref["high"] if s["rate"] >= ref["cut"] else ref["low"]
        adj = s["raw"][0] / base[0], s["raw"][1] / base[1]
        p = previous.get(name, {})
        last = p.get("exclusive", 1.0)
        others = [n[1] for k, n in normalized.items() if k != name]
        result[name] = [
            *v,
            s["local"],
            s["direct"],
            s["other"],
            s["tail"],
            v[1] / max(0.1, np.median(others) if others else 1.0),
            s["orphan"],
            s["rate"],
            *adj,
            p.get("error", 0.0),
            last,
            0.65 * adj[1] + 0.35 * p.get("ewma", 1.0),
            max(0, s["raw"][0] - s["raw"][1]),
        ]
    return result


def context(x):
    return dict(error=float(x[2]), exclusive=float(x[13]), ewma=float(x[16]))


def detector_scores(X, b):
    X = np.asarray(X)
    z = np.max((X[:, :5] - b["center"]) / b["spread"], axis=1)
    limit = np.maximum(X[:, 0] / 2, X[:, 2] / 0.15)
    adaptive = np.maximum(X[:, 12] / 1.8, X[:, 2] / 0.15)
    ewma = np.maximum(X[:, 16] / 1.55, (0.75 * X[:, 2] + 0.25 * X[:, 14]) / 0.13)
    result = {"fixed": limit, "mad": z, "adaptive": adaptive, "ewma": ewma}
    return result


def detector(X, b, name):
    if name == "legacy_forest":
        return -legacy_model()["detector"].score_samples(np.asarray(X)[:, :5])
    if name == "new_forest":
        return -b["forest"].score_samples(X)
    if name == "hybrid":
        return np.maximum(
            detector_scores(X, b)["adaptive"],
            (-b["forest"].score_samples(X) - 0.45) * 4,
        )
    return detector_scores(X, b)[name]


def rank_score(x, anomaly, name):
    local = x[5]
    direct = x[6]
    own = np.clip((x[13] - 1) / 3, 0, 1)
    peer = np.clip((x[9] - 1) / 3, 0, 1)
    if name == "error":
        return x[2]
    if name == "latency":
        return x[0]
    if name == "anomaly":
        return anomaly
    if name == "local":
        return 0.65 * local + 0.35 * own
    if name == "peer":
        return 0.55 * direct + 0.35 * peer + 0.10 * own
    if name == "no_error":
        return 0.75 * peer + 0.25 * own
    if name == "no_peer":
        return 0.8 * direct + 0.2 * own
    raise ValueError(name)


def probabilities(est, X, temp):
    p = np.clip(est.predict_proba(X), 1e-9, 1) ** (1 / temp)
    return p / p.sum(axis=1, keepdims=True)


def classify(p, x, b):
    top = b["classes"][int(np.argmax(p))]
    abstain = max(p) < b["confidence"] or (b["reject_other"] and x[7] > 0)
    return top, "unknown" if abstain else top


def investigate(spans, previous=None):
    b = bundle()
    obs = observe(spans)
    if not obs:
        return []
    vectors = vectorize(obs, b, previous or {})
    names = sorted(obs)
    X = np.array([vectors[n] for n in names])
    signal = detector(X, b, b["detector_name"])
    cols = b["columns"]
    est = b["classifier"]
    probs = probabilities(est, X[:, cols], b["temperature"])
    edges = topology(spans)
    rows = []
    for i, n in enumerate(names):
        x = X[i]
        s = obs[n]
        p = probs[i]
        top, cat = classify(p, x, b)
        perturb = np.repeat(x[cols][None, :], len(cols), axis=0)
        np.fill_diagonal(perturb, b["replacement"])
        deltas = (
            p.max() - probabilities(est, perturb, b["temperature"])[:, np.argmax(p)]
        )
        rows.append(
            dict(
                service=n,
                score=float(rank_score(x, signal[i], b["ranker"])),
                anomaly=float(signal[i]),
                anomalous=bool(signal[i] >= b["cutoff"]),
                category=cat,
                leading_class=top,
                confidence=float(p.max()),
                evidence=dict(zip(FEATURES, s["raw"])),
                model_version="checkout-v3",
                explanation_kind="probability_replacement",
                explanation={NAMES[j]: float(d) for j, d in zip(cols, deltas)},
                normalized=dict(zip(NAMES, x.tolist())),
                history=context(x),
                observed_spans=s["n"],
                local_error=s["local"],
                downstream=[e["callee"] for e in edges if e["caller"] == n],
                trace_id=s["trace"],
                recommendation=ACTIONS[cat],
            )
        )
    return sorted(rows, key=lambda r: (-r["score"], r["service"]))
