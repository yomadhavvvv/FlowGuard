import gzip
import json
import time
from uuid import uuid4
import numpy as np
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import db, REPLAY, migrate
from app.worker import connected
from demo.checkout import Checkout
from ml.features import features, topology
from ml.engine import investigate
from scripts.collect import DATA

HEADER = {"X-FlowGuard-Request": "console"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app, headers=HEADER) as c:
        yield c


@pytest.fixture
def owner(client):
    with TestClient(app, headers=HEADER) as c:
        mail = f"{uuid4()}@example.test"
        assert (
            c.post(
                "/api/v1/auth/register",
                json={"email": mail, "password": "a local test passphrase"},
            ).status_code
            == 201
        )
        a = c.post("/api/v1/applications", json={"name": "Integration checkout"}).json()
        key = c.post(f"/api/v1/applications/{a['id']}/api-keys").json()
        yield c, a["id"], key
        with db() as conn:
            conn.execute("DELETE FROM users WHERE email=%s", (mail,))


def test_ready_migrations(client):
    migrate()
    assert client.get("/ready").json() == {"status": "ready"}
    assert client.get("/health").status_code == 200


def test_replay(client):
    from app.pipeline import seed_replay

    with db() as c:
        seed_replay(c)
    o = client.get(f"/api/v1/applications/{REPLAY}/overview").json()
    assert len(o["windows"]) == 48 and o["incidents"]
    assert client.post(f"/api/v1/applications/{REPLAY}/api-keys").status_code == 404


def test_private_authorization(owner):
    c, aid, key = owner
    with TestClient(app, headers=HEADER) as other:
        other.post("/api/v1/demo/sessions")
        assert other.get(f"/api/v1/applications/{aid}/overview").status_code == 404
        assert (
            other.delete(f"/api/v1/applications/{aid}/api-keys/{key['id']}").status_code
            == 404
        )
    assert "key" not in c.get(f"/api/v1/applications/{aid}/api-keys").json()[0]


def test_csrf_guard(client):
    with TestClient(app) as c:
        assert c.post("/api/v1/demo/sessions").status_code == 403


def test_ingest_and_revoke(owner):
    c, aid, key = owner
    h = {"Authorization": "Bearer " + key["key"]}
    base = dict(eid="event-1", ts=time.time(), service="cart")
    for kind, row in [
        ("metrics", dict(name="connections", value=4)),
        ("logs", dict(level="WARN", message="token=example\nnew line")),
        ("deployments", dict(version="v3")),
    ]:
        data = [base | row]
        url = "/api/v1/ingest/" + kind
        assert c.post(url, json=data, headers=h).json() == {
            "accepted": 1,
            "duplicates": 0,
        }
        assert c.post(url, json=data, headers=h).json() == {
            "accepted": 0,
            "duplicates": 1,
        }
        item = c.get(f"/api/v1/applications/{aid}/telemetry/{kind}").json()[0]
        if kind == "logs":
            assert item["message"] == "token=[redacted] new line"
    c.delete(f"/api/v1/applications/{aid}/api-keys/{key['id']}")
    assert c.post(url, json=data, headers=h).status_code == 401


def test_connected_pipeline(owner):
    c, aid, key = owner
    with gzip.open(DATA, "rt") as f:
        rows = [json.loads(next(f)) for _ in range(4)]
    for i, w in enumerate(rows):
        floor = min(s["ts"] for s in w["spans"])
        for s in w["spans"]:
            s["ts"] = int(time.time() / 10) * 10 - 80 + 10 * i + s["ts"] - floor
        resp = c.post(
            "/api/v1/ingest/traces",
            json=w["spans"],
            headers={"Authorization": "Bearer " + key["key"]},
        )
        assert resp.status_code == 202, resp.text
        with db() as conn:
            connected(conn)
    o = c.get(f"/api/v1/applications/{aid}/overview").json()
    assert len(o["windows"]) == 4 and o["incidents"]
    path = f"/api/v1/applications/{aid}/incidents/{o['incidents'][0]['id']}"
    assert c.patch(path, json={"state": "acknowledged"}).status_code == 200
    assert "Ranked evidence" in c.get(path + "/report").text
    assert c.patch(path, json={"state": "resolved"}).status_code == 200
    assert c.patch(path, json={"state": "acknowledged"}).status_code == 409


