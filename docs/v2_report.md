# FlowGuard audited portfolio release

The private full-stack application runs on PostgreSQL, FastAPI, React and a separately supervised worker. The downloadable archive also includes a public-deployment edition in `portfolio/`. It uses two static HTML documents containing only the recorded benchmark application. No public deployment or GitHub publication was performed.

## What changed

The audit reproduced every original non-timing evaluation field by retraining from the previous source archive. The shipped model artifact remains byte-identical. The audit found that the original dataset favored separable status-code patterns, the ranker could cancel unrelated caller and child failures, span IDs were treated as unique across an application, and widely separated samples could confirm an incident. The implementation now matches propagation by trace and parent span, scopes span identity to its trace, and applies a 25-second bound to the confirmation window. Class names and reference service names are derived from training data only. A regression test reconstructs XGBoost raw margins from the signed TreeSHAP values.

## Before and after

The later challenge contains 50 fresh service restarts, 8,422 retained spans and 1,099 eligible service windows. It includes traffic spikes, altered fanout, ramped intermittent faults, missing observations and a novel failure category. The original models, cutoffs and comparison rules were frozen before scoring it.

| Measure | Original benchmark | Later challenge |
| --- | ---: | ---: |
| Isolation Forest F1 | .960 | .532 |
| Fixed-limit detector F1 | 1.000 | .761 |
| Robust deviation F1 | .941 | .621 |
| XGBoost macro F1 on known root windows | .958 | .507 |
| Logistic regression macro F1 | 1.000 | .268 |
| Evidence ranking Top-1 | 12/12 | 24/50 |
| Highest anomaly score Top-1 | 7/12 | 18/50 |

On the challenge, the updated ranker reached Top-3 .88, MRR .668 and candidate coverage .90. Five first-fault windows lacked their injected service. The matched-parent correction had the same aggregate Top-1 result as the previous ranker. Omitting the anomaly term reached .70 Top-1 on this challenge; that is an exploratory ablation requiring a new untouched evaluation set before changing the weights. XGBoost abstained on eight of 29 novel-class windows. The 21 known-class assignments to novel inputs limit the use of its confidence score.

Nine independent RCAEval trace cases had zero or missing statusCode values. They could not support the actual HTTP-trained models without fabricated features. Two external duration-based localization methods both ranked the injected service first in three of nine cases. Each succeeded on the three checkout cases and missed the top three on all six currency and email cases. Detailed metrics, file hashes, confusion matrices and evaluation boundaries are in docs/audit.md and artifacts/.

## Product, security and deployment

The model dashboard now displays the harder benchmark, and an abstained prediction distinguishes its explanation from a known-class diagnosis. The public landing links directly to a recorded investigation. The archive includes genuine screenshots of landing, overview, investigation, model evaluation and the lab. Browser checks exercised the other main pages, filtering, trace navigation and report export.

The public exporter reads a fixed, read-only replay through unauthenticated endpoints. It runs without production data, backend credentials or session cookies. The exported site exposes no live fault controls or ingestion service. The full deployment retains owner-scoped data access, expiring demo controls and revocable keys. The CSRF exemption was narrowed to the ingestion route prefix. Secrets, environment files, database dumps, caches and raw external datasets were excluded from release packaging.

A short live measurement sampled about 167 MiB API RSS, 143 MiB worker RSS and a 12 MB development database. These are workload-specific process samples. The static edition fits the verified Cloudflare Pages asset limits and requires no application compute or database on that host.

## Verification and remaining limits

- Nineteen Python tests passed against real PostgreSQL. Four React component tests passed. TypeScript and the Vite production build passed.
- A clean extraction of the tracked source built a new Docker image. The updated API and worker started against the existing PostgreSQL volume, with the new migration applied.
- Chromium exercised the live scenario, incident, expiry, recovery and exported report. Overview layout checks passed at 390, 768 and 1440 pixels. Automated accessibility checks reported zero violations in the selected rules at 390 and 1440 pixels.
- Chromium also exercised the static landing, incident evidence, trace waterfall, log search, model evaluation and report export. All HTTP requests during this workflow fetched one of the two static documents. This managed Chromium blocks direct file navigation; the verified independent route uses a local static HTTP server.
- The deployed worker was restarted during an active private fault. The original run identifier and expiry survived, the new worker resumed collection, and automatic recovery was observed across 13 measured windows.
- External zero-shot model quality, long-duration load, fine-grained team RBAC and independent security certification remain open. The portfolio evaluation uses controlled service behavior and a small external sample. It does not establish production accuracy.

## Use the delivery

From the extracted FlowGuard directory, run `python3 -m http.server 4173 --bind 127.0.0.1 --directory portfolio` and open http://127.0.0.1:4173. For the live lab, run `python3 -m scripts.configure`, then `docker compose up -d --build` and open http://127.0.0.1:3000. For authorized public deployment, upload only the two portfolio HTML files using the procedure in docs/deployment.md. Verified role-specific resume bullets are in docs/resume_bullets.md, with supporting implementation questions in docs/interview_guide.md.
