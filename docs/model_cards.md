# Model cards · checkout-v1

The active V3 detector, classifier, ranking heuristic and explanations are documented in the [V3 model card](v3_evaluation.md). The following sections describe the original bundle.

## Isolation Forest

The detector operates on five normalized service features. It uses 90 trees, one inference thread and seed 41. Training includes all healthy-labeled training windows and every fourth affected training window, which gives the model some variation in otherwise constant status-code features. Anomaly scores are the negative of scikit-learn score_samples. A validation F1 sweep selects the threshold. Read the precise cutoff in artifacts/evaluation.json. Four spans per service are required for inference.

Healthy training medians normalize the two latency inputs. A global reference covers unseen names. Highly variable normal workloads can trigger false alarms. Test precision was 0.9231, recall 1.0000 and F1 0.9600. Four of 144 unaffected service windows were flagged and all 48 affected windows were detected. The normalized fixed limits scored F1 1.0000 and the robust median-deviation baseline scored 0.9412.

## XGBoost classifier

The classifier uses 55 boosting rounds, maximum depth 3, learning rate 0.15, one CPU thread and seed 41. It fits the four fault categories at the injected leaf. Six held-out examples per class give 24 root-service predictions. Accuracy was 23/24 and macro F1 was 0.9580. One HTTP-error window landed in the deadline class. Logistic regression reached macro F1 1.0000. The classes produce distinctive status distributions by design.

The runtime emits unknown when the maximum native class weight falls below 0.65. This cutoff is an engineering setting. The weights have no external calibration, and the test classification report scores the top class on labeled root windows before abstention. TreeSHAP contributions are in raw class-margin units. The predicted class bias plus its signed contributions reconstructs that class margin. Feature gain is a separate global measure.

## Evidence ranker

A transparent score combines 0.40 local excess error, 0.35 exclusive-time deviation, 0.20 anomaly severity and 0.05 throttle/deadline evidence. Components are bounded to [0,1]. The graph comes from trace parents. Missing children can inflate local duration. The fixed weights were selected as engineering assumptions. They have not been fitted to independent production incidents.

Across the first fault window of each of 12 held-out runs, Top-1 was 12/12, Top-3 was 12/12, MRR was 1.0 and candidate coverage was 12/12. Ranking by highest anomaly score alone placed the root first in 7/12. This is a per-run offline ranking measurement. Detector event recall and elapsed request-window time in the JSON report do not include the two-window live confirmation rule, worker scheduling or network/UI delay.

## Artifacts and reproducibility

The bundle contains estimators, class order, healthy references and threshold. Training and inference import the same feature and normalization functions. Use the exact locked Python dependencies to load the trusted joblib artifact. artifacts/evaluation.json includes the confusion matrix, PR and ROC areas, timing samples summarized as percentiles and dataset checksum. Model inference uses CPUs and needs no remote model provider. Warm investigation latency measures feature extraction, two estimators, TreeSHAP, graph and ranking on 24 fault windows, without database or HTTP overhead. Values vary with host load.

Intended uses are checkout-lab diagnosis, education and external application experiments with human review. Fault varieties beyond the four measured classes, arbitrary topologies, missing spans, substantially different healthy latencies and production traffic need independent evaluation. Misleadingly confident predictions are possible.

## Follow-up validation

The original model bundle is unchanged. A later 50-run challenge measured Forest F1 .532, fixed-limit F1 .761, XGBoost macro F1 .507 and logistic macro F1 .268. RCA Top-1 was 24/50. The trace-specific RCAEval checks exercise separate duration baselines. Read the [audit and ablations](audit.md) before quoting original scores.
