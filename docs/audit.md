# Engineering and model audit

## What the first experiment established

The original archive ran from a fresh extraction. Training on its frozen capture reproduced every saved metric and class confusion count except elapsed timing. The model bundle was preserved byte-for-byte (SHA-256 `912d6ee44883c1193b4480cd506353eb303c6b8372ef3dab921a57ccf2735734`). demo/checkout.py makes real loopback HTTP requests. The worker passes spans to ml/engine.py without the control envelope. The supervised label is supplied only to the offline trainer and evaluator. The five inference features are observable durations and HTTP status fractions. Service names select training-set reference values. The Forest fitting population is label-curated; this is a mostly healthy fit, rather than label-free data selection.

The first workload made several classes identifiable from their explicit HTTP semantics. Each root block had only eight requests, similar intensity and concurrency cycles recurred across partitions, and three eligible leaf services shared one topology. This explains the strong static and logistic baselines. A gateway labeled “affected” during an injected phase can still have entirely normal sampled requests. That label noise increases with intermittence.

We checked trace IDs across every window in both archives, verified chronology between the original 60 run groups and verified the new capture started later. The audit found no shared trace across windows. The initial trainer enumerated class names and service names across all partitions. The labels and services already occurred in training, but the code now derives both vocabularies exclusively from training rows. Cutoff selection uses validation runs only. Classifier TreeSHAP bias plus signed feature contributions reconstruct the leading-class raw margin in a new regression test. A displayed abstention now identifies which class the contributions actually explain.

## Prospective workload challenge

The trained artifacts and original baselines stayed fixed. Fifty later runs each restarted the checkout servers with a separate seed. Each run used two healthy, three injected and one recovery window. The experiment varied concurrency up to six, changed fanout, repeated a dependency on some routes, introduced short harmless latency increases and ramped fault activation and delay. It randomly omitted about 8% of spans and deliberately hid the root service from the first fault window in five runs. Forty runs used an existing class. Ten injected a previously unseen validation rejection (HTTP 422). The work remained bounded to fixed loopback services. Random scheduling changes measured duration across recaptures; the archived measurements are reproducible evaluation inputs.

The fixed capture contains 8,422 retained spans, 300 request windows and 1,099 eligible service windows. Each gate evaluates the same rows. Static limits and robust deviations use a continuous pre-threshold score for average precision. Thread scheduling can degrade healthy windows, and a ramp may cause no visible error on its first window. First-phase labels remain as designed. Detection latency measures completion of the first affected, flagged request window among detected runs. It excludes persistence, worker waits, confirmation and frontend delivery.

| Detector | Original F1 | Challenge precision | Recall | F1 | False-positive rate | Average precision | Runs detected | Median first flag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Isolation Forest | .960 | .426 | .708 | .532 | .351 | .461 | 50/50 | .073 s |
| Fixed limits | 1.000 | .873 | .675 | .761 | .036 | .857 | 50/50 | .104 s |
| Robust deviation | .941 | .475 | .898 | .621 | .364 | .663 | 50/50 | .068 s |

On 116 eligible known-class root windows, XGBoost forced-choice macro F1 was .507, down from .958. Logistic regression scored .268, down from 1.000. XGBoost abstained on 22 known windows and 8 of 29 observed novel-class windows. It assigned a known class to the other 21 novel windows. The abstention weight is uncalibrated. Error patterns dominated by latency and successful requests were especially difficult. Per-class precision, recall, F1 and confusion matrices for both estimators are in artifacts/challenge.json.

The fixed limits are the strongest tested alerting baseline by F1 and false-positive rate. Retain the learned models for investigation and comparison. Switching the runtime alert policy after examining this challenge would require an additional prospective acceptance set. No weights, thresholds or model parameters were tuned against the challenge. These data support no general production superiority claim.

## Root cause ranking

The original ranker subtracted the maximum downstream error rate from the caller's aggregate error rate. This can cancel failures occurring on different requests. The updated implementation counts a caller error as propagated only when an observed failed child identifies that same trace and parent span. The weight scheme stays fixed. A regression test separates child-only and parent-only failures on disjoint trace IDs. Missing children can still overstate local error and exclusive time. The correction did not change the aggregate Top-1 result on the challenge.

Each of 50 runs contributes its first fault window, including runs with a completely hidden root. A missing root gets zero reciprocal rank and misses both cutoffs. All score ties resolve alphabetically. The first-anomalous baseline advances through completed request groups within the same window until a service crosses the frozen cutoff. It can return no candidate.

