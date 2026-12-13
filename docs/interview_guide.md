# Explaining FlowGuard in an interview

## Defending the final comparison

- **How did you protect the test set?** Historical misses guided the hypotheses. Development fitted the candidates, validation selected the policy, and the policy was committed before collecting 40 final runs. Both versions then scored the same spans.
- **Why choose a simple detector?** On validation, median-deviation F1 was 0.894 and newly trained Isolation Forest scored 0.611. On the prospective capture the selected detector flagged 1.2% of unaffected service windows.
- **What remains difficult?** The primary service was invisible in four runs. The ranker also missed four visible roots. All 23 HTTP 409 windows were rejected by a status rule. We have no corresponding evidence for unfamiliar server-side faults.
- **What would you validate elsewhere?** Measure false alarms, calibration, unknowns and root coverage on another instrumented application with reliable HTTP status fields. The examined public traces support duration baselines only.

## Thirty seconds

FlowGuard helps an engineer investigate a slow or failing API request. It collects HTTP traces, detects abnormal service windows using deviations from healthy service medians and classifies four failure patterns with XGBoost. The investigation page ranks services using measured local latency and propagated errors, then links to the spans that produced the ranking.

## Sixty seconds

Start with the checkout example. A slow inventory request also slows the gateway. Looking only at the end-to-end duration can send an engineer to the wrong service. FlowGuard subtracts the time covered by child spans, compares each service with its healthy behavior and looks for local errors. The demo runs four real HTTP services on loopback. Fault controls and model inputs have separate interfaces. A recruiter can start a bounded fault, inspect the evidence and watch the incident resolve. The frozen experiment uses 60 independent runs, including 12 held out for testing. Simpler baselines performed very well on this controlled data.

## Three-minute technical walkthrough

- **First minute.** Open Overview in the recorded environment. Point out the time anchor, four services and caller-to-callee direction. Open a recorded incident and follow a candidate's trace. Show how gateway and leaf durations overlap.
- **Second minute.** Launch Failure lab, choose a service and run an error spike for 15 seconds. Explain how the worker uses a fixed inventory and a single active-run constraint. Watch two anomalous windows confirm a private incident.
- **Third minute.** Open the investigation, inspect the change in class probability when each feature is replaced by its reference value, export its report and watch recovery. Open Model evaluation. Explain the grouped split, compare the static baseline using deviations from healthy service medians and identify what the small benchmark cannot establish.

## Code walkthrough

| File or function | Input and responsibility | Output and tradeoff |
| --- | --- | --- |
| demo/checkout.py · Checkout.window | Execute eight real checkout requests using bounded concurrency and W3C headers | Complete span groups. Loopback gives repeatability and a narrow domain. |
| app/main.py · ingest | Authenticate an application key and validate a bounded batch | Stored signals and accepted/duplicate counts. Processing happens after acknowledgement. |
| app/worker.py · connected | Claim the oldest eligible event-time bucket | One atomic analysis result and watermark. Late data remains searchable. |
| ml/features.py · features | Group spans by service and clip/merge child intervals | Five numeric features per eligible service. Missing child spans bias exclusive time. |
| scripts/train.py · main | Load measured windows with separated ground truth | Versioned model bundle and held-out benchmarks. Fixed capture supports reproducibility. |
| ml/engine.py · investigate | Normalize observations, score features and inspect observed edges | Ranked candidates, evidence, trace links, recommendations and local contributions. |
| app/pipeline.py · analyze | Receive ranked service evidence and prior window | Correlated incidents and a bounded timeline, committed with the input window. |
| web/src/pages.tsx · Investigation | Fetch an authorized incident snapshot | Inspect rank, evidence, logs, explanation, notes and export. |

## Questions and answers