def test_lab_boundaries(owner):
    c, aid, key = owner
    lab = c.post("/api/v1/demo/sessions").json()["id"]
    params = dict(scenario="latency", target="inventory", intensity=2, duration=5)
    assert c.post(f"/api/v1/demo/sessions/{aid}/runs", json=params).status_code == 403
    path = f"/api/v1/demo/sessions/{lab}"
    assert c.post(path + "/runs", json=params | {"target": "other"}).status_code == 422
    assert c.post(path + "/runs", json=params | {"duration": 500}).status_code == 422
    assert c.post(path + "/runs", json=params).status_code == 201
    assert c.post(path + "/runs", json=params).status_code == 409
    assert c.post(path + "/stop").status_code == 200
    assert c.get(path + "/runs").json()[0]["state"] == "stopped"
    assert c.post(path + "/reset").status_code == 200


@pytest.mark.parametrize(
    "scenario,status",
    [("errors", 503), ("deadline", 504), ("backpressure", 429), ("latency", 200)],
)
def test_http_faults(scenario, status):
    with Checkout() as lab:
        lab.set_fault(scenario, "inventory", 3, 3)
        spans = lab.window()
        leaf = [r for r in spans if r["service"] == "inventory"]
        assert status in [s["status"] for s in leaf]
        if scenario == "latency":
            assert max(r["duration_ms"] for r in leaf) > 20
        assert len(topology(spans)) == 3
        lab.fault = None
        assert all(r["status"] == 200 for r in lab.window())


def test_model_contract():
    assert features([]) == {} and investigate([]) == []
    with gzip.open(DATA, "rt") as f:
        w = json.loads(next(f))
    rank = investigate(w["spans"])
    assert len(rank) == 4
    assert all(set(r["explanation"]) == set(r["evidence"]) for r in rank)
    assert all(0 <= r["score"] <= 1 for r in rank)


def test_exclusive_overlapping_children():
    parent = dict(
        trace_id="t",
        span_id="root",
        parent_id=None,
        service="a",
        duration_ms=100,
        ts=0.0,
        status=200,
    )
    spans = []
    for i in range(4):
        root = parent | dict(trace_id=str(i))
        spans += [
            root,
            root
            | dict(span_id="x", parent_id="root", service="b", ts=0.01, duration_ms=70),
            root
            | dict(span_id="y", parent_id="root", service="b", ts=0.04, duration_ms=40),
        ]
    assert np.isclose(features(spans)["a"][1], 30)


def test_otlp_http_json(owner):
    c, aid, key = owner
    ns = time.time_ns()
    span = dict(
        traceId="a" * 32,
        spanId="b" * 16,
        startTimeUnixNano=str(ns),
        endTimeUnixNano=str(ns + 8000000),
        attributes=[{"key": "http.response.status_code", "value": {"intValue": "201"}}],
    )
    wire = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "billing"}}
                    ]
                },
                "scopeSpans": [{"spans": [span]}],
            }
        ]
    }
    r = c.post(
        "/api/v1/ingest/otlp/v1/traces",
        json=wire,
        headers={"Authorization": "Bearer " + key["key"]},
    )
    assert r.status_code == 200 and r.json() == {}
    result = c.get(f"/api/v1/applications/{aid}/telemetry/traces").json()[0]
    assert result["duration_ms"] == 8 and result["status"] == 201


def test_auth_workspace(owner):
    c, aid, key = owner
    email = c.get("/api/v1/auth/me").json()["user"]["email"]
    w = c.get("/api/v1/workspaces").json()[0]["id"]
    assert (
        c.patch("/api/v1/workspaces/" + w, json={"name": "Operations"}).json()["name"]
        == "Operations"
    )
    assert (
        c.patch("/api/v1/applications/" + aid, json={"name": "Service A"}).json()[
            "name"
        ]
        == "Service A"
    )
    assert c.post("/api/v1/auth/logout").status_code == 200
    assert c.get("/api/v1/applications/" + aid + "/overview").status_code == 404
    assert (
        c.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "a local test passphrase"},
        ).status_code
        == 200
    )
    assert c.get("/api/v1/applications/" + aid + "/overview").status_code == 200


