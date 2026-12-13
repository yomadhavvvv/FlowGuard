# V3 model card and evaluation

## Data and policy freeze

The original 60-run experiment and the historical 50-run challenge are preserved. The challenge informed development. The final comparison uses 40 new service restarts collected after commit a48a664 froze the code, selection report and model artifact. No tuning followed final scoring. Times, seeds, SHA-256 checksums and group sizes are recorded in artifacts/v3_final.json. The evaluation checked that no trace crossed windows or datasets and that the five captures were chronologically ordered.

| Capture | Runs | Request windows | Observed spans |
|---|---:|---:|---:|
| original | 60 | 240 | 7,680 |
| challenge | 50 | 300 | 8,422 |
| development | 60 | 409 | 11,786 |
| validation | 30 | 211 | 6,061 |
| final | 40 | 276 | 7,900 |

A second leaf receives intermittent latency on a fixed one-fifth of runs. Primary-root rank is scored against the designated primary service throughout. Four first-fault windows in the final set deliberately omit that service. Final spike concurrency is eight. Injection activation and delay vary across runs. The final workload contains some more visible fault windows than the earlier challenge; use the paired comparison below.

## Model selection

The first 45 development groups fit the training-only reference distributions, detector candidates and classifiers. The last 15 were reserved for a four-value temperature sweep. Thirty later validation groups selected the detector by F1, with lower false-positive rate breaking ties. Known-class macro F1 selected the classifier, with log loss breaking ties. A separate five-class validation score selected the rejection settings. There was no second optimization pass on the final capture.

| Detector candidate | Validation F1 | False-positive rate |
|---|---:|---:|
| fixed | 0.880 | 0.012 |
| adaptive | 0.886 | 0.011 |
| ewma | 0.832 | 0.028 |
| mad | 0.894 | 0.009 |
| legacy_forest | 0.615 | 0.267 |
| new_forest | 0.611 | 0.193 |
| hybrid | 0.886 | 0.011 |

The chosen detector takes the maximum robust deviation across the original five service-normalized features. It uses development medians, median absolute deviations with floors for low-variance features, and a validation-selected cutoff of 6.25. Both historical and newly fitted Isolation Forest variants had higher validation false-positive rates. The hybrid added no measured validation gain over adaptive limits.

| Classifier features | Logistic regression | Random forest | XGBoost |
|---|---:|---:|---:|
| basic | 0.9266 | 0.9279 | 0.9573 |
| extended | 0.9416 | 0.9415 | 0.9412 |
| no_history | 0.9416 | 0.9398 | 0.9576 |

These are forced-choice validation macro F1 scores. The winning XGBoost uses 55 depth-three trees and 15 inputs. Its advantage over basic XGBoost was small. Inputs include matched local errors, non-502 local errors, non-429 client errors, tail/median latency, exclusive duration relative to peers, missing parents, log request rate, service/rate-adjusted latency and a proxy for time spent in dependencies. The proxy is the difference between total and exclusive p95 and is approximate. Rolling prior error, exclusive latency and EWMA were tested and dropped from this classifier. Runtime and offline evaluation use ml/v3.py. Logs, retry counts and client timeouts without span evidence are not imputed.

Temperature 0.7 was selected on the development calibration subset. Validation log loss increased from .181 to .186, so calibration quality is uncertain. A class weight below .5 or an observed non-429 HTTP 4xx triggers abstention. The latter is an explicit novelty rule. Rejection of HTTP 409 in final testing is narrow evidence about novel client errors. Novel server failures with familiar status codes can still be accepted.

The ranker combines 55% matched local non-502 error, 35% relative exclusive latency against observed peers and 10% rate-adjusted exclusive latency. On validation, Top-1 was .733, versus .700 when omitting peer evidence and .333 when omitting direct errors. A learned ranker would have few independent labeled incident groups and substantial topology-specific confounding. The release keeps a transparent heuristic with a supported trace for each candidate. Its score is uncalibrated.

## Same untouched final observations

The capture has 1,003 eligible service windows. Both pipelines saw the same retained spans. Classification focuses on labeled primary roots; reported known-class macro F1 is before abstention. The full confusion matrices and per-class reports with abstention are in the JSON report.

