"""Bounded model selection. No final split input."""

from collections import defaultdict
import hashlib, json
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import f1_score, log_loss
from xgboost import XGBClassifier
from ml import v3
from .challenge_evaluate import read
from .v3_collect import path

CLASSES = ["backpressure", "deadline", "errors", "latency"]


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(split):
    return [(w["truth"], v3.observe(w["spans"]), w["spans"]) for w in read(path(split))]


def affected(t, n):
    return t["phase"] == "fault" and n in ("gateway", t["root"], t["secondary"])


def records(windows, b):
    out = []
    last = None
    history = {}
    for t, obs, spans in windows:
        if t["run"] != last:
            history = {}
            last = t["run"]
        xs = v3.vectorize(obs, b, history)
        history = {n: v3.context(x) for n, x in xs.items()}
        for n, x in xs.items():
            out.append((t, n, x))
    return out


def references(w):
    groups = defaultdict(list)
    for t, obs, _ in w:
        if t["run"] >= 45 or t["phase"] == "fault":
            continue
        for n, s in obs.items():
            for k in ("*", n):
                groups[k].append([s["rate"], *s["raw"][:2]])
    out = {}
    for k, rows in groups.items():
        a = np.array(rows)
        cut = np.median(a[:, 0])
        low = a[a[:, 0] < cut, 1:]
        high = a[a[:, 0] >= cut, 1:]
        out[k] = dict(
            cut=cut,
            low=np.maximum(0.1, np.median(low, axis=0)),
            high=np.maximum(0.1, np.median(high, axis=0)),
        )
    return out


def root_rows(rows):
    return [(t, x) for t, n, x in rows if t["phase"] == "fault" and n == t["root"]]


def rank_stats(groups):
    rr = np.array([r or 100000 for r in groups])
    return dict(
        top1=float(np.mean(rr == 1)),
        top3=float(np.mean(rr <= 3)),
        mrr=float(np.mean([1 / r if r else 0 for r in groups])),
        coverage=sum(r is not None for r in groups) / len(groups),
    )


def ranks(rows, scores):
    groups = defaultdict(list)
    roots = {}
    for (t, n, x), score in zip(rows, scores):
        if t["index"] == 2:
            groups[t["run"]].append((n, float(score)))
            roots[t["run"]] = t["root"]
    result = []
    for run, g in groups.items():
        ordered = [n for n, _ in sorted(g, key=lambda pair: (-pair[1], pair[0]))]
        result.append(ordered.index(roots[run]) + 1 if roots[run] in ordered else None)
    return rank_stats(result)


