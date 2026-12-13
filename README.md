# FlowGuard

### AI-Powered API Observability & Root Cause Analysis

[![CI Status](https://github.com/yomadhavvvv/FlowGuard/actions/workflows/verify.yml/badge.svg)](https://github.com/yomadhavvvv/FlowGuard/actions/workflows/verify.yml)
[![Interactive Demo](https://img.shields.io/badge/Demo-Explore_FlowGuard-2ea88a)](https://flowguard-portfolio.vercel.app/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6)
![Docker](https://img.shields.io/badge/Docker-2496ED)

FlowGuard is an end-to-end AIOps platform that detects abnormal API behavior, classifies application failures, and identifies probable root causes using distributed traces, machine learning, and service-level evidence.

Instead of simply reporting that an API is failing, FlowGuard helps developers investigate **what failed, where it failed, and why a particular service is the leading root cause candidate.**

The complete application runs locally without external LLM APIs or paid model services.

**[Explore Interactive Demo](https://flowguard-portfolio.vercel.app/) · [Architecture](docs/architecture.md) · [ML Evaluation](docs/v3_evaluation.md) · [API Documentation](docs/api.md)**

![FlowGuard dashboard](docs/screenshots/overview-1440.png)

> The public demonstration uses recorded benchmark telemetry. Live ML inference, telemetry ingestion, and fault simulation are available through the full Docker deployment.

---

## Performance Highlights

FlowGuard V3 was evaluated on 40 fresh controlled application runs collected after model selection and policy freeze. Both the historical and V3 implementations evaluated the same final telemetry.

| Metric | Historical Policy | FlowGuard V3 |
|---|---:|---:|
| Anomaly detection F1 | 0.617 | **0.930** |
| False-positive rate | 34.7% | **1.2%** |
| Known-class macro F1 | 0.669 | **0.989** |
| Root cause Top-1 | 72.5% | **80.0%** |
| Root cause Top-3 | 90.0% | **90.0%** |
| Mean reciprocal rank | 0.808 | **0.850** |
| Median investigation latency | 6.764 ms | **3.128 ms** |

### Evaluation at a glance

- **41,849 HTTP spans** collected across five measured datasets.
- **240 independent application runs** across historical and V3 experiments.
- **96.5% relative reduction in false-positive rate** on the paired final benchmark.
- **32/40** primary root causes ranked first.
- **36/40** primary root causes ranked within the top three.
- **23/23** novel HTTP 409 windows rejected in the controlled novelty experiment.
- **21 backend and 4 frontend tests** passed in the V3 release verification.

The fixed-limit detector achieved 0.898 F1 on the same final dataset. V3's statistical detector was selected through validation rather than algorithm popularity.

These results apply to controlled checkout workloads. Generalization to unrelated production applications remains unverified.

See the [complete V3 evaluation](docs/v3_evaluation.md) and [final evaluation artifact](artifacts/v3_final.json).

---

## Key Features

### Intelligent Anomaly Detection

- Robust Median Absolute Deviation-based detection.
- Service-normalized telemetry features.
- Detection of abnormal latency and HTTP error behavior.
- Consecutive-window incident confirmation.
- Comparison against statistical and Isolation Forest baselines.

### Machine Learning-Based Failure Classification

- XGBoost classification using 15 selected telemetry features.
- Elevated latency detection.
- HTTP error spike classification.
- Request throttling classification.
- Deadline exceeded classification.
- Confidence-based abstention and explicit novelty handling.

### Evidence-Based Root Cause Investigation

- Service-level candidate ranking.
- Local error attribution.
- Exclusive span latency analysis.
- Peer-relative performance comparison.
- Trace-linked supporting evidence.
- Human-readable investigation recommendations.

### Distributed Tracing and Telemetry

- Trace-linked logs and metrics.
- HTTP request tracing.
- Service dependency visualization.
- Request waterfall inspection.
- OpenTelemetry HTTP JSON ingestion adapter.
- Deployment event ingestion.

### Explainable AI

- Feature replacement probability analysis for V3 predictions.
- Supporting telemetry for ranked root cause candidates.
- Historical TreeSHAP explanations retained for earlier models.
- Explicit distinction between model evidence and confirmed causation.

### Interactive Failure Laboratory

- Controlled HTTP fault injection.
- Configurable target service, duration, and intensity.
- Automatic anomaly detection and incident investigation.
- Bounded fault expiration.
- Recovery verification.
- Incident report export.

### Application Management

- Account registration and authentication.
- Application-scoped telemetry ingestion keys.
- Key revocation.
- Workspace isolation.
- Recorded benchmark replay.
- Searchable telemetry and incident history.

---

## Application Screenshots

### System Overview

Monitor request volume, API latency, error rates, dependencies, and recent incidents.

![System overview](docs/screenshots/overview-1440.png)

### Incident Investigation

Investigate suspected root causes through model predictions, service-level evidence, and distributed traces.

![Incident investigation](docs/screenshots/v3-live-investigation.png)

### Failure Laboratory

Run controlled fault scenarios against an isolated checkout application.

![Failure laboratory](docs/screenshots/laboratory.png)

### Model Evaluation

Inspect model performance, historical benchmarks, and baseline comparisons.

![Model evaluation](docs/screenshots/model-evaluation.png)

---

## System Architecture

FlowGuard uses a modular FastAPI backend, a React frontend, PostgreSQL persistence, and an independently supervised analysis worker.

```mermaid
flowchart TD
    A[Instrumented Application] --> B[Telemetry Ingestion API]
    C[OpenTelemetry JSON Exporter] --> B
    B --> D[(PostgreSQL)]

    E[Private Failure Laboratory] --> F[Checkout HTTP Services]
    F --> G[Distributed HTTP Spans]
    G --> H[Analysis Worker]

    D --> H
    H --> I[Window Aggregation]
    I --> J[Feature Engineering]

    J --> K[MAD Anomaly Detector]
    J --> L[XGBoost Classifier]

    K --> M[Incident Analysis]
    L --> M
    M --> N[Evidence-Based Root Cause Ranking]
    N --> O[Feature Replacement Explanations]
    O --> D

    D --> P[FastAPI REST API and SSE]
    P --> Q[React Observability Console]
```

### Checkout Application Topology

```mermaid
flowchart LR
    A[Checkout Gateway] --> B[Inventory Service]
    A --> C[Payment Service]
    A --> D[Shipping Service]
```

Each service generates trace-linked HTTP observations. The analysis pipeline receives observed telemetry rather than the selected fault scenario's ground-truth label.

The public Vercel deployment is a separate, self-contained static replay. It does not connect to a user's local PostgreSQL database or execute live fault injection.

See the [architecture documentation](docs/architecture.md) for persistence, processing, and deployment details.

---

## Machine Learning Pipeline

### 1. Telemetry Collection

The instrumented checkout application generates HTTP spans containing request durations, response status codes, service identities, and trace relationships.

### 2. Feature Engineering

Observed spans are transformed into service-window features, including:

- Error fraction.
- Tail latency.
- Exclusive span latency.
- Matched local errors.
- Request rate.
- Peer-relative latency.
- Missing parent indicators.
- Service and workload-adjusted performance.

### 3. Anomaly Detection

The active V3 detector uses robust statistical deviation based on development-set medians and median absolute deviations.

Isolation Forest, fixed thresholds, adaptive thresholds, EWMA, and hybrid approaches were evaluated during model selection.

MAD was selected based on validation performance and its lower false-positive rate.

### 4. Failure Classification

XGBoost classifies known failure patterns using 15 selected features.

Logistic Regression and Random Forest were evaluated as alternatives.

The inference pipeline also supports abstention for low-confidence predictions and selected novel client-error patterns.

### 5. Root Cause Localization

The V3 ranker combines:

| Evidence | Weight |
|---|---:|
| Matched local non-502 error evidence | 55% |
| Exclusive latency relative to observed peers | 35% |
| Rate-adjusted exclusive latency | 10% |

The ranking score represents relative supporting evidence, not a calibrated probability of causation.

### 6. Explainability

V3 measures how the leading-class probability changes when an individual feature is replaced with its development-set median.

These contributions are non-additive and do not establish physical causation.

### 7. Incident Management

An incident is confirmed after two consecutive anomalous windows sharing an affected service.

Automatic recovery requires two observed healthy windows at the candidate service.

---

## Dataset and Experimental Design

| Dataset | Independent Runs | HTTP Spans |
|---|---:|---:|
| Original benchmark | 60 | 7,680 |
| Historical challenge | 50 | 8,422 |
| V3 development | 60 | 11,786 |
| V3 validation | 30 | 6,061 |
| V3 final evaluation | 40 | 7,900 |
| **Total** | **240** | **41,849** |

The experimental methodology includes:

- Independent run-based dataset grouping.
- Chronologically separated captures.
- Training-only reference distributions.
- Separate validation and final evaluation.
- Model and policy freeze before final data collection.
- Identical final observations for historical and V3 comparisons.
- Trace overlap and dataset integrity checks.

The historical challenge informed development and is not presented as an untouched final test set.

See the [dataset card](docs/dataset_card.md) and [V3 experimental protocol](docs/v3_protocol.md).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL 16 |
| Machine Learning | XGBoost, Scikit-learn, NumPy, Joblib |
| Anomaly Detection | Median Absolute Deviation, Isolation Forest baselines |
| Explainability | Feature replacement analysis, historical TreeSHAP |
| Observability | OpenTelemetry JSON adapter, W3C trace context |
| Communication | REST APIs, Server-Sent Events |
| Testing | Pytest, frontend component tests, Playwright |
| Infrastructure | Docker, Docker Compose |
| CI | GitHub Actions |
| Public Demo | Vercel |

---

## Quick Start

### Prerequisites

- Docker Desktop or Docker Engine.
- Docker Compose v2.
- Python 3.
- Sufficient disk space for the application images.

No external model API keys are required.

### Clone the repository

```bash
git clone https://github.com/yomadhavvvv/FlowGuard.git
cd FlowGuard
```

### Windows PowerShell

```powershell
python -m scripts.configure
docker compose -p flowguard-v3 up -d --build
docker compose -p flowguard-v3 ps
curl.exe -fsS http://127.0.0.1:3000/ready
```

### Linux and macOS

```bash
python3 -m scripts.configure
docker compose -p flowguard-v3 up -d --build
docker compose -p flowguard-v3 ps
curl -fsS http://127.0.0.1:3000/ready
```

The configuration helper generates a random local database password and stores it in an ignored `.env` file.

### Application URLs

| Resource | URL |
|---|---|
| Observability dashboard | http://127.0.0.1:3000 |
| Introduction | http://127.0.0.1:3000/welcome.html |
| Swagger API documentation | http://127.0.0.1:3000/docs |
| Readiness endpoint | http://127.0.0.1:3000/ready |

### Stop the application

```bash
docker compose -p flowguard-v3 stop
```

Resume it without deleting the database:

```bash
docker compose -p flowguard-v3 start
```

---

## Interactive Demonstration

### Public Demo

Visit:

**https://flowguard-portfolio.vercel.app/**

Explore recorded incidents, distributed traces, telemetry, service dependencies, model evaluation, and downloadable incident reports.

No registration is required.

### Live Local Demo

1. Launch the full Docker application.
2. Open the Failure lab.
3. Select HTTP error spike.
4. Choose the inventory service.
5. Set the intensity and duration.
6. Start the scenario.
7. Inspect the resulting incident and root cause ranking.
8. Follow the supporting distributed trace.
9. Export the investigation report.
10. Observe automatic recovery.

### Offline Portfolio Replay

The replay can also run without Docker or PostgreSQL.

From the repository root:

```bash
python -m http.server 4173 --bind 127.0.0.1 --directory portfolio
```

Open http://127.0.0.1:4173.

---

## Connect Your Own Application

FlowGuard supports application-scoped telemetry ingestion.

1. Create an account from Settings.
2. Register an application.
3. Generate a scoped ingestion API key.
4. Configure your telemetry sender.
5. Send supported logs, metrics, HTTP traces, or deployment events.
6. Inspect telemetry and trace-derived incidents.

Never publish ingestion credentials or send sensitive application payloads without sanitizing them.

See the [API guide](docs/api.md) and [OpenAPI specification](docs/openapi.json).

---

## Reproduce Machine Learning Results

Use Python 3.12 and the locked release dependencies.

Run these commands in a separate checkout to preserve the original shipped model artifacts.

### Create an environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -r requirements-dev.txt
```

For Windows PowerShell, activate the environment using:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Train and evaluate V3

```bash
python -m scripts.v3_errors
python -m scripts.v3_train
python -m scripts.v3_final
```

The historical training pipeline is available separately:

```bash
python -m scripts.train
```

The repository includes measured datasets, model artifacts, experiment specifications, and evaluation results.

Do not tune parameters against the frozen final evaluation dataset.

See [V3 evaluation](docs/v3_evaluation.md) for reproducibility conditions, thread settings, model selection, and evaluation methodology.

---

## Testing and Continuous Integration

FlowGuard includes:

- Backend unit and integration tests.
- PostgreSQL transaction and persistence tests.
- ML evaluation and regression tests.
- React component tests.
- TypeScript production build verification.
- Chromium browser end-to-end checks.
- Automated accessibility checks.
- Worker restart and recovery verification.

### Backend tests

Configure `DATABASE_URL` to point to a disposable PostgreSQL test database.

```bash
python -m pytest -q
```

Never run the integration suite against an important production database.

### Frontend tests

```bash
cd web
npm ci
npm test
npm run build
```

### Browser verification

With the application running:

```bash
python -m playwright install chromium
python -m scripts.browser_check
python -m scripts.accessibility
```

The GitHub Actions workflow automates backend, database, frontend, historical training, browser, and replay verification.

See [CI workflow](.github/workflows/verify.yml) and [release verification](FINAL_REPORT.md).

---

## Repository Structure

```text
FlowGuard/
├── app/                  # FastAPI backend and analysis worker
├── artifacts/            # Models and evaluation artifacts
├── data/                 # Measured telemetry datasets
├── demo/                 # Instrumented checkout application
├── docs/                 # Documentation and screenshots
├── migrations/           # PostgreSQL schema migrations
├── ml/                   # Feature engineering and ML inference
├── portfolio/            # Standalone public replay
├── scripts/              # Training, evaluation and verification
├── tests/                # Backend and integration tests
├── web/                  # React and TypeScript frontend
├── .github/workflows/    # Continuous integration
├── compose.yaml          # Multi-container deployment
├── Dockerfile
├── requirements.lock
├── LICENSE
└── README.md
```

---

## Security

FlowGuard implements:

- Salted scrypt password hashing.
- Hashed session tokens and ingestion keys.
- Application-scoped authorization.
- HttpOnly and SameSite session cookies.
- Parameterized database queries.
- Telemetry sanitization.
- Bounded request payloads.
- In-memory rate limiting.
- Restricted and automatically expiring fault scenarios.
- Non-root application containers.
- Loopback-only host binding by default.

The public replay does not expose the live backend or database.

The complete backend requires further hardening before internet-facing production deployment.

Read the [security review](docs/security.md) for implementation details and operating boundaries.

---

## Limitations

FlowGuard is an experimental AIOps and observability platform, not a production-certified monitoring service.

- Model evaluation is based on controlled checkout workloads.
- Generalization to unrelated applications remains unverified.
- External datasets lacked compatible HTTP status information for evaluating the complete trained pipeline.
- Standalone metrics and logs do not independently trigger the current trace-driven anomaly detector.
- Root cause rankings are evidence-based hypotheses rather than proof of causation.
- Probability calibration remains uncertain.
- The current deployment uses a single analysis worker.
- Distributed rate limiting, broader storage quotas, and independent production security testing remain outside the verified release.

Historical benchmarks and unsuccessful experiments are preserved to document the development process transparently.

See [known issues](KNOWN_ISSUES.md) and [V3 error analysis](docs/v3_error_analysis.md).

---

## Documentation

| Document | Description |
|---|---|
| [Architecture](docs/architecture.md) | System design and database relationships |
| [API Guide](docs/api.md) | Application integration and ingestion |
| [Dataset Card](docs/dataset_card.md) | Data collection and limitations |
| [Model Cards](docs/model_cards.md) | Historical model behavior |
| [V3 Evaluation](docs/v3_evaluation.md) | Final model selection and performance |
| [V3 Protocol](docs/v3_protocol.md) | Experimental methodology |
| [Error Analysis](docs/v3_error_analysis.md) | Generalization failures and improvements |
| [Security](docs/security.md) | Security implementation and boundaries |
| [Deployment](docs/deployment.md) | Deployment instructions |
| [Final Report](FINAL_REPORT.md) | Implementation and verification results |

---

## License

FlowGuard's project code and original datasets are distributed under the [MIT License](LICENSE).

Third-party datasets and dependencies retain their respective licenses.

---

**FlowGuard — From an API failure to actionable engineering evidence.**

[Explore the Interactive Demo](https://flowguard-portfolio.vercel.app/) · [View Source Code](https://github.com/yomadhavvvv/FlowGuard)