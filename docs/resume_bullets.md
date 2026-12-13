# Resume variants

## V3 portfolio bullets

- **ML engineering.** Reduced the false-positive rate on 1,003 held-out checkout service windows from 34.7% to 1.2% by replacing Isolation Forest with a validation-selected robust detector. Recall was 90.0%.
- **Applied ML.** Raised four-class failure classification macro F1 from 0.669 to 0.989 across 89 known root windows using status and service-relative timing evidence. Verified byte-identical retraining.
- **Backend engineering.** Integrated span-only inference and evidence ranking into a PostgreSQL-backed incident worker. Verified fault detection, worker restart, incident recovery and report export. The primary service ranked first in 32 of 40 prospective runs.

## Earlier releases

**SWE / SDE** — Built FlowGuard, a React and FastAPI observability console that links anomalous requests to service-level evidence, distributed traces and downloadable incident reports.

**Backend** — Implemented tenant-scoped telemetry ingestion, idempotent writes, expiring sessions, scoped API keys and a PostgreSQL-backed analysis worker with transactional watermarking.

**AI / ML** — Trained Isolation Forest and XGBoost on measured checkout telemetry. Achieved anomaly F1 of 0.960 across 192 held-out service windows and classification macro F1 of 0.958 on 24 labeled root windows.

**Data science** — Designed a 60-run grouped experiment, compared learned detectors with three statistical/classification baselines and documented a public RCAEval latency baseline that ranked the injected service fourth in three cases.

**Platform / DevOps** — Instrumented a four-service HTTP checkout lab with W3C trace propagation and bounded fault controls. Verified the full fault, detection, investigation, expiry and recovery workflow in Chromium.

## Portfolio description

FlowGuard helps developers investigate a failing API by connecting measurements to the services that produced them. Its private lab measures real checkout traffic under four controlled fault scenarios. The dashboard shows what changed, why a service leads the ranking and which trace to inspect next. The repository includes the data capture, trained models, baseline comparisons and reproducible tests.

## Audited release variants

- **SWE / SDE.** Built and browser-tested a React observability console that links measured HTTP requests to incident reports, and packaged a two-file static edition for portfolio demonstrations.
- **Backend.** Implemented PostgreSQL-backed ingestion and incident processing; corrected trace-scoped idempotency and stale-window confirmation, with regression tests covering retries, access boundaries and worker-driven investigations.
- **AI / ML.** Designed a 50-run workload-shift evaluation covering 8,422 observed spans. Compared frozen Isolation Forest and XGBoost models with simple baselines, measured unknown-class abstention and evaluated evidence-based localization against four alternative rankers.
- **Data science.** Evaluated latency-based localization on nine pinned RCAEval trace cases across three injected services, documented schema incompatibility and reported per-case ranking failures.
