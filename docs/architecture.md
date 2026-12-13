# Architecture and database

FlowGuard uses a same-origin React console and FastAPI modular monolith. An independently supervised process owns checkout traffic and window analysis. Both processes use PostgreSQL. The API accepts measurements even while the analyzer is restarting.

```mermaid
flowchart LR
  Client[Connected app or OTLP JSON exporter] -->|scoped bearer key| API[FastAPI]
  Operator[Browser] -->|session cookie| API
  API --> DB[(PostgreSQL)]
  Worker[Analysis worker] -->|claim closed buckets| DB
  Worker --> GW[Loopback gateway]
  GW --> Inventory
  GW --> Payments
  GW --> Shipping
  GW -->|W3C linked spans| Worker
  Worker --> Features[Window features]
  Features --> Models[Isolation Forest and XGBoost]
  Models --> RCA[Local evidence ranking]
  RCA --> DB
  DB --> API
  API -->|REST and SSE| Operator
```

## Persistence

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : authenticates
  USERS ||--o{ APPLICATIONS : owns
  APPLICATIONS ||--o{ KEYS : issues
  APPLICATIONS ||--o{ TELEMETRY : receives
  APPLICATIONS ||--o{ WINDOWS : aggregates
  APPLICATIONS ||--o{ INCIDENTS : investigates
  APPLICATIONS ||--o{ RUNS : exercises
  APPLICATIONS ||--o| WATERMARKS : advances
  INCIDENTS ||--o{ ANALYST_NOTES : records
  USERS ||--o{ ANALYST_NOTES : writes
```

Each account has a personal workspace. A replay application has no owner and is read-only. Anonymous lab sessions get a separate guest owner. Unique application, signal and event identifiers make retries idempotent. B-tree indexes support time-range retrieval. An expression index supports trace lookup. Windows and incidents retain a JSONB snapshot of the evidence used for ranking.

## Analysis and recovery

Connected spans enter ten-second UTC buckets. Five seconds of grace allows related spans to arrive. The worker analyzes up to 2,048 spans per closed bucket, writes the result and watermark, and marks inputs in one transaction. Later spans and excess spans stay available to explorers but do not revise a closed bucket. A PostgreSQL advisory lock limits the process to one analyzer. Losing its connection terminates the process, and Compose restarts it. A worker crash rolls back an unfinished transaction.

The private lab instead collects eight complete checkout requests per window. Each HTTP request propagates a W3C trace ID and parent span ID. The gateway makes sequential calls to three services. The analysis receives the resulting spans. The lab control record stays outside the feature contract.

Two consecutive anomalous windows sharing an anomalous service confirm an incident. The ranker combines the local error fraction after child error subtraction, scaled exclusive latency, anomaly severity and observed throttle/deadline fractions. It subtracts the union of child intervals clipped to the parent duration. Ranking is a heuristic, and ties resolve deterministically. Recovery requires two observed healthy windows at the candidate. A missing service does not count as recovery. Manual resolution and automatic recovery have distinct timeline entries.

## Serving limits

The overview returns at most 240 windows and 100 incidents. Raw explorers page at most 250 records at once. Client charts and graph labels are derived from the returned samples. The topology diagram draws up to eleven nodes and lists the latest observed edges. SSE carries a window identifier and heartbeats, with periodic polling for fallback. It does not retain a separate event queue. The worker prunes connected telemetry, windows, runs and incidents after seven days. Guest data expires after two hours. Replay data preserves the original benchmark timestamps.

## Routing and deployment

The API serves the static Vite build, Swagger UI and session endpoints. Compose runs API, worker and PostgreSQL on an internal network with only the HTTP port mapped to loopback by default. The worker's four demo listeners bind to its own loopback interface, select ephemeral ports and have a fixed service inventory. A database partial unique index permits one active run across the deployment. Deployment behind a TLS proxy requires secure cookies and a configured external authentication/registration policy.
