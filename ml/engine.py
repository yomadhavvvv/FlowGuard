from functools import lru_cache
from pathlib import Path
import joblib
import numpy as np
from xgboost import DMatrix
from .features import FEATURES, features, topology

MODELS = Path("artifacts/models.joblib")
ACTIONS = {
    "latency": "Compare exclusive duration with recent traces and inspect slow local operations.",
    "errors": "Inspect the earliest failing child span and its service logs before changing routing.",
    "backpressure": "Check admission limits and queue depth before increasing concurrency.",
    "deadline": "Compare dependency duration with the caller deadline and review timeout budgets.",
    "unknown": "Collect more spans and compare the first local error with its parent operation.",
}


def normalize(bundle, name, values):
    base = bundle["reference"].get(name, bundle["reference"]["*"])
    return [values[0] / base[0], values[1] / base[1], *values[2:]]


@lru_cache(maxsize=1)
def model():
    return joblib.load(MODELS)


def investigate(spans, bundle=None):
    b = bundle if bundle is not None else model()
    signals = features(spans)
    if not signals:
        return []
    names = sorted(signals)
    values = np.array([normalize(b, n, signals[n]) for n in names])
    anomaly = -b["detector"].score_samples(values)
    probabilities = b["classifier"].predict_proba(values)
    contributions = (
        b["classifier"].get_booster().predict(DMatrix(values), pred_contribs=True)
    )
    edges = topology(spans)
    # Only failed children of the same failed parent can explain a caller error.
    propagated = {
        (s["trace_id"], s.get("parent_id")) for s in spans if s["status"] >= 400
    }
    result = []
    for i, name in enumerate(names):
        p95, own, errors, throttle, deadline = signals[name]
        deps = [e for e in edges if e["caller"] == name]
        observed = [s for s in spans if s["service"] == name]
        local_error = sum(
            s["status"] >= 400 and (s["trace_id"], s["span_id"]) not in propagated
            for s in observed
        ) / len(observed)
        local_time = np.clip((values[i, 1] - 1) / 4, 0, 1)
        severity = np.clip((anomaly[i] - b["threshold"] + 0.1) / 0.25, 0, 1)
        score = (
            0.40 * local_error
            + 0.35 * local_time
            + 0.20 * severity
            + 0.05 * max(throttle, deadline)
        )
        pred = probabilities[i]
        category = b["classes"][int(pred.argmax())] if pred.max() >= 0.65 else "unknown"
        result.append(
            dict(
                service=name,
                score=round(float(score), 4),
                anomaly=round(float(anomaly[i]), 5),
                anomalous=bool(anomaly[i] >= b["threshold"]),
                category=category,
                leading_class=b["classes"][int(pred.argmax())],
                observed_spans=len(observed),
                confidence=round(float(pred.max()), 4),
                evidence=dict(zip(FEATURES, signals[name])),
                model_version="checkout-v1",
                explanation=dict(
                    zip(
                        FEATURES,
                        contributions[i, int(pred.argmax()), :-1]
                        .astype(float)
                        .tolist(),
                    )
                ),
                margin_bias=float(contributions[i, int(pred.argmax()), -1]),
                normalized=dict(zip(FEATURES, values[i].tolist())),
                downstream=[e["callee"] for e in deps],
                local_error=local_error,
                trace_id=max(
                    (s for s in spans if s["service"] == name),
                    key=lambda s: (s["status"] >= 400, s["duration_ms"]),
                )["trace_id"],
                recommendation=ACTIONS[category],
            )
        )
    return sorted(result, key=lambda r: -r["score"])