1. **What engineering problem motivated the project?** A caller can look unhealthy because of a callee. FlowGuard preserves enough trace context to investigate where time and errors originated.
2. **Where does AI enter the request path?** The background analyzer loads two independently trained estimators from the shipped bundle. The dashboard renders their persisted results.
3. **Why use FastAPI?** Its request models validate the ingestion contract and generate interactive OpenAPI documentation from the same definitions.
4. **Why use PostgreSQL?** One transactional store handles tenant data, time-indexed telemetry, JSON evidence, unique event IDs and a worker lease.
5. **Why a modular monolith?** One API process keeps session scope and deployment manageable. The separately supervised worker removes model inference from the ingestion response path.
6. **Why put role checks on the server?** A browser user controls their navigation. The access function joins the requested application to the current session owner on every private read or write.
7. **What is a service window?** It is one service's measurements in an analysis interval. Demo intervals contain eight complete checkout requests. Connected intervals span ten seconds.
8. **How does an app authenticate ingestion?** It sends an application-scoped bearer key. The database stores the SHA-256 digest and display prefix.
9. **How are passwords protected?** A per-user random salt and scrypt make guessing costly. Session and API tokens are random high-entropy values with separate hashes.
10. **How do sessions expire?** The server checks an absolute database expiry and sets an HttpOnly cookie with a matching lifetime. Logout revokes its digest.
11. **What happens if a client retries a batch?** A composite primary key on app, kind and event identifier makes inserts idempotent. The response reports duplicates.
12. **How are requests correlated across processes?** The gateway propagates traceparent. Child spans carry the same trace ID and the caller’s span ID as parent.
13. **Why trust event time?** It better describes when a request occurred. Ingestion bounds clock skew, groups by event time and grants a short lateness interval.
14. **What happens to late spans?** After a bucket watermark advances, late records remain searchable. They do not retroactively change an incident snapshot.
15. **How does a crash affect a bucket?** The result, watermark and processed flags share a transaction. A failed commit leaves the bucket eligible for retry.
16. **What prevents two analyzers?** One PostgreSQL session-level advisory lock owns the worker role. A lost lease connection exits the process.
17. **What is feature warm-up?** A service needs at least four spans. A smaller group produces insufficient evidence and cannot establish recovery.
18. **What are the five features?** Service p95 duration, exclusive p95 duration, error fraction, HTTP 429 fraction and HTTP 504 fraction.
19. **How is exclusive time computed?** Clip child intervals to their parent and subtract their union. Summing overlapping child durations would subtract shared time twice.
20. **Why use service baselines?** The gateway normally takes longer than a leaf. Train-only healthy medians scale its latency features against its own reference.
21. **How are new service names handled?** The model bundle includes a global fallback reference. An unseen service can receive misleading scores, so its evidence needs review.
22. **What makes Isolation Forest unsupervised?** Its trees partition feature space without a class-label loss. Rare observations generally reach a leaf in fewer splits.
23. **Why include a few fault observations when fitting it?** Healthy-only HTTP status columns can be constant. A mostly healthy fit with a sparse affected sample lets the trees partition those dimensions. The fitting population is intentionally curated.
24. **Is an anomaly score a probability?** No. FlowGuard negates score_samples so larger scores are more anomalous, then compares the result with a validation-derived cutoff.
25. **How is the cutoff chosen?** Maximize validation-window F1. A tie chooses the higher cutoff. The held-out runs do not choose the threshold.
26. **Why XGBoost?** A compact boosted-tree ensemble handles nonlinear interactions among a few tabular features and supports native per-prediction feature contributions.
27. **How does boosting work?** New trees reduce the current ensemble's loss. Learning rate and tree depth control the size and complexity of each update.
28. **Which samples train the classifier?** Only fault windows at the injected service. Upstream symptoms and healthy windows do not enter the supervised fault-class fit.
29. **How do you avoid label leakage?** The feature interface accepts spans. Scenario metadata, selected targets, log text and run IDs stay outside the numeric feature vector.
30. **How did you avoid split leakage?** Adjacent windows from a run remain in the same chronological split. Healthy references are fitted before validation or testing.
31. **What does validation test?** It selects the anomaly cutoff. The held-out split estimates behavior on later independent runs of the same workload family.
32. **What does precision measure?** The fraction of flagged service windows labeled affected. Incidental scheduling spikes can lower precision.
33. **What does recall measure?** The fraction of labeled affected windows flagged. Event recall separately counts runs with at least one detected fault window.
34. **Why report macro F1?** It gives each fault category equal weight. A weighted or overall score can obscure a rare class’s failure.
35. **What does the confusion matrix reveal?** One held-out HTTP-error root window was classified as a deadline. Twenty-three of 24 root windows received the correct class.
36. **How do you measure false-positive rate?** Divide false-positive healthy windows by all true healthy windows. It differs from one minus precision.
37. **Did the learned models beat all baselines?** The static detector and logistic classifier both scored perfectly on these small splits. The learned models scored slightly lower.
38. **How is an unfamiliar incident labeled?** If the largest XGBoost class weight is below 0.65, emit unknown. An overconfident model can still misclassify an unfamiliar input.
39. **How calibrated is model confidence?** Class weights are uncalibrated. A reliability study on more independent incident types would be needed before interpreting them as probabilities of correctness.
40. **What does TreeSHAP explain?** Native XGBoost contributions decompose the leading class margin into feature contributions and a bias. They explain the prediction, not physical causation.
41. **How does the system rank a likely cause?** It combines local error fraction, relative exclusive latency, anomaly severity and throttle/deadline evidence. Parent errors inherited from a failing child provide less local evidence.
42. **What does MRR measure?** Average the reciprocal of the injected service's rank. Moving a correct service from second to first increases that run’s contribution from 0.5 to 1.
43. **How did you benchmark ranking?** Rank candidates in the first fault window of each held-out run and compare with the injected leaf. The highest-anomaly-only baseline is evaluated on the same windows.
44. **Can graph cycles cause infinite traversal?** The implementation joins observed parent-child span identifiers and scores direct edges. It does not recursively traverse an assumed DAG.
45. **How are duplicate incidents controlled?** Two consecutive anomalous windows confirm an incident. The transaction locks active incidents in the application and updates a matching candidate.
46. **How is recovery recognized?** Two windows must directly observe the candidate as healthy. Missing observations leave the incident open. Manual resolution writes a different timeline entry.
47. **Why use SSE?** The browser needs one-way notification of changed window IDs. A lightweight event stream, heartbeats and periodic reads suit that direction of traffic.
48. **Which indexes matter?** Application, signal kind and descending event time support explorers. A partial unprocessed-span index supports the worker and a trace-ID expression index supports investigation.
49. **How are faults constrained?** Only three fixed loopback leaf services are eligible. Duration and intensity are bounded, run concurrency is one, and both DB and handler deadlines expire the fault.
50. **How do you protect telemetry in logs?** Validate fields, remove control characters, redact common credential patterns and render plain text in React. Producer-side redaction remains necessary.
51. **Which implementation was most technically demanding?** Computing exclusive durations from overlapping child intervals and separating propagated errors from local ones. The overlap regression test covers a case where naive summation is wrong.
52. **Why use public data separately?** RCAEval offers aggregate metrics with a different schema. A separate latency-only experiment preserves the meaning of its labels and avoids inventing span features.
53. **What did the external experiment show?** Checkout ranked fourth in each of three checkout-delay cases by relative p90 increase. The most dramatic latency change did not identify the injected service.
54. **How would you handle ten times the traffic?** First measure DB, API and inference saturation separately. Candidates for testing include connection pooling, per-application worker leases, partitioned retention and more efficient batch writes.
55. **How could model drift be monitored?** Compare feature distributions and alert rates by service with the training reference and investigate changes in workload mix. Automated drift alerting is future work.
56. **What is the largest evaluation limitation?** Twelve held-out incidents share one topology, host and fault family. A second independent workload with different dependencies and instrumentation is needed for transfer claims.
57. **Which decisions belong to a human operator?** Changing timeouts, scaling a dependency or altering deployment state. FlowGuard offers evidence and suggested checks, and has no production remediation executor.
58. **How would you reproduce the result?** Use the locked runtime, the measured archive and the training command in README. Check the SHA-256 before comparing classification and ranking metrics. Timing can vary across machines.

