# Evaluation report

For the paired 40-run final comparison see the [V3 evaluation](v3_evaluation.md). For the historical harder challenge see the [50-run audit](audit.md). The results below describe the original benchmark.

The frozen capture contains 60 runs across four fault categories. The chronological grouped split is 36/12/12. The held-out portion includes 384 complete requests, 1,536 spans and 192 service windows. Of those service windows, 48 are labeled affected. All point estimates below apply to this specific workload.

| Detector | Precision | Recall | F1 | False-positive rate |
| --- | ---: | ---: | ---: | ---: |
| Isolation Forest | 0.9231 | 1.0000 | 0.9600 | 0.0278 |
| Fixed limits | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| Robust deviation | 0.8889 | 1.0000 | 0.9412 | 0.0417 |

Isolation Forest average precision was 0.9674 and ROC-AUC was 0.9923. The static baseline performed best on this small, visibly separated benchmark. The production incident workflow adds a two-window confirmation rule.

XGBoost achieved accuracy 23/24 and macro F1 0.9580 on class-labeled fault windows at the injected leaf. The logistic baseline achieved macro F1 1.0000. Six observations represent each class; percentages carry substantial sampling uncertainty.

| Actual class | Backpressure | Deadline | Errors | Latency |
| --- | ---: | ---: | ---: | ---: |
| Backpressure | 6 | 0 | 0 | 0 |
| Deadline | 0 | 6 | 0 | 0 |
| Errors | 0 | 1 | 5 | 0 |
| Latency | 0 | 0 | 0 | 6 |

The evidence ranker placed the injected service first in 12/12 held-out runs, giving Top-3 1.00, MRR 1.00 and candidate coverage 1.00. Highest anomaly score alone placed it first in 7/12 runs. A 95% Wilson interval for 12 successes in 12 trials is approximately 0.76–1.00; this describes sampling uncertainty within the experiment. It cannot establish generalization to other systems.

The full investigation on 24 held-out fault windows measured 11.67 ms median and 50.75 ms p95 in this cloud run. Feature extraction, both estimators, TreeSHAP, topology and ranking are included. Database I/O and incident confirmation are excluded. The machine exposed three x86-64 CPUs on Intel Xeon Platinum 8573C hardware. Timing is sensitive to concurrent processes.

The bounded API measurement accepted 1,024 metrics in 0.564 seconds, with 32 batches of 32 and four concurrent clients. Batch latency was 67.53 ms median and 88.17 ms p95. This one short local run does not measure sustained capacity, a production SLO or remote network latency.

The separate RCAEval latency-only experiment ranked the injected checkout service fourth in all three tested cases. These external aggregate metrics cannot supply the frozen trace classifier’s inputs. The original model family remains externally unvalidated.

Machine-readable evidence is in [checkout evaluation](../artifacts/evaluation.json), [public benchmark](../artifacts/rcaeval.json) and [local API measurement](../artifacts/api_benchmark.json).

The [follow-up engineering audit](audit.md) reports 50 additional prospective challenge runs, nine external trace cases, changed-workload classification confusion matrices, novel-class behavior and an RCA ablation. The original 12 held-out runs remain the historical benchmark.
