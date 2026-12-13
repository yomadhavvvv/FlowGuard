# FlowGuard V3 release report

The final release deploys a robust anomaly detector, an XGBoost failure classifier and a service ranker based on local errors and peer-relative latency. All three consume observed telemetry. The original and harder historical benchmarks remain available.

| Same 40 prospective checkout runs | Previous | V3 |
|---|---:|---:|
| Detection F1, 1,003 eligible service windows | 0.617 | 0.930 |
| Forced-choice macro F1, 89 known primary-root windows | 0.669 | 0.989 |
| Primary root ranked first | 29/40 | 32/40 |
| Primary root ranked in top three | 36/40 | 36/40 |
| Novel HTTP 409 windows rejected | 6/23 | 23/23 |
| Median investigation compute time, excluding persistence | 6.76 ms | 3.13 ms |

The final capture followed policy freeze a48a664. The V3 artifact SHA-256 is 4e36375958fe8721a3f084a77e539e0243dea887286d16d2827fab9d162290cb. Independent retraining reproduced the same bytes and selection report. Fixed limits achieved detection F1 of 0.898. Four first-fault windows omitted the primary service. Novel status rejection is rule-based. Cross-application accuracy remains unverified.

## Executed checks

- 21 backend tests passed against PostgreSQL, with one upstream test-client deprecation warning. Regression coverage includes scenario metadata isolation and split/freeze integrity.
- Four frontend tests and the production frontend build passed. Browser checks at three widths exercised replay, trace navigation, a real fault, investigation, expiry, recovery and export.
- Worker restart retained the run ID and expiry, resumed processing and completed recovery across 15 measured windows.
- Automated accessibility checks passed 25 checks per width at 390 and 1440 pixels. The two-file replay passed a standalone static server check.
- The private Compose deployment used the existing dependency image with V3 release files mounted. Clean image construction and public live deployment remain unverified.

## Included evidence

[Historical original](docs/evaluation.md) · [Historical challenge](docs/audit.md) · [Error analysis](docs/v3_error_analysis.md) · [Prospective evaluation and reproduction](docs/v3_evaluation.md) · [Machine-readable final metrics](artifacts/v3_final.json) · [Deployment readiness](docs/deployment.md) · [Live investigation screenshot](docs/screenshots/v3-live-investigation.png)