| Ranking method | Top-1 | Top-3 | MRR | Candidate coverage |
| --- | ---: | ---: | ---: | ---: |
| Matched-parent evidence | .48 | .88 | .668 | .90 |
| Previous aggregate evidence | .48 | .88 | .668 | .90 |
| Highest anomaly | .36 | .82 | .590 | .90 |
| Highest error fraction | .14 | .88 | .495 | .90 |
| First anomalous service | .26 | .58 | .407 | .58 |
| Highest relative p95 | .50 | .84 | .658 | .90 |
| Omit local error | .34 | .80 | .575 | .90 |
| Omit exclusive-time component | .52 | .88 | .688 | .90 |
| Omit anomaly component | .70 | .86 | .783 | .90 |

The original held-out set had 12/12 Top-1, compared with 24/50 here. Removing anomaly severity improved challenge Top-1, while lowering Top-3 slightly. That ablation is exploratory. The challenge is already observed and cannot independently validate a revised weight. Intermittent upstream errors, missing children and subtle overlapping timings make the ranking uncertain. No automated remediation follows a score.

## Independent external traces

Downloaded nine MIT-licensed, revision-pinned RCAEval RE2 Online Boutique delay cases covering checkout, currency and email. The raw trace schema contains traceID, spanID, parentSpanID, reporting serviceName, microsecond timestamps and durations. Across these nine files every nonmissing statusCode was zero. Nothing establishes per-span HTTP 429, 504 or general HTTP-error fractions. Imputing HTTP successes would distort the five-feature model. The original HTTP-trained Forest and XGBoost therefore have **no zero-shot external performance estimate**.

scripts/external_traces.py implements an external trace-specific baseline with no retraining. It compares service p95 in two-minute intervals before and after known injection time. A second baseline subtracts the clipped union of observed child intervals before calculating service p95. Each side needs at least four observations and a positive pre-injection reference. serviceName is the reporting component; client/server instrumentation can disagree with the physical point of delay. Selection by known onset evaluates localization within an incident, not detection.

Both methods ranked the injected service first in all three checkout cases and outside the top three for all six currency/email cases. Top-1 and Top-3 were each 3/9; total-p95 MRR was .456, exclusive-p95 MRR .458, and coverage was 9/9. These trace-based results use different quantities and intervals from the earlier external metric baseline that ranked checkout fourth. Per-case ranks, before/after samples, status counts and checksums are in artifacts/external_traces.json. The earlier metric baseline was rerun separately.

## Software review

- app/pipeline.py and migration 003 scope span idempotency to (application, trace, span). A retry is still ignored and two different traces can reuse a span ID. Existing rows are migrated in a transaction.
- Consecutive-window confirmation now requires the earlier window to fall within 25 seconds. Widely separated observations can no longer open an incident together. A regression test exercises a 90-second gap.
- The CSRF-header exemption is scoped to the versioned ingestion prefix. Private routes still check ownership; the replay exporter reads only a fixed server-defined application without credentials. It rejects non-replay data and unexpected investigation notes.
- A static public deployment contains only two generated HTML documents. There are no server sessions, private workspaces, ingestion keys, workers or writable lab routes in that deployment. The browser test follows an incident, exports a real report, opens its trace, searches logs and opens model evaluation while asserting the only HTTP requests fetch those two documents.
- The landing page and console link directly to recorded investigations in the static build. Model evaluation shows the harder workload above the detailed original metrics. The interactive local lab and connected workspace remain available in Compose.
- Core isolation, real HTTP instrumentation, trained-model provenance, model explanations, report generation, live controls and database persistence were reviewed against source and exercised through the API/browser tests. No penetration testing, third-party security certification or cloud production load certification was performed.

## Reproduce

Use the locked setup in README. Set OMP_NUM_THREADS=1 and OPENBLAS_NUM_THREADS=1 for comparable CPU usage. Run `python -m scripts.challenge_evaluate` on the shipped capture. It checks group and trace separation, fits only the historical training-set logistic and robust baselines and writes artifacts/challenge.json. Use a separate checkout for an optional recapture with `python -m scripts.challenge_collect`. To repeat the external evaluation, install duckdb==1.4.4 and httpx==0.28.1, then run `python -m scripts.external_traces`. Original results and artifacts stay available. See [RCAEval dataset and license](https://huggingface.co/datasets/phamquiluan/RCAEval).
