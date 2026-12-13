import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import secrets
import time
from uuid import UUID, uuid4
from fastapi import APIRouter, Body, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from psycopg.errors import UniqueViolation
from typing import Annotated
from .db import db, migrate
from .otel import Export, convert
from .management import router as management
from .pipeline import save, seed_replay
from .schemas import Account, Name, Run, Span, Metric, Log, Deployment, Status
from .security import access, digest, limit, matches, password_hash, session, user
from ml.engine import model
from ml.v3 import bundle as v3_bundle


@asynccontextmanager
async def lifespan(app):
    def initialize():
        migrate()
        model()
        v3_bundle()
        with db() as c:
            seed_replay(c)

    await asyncio.to_thread(initialize)
    yield


app = FastAPI(title="FlowGuard API", version="1.0.0", lifespan=lifespan)
api = APIRouter(prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Invalid request",
            "fields": [{"field": e["loc"], "reason": e["type"]} for e in exc.errors()],
        },
        422,
    )


@app.middleware("http")
async def protection(req, call_next):
    if req.method in ("POST", "PATCH", "DELETE"):
        if (
            req.headers.get("transfer-encoding")
            or not req.headers.get("content-length", "0").isdigit()
            or int(req.headers.get("content-length", "0")) > 262144
        ):
            return JSONResponse({"detail": "Use a bounded batch below 256 KiB"}, 413)
        if (
            not req.url.path.startswith("/api/v1/ingest/")
            and req.headers.get("x-flowguard-request") != "console"
        ):
            return JSONResponse({"detail": "Missing X-FlowGuard-Request header"}, 403)
    response = await call_next(req)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if req.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "up"}


@app.get("/ready")
def ready():
    try:
        with db() as c:
            c.execute("SELECT 1 FROM migrations").fetchone()
        model()
        v3_bundle()
    except Exception:
        raise HTTPException(503, "Dependency unavailable")
    return {"status": "ready"}


@api.post("/auth/register", status_code=201)
def register(a: Account, request: Request, response: Response):
    limit(("register", request.client.host), 6)
    if os.getenv("REGISTRATION", "true").lower() != "true":
        raise HTTPException(403, "Registration disabled")
    with db() as c:
        uid = uuid4()
        try:
            c.execute(
                "INSERT INTO users(id,email,password) VALUES(%s,%s,%s)",
                (uid, a.email.lower(), password_hash(a.password)),
            )
        except UniqueViolation:
            raise HTTPException(409, "Account unavailable")
        session(c, uid, response)
        return {"id": uid, "email": a.email.lower(), "guest": False}


@api.post("/auth/login")
def login(a: Account, request: Request, response: Response):
    limit(("login", request.client.host), 12)
    with db() as c:
        row = c.execute(
            "SELECT * FROM users WHERE email=%s", (a.email.lower(),)
        ).fetchone()
        if not row or not matches(a.password, row["password"]):
            raise HTTPException(401, "Invalid credentials")
        session(c, row["id"], response)
        return {"id": row["id"], "email": row["email"], "guest": False}


@api.post("/auth/logout")
def logout(request: Request, response: Response):
    with db() as c:
        c.execute(
            "DELETE FROM sessions WHERE digest=%s",
            (digest(request.cookies.get("flowguard_session", "")),),
        )
    response.delete_cookie("flowguard_session")
    return {"ok": True}


@api.get("/auth/me")
def me(request: Request):
    with db() as c:
        return {"user": user(c, request, False)}


@api.post("/demo/sessions")
def demo_session(request: Request, response: Response):
    limit(("guest", request.client.host), 20)
    with db() as c:
        who = user(c, request, False)
        if not who:
            uid = uuid4()
            c.execute("INSERT INTO users(id,guest) VALUES(%s,true)", (uid,))
            session(c, uid, response)
        else:
            uid = who["id"]
        c.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (uid,))
        row = c.execute(
            "SELECT id,name,mode FROM applications WHERE owner=%s AND mode='demo'",
            (uid,),
        ).fetchone()
        if row:
            return row
        return c.execute(
            "INSERT INTO applications(id,owner,name,mode) VALUES(%s,%s,'Checkout lab','demo') RETURNING id,name,mode",
            (uuid4(), uid),
        ).fetchone()


