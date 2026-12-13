# Release status

## V3 release

Completed development, validation and prospective testing on 60, 30 and 40 new runs. The production inference path and replay include V3. Independent retraining reproduced the shipped model byte for byte. See [release verification](FINAL_REPORT.md).

Completed the working private release. Repository, telemetry capture, models, runbooks, console, tests, deployment files, screenshots and interview materials are included. The healthy Compose stack exposes the dashboard and scoped private demo on port 3000.

| Milestone | Evidence |
| --- | --- |
| Environment and foundation | Empty workspace initialized as a local Git repository. Python 3.12, Node, PostgreSQL 16, Docker and Chromium exercised. |
| Measured dataset and training | python -m scripts.collect and python -m scripts.train executed. Frozen data, model bundle and artifacts/evaluation.json are included. |
| Independent data experiment | Three pinned RCAEval cases processed by scripts/public_benchmark.py. |
| Integration | 15 Python tests passed on a disposable real PostgreSQL database. |
| Frontend | Four component tests, TypeScript check and production build passed. |
| Browser and accessibility | scripts/browser_check.py passed against Compose, including automatic expiry/recovery and export. Two axe scans completed with zero reported violations. |
| Deployment | Image built with approved proxy CA. API and database healthy. Worker processed the end-to-end live fault. |
| Measurement | scripts/benchmark_api.py accepted 1,024 events. Results are in artifacts/api_benchmark.json. |

**Resolved failures.** Corrected the typed fetch hook, changed a browser locator to use the accessible role, supplied the builder CA and restructured the image for the cloud Docker VFS disk budget. The Python suite emits one upstream test-client deprecation warning.

**Pending.** Personal-workspace release only. Team roles, model drift, external trace evaluation, full-scale benchmarks, production security review and a hosted CI run remain pending. Public repository and public hosting were outside the requested delivery mode.

**Next engineering action.** Exercise the span adapter on a second independent workload and measure the ranker's false positives and missed causes. Reuse the frozen checkout suite as a regression benchmark. Consult README.md, docs/model_cards.md, FINAL_REPORT.md and KNOWN_ISSUES.md.

## Final audit release

Completed the grouped workload challenge, nine external trace case studies, ranker ablations, trace-scoped deduplication, bounded incident confirmation, signed contribution regression, static public portfolio export and portfolio materials. The source built from an archived tree, and both static and live browser paths were tested. See FINAL_REPORT.md and docs/audit.md for measured outcomes. Further external validation requires per-span HTTP status semantics and independent cause labels.
