# Predictive Maintenance System

Predicts machine failure from sensor readings and tracks the resulting maintenance alerts: a scikit-learn model
behind a FastAPI service, PostgreSQL storage and a React dashboard, runnable with Docker.

> **Status:** a portfolio / learning project built on a **synthetic** dataset. It is not validated on real
> machines and must not be used to make safety or maintenance decisions on its own.

![Dashboard with demo data](docs/screenshots/dashboard.png)

## Contents

[Problem](#problem-and-objectives) · [Architecture](#architecture) · [Stack](#technology-stack) ·
[ML](#dataset-and-ml-workflow) · [Results](#model-comparison-and-results) · [Features](#features) ·
[Docker](#run-with-docker) · [Local setup](#run-locally) · [Configuration](#environment-variables) ·
[Tests](#testing) · [Limitations](#limitations) · [Documentation](#documentation)

## Problem and objectives

Unplanned machine failures stop production, while servicing on a fixed calendar wastes effort on healthy machines.
The aim is to flag machines whose current readings resemble past failures, so inspection can be targeted.

- Predict failure from six inputs: machine type, air and process temperature, rotational speed, torque, tool wear.
- Let the user choose how many false alarms to accept (alert thresholds).
- Explain each prediction, store history and manage alerts through a web interface.

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|HTTP :8080| N[nginx<br/>React build]
  N -->|/api| A[FastAPI]
  A --> M[(Model artifact<br/>joblib + SHA-256)]
  A --> D[(PostgreSQL)]
```

More diagrams (backend layers, request flow, ML pipeline) and the folder structure:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Database ER diagram: [docs/DATABASE.md](docs/DATABASE.md).

## Technology stack

| Area | Tools |
|---|---|
| ML | Python 3.12, pandas, NumPy, scikit-learn 1.10, SHAP (XGBoost and imbalanced-learn in experiments) |
| Backend | FastAPI, Uvicorn, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL 16 |
| Frontend | React, TypeScript, Vite, React Router, Axios, Tailwind CSS, Recharts, Lucide |
| Testing and delivery | pytest, Vitest, React Testing Library, Playwright, Docker Compose, nginx |

## Dataset and ML workflow

[AI4I 2020 Predictive Maintenance Dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)
(UCI, CC BY 4.0): 10,000 **synthetic** rows, 339 failures (3.39 %). Identifiers and the five failure-mode flags are
excluded (the flags would leak the answer).

Stratified 80/20 split made first (8,000 train, 2,000 test) → four engineered features (temperature difference,
power, strain, wear × torque) → baselines → nested cross-validated tuning on training data only → alert
thresholds from out-of-fold scores → packaged, hash-checked artifact (v1.0.1).

## Model comparison and results

Phase 3 baselines: class-weighted, 5-fold × 3 cross-validation on training data, threshold 0.5.

| Model | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| Logistic Regression | 0.198 | 0.888 | 0.324 | 0.945 | 0.510 |
| Decision Tree | 0.402 | 0.915 | 0.558 | 0.944 | 0.839 |
| Random Forest | 0.960 | 0.812 | 0.878 | 0.979 | 0.893 |
| XGBoost | 0.816 | 0.820 | 0.817 | 0.975 | 0.864 |

**Final model** (Random Forest, 400 trees, depth 6) on the 2,000-row held-out test set, 68 failures, frozen
model and thresholds. PR-AUC **0.905**, ROC-AUC **0.978**.

| Alert threshold | Caught | Missed | False alarms | Recall | Precision |
|---|---|---|---|---|---|
| A = 0.215 (default) | 57 | 11 | 4 | 0.838 | 0.934 |
| B = 0.535 | 52 | 16 | 0 | 0.765 | 1.000 |
| C = 0.395 | 56 | 12 | 3 | 0.824 | 0.949 |

**The important weakness:** at threshold A the model caught every heat-dissipation, power and overstrain failure
in the test set, but **none of the 9 pure tool-wear failures**. Details and caveats:
[docs/ML_EVALUATION.md](docs/ML_EVALUATION.md).

**Explainability:** temperature difference, power, strain and rotational speed each carry about 20 % of SHAP
importance, tool wear about 10 %. These are associations the model learned, not causes of failure. Each
prediction in the app shows its five largest contributions.

## Features

- **Backend:** versioned REST API, roles (viewer, operator, admin), login rate limit, one transaction per
  reading + prediction + alert, alert de-duplication, health check, safe error messages.
- **Frontend:** login, dashboard, machines (register, edit, retire), sensor submission with explanation, alerts
  (acknowledge, resolve), prediction history, analytics; works on phone widths.

| Prediction | Alerts |
|---|---|
| ![Prediction](docs/screenshots/prediction.png) | ![Alerts](docs/screenshots/alerts.png) |

More: [machine details](docs/screenshots/machine-details.png), [analytics](docs/screenshots/analytics.png),
[history](docs/screenshots/history.png), [mobile](docs/screenshots/mobile.png). All screenshots show made-up demo data.

## API

Interactive documentation (Swagger) is at `/docs` on the backend. Reference: [docs/API.md](docs/API.md).

`POST /api/v1/machines/1/readings` (operator login; machine of type H):

```json
{"air_temperature_k": 304.0, "process_temperature_k": 313.2, "rotational_speed_rpm": 1271,
 "torque_nm": 68.6, "tool_wear_min": 161}
```

Response (shortened; IDs and times omitted):

```json
{"prediction": {"predicted_failure": 1, "failure_probability": 0.8086, "risk_level": "CRITICAL",
                "model_version": "1.0.1", "alert_threshold": 0.215, "warnings": []},
 "alert": {"alert_type": "predicted_failure", "severity": "CRITICAL", "status": "open"}}
```

`failure_probability` is a model score for ranking risk, **not** a calibrated probability.

## Run with Docker

Needs Docker with Compose. In the project root, create `.env` (from `.env.example` if you have none) and set
`POSTGRES_PASSWORD` (letters and digits).

```bash
docker compose up -d --build --wait
docker compose exec backend python create_user.py --email you@example.com --name "Your Name" --role admin
```

Open <http://localhost:8080>; Swagger is at <http://localhost:8001/docs>. If a port is taken, set
`FRONTEND_PORT` or `BACKEND_PORT` in `.env`. `docker compose down` keeps your data; **`down -v` deletes it**.
Backups, updates and hosting: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Run locally

Needs Python 3.12, Node.js 22.12+ and PostgreSQL. Create the databases as in [docs/DATABASE.md](docs/DATABASE.md).

```bash
python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # Linux/macOS: cp .env.example .env ; then edit it
alembic upgrade head
python create_user.py --email you@example.com --name "Your Name" --role admin
uvicorn api.main:app --app-dir src --env-file .env
```

Second terminal:

```bash
cd frontend
npm ci
npm run dev                      # http://localhost:5173
```

Forgot a password: `python create_user.py --email you@example.com --reset-password`.

## Environment variables

| Variable | Used by | Meaning |
|---|---|---|
| `PM_DATABASE_URL` | local backend | full PostgreSQL URL (overrides the parts below) |
| `PM_DB_HOST`, `PORT`, `NAME`, `USER`, `PASSWORD` (prefix `PM_DB_`) | backend | URL built from parts |
| `PM_TEST_DATABASE_URL` | tests | disposable database, name ending `_test` |
| `PM_ENV`, `PM_LOG_LEVEL`, `PM_MODEL_DIR` | backend | environment label, logging, artifact folder |
| `PM_CORS_ORIGINS` | backend | only if the browser calls the API from another origin |
| `PM_ALERT_MIN_RISK_LEVEL` | backend | alert level without a failure prediction (default `HIGH`) |
| `PM_ALLOW_REGISTRATION` | backend | `true` allows public sign-up of read-only accounts (default `false`) |
| `POSTGRES_*`, `FRONTEND_PORT`, `FRONTEND_BIND`, `BACKEND_PORT` | Compose | database and ports |
| `VITE_API_BASE_URL`, `API_PROXY_TARGET`, `FRONTEND_URL` | `frontend/.env` | API path, dev proxy, dev address |

## Testing

```bash
pytest                           # needs PM_TEST_DATABASE_URL, otherwise API/database tests are skipped
cd frontend && npm test
pip install playwright && playwright install chromium
python scripts/e2e_check.py      # from the project root; WIPES the _test database
```

Latest results: 224 pytest, 7 frontend and 18 end-to-end checks passed on Linux.
Scope and gaps: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Limitations

- Synthetic training data; no validation on real machines; tool-wear failures are largely not detected.
- The score is not calibrated; no drift monitoring or retraining process.
- HTTP Basic login: HTTPS is required beyond your own computer. No user management screen or current-user endpoint.
- The login limit is held in memory per process.
- Dashboard statistics are calculated in the browser from the newest 2,000 predictions.
- Not deployed to any host.

## Future improvements

Validate on real labelled data and calibrate the score; add a tool-wear rule or model; cookie or token sessions and
user management; server-side analytics endpoints; CI that runs the tests and builds the images; monitoring of input
drift and alert quality; automated backups.

## Documentation

| Document | Content |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | diagrams, layers, folder structure |
| [ML evaluation](docs/ML_EVALUATION.md) | measured results and their limits |
| [API](docs/API.md) · [Database](docs/DATABASE.md) | endpoints; schema and migrations |
| [Deployment](docs/DEPLOYMENT.md) | Docker operations, hosting options, checklist |
| [Test report](docs/TEST_REPORT.md) · [Audit report](docs/AUDIT_REPORT.md) | testing, security, performance |
| [Final report](docs/FINAL_REPORT.md) | assessment and open issues |
| [GitHub guide](docs/GITHUB.md) | publishing this repository |
| [Model package](src/ml/README.md) · [Project history](docs/PROJECT_HISTORY.md) | engine usage; phase notes |