@api.get("/applications")
def applications(request: Request):
    with db() as c:
        who = user(c, request, False)
        return c.execute(
            "SELECT id,name,mode FROM applications WHERE owner=%s OR mode='replay' ORDER BY created",
            (who["id"] if who else None,),
        ).fetchall()


@api.post("/applications", status_code=201)
def create_app(body: Name, request: Request):
    with db() as c:
        who = user(c, request)
        if who["guest"]:
            raise HTTPException(403, "Register to connect an application")
        c.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (who["id"],))
        if (
            c.execute(
                "SELECT count(*) AS n FROM applications WHERE owner=%s", (who["id"],)
            ).fetchone()["n"]
            >= 10
        ):
            raise HTTPException(409, "Application limit reached")
        return c.execute(
            "INSERT INTO applications(id,owner,name,mode) VALUES(%s,%s,%s,'connected') RETURNING id,name,mode",
            (uuid4(), who["id"], body.name),
        ).fetchone()


@api.get("/applications/{aid}/api-keys")
def keys(aid: UUID, request: Request):
    with db() as c:
        access(c, request, aid, True)
        return c.execute(
            "SELECT id,prefix,created FROM keys WHERE app=%s ORDER BY created DESC",
            (aid,),
        ).fetchall()


@api.post("/applications/{aid}/api-keys", status_code=201)
def new_key(aid: UUID, request: Request):
    with db() as c:
        if access(c, request, aid, True)["mode"] != "connected":
            raise HTTPException(403, "Connected application required")
        limit(("keys", str(aid)), 10)
        key = "fg_" + secrets.token_urlsafe(32)
        kid = uuid4()
        c.execute(
            "INSERT INTO keys(id,app,digest,prefix) VALUES(%s,%s,%s,%s)",
            (kid, aid, digest(key), key[:10]),
        )
        return {"id": kid, "key": key}


@api.delete("/applications/{aid}/api-keys/{kid}")
def revoke(aid: UUID, kid: UUID, request: Request):
    with db() as c:
        access(c, request, aid, True)
        c.execute("DELETE FROM keys WHERE id=%s AND app=%s", (kid, aid))
        return {"ok": True}


def ingest(request, kind, events):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    with db() as c:
        row = c.execute(
            "SELECT app FROM keys WHERE digest=%s", (digest(token),)
        ).fetchone()
        if not row:
            raise HTTPException(401, "Invalid ingestion key")
        limit(("ingest", str(row["app"])), 120)
        n = save(c, row["app"], kind, [e.model_dump() for e in events])
        return {"accepted": n, "duplicates": len(events) - n}


@api.post("/ingest/otlp/v1/traces")
def otlp_http(request: Request, batch: Export):
    ingest(request, "traces", convert(batch))
    return {}


@app.get("/metrics", include_in_schema=False)
def process_metrics():
    return Response(
        "# TYPE flowguard_up gauge\nflowguard_up 1\n",
        media_type="text/plain; version=0.0.4",
    )


@api.post("/ingest/traces", status_code=202)
def traces(
    request: Request, events: Annotated[list[Span], Body(min_length=1, max_length=256)]
):
    return ingest(request, "traces", events)


@api.post("/ingest/metrics", status_code=202)
def metrics(
    request: Request,
    events: Annotated[list[Metric], Body(min_length=1, max_length=256)],
):
    return ingest(request, "metrics", events)


@api.post("/ingest/logs", status_code=202)
def logs(
    request: Request, events: Annotated[list[Log], Body(min_length=1, max_length=256)]
):
    return ingest(request, "logs", events)


@api.post("/ingest/deployments", status_code=202)
def deployments(
    request: Request,
    events: Annotated[list[Deployment], Body(min_length=1, max_length=256)],
):
    return ingest(request, "deployments", events)


