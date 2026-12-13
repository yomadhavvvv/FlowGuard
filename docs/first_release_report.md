# FlowGuard implementation report

## Project status

**Completed and verified for a private portfolio demonstration.** The build runs a PostgreSQL-backed observability console, two trained models, an instrumented checkout application and a bounded failure lab. The broader production roadmap is **partially completed**. The acceptance gaps are listed below and in KNOWN_ISSUES.md.

## Application links

The private preview and archive links are supplied in the delivery message. The preview requires access to the selected cloud environment and runs while that environment is available. The archive includes everything needed to run independently. The local Compose application uses http://127.0.0.1:3000 and the API reference uses http://127.0.0.1:3000/docs. The delivery preference was a private preview and downloadable source archive. No public GitHub repository or public deployment was created.

## Implemented features

- Register a personal workspace application, issue a scoped key, ingest metrics, logs, HTTP traces and deployment events, and revoke the key.
- Follow observed dependencies, search telemetry and inspect request waterfalls. Explore 48 recorded benchmark windows or start a session-isolated live lab.
- Exercise four real HTTP fault behaviors on three eligible services. Select intensity and duration, stop early, reset and observe automatic expiry and recovery.
- Detect anomalous windows, classify failures, rank services, inspect signed TreeSHAP contributions, view supporting traces and logs, change status, add notes and download Markdown reports.
- Serve the React build and versioned API from one origin. A separate worker uses PostgreSQL transactions and a lease to analyze spans and manage retention.

## Machine learning results

The measured checkout capture includes 60 runs and 7,680 spans. The train, validation and test partitions contain 36, 12 and 12 entire runs. Isolation Forest reached F1 0.960 on 192 held-out service windows. XGBoost reached macro F1 0.958 on 24 labeled root-service windows. The fixed detector and logistic classifier each reached 1.000 on their respective benchmarks. The robust-deviation detector reached F1 0.941.

The evidence ranker placed the injected service first in 12/12 runs, versus 7/12 for highest anomaly score alone. Median warm investigation latency was 11.67 ms and p95 was 50.75 ms over 24 windows. The independent RCAEval relative-latency baseline ranked checkout fourth in all three external cases. Testing the actual checkout-trained estimators against independently labeled external traces remains open. See docs/evaluation.md, docs/model_cards.md and artifacts/evaluation.json for definitions and complete metrics.

## Testing results

| Verification | Observed outcome |
| --- | --- |
| Python, API, real PostgreSQL, instrumentation and ML suite | 15 passed, 0 failed, 0 skipped. One test-client deprecation warning. |
| React component suite | 4 passed, 0 failed, 0 skipped. |
| Production frontend | TypeScript check and Vite build passed. |
| Chromium end-to-end | Passed against deployed containers. Checked replay, incident investigation, waterfall, navigation, live fault, expiry, recovery and Markdown export. |
| Responsive layout | No horizontal document overflow at 390, 768 and 1440 px in the checked overview. |
| Automated accessibility | Overview at 390 and 1440 px passed 25 axe checks each with no reported violations in the selected WCAG rule set. |
| PostgreSQL and model readiness | Readiness and health endpoints returned success. All three Compose services started. |
| Ingestion sample | 1,024 metrics accepted in 32 requests with four concurrent clients. Observed 1,814 events/s in the short local run. |

The browser initially timed out selecting a form control by its wrapping label text. Using its accessible combobox role and name fixed the check. No unresolved test failures remain in the executed suite. Five genuine screenshots are included. Accessibility results cover the tested overview and rules, and have no formal certification status.

## Deployment results

The API and worker use a shared non-root CPU image. PostgreSQL 16 stores telemetry and incidents. The cloud environment’s certificate authority had to be supplied to BuildKit as a secret. Its VFS storage driver exhausted disk space with an earlier multilayer image; consolidating copy/install steps and removing project build caches allowed the final image and three-service stack to run. The private preview uses HTTPS at the environment gateway and Secure cookies. An unauthenticated request to that gateway returned HTTP 401. The internal HTTP listener, application routes and browser workflow were independently verified. No paid resources were provisioned.

## Security review

Verified application-scoped authorization, read-only replay, cookie-authenticated mutations, key revocation, duplicate suppression, log scrubbing and demo parameter bounds. The lab has no arbitrary host input and never sends real payments. The archive excludes credentials, session data and local database files. Review docs/security.md for the trust model and outstanding production controls.

## Remaining work

The full brief includes team RBAC, drift monitoring, richer topology navigation, wider time-series evaluation, deployment-aware evidence weighting and longer-duration performance testing. Those features or validations remain pending. The single-worker design limits scale. The learned models require external validation and calibration before production use. Optional deep learning, notifications, public deployment and remote CI execution were not included. Host credentials and repository publication are unnecessary for this private release.

## Resume achievements

- Built a PostgreSQL-backed API observability console with trace-linked incident investigation, expiring private labs and independently trained models.
- Evaluated failure detection on 192 held-out service windows, with F1 0.960, and ranked the injected service first across 12 of 12 independent held-out checkout runs.
- Verified the full fault-to-recovery workflow with Chromium and tested tenant isolation, ingest-key revocation and PostgreSQL retry behavior.

## Demonstration instructions

Open the private preview. Choose a recorded incident and inspect its supporting trace. Open Failure lab, run an HTTP error spike on inventory for 15 seconds and follow the resulting incident. Inspect candidate evidence, open a trace and export the report. Return to the lab to observe recovery, then review the baseline comparisons under Model evaluation. Allow three to five minutes.

## Developer continuation

Unzip the archive, enter its FlowGuard directory and run `python3 -m scripts.configure`, then `docker compose up -d --build`. Use `curl -fsS http://127.0.0.1:3000/ready` before opening the console. README.md contains reproduction commands, docs/interview_guide.md contains 58 project-specific questions and answers, and PROGRESS.md and KNOWN_ISSUES.md identify the next engineering work.