def test_trace_scoped_span_identity(client):
    from app.pipeline import save
    from psycopg import Rollback

    now = time.time()
    base = dict(service="a", span_id="b" * 16, ts=now, duration_ms=1.0, status=200)
    rows = [dict(base, trace_id=uuid4().hex) for _ in range(2)]
    with db() as conn, conn.transaction():
        assert save(conn, REPLAY, "traces", rows) == 2
        assert save(conn, REPLAY, "traces", rows) == 0
        raise Rollback()


def test_only_matching_failed_children_explain_caller_errors():
    spans = []
    for i in range(8):
        base = dict(trace_id=str(i), ts=1.0 + i, duration_ms=5)
        spans.extend(
            [
                dict(
                    base,
                    service="gateway",
                    span_id="p",
                    parent_id=None,
                    status=502 if i < 4 else 200,
                ),
                dict(
                    base,
                    service="inventory",
                    span_id="c",
                    parent_id="p",
                    status=503 if i >= 4 else 200,
                ),
            ]
        )
    caller = next(r for r in investigate(spans) if r["service"] == "gateway")
    assert caller["local_error"] == 0.5


def test_signed_contributions_reconstruct_class_margin():
    from xgboost import DMatrix
    from ml.engine import model

    with gzip.open(DATA, "rt") as f:
        spans = json.loads(next(f))["spans"]
    b = model()
    for r in investigate(spans):
        values = np.array([list(r["normalized"].values())])
        margins = (
            b["classifier"]
            .get_booster()
            .predict(DMatrix(values), output_margin=True)[0]
        )
        assert np.isclose(
            sum(r["explanation"].values()) + r["margin_bias"],
            margins[b["classes"].index(r["leading_class"])],
            atol=1e-5,
        )


def test_stale_window_does_not_confirm_incident():
    from app.pipeline import analyze

    with gzip.open(DATA, "rt") as f:
        rows = [json.loads(line) for line in f]
    fault = next(r for r in rows if r["truth"]["phase"] == "fault")
    aid = uuid4()
    from psycopg import Rollback

    with db() as conn, conn.transaction():
        conn.execute(
            "INSERT INTO applications(id,name,mode) VALUES(%s,'audit','connected')",
            (aid,),
        )
        analyze(conn, aid, fault["spans"])
        analyze(conn, aid, [s | {"ts": s["ts"] + 90} for s in fault["spans"]])
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM incidents WHERE app=%s", (aid,)
            ).fetchone()["n"]
            == 0
        )
        raise Rollback()


def test_v3_only_uses_observed_spans_and_persists_explanation():
    from ml import v3

    with gzip.open(DATA, "rt") as source:
        spans = json.loads(next(source))["spans"]
    original = v3.investigate(spans)
    modified = v3.investigate(
        [s | {"scenario": "errors", "root": "made-up", "phase": "fault"} for s in spans]
    )
    assert original == modified
    assert all(
        r["model_version"] == "checkout-v3"
        and r["explanation_kind"] == "probability_replacement"
        for r in original
    )
    assert all(len(r["normalized"]) == len(v3.NAMES) for r in original)
    assert v3.investigate(spans[:1]) == []


def test_v3_policy_is_the_validation_frozen_bundle():
    from ml import v3
    from scripts.v3_train import checksum

    selected = json.loads(open("artifacts/v3_selection.json").read())
    final = json.loads(open("artifacts/v3_final.json").read())
    assert checksum(v3.BUNDLE) == selected["bundle_sha256"] == final["bundle_sha256"]
    assert selected["selected"] == final["selected"]
    assert final["manifest"]["validation"]["end"] < final["manifest"]["final"]["start"]
