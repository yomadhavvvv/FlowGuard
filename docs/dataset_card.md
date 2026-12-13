# Dataset card

## Prospective V3 captures

Three additional compressed captures contain 60 development, 30 validation and 40 final checkout runs. The run is the independent experimental unit. Five percentiles or multiple service windows from a run do not constitute independent runs. Each split uses disjoint trace IDs and separate fault labels. See the [collection protocol](v3_protocol.md) and [capture counts and inclusion rules](v3_evaluation.md).

## Checkout capture

`data/checkout.jsonl.gz` contains measured HTTP spans from the local lab. Sixty runs generated 240 nonoverlapping windows, 1,920 complete checkout requests, and 7,680 spans. Each run contains one healthy window, two fault windows and one recovery window. Runs rotate through three target services, three intensity levels and one to three concurrent checkout requests. Each window covers eight requests. Status codes and durations are measured by the handlers. The four fault mechanisms are deterministic operations gated by seeded stochastic selection. OS scheduling and trace identifiers vary across recaptures.

Each line has a separate ground-truth envelope and a list of spans. The envelope carries the run, phase, category, injected service, intensity and concurrency. The training program uses this information for labels and splits. Online inference accepts only spans. Service identity selects a healthy reference distribution. Service identity, fault button, run ID and log messages are excluded from the numeric model input.

Runs 0–35 train, 36–47 select the anomaly cutoff and 48–59 form the held-out set. There are 576, 192 and 192 service windows respectively. Windows from the same run stay together. Each failure class appears in six held-out root-service windows. The gateway and injected leaf are labeled affected during fault periods. Incidental scheduling delays and probabilistic fault activation can disagree with this phase label.

Reproduce the frozen evaluation with `python -m scripts.train`. Recapture into a separate working copy with `python -m scripts.collect` before retraining. The capture's SHA-256 is in `artifacts/evaluation.json`. The archived data were generated for this project and contain no external traffic.

## Independent RCAEval experiment

`scripts/public_benchmark.py` downloads the metrics and injection time for three Online Boutique checkout-delay cases from RE2. The Hugging Face dataset card records an MIT license. Revision `8b6c06a7a15bcecdbf70b611a13b789c5925dc17` fixes the download inputs. Each case compares per-service p90 metric values in the five minutes preceding and following the injection. We rank services by the ratio of post- to pre-injection medians. Per-file SHA-256 digests, row counts and complete rankings are in `artifacts/rcaeval.json`.

The injected checkout service ranked fourth in all three cases. This illustrates how other components can exhibit larger relative latency changes. These results evaluate the external latency-only baseline. The checkout-trained detector and trace ranker have not been validated on RCAEval. The aggregate metric schema lacks the parent-child HTTP spans required by the frozen model contract. Raw external files are downloaded on demand and excluded from the distribution.

```sh
python -m pip install duckdb==1.4.4 httpx==0.28.1
python -m scripts.public_benchmark
```

Sources and attribution are available in the [RCAEval repository](https://github.com/phamquiluan/RCAEval) and [dataset card](https://huggingface.co/datasets/phamquiluan/RCAEval).

The separate challenge capture, data/challenge.jsonl.gz, contains 300 windows from 50 later service restarts. It belongs exclusively to evaluation. The 8,422 observed spans include incomplete traces and changed service fanout. Validation-error responses (HTTP 422) form a novel class. Full design, phase labels and limitations are in [the audit](audit.md). External trace acquisition uses the same pinned dataset revision and stores only aggregate measurements and content hashes in the repository.
