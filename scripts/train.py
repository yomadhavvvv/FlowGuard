"""Reproduce a fixed train/validation/test split from the archived measured windows."""

import gzip
import hashlib
import json
from pathlib import Path
import time
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier
from ml.engine import MODELS, investigate, normalize
from ml.features import FEATURES, features
from scripts.collect import DATA


def binary(y, p):
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[False, True]).ravel()
    return dict(
        precision=precision_score(y, p, zero_division=0),
        recall=recall_score(y, p, zero_division=0),
        f1=f1_score(y, p, zero_division=0),
        false_positive_rate=fp / (tn + fp),
        false_negative_rate=fn / (fn + tp),
    )


def main():
    with gzip.open(DATA, "rt") as f:
        windows = [json.loads(line) for line in f]
    rows = []
    for w in windows:
        t = w["truth"]
        for svc, v in features(w["spans"]).items():
            cause = svc == t["root"] and t["phase"] == "fault"
            # A faulted chain impacts both the injected leaf and its gateway.
            affected = t["phase"] == "fault" and svc in (t["root"], "gateway")
            rows.append((t["run"], svc, v, affected, t["category"] if cause else None))
    healthy = [r for r in rows if r[0] < 36 and not r[3]]
    refs = {
        n: np.median(
            [r[2][:2] for r in healthy if n == "*" or r[1] == n], axis=0
        ).tolist()
        for n in ["*", *sorted(set(r[1] for r in healthy))]
    }
    b = {
        "reference": refs,
        "classes": sorted(set(r[4] for r in rows if r[0] < 36 and r[4])),
    }
    X = np.array([normalize(b, r[1], r[2]) for r in rows])
    y = np.array([r[3] for r in rows])
    runs = np.array([r[0] for r in rows])
    train, val, test = runs < 36, (runs >= 36) & (runs < 48), runs >= 48
    rare = np.flatnonzero(train & y)[::4]
    detector = IsolationForest(n_estimators=90, random_state=41, n_jobs=1)
    detector.fit(X[np.r_[np.flatnonzero(train & ~y), rare]])
    scores = -detector.score_samples(X)
    # Prefer the higher cutoff on a validation tie.
    candidates = sorted(set(scores[val]))
    threshold = max(candidates, key=lambda v: (f1_score(y[val], scores[val] >= v), v))
    b.update(detector=detector, threshold=float(threshold))
    labels = np.array([b["classes"].index(r[4]) if r[4] else -1 for r in rows])
    classifier = XGBClassifier(
        n_estimators=55, max_depth=3, learning_rate=0.15, n_jobs=1, random_state=41
    )
    xs, ys = X[train & (labels >= 0)], labels[train & (labels >= 0)]
    classifier.fit(xs, ys)
    logistic = LogisticRegression(max_iter=500).fit(xs, ys)
    b["classifier"] = classifier
    MODELS.parent.mkdir(exist_ok=True)
    joblib.dump(b, MODELS, compress=3)
    xx, yy = X[test & (labels >= 0)], labels[test & (labels >= 0)]
    pp = classifier.predict(xx)
    evaluation = dict(
        sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
        runs=[36, 12, 12],
        service_windows=[int(sum(z)) for z in (train, val, test)],
        spans=sum(len(w["spans"]) for w in windows),
        features=FEATURES,
        classes=b["classes"],
        threshold=float(threshold),
        anomaly=binary(y[test], scores[test] >= threshold),
        pr_auc=average_precision_score(y[test], scores[test]),
        roc_auc=roc_auc_score(y[test], scores[test]),
        static=binary(y[test], (X[test, 0] > 2.0) | (X[test, 2] > 0.15)),
        classifier=classification_report(
            yy, pp, target_names=b["classes"], output_dict=True, zero_division=0
        ),
        confusion=confusion_matrix(yy, pp).tolist(),
        importance=classifier.feature_importances_.tolist(),
        logistic_macro_f1=f1_score(yy, logistic.predict(xx), average="macro"),
    )
    # Robust baseline uses healthy training medians and median absolute deviations.
    center = np.median(X[train & ~y], axis=0)
    spread = np.maximum(
        np.median(abs(X[train & ~y] - center), axis=0), [0.05, 0.05, 0.02, 0.02, 0.02]
    )
    robust = np.max((X[test] - center) / spread, axis=1) > 6
    evaluation["robust"] = binary(y[test], robust)
    ranks = []
    simple = []
    detected = 0
    timings = []
    delays = []
    for run in range(48, 60):
        fault = [
            w
            for w in windows
            if w["truth"]["run"] == run and w["truth"]["phase"] == "fault"
        ]
        first = min(s["ts"] for s in fault[0]["spans"])
        hit = False
        for i, w in enumerate(fault):
            start = time.perf_counter()
            candidates = investigate(w["spans"], b)
            timings.append((time.perf_counter() - start) * 1000)
            if not hit and any(c["anomalous"] for c in candidates):
                detected += 1
                hit = True
                delays.append(
                    max(s["ts"] + s["duration_ms"] / 1000 for s in w["spans"]) - first
                )
            if i == 0:
                root = w["truth"]["root"]
                ranks.append(
                    next(
                        i + 1 for i, c in enumerate(candidates) if c["service"] == root
                    )
                )
                simple.append(
                    max(
                        sorted(candidates, key=lambda c: c["service"]),
                        key=lambda c: c["anomaly"],
                    )["service"]
                    == root
                )
    evaluation["rca"] = dict(
        incidents=len(ranks),
        top1=float(np.mean(np.array(ranks) == 1)),
        top3=float(np.mean(np.array(ranks) <= 3)),
        mrr=float(np.mean(1 / np.array(ranks))),
        coverage=1.0,
        anomaly_only_top1=float(np.mean(simple)),
        event_recall=detected / len(ranks),
        median_detection_seconds=float(np.median(delays)) if delays else None,
    )
    evaluation["investigation_p50_ms"] = float(np.median(timings))
    evaluation["investigation_p95_ms"] = float(np.percentile(timings, 95))
    Path("artifacts/evaluation.json").write_text(
        json.dumps(evaluation, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                k: evaluation[k]
                for k in ("service_windows", "anomaly", "rca", "investigation_p50_ms")
            }
        )
    )


if __name__ == "__main__":
    main()