@api.get("/applications/{aid}/overview")
def overview(aid: UUID, request: Request, seconds: int = Query(900, ge=5, le=604800)):
    with db() as c:
        info = access(c, request, aid)
        last = c.execute(
            "SELECT max(ts) AS ts FROM windows WHERE app=%s", (aid,)
        ).fetchone()["ts"]
        end = last if last and info["mode"] == "replay" else time.time()
        windows = c.execute(
            """SELECT ts,summary FROM (SELECT ts,summary FROM windows WHERE app=%s AND ts>=%s
                          ORDER BY ts DESC,id DESC LIMIT 240) w ORDER BY ts""",
            (aid, end - seconds),
        ).fetchall()
        incidents = c.execute(
            """SELECT id,opened,last_seen,state,root,category,severity FROM incidents
                             WHERE app=%s AND last_seen>=%s ORDER BY last_seen DESC LIMIT 100""",
            (aid, end - seconds),
        ).fetchall()
        return dict(
            application={"id": aid, "mode": info["mode"], "name": info["name"]},
            windows=windows,
            incidents=incidents,
            last=last,
        )


@api.get("/applications/{aid}/telemetry/{kind}")
def telemetry(
    aid: UUID,
    kind: str,
    request: Request,
    service: str = "",
    trace_id: str = "",
    q: str = "",
    offset: int = Query(0, ge=0, le=10000),
    limit_rows: int = Query(80, ge=1, le=250),
):
    if kind not in ("logs", "metrics", "traces", "deployments"):
        raise HTTPException(404, "Unknown signal")
    with db() as c:
        access(c, request, aid)
        return [
            r["body"]
            for r in c.execute(
                """SELECT body FROM telemetry WHERE app=%s AND kind=%s
            AND (%s='' OR service=%s) AND (%s='' OR body->>'trace_id'=%s) AND (%s='' OR body::text ILIKE %s)
            ORDER BY ts DESC,eid LIMIT %s OFFSET %s""",
                (
                    aid,
                    kind,
                    service,
                    service,
                    trace_id,
                    trace_id,
                    q,
                    "%" + q[:100] + "%",
                    limit_rows,
                    offset,
                ),
            ).fetchall()
        ]