## Defending the audited release

59. **What changed when the test got harder?** scripts/challenge_collect.py restarted the application for 50 later runs, varied traffic and topology, ramped intermittent faults and removed observations. With the shipped models frozen, Forest F1 fell from .960 to .532. Fixed limits scored .761. Those comparisons describe the measured workloads.
60. **Why retain both detector families?** The Forest provides a multivariate comparison; static limits are simpler and had fewer false positives here. Selecting a live policy on the just-observed challenge needs another untouched evaluation. We preserved the shipped model rather than retrofitting a winner.
61. **Can the classifier recognize an unseen failure?** Only partially. The frozen XGBoost abstained on 8 of 29 observed validation-error windows; the other 21 received a known class. It also abstained on 22 known-class windows. Its class weights have no external calibration.
62. **How do you know the explanations refer to the model?** tests/test_flowguard.py reconstructs the selected raw XGBoost class margin from its native TreeSHAP bias and signed contributions. The leading class is recorded even if the output abstains.
63. **Why should request identity change an RCA score?** Two services can each have 50% errors on entirely different requests. ml/engine.py matches trace and parent-span identifiers before treating a caller failure as propagated.
64. **What can you claim from public data?** scripts/external_traces.py evaluated separate duration-based localization baselines on nine labeled RCAEval trace cases. They ranked the root first in three. The source lacked HTTP statuses for our trained feature contract. Public trace results do not validate the HTTP-trained models.
65. **Did every evidence component help?** Omission of anomaly severity raised challenge Top-1 from .48 to .70 but slightly lowered Top-3. It is an exploratory ablation. Reusing the observed challenge to endorse a new weight would overstate confidence.
66. **How can a recruiter explore it without operating infrastructure?** scripts/export_replay.py materializes only the immutable checkout application's authorized read views into two static HTML files. scripts/check_replay.py checks that navigation and report export use those files alone. Live experiments run on the separate local Compose stack.