| Detector | Precision | Recall | F1 | False-positive rate | Average precision | Event recall | Median first flag (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| v3 | 0.962 | 0.900 | 0.930 | 0.012 | 0.972 | 1.000 | 0.070 |
| legacy_forest | 0.466 | 0.912 | 0.617 | 0.347 | 0.693 | 1.000 | 0.067 |
| original_fixed | 0.900 | 0.896 | 0.898 | 0.033 | 0.968 | 1.000 | 0.079 |
| adaptive | 0.957 | 0.892 | 0.923 | 0.013 | 0.972 | 1.000 | 0.079 |
| ewma | 0.849 | 0.852 | 0.850 | 0.050 | 0.928 | 1.000 | 0.075 |
| mad | 0.962 | 0.900 | 0.930 | 0.012 | 0.972 | 1.000 | 0.070 |
| new_forest | 0.527 | 0.704 | 0.603 | 0.210 | 0.692 | 0.975 | 0.088 |
| hybrid | 0.957 | 0.892 | 0.923 | 0.013 | 0.972 | 1.000 | 0.079 |

Event recall counts runs with at least one flagged affected service. First-flag delay ends at the measured end of the first such window. It excludes incident confirmation, ingestion and browser refresh.

| Classifier | Known macro F1 | Known abstentions | Novel windows rejected |
|---|---:|---:|---:|
| legacy | 0.669 | 7/89 | 6/23 |
| v3 | 0.989 | 0/89 | 23/23 |

V3 confusion matrix, including abstentions. Rows are actual classes; columns are assigned classes.

| Actual | backpressure | deadline | errors | latency | unknown |
|---|---:|---:|---:|---:|---:|
| backpressure | 22 | 0 | 0 | 0 | 0 |
| deadline | 0 | 23 | 1 | 0 | 0 |
| errors | 0 | 0 | 22 | 0 | 0 |
| latency | 0 | 0 | 0 | 21 | 0 |
| unknown | 0 | 0 | 0 | 0 | 23 |

| Ranking method | Top-1 | Top-3 | MRR | Coverage |
|---|---:|---:|---:|---:|
| v3 | 0.800 | 0.900 | 0.850 | 0.900 |
| legacy | 0.725 | 0.900 | 0.808 | 0.900 |
| first_anomalous | 0.150 | 0.825 | 0.460 | 0.850 |
| highest_anomaly | 0.425 | 0.900 | 0.650 | 0.900 |
| highest_error | 0.200 | 0.875 | 0.544 | 0.900 |
| relative_latency | 0.425 | 0.850 | 0.625 | 0.900 |

Median / p95 investigation times were 3.13 / 5.03 ms for V3 and 6.76 / 10.08 ms for the historical pipeline on this CPU run. These timings include their respective explanations and ranking and exclude DB writes. V3 explanations measure the change in leading-class probability after replacing a single feature with its development median. The values are non-additive and do not prove physical causation. Historical stored rows retain their signed TreeSHAP display.

## External evidence and reproduction

In addition to the nine Online Boutique RCAEval traces checked in the previous audit, two revision-pinned Train Ticket captures were downloaded and inspected. All 1,143,435 RE2 authentication-service CPU spans and all 88,159 RE3 authentication-service F1 spans had null statusCode. The earlier files had only missing or zero statusCode. No HTTP 429, 504 or general HTTP error fractions can be recovered reliably. Therefore neither an actual external zero-shot score nor an external retrained score is reported. The earlier external duration-only localization results remain separate.

Use the release dependencies with Python 3.12. In a separate checkout, run the following from the repository root. Training writes a new artifact; preserve the shipped copy when verifying reproducibility.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m scripts.v3_errors
python -m scripts.v3_train
python -m scripts.v3_final
```

To repeat external schema inspection install duckdb==1.4.4 and httpx==0.28.1 and run python -m scripts.v3_external_check. New measurements require a separate checkout with empty V3 data destinations. Run scripts.v3_collect separately for development, validation and final, freezing the policy before collecting final. Each collector refuses to overwrite an existing split. Operating-system scheduling and trace identifiers vary on recapture.

See [historical error analysis](v3_error_analysis.md), [prespecified protocol](v3_protocol.md), [selection and ablations](../artifacts/v3_selection.json), [final result](../artifacts/v3_final.json), and [external checksums](../artifacts/v3_external.json).