@api.get("/applications/{aid}/incidents/{iid}")
def incident(aid: UUID, iid: int, request: Request):
    with db() as c:
        access(c, request, aid)
        row = c.execute(
            "SELECT * FROM incidents WHERE id=%s AND app=%s", (iid, aid)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Incident unavailable")
        row["notes"] = c.execute(
            "SELECT id,body,created FROM analyst_notes WHERE incident=%s ORDER BY id DESC LIMIT 50",
            (iid,),
        ).fetchall()
        row["logs"] = [
            r["body"]
            for r in c.execute(
                """SELECT body FROM telemetry WHERE app=%s AND kind='logs'
            AND service=%s AND ts BETWEEN %s AND %s ORDER BY ts DESC LIMIT 5""",
                (aid, row["root"], row["opened"] - 1, row["last_seen"] + 1),
            ).fetchall()
        ]
        row["deployments"] = [
            r["body"]
            for r in c.execute(
                """SELECT body FROM telemetry WHERE app=%s AND kind='deployments'
            AND service=%s AND ts BETWEEN %s AND %s ORDER BY ts DESC LIMIT 3""",
                (aid, row["root"], row["opened"] - 1800, row["last_seen"]),
            ).fetchall()
        ]
        return row


@api.patch("/applications/{aid}/incidents/{iid}")
def update_incident(aid: UUID, iid: int, body: Status, request: Request):
    with db() as c:
        access(c, request, aid, True)
        row = c.execute(
            "SELECT state,timeline FROM incidents WHERE id=%s AND app=%s FOR UPDATE",
            (iid, aid),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Incident unavailable")
        if row["state"] == "resolved":
            raise HTTPException(409, "Incident has already resolved")
        history = row["timeline"] + [
            dict(ts=time.time(), event="Operator marked incident " + body.state)
        ]
        c.execute(
            "UPDATE incidents SET state=%s,timeline=%s WHERE app=%s AND id=%s",
            (body.state, Jsonb(history[-100:]), aid, iid),
        )
        return {"state": body.state}


@api.get("/applications/{aid}/incidents/{iid}/report")
def report(aid: UUID, iid: int, request: Request):
    r = incident(aid, iid, request)
    lines = [
        f"# FlowGuard incident FG-{iid}",
        f"Status: {r['state']}",
        f"Severity: {r['severity']}",
        f"Application: {aid}",
        f"Detected (Unix UTC): {r['opened']}",
        f"Model: {r['candidates'][0].get('model_version', 'checkout-v1')}",
        f"Leading candidate: {r['root']}",
        f"Failure classification: {r['category']}",
        "",
        "## Ranked evidence",
        "",
    ]
    for i, c in enumerate(r["candidates"], 1):
        e = c["evidence"]
        lines.append(
            f"{i}. {c['service']} — score {c['score']:.3f}, exclusive p95 {e['exclusive_p95_ms']:.1f} ms, HTTP error fraction {e['error_fraction']:.2f}. Trace {c['trace_id']}."
        )
    lines += [
        "",
        "## Investigation",
        r["candidates"][0]["recommendation"],
        "",
        "## Timeline",
    ] + [f"- {e['ts']:.3f} {e['event']}" for e in r["timeline"]]
    lines += [
        "",
        "Ranking weights are heuristic. Missing child spans can inflate exclusive duration.",
    ]
    return Response(
        "\n".join(lines),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="FG-{iid}.md"'},
    )


@api.get("/models")
def models():
    result = json.loads(Path("artifacts/evaluation.json").read_text())
    challenge = Path("artifacts/challenge.json")
    if challenge.exists():
        result["challenge"] = json.loads(challenge.read_text())
    result["v3"] = json.loads(Path("artifacts/v3_final.json").read_text())
    return result


@api.get("/demo/scenarios")
def scenarios():
    from demo.checkout import LEAVES, SCENARIOS

    return {"scenarios": SCENARIOS, "targets": LEAVES}


@api.get("/demo/sessions/{aid}/runs")
def runs(aid: UUID, request: Request):
    with db() as c:
        access(c, request, aid, True)
        return c.execute(
            "SELECT * FROM runs WHERE app=%s ORDER BY started DESC LIMIT 20", (aid,)
        ).fetchall()


@api.post("/demo/sessions/{aid}/runs", status_code=201)
def start(aid: UUID, body: Run, request: Request):
    with db() as c:
        if access(c, request, aid, True)["mode"] != "demo":
            raise HTTPException(403, "Lab environment required")
        limit(("start", request.client.host), 10)
        now = time.time()
        c.execute(
            "UPDATE runs SET state='expired' WHERE state='running' AND expires<=%s",
            (now,),
        )
        try:
            return c.execute(
                """INSERT INTO runs VALUES(%s,%s,%s,%s,%s,%s,%s,'running') RETURNING *""",
                (
                    uuid4(),
                    aid,
                    body.scenario,
                    body.target,
                    body.intensity,
                    now,
                    now + body.duration,
                ),
            ).fetchone()
        except UniqueViolation:
            raise HTTPException(
                409, "The lab is busy. Try again after the current run."
            )


@api.post("/demo/sessions/{aid}/stop")
def stop(aid: UUID, request: Request):
    with db() as c:
        access(c, request, aid, True)
        c.execute(
            "UPDATE runs SET state='stopped',expires=%s WHERE app=%s AND state='running'",
            (time.time(), aid),
        )
        return {"ok": True}


@api.post("/demo/sessions/{aid}/reset")
def reset(aid: UUID, request: Request):
    with db() as c:
        if access(c, request, aid, True)["mode"] != "demo":
            raise HTTPException(403, "Lab environment required")
        c.execute("UPDATE runs SET state='reset' WHERE app=%s", (aid,))
        for table in ("windows", "incidents", "telemetry"):
            c.execute(f"DELETE FROM {table} WHERE app=%s", (aid,))
        return {"ok": True}


@api.get("/applications/{aid}/events")
async def events(aid: UUID, request: Request):
    def cursor():
        with db() as c:
            access(c, request, aid)
            return (
                c.execute(
                    "SELECT max(id) AS id FROM windows WHERE app=%s", (aid,)
                ).fetchone()["id"]
                or 0
            )

    await asyncio.to_thread(cursor)

    async def stream():
        previous = None
        for _ in range(60):
            if await request.is_disconnected():
                break
            try:
                latest = await asyncio.to_thread(cursor)
            except HTTPException:
                break
            if latest != previous:
                yield f"id: {latest}\ndata: {latest}\n\n"
                previous = latest
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(3)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


app.include_router(api)
app.include_router(management)
if Path("web/dist").is_dir():
    app.mount("/", StaticFiles(directory="web/dist", html=True), name="console")