def train():
    dev = load("development")
    val = load("validation")
    b = dict(classes=CLASSES, references=references(dev))
    d = records(dev, b)
    v = records(val, b)
    X = np.array([x for t, n, x in v])
    y = np.array([affected(t, n) for t, n, x in v])
    normal = np.array([x for t, n, x in d if t["run"] < 45 and not affected(t, n)])
    b["center"] = np.median(normal[:, :5], axis=0)
    b["spread"] = np.maximum(
        np.median(abs(normal[:, :5] - b["center"]), axis=0),
        [0.05, 0.05, 0.02, 0.02, 0.02],
    )
    b["forest"] = IsolationForest(n_estimators=70, random_state=73, n_jobs=1).fit(
        normal
    )
    report = {
        "detectors": {},
        "classifiers": {},
        "rankers": {},
        "sha256": {s: checksum(path(s)) for s in ("development", "validation")},
    }
    best = (-1, -1)
    for name in (
        "fixed",
        "adaptive",
        "ewma",
        "mad",
        "legacy_forest",
        "new_forest",
        "hybrid",
    ):
        s = v3.detector(X, b, name)
        cuts = np.unique(np.r_[1.0, np.quantile(s, np.linspace(0.50, 0.98, 25))])
        cutoff = max(cuts, key=lambda c: (f1_score(y, s >= c), -np.mean(s[~y] >= c)))
        flags = s >= cutoff
        score = f1_score(y, flags)
        fpr = np.mean(flags[~y])
        report["detectors"][name] = dict(f1=score, fpr=fpr, cutoff=float(cutoff))
        if (score, -fpr) > best:
            best = (score, -fpr)
            b.update(detector_name=name, cutoff=float(cutoff))
    train_rows = [
        (t, x) for t, x in root_rows(d) if t["run"] < 45 and t["category"] in CLASSES
    ]
    cal_rows = [
        (t, x) for t, x in root_rows(d) if t["run"] >= 45 and t["category"] in CLASSES
    ]
    known = [(t, x) for t, x in root_rows(v) if t["category"] in CLASSES]

    def matrix(rows, cols):
        return np.array([x for t, x in rows])[:, cols], np.array(
            [CLASSES.index(t["category"]) for t, x in rows]
        )

    best = (-1, -100)
    for label, cols in [
        ("basic", v3.BASE),
        ("extended", v3.FULL),
        ("no_history", [i for i in v3.FULL if i not in (14, 15, 16)]),
    ]:
        xt, yt = matrix(train_rows, cols)
        xc, yc = matrix(cal_rows, cols)
        xv, yv = matrix(known, cols)
        for name, est in [
            (
                "logistic",
                make_pipeline(
                    StandardScaler(),
                    LogisticRegression(C=0.5, max_iter=500, class_weight="balanced"),
                ),
            ),
            (
                "forest",
                RandomForestClassifier(
                    n_estimators=80,
                    max_depth=5,
                    min_samples_leaf=3,
                    class_weight="balanced",
                    random_state=73,
                    n_jobs=1,
                ),
            ),
            (
                "xgboost",
                XGBClassifier(
                    n_estimators=55,
                    max_depth=3,
                    learning_rate=0.12,
                    n_jobs=1,
                    random_state=73,
                ),
            ),
        ]:
            est.fit(xt, yt)
            temp = min(
                [0.7, 1.0, 1.5, 2.0],
                key=lambda a: log_loss(
                    yc, v3.probabilities(est, xc, a), labels=range(4)
                ),
            )
            prob = v3.probabilities(est, xv, temp)
            score = f1_score(yv, prob.argmax(1), average="macro")
            loss = log_loss(yv, prob, labels=range(4))
            report["classifiers"][name + "_" + label] = dict(
                macro_f1=score,
                calibrated_log_loss=loss,
                raw_log_loss=log_loss(yv, est.predict_proba(xv), labels=range(4)),
                temperature=temp,
            )
            if (score, -loss) > best:
                best = (score, -loss)
                b.update(
                    classifier=est,
                    columns=cols,
                    classifier_name=name + "_" + label,
                    temperature=temp,
                    replacement=np.median(xt, axis=0),
                )
    roots = root_rows(v)
    xr = np.array([x for t, x in roots])
    probs = v3.probabilities(b["classifier"], xr[:, b["columns"]], b["temperature"])
    targets = [
        t["category"] if t["category"] in CLASSES else "unknown" for t, x in roots
    ]
    best = -1
    for conf in [0.35, 0.5, 0.65, 0.8]:
        for reject in (False, True):
            cfg = dict(b, confidence=conf, reject_other=reject)
            pred = [v3.classify(p, x, cfg)[1] for p, x in zip(probs, xr)]
            score = f1_score(
                targets,
                pred,
                labels=[*CLASSES, "unknown"],
                average="macro",
                zero_division=0,
            )
            if score > best:
                best = score
                b.update(confidence=conf, reject_other=reject)
    sig = v3.detector(X, b, b["detector_name"])
    best = (-1, -1)
    for name in ("local", "peer", "no_peer", "no_error", "error", "latency", "anomaly"):
        res = ranks(v, [v3.rank_score(x, s, name) for x, s in zip(X, sig)])
        report["rankers"][name] = res
        key = (res["top1"], res["mrr"])
        if key > best:
            best = key
            b["ranker"] = name
    report["selected"] = {
        k: b[k]
        for k in (
            "detector_name",
            "cutoff",
            "classifier_name",
            "temperature",
            "ranker",
            "confidence",
            "reject_other",
        )
    }
    joblib.dump(b, v3.BUNDLE, compress=3)
    report["bundle_sha256"] = checksum(v3.BUNDLE)
    from pathlib import Path

    Path("artifacts/v3_selection.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["selected"])


if __name__ == "__main__":
    train()
