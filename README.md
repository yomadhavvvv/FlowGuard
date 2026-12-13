# FlowGuard

FlowGuard is an API observability and root cause analysis platform. Start with real HTTP checkout traces, follow an incident to the service with the strongest local evidence, then run a bounded experiment in a private lab. The application runs locally without external model APIs.

![FlowGuard overview showing measured requests, latency, a service graph and investigated incidents](docs/screenshots/overview-1440.png)

[![CI Status](https://github.com/yomadhavvvv/FlowGuard/actions/workflows/verify.yml/badge.svg)](https://github.com/yomadhavvvv/FlowGuard/actions/workflows/verify.yml)

[![Interactive Demo](https://img.shields.io/badge/Demo-Explore_FlowGuard-2ea88a)](https://flowguard-portfolio.vercel.app/)

## Live Interactive Demo

**https://flowguard-portfolio.vercel.app/**

Explore recorded application telemetry, investigate incidents, inspect distributed traces and review machine learning evaluation results without installing any dependencies.

The public demonstration uses recorded benchmark telemetry. The complete backend, live ML inference and interactive failure simulation laboratory are available through the Docker Compose deployment.

## Portfolio replay

The release ZIP includes `portfolio/index.html` and `portfolio/replay.html`. From the extracted FlowGuard directory run `python3 -m http.server 4173 --bind 127.0.0.1 --directory portfolio` and open http://127.0.0.1:4173. The replay includes trace navigation, model evaluation and downloadable incident reports. It needs no account, database, training step or live cloud preview.

**V3 results.** On 40 new checkout runs collected after model selection, anomaly F1 rose from 0.617 to 0.930, known-class macro F1 from 0.669 to 0.989, and first-ranked primary roots from 29 to 32. Both versions scored the same telemetry. The fixed detector scored 0.898. External transfer remains unverified. See the [final evaluation](docs/v3_evaluation.md), [error analysis](docs/v3_error_analysis.md) and [release verification](FINAL_REPORT.md).

## Run locally

Requires Python 3 for the configuration helper, Docker Engine with BuildKit and Docker Compose v2. Use a machine with enough free disk for PostgreSQL, the Python scientific stack and the frontend build. Docker VFS storage needs substantially more disk than overlay-based storage.

```sh
python3 -m scripts.configure
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:3000/ready
```

Open http://127.0.0.1:3000 for the console, /welcome.html for the introduction, or /docs for the interactive API. The configuration helper writes a random local database password to an ignored .env and preserves existing credentials. The first launch applies versioned migrations and reprocesses 48 historical windows through the shipped models. Wait for readiness. Use `docker compose stop` to pause the deployment, and `docker compose start` to resume with data intact.

## A four-minute demonstration

1. **Follow a recorded request.** Open an incident on the Overview page. Visit its supporting trace, compare the gateway and leaf spans, and inspect the explanation. The replay preserves the genuine capture timestamps.
2. **Create a private incident.** Open Failure lab, choose HTTP error spike, select inventory, choose 15 seconds and press Start scenario. The engine waits for two anomalous windows. The selected fault is experiment ground truth.
3. **Inspect and recover.** Open the lab incident. Compare exclusive p95 and local error evidence, inspect the model contributions, add a note, and export the report. Return to the lab to observe expiry and two healthy windows resolving the incident.
4. **Review the benchmark.** Open Model evaluation and compare the learned models with their simpler baselines. Use the application selector to return to the historical replay.

## Connect your application

Use Settings to create an account, register an application and issue a scoped API key. The JSON ingestion endpoints accept metrics, logs, traces and deployment events. A documented OpenTelemetry HTTP JSON adapter supports server spans. The included sender can generate genuine checkout traffic for your own application. See [API guide](docs/api.md) and [OpenAPI snapshot](docs/openapi.json).

## Historical original benchmark

| Evaluation | Result |
| --- | --- |
| Checkout capture | 60 runs, 7,680 HTTP spans, four fault categories |
| Anomaly detection | Isolation Forest F1 0.960 on 192 held-out service windows. Static baseline 1.000 and robust baseline 0.941. |
| Failure classification | XGBoost macro F1 0.958 on 24 held-out root windows. Logistic regression 1.000. |
| Root cause ranking | Top-1 12/12 on first fault windows. Highest-anomaly baseline 7/12. |
| Independent public baseline | Checkout ranked fourth in each of three RCAEval checkout-delay cases using a relative-latency baseline. |
| Local API ingestion | 1,024 metrics in 32 batches, four concurrent clients, 1,814 events/s in one short loopback run. |

Timing values, denominators and limitations are in the [evaluation report](docs/evaluation.md). The checkout data come from one controlled topology. The public baseline uses a different schema.

## Reproduce training and verification

Use Python 3.12 and Node 22 or later. Install the locked runtime and development requirements inside a virtual environment. The commands below assume a POSIX shell.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock -r requirements-dev.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.train
cd web
npm ci
npm test
npm run build
cd ..
```

Set DATABASE_URL to a **disposable PostgreSQL database** before running `python -m pytest -q`. The suite applies migrations, writes fixtures and verifies real commits. Browser checks require the Compose API and worker. Install Chromium with `python -m playwright install chromium`, then run `python -m scripts.browser_check` and `python -m scripts.accessibility`. An existing browser can be used with CHROME_BIN. Screenshots are written to docs/screenshots. The browser suite needs an available private-lab slot.

To measure ingestion on a development instance with local HTTP cookies, run `python -m scripts.benchmark_api`. The script creates a dedicated account and application, stores test metrics, and revokes its ingest key afterward. The training program writes artifacts; rebuilding the image picks up changed artifacts. The data collection command `python -m scripts.collect` replaces the frozen capture, so use a separate checkout when generating a new dataset.

## Source layout

| Directory | Contents |
| --- | --- |
| app, migrations | API, schema, sessions, ingestion, background worker and incident processing |
| demo, ml, scripts | Instrumented services, feature engineering, evidence ranker, training and verification |
| artifacts, data | Trained models, measured capture, evaluation and accessibility reports |
| web | React, TypeScript and Vite console, frontend tests and landing page |
| tests, .github/workflows | Backend, PostgreSQL integration, ML, CI and browser verification |
| docs | Architecture and ER diagrams, data and model cards, API, screenshots and portfolio materials |

Read the [architecture](docs/architecture.md), [dataset card](docs/dataset_card.md), [model cards](docs/model_cards.md), [security review](docs/security.md), [interview guide](docs/interview_guide.md), [resume variants](docs/resume_bullets.md), [deployment guide](docs/deployment.md) and [implementation report](FINAL_REPORT.md). Project code and original data are distributed under the [MIT license](LICENSE); third-party data and libraries retain their own licenses.
