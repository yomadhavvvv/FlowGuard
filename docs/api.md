# API guide

The running application serves interactive documentation at `/docs` and the versioned schema at `/openapi.json`. The browser uses the same origin. APIs return JSON except for SSE and Markdown report downloads.

## Connected application

1. Create an account in Settings. The password must be 12–128 characters.
2. Register an application and issue a key. Copy the key when displayed.
3. Set FLOWGUARD_KEY in your shell, then run `python -m demo.adapter` from the repository root. Optionally set FLOWGUARD_URL. The adapter makes real checkout requests on loopback and submits their spans, logs and duration measurements to that application.
4. Inspect Logs, Traces and Metrics immediately. Connected window analysis runs after a ten-second bucket closes and the five-second grace interval passes.

`POST /api/v1/ingest/{metrics,logs,traces,deployments}` accepts an array of 1–256 JSON events with `Authorization: Bearer <key>`. Each event has service and Unix-seconds ts. Metrics have eid, name, finite value and unit. Logs have eid, level, message and optional trace_id. Deployments have eid and version. Spans have trace_id, span_id, optional parent_id, duration_ms and HTTP status. Trace IDs use 32 lowercase hex digits and span IDs use 16. Use a unique event or span ID per application and signal.

A successful adapter request returns HTTP 202 with accepted and duplicate counts. Retrying the same event returns zero new rows. Invalid keys return 401, invalid schemas return 422, oversized requests return 413 and rate limiting returns 429. The server accepts events from the previous day and allows 30 seconds of clock skew into the future.

## OpenTelemetry

Point an OTLP/HTTP JSON trace exporter at `/api/v1/ingest/otlp/v1/traces` with the same bearer key. Supply service.name on the resource and http.response.status_code (or http.status_code) as an integer span attribute. The adapter maps nanosecond start/end instants, traceId, spanId and parentSpanId into the same trace schema. It returns HTTP 200 and an empty JSON object for a successful export. This adapter supports that HTTP server-span subset. gRPC, protobuf and OTLP metrics/logs are outside its protocol coverage.

## Browser and automation

Send `X-FlowGuard-Request: console` on session-authenticated POST, PATCH and DELETE calls. Store cookies from the registration, login or demo-session response. A replay can be browsed without a session. Application-scoped GET routes enforce access for private records.

| Operation | Route under /api/v1 |
| --- | --- |
| List or register applications | GET or POST /applications |
| Rename or remove connected app | PATCH or DELETE /applications/{aid} |
| Issue or list keys | POST or GET /applications/{aid}/api-keys |
| Revoke key | DELETE /applications/{aid}/api-keys/{kid} |
| Read recent windows and incidents | GET /applications/{aid}/overview?seconds=900 |
| Filter and page events | GET /applications/{aid}/telemetry/{kind}?service=inventory&q=HTTP&offset=0 |
| Watch for new windows | GET /applications/{aid}/events |
| Investigate or change status | GET or PATCH /applications/{aid}/incidents/{iid} |
| Add note or export report | POST …/incidents/{iid}/notes or GET …/incidents/{iid}/report |
| Create a private lab | POST /demo/sessions |
| Run a scenario or view history | POST or GET /demo/sessions/{aid}/runs |
| Stop or reset | POST /demo/sessions/{aid}/stop or /reset |
| Read frozen evaluation | GET /models |

A lab run accepts scenario, target, intensity and duration. A busy lab returns HTTP 409. An unavailable private resource returns 404. The SSE stream rechecks authorization, emits a changed window ID, sends a heartbeat every three seconds and reconnects periodically. The UI also polls while a connected or lab application is selected.

The liveness and readiness endpoints are `/health` and `/ready`. Readiness checks database reachability and local model loading. The Prometheus exposition at `/metrics` exposes process liveness. Raw telemetry, session identifiers and keys are excluded.
