from collections import Counter
import gzip
import json
import numpy as np
from psycopg.types.json import Jsonb
from ml.v3 import investigate
from ml.features import topology
from .db import REPLAY


def save(c, app, kind, events, processed=False):
    rows = [
        (
            app,
            kind,
            (s["trace_id"] + ":" + s["span_id"]) if kind == "traces" else s["eid"],
            s["ts"],
            s["service"],
            Jsonb(s),
            processed,
        )
        for s in events
    ]
    with c.cursor() as cur:
        cur.executemany(
            """INSERT INTO telemetry(app,kind,eid,ts,service,body,processed)
                        VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            rows,
        )
        return cur.rowcount


def analyze(c, app, spans):
    if not spans:
        return
    ts = max(s["ts"] for s in spans)
    previous = c.execute(
        "SELECT summary FROM windows WHERE app=%s AND ts BETWEEN %s AND %s ORDER BY ts DESC,id DESC LIMIT 1",
        (app, ts - 25, ts),
    ).fetchone()
    history = (
        {
            r["service"]: r["history"]
            for r in previous["summary"]["candidates"]
            if r.get("model_version") == "checkout-v3" and "history" in r
        }
        if previous
        else {}
    )
    ranked = investigate(spans, history)
    roots = [s for s in spans if not s.get("parent_id")] or spans
    errors = sum(s["status"] >= 400 for s in roots)
    summary = dict(
        requests=len(roots),
        errors=errors,
        p95_ms=float(np.percentile([s["duration_ms"] for s in roots], 95)),
        services=dict(Counter(s["service"] for s in spans)),
        edges=topology(spans),
        candidates=ranked,
    )
    c.execute(
        "INSERT INTO windows(app,ts,summary) VALUES(%s,%s,%s)",
        (app, ts, Jsonb(summary)),
    )
    active = c.execute(
        "SELECT * FROM incidents WHERE app=%s AND state<>'resolved' ORDER BY id FOR UPDATE",
        (app,),
    ).fetchall()
    if not ranked:
        return
    anomalous = {r["service"] for r in ranked if r["anomalous"]}
    top = ranked[0]
    # Follow the local evidence leader. Do not open independent incidents for propagated gateway failures.
    matching = (
        next(
            (
                r
                for r in active
                if r["root"] == top["service"] or r["root"] in anomalous
            ),
            None,
        )
        if anomalous
        else None
    )
    for item in active:
        if matching and item["id"] == matching["id"]:
            continue
        # Only count recovery windows that observed this candidate.
        candidate = next((r for r in ranked if r["service"] == item["root"]), None)
        if candidate is None or candidate["anomalous"]:
            continue
        streak = item["healthy_streak"] + 1
        if streak >= 2:
            timeline = item["timeline"] + [
                dict(ts=ts, event="Recovered after two healthy windows")
            ]
            c.execute(
                "UPDATE incidents SET state='resolved',last_seen=%s,timeline=%s WHERE id=%s",
                (ts, Jsonb(timeline[-100:]), item["id"]),
            )
        else:
            c.execute(
                "UPDATE incidents SET healthy_streak=%s WHERE id=%s",
                (streak, item["id"]),
            )
    if not anomalous:
        return
    ratio = errors / max(1, len(roots))
    severity = (
        "critical"
        if ratio >= 0.9
        else "high"
        if ratio >= 0.5
        else "medium"
        if ratio or top["evidence"]["exclusive_p95_ms"] >= 20
        else "low"
    )
    if matching:
        history = matching["timeline"]
        if (
            matching["root"] != top["service"]
            or matching["category"] != top["category"]
        ):
            history = history + [
                dict(ts=ts, event="Leading evidence changed", service=top["service"])
            ]
        c.execute(
            """UPDATE incidents SET last_seen=%s,root=%s,category=%s,severity=%s,candidates=%s,healthy_streak=0,timeline=%s WHERE id=%s""",
            (
                ts,
                top["service"],
                top["category"],
                severity,
                Jsonb(ranked),
                Jsonb(history[-100:]),
                matching["id"],
            ),
        )
    else:
        prior = (
            {r["service"] for r in previous["summary"]["candidates"] if r["anomalous"]}
            if previous
            else set()
        )
        if not anomalous.intersection(prior):
            return
        history = [
            dict(
                ts=ts,
                event="Confirmed across consecutive windows",
                service=top["service"],
            )
        ]
        c.execute(
            """INSERT INTO incidents(app,opened,last_seen,state,root,category,severity,candidates,timeline)
                  VALUES(%s,%s,%s,'open',%s,%s,%s,%s,%s)""",
            (
                app,
                ts,
                ts,
                top["service"],
                top["category"],
                severity,
                Jsonb(ranked),
                Jsonb(history),
            ),
        )


def record_demo(c, app, spans):
    save(c, app, "traces", spans, True)
    logs = [
        dict(
            eid=s["span_id"],
            ts=s["ts"],
            service=s["service"],
            trace_id=s["trace_id"],
            level="ERROR" if s["status"] >= 400 else "INFO",
            message=f"GET /checkout returned HTTP {s['status']}",
        )
        for s in spans
    ]
    metrics = [
        dict(
            eid=s["span_id"],
            ts=s["ts"],
            service=s["service"],
            name="http.server.duration",
            unit="ms",
            value=s["duration_ms"],
        )
        for s in spans
    ]
    save(c, app, "logs", logs, True)
    save(c, app, "metrics", metrics, True)
    analyze(c, app, spans)


def seed_replay(c):
    c.execute("SELECT pg_advisory_xact_lock(3487102)")
    if c.execute("SELECT 1 FROM applications WHERE id=%s", (REPLAY,)).fetchone():
        return
    c.execute(
        "INSERT INTO applications(id,name,mode) VALUES(%s,'Checkout replay','replay')",
        (REPLAY,),
    )
    with gzip.open("data/checkout.jsonl.gz", "rt") as f:
        for line in f:
            w = json.loads(line)
            if w["truth"]["run"] >= 48:
                record_demo(c, REPLAY, w["spans"])
