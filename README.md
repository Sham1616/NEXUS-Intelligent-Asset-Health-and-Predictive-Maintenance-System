# NEXUS – Intelligent Asset Health & Predictive Maintenance System

**NEXUS** is an end-to-end AI-powered industrial asset health monitoring and predictive maintenance platform built with React, TypeScript, FastAPI, PostgreSQL, SQLAlchemy, Alembic, and Scikit-learn.

---

## 1. Project Overview

Industrial facilities rely on mission-critical mechanical and electrical equipment—pumps, chillers, generators, air handling units (AHUs), and elevators. Unplanned downtime leads to expensive emergency repairs, safety risks, and production losses. NEXUS ingests multi-sensor telemetry, validates readings against asset-specific physical limits, detects degradation early using machine learning, explains risk drivers, generates actionable maintenance recommendations, deduplicates alerts, and orchestrates maintenance work orders through completion.

## 2. Problem Statement

Traditional reactive ("run-to-failure") and rigid calendar-based preventive maintenance miss early degradation signals or waste technician hours on healthy equipment. Organizations need a unified platform that turns raw sensor streams into explainable health scores, failure probabilities, Remaining Useful Life (RUL) estimates, and closed-loop technician workflows.

## 3. Key Features

- **Role-Based Access Control (RBAC)**: Backend-enforced permissions for **Admin**, **Maintenance Manager**, and **Technician** with JWT authentication, bcrypt password hashing, and token revocation on logout.
- **Asset Management**: Full CRUD for industrial Pumps, Chillers, Generators, AHUs, and Elevators with search, category/health filters, and maintenance history.
- **Asset-Specific Sensor Ingestion & Validation**: Single reading, bulk JSON, and CSV upload with physical bounds validation per asset type, duplicate detection, late/stale reading detection, and rejected-reading audit logs.
- **Progressive Sensor Simulator**: Realistic simulation of `healthy`, `degrading`, and `critical` equipment via CLI (`python -m app.simulator.run`) or Admin UI controls.
- **Explainable ML Pipeline**:
  - `RandomForestClassifier` for failure risk & probability
  - Deterministic 0–100 Asset Health Score (`Good` 80–100, `Watch` 50–79, `Critical` 0–49)
  - `RandomForestRegressor` for Remaining Useful Life (RUL) estimation
  - `SHAP TreeExplainer` with deterministic deviation fallback
- **AI Maintenance Recommendations**: Optional external LLM integration with a built-in deterministic domain rule-based fallback engine.
- **Alert Deduplication & Work Order Lifecycle**: Deduplicates repeated alerts by `(asset_id, issue_key)`, auto-creates work orders for critical issues, supports technician assignment, optimistic concurrency control, and completion reporting.

## 4. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, Axios, React Router, React Hook Form, Zod, Vitest
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, python-jose (JWT), bcrypt
- **Database**: PostgreSQL 16 (with SQLite support for isolated tests/local fallback)
- **AI/ML**: Scikit-learn, Pandas, NumPy, Joblib, SHAP
- **Infrastructure**: Docker, Docker Compose, Nginx

## 5. Architecture & 6. Architecture Diagram

See detailed design in [docs/architecture.md](docs/architecture.md).

```mermaid
flowchart LR
    Frontend["React + TypeScript UI"] -->|REST + JWT| Backend["FastAPI Backend"]
    Backend --> DB[("PostgreSQL")]
    Backend --> ML["Random Forest + SHAP"]
    Backend --> Sim["Sensor Simulator"]
    Backend --> Alerts["Alert & Work Order Engine"]
    Backend --> Rec["AI Recommendation Service"]
```

## 7. Database ER Diagram

Full schema and entity relationships are documented in [docs/database-design.md](docs/database-design.md).

## 8. Folder Structure

```text
nexus-asset-health/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (auth, assets, sensors, predictions, alerts, work_orders, dashboard, users, simulator)
│   │   ├── core/           # Config, JWT/bcrypt security, domain exceptions
│   │   ├── database/       # SQLAlchemy engine/session, Base, demo seed script
│   │   ├── ml/             # Feature engineering, synthetic dataset generator, training, predictor, health score, SHAP explainer
│   │   ├── models/         # Relational SQLAlchemy models
│   │   ├── schemas/        # Pydantic v2 request/response schemas
│   │   ├── services/       # Business logic & recommendation services
│   │   ├── simulator/      # Progressive sensor simulator engine & CLI
│   │   └── main.py         # FastAPI entry point & health check
│   ├── migrations/         # Alembic migrations
│   ├── tests/              # Pytest automated test suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable UI badges, dialogs, state banners
│   │   ├── contexts/       # AuthContext, ToastContext
│   │   ├── layouts/        # AppLayout (dark navy sidebar + topbar)
│   │   ├── pages/          # Dashboard, Assets, AssetDetail, Sensors, Predictions, Alerts, WorkOrders, TechnicianPortal, Users, Settings
│   │   ├── services/       # Axios client & typed API modules
│   │   ├── tests/          # Vitest component tests
│   │   ├── types/          # TypeScript interfaces
│   │   └── utils/          # Formatting & health helpers
│   ├── package.json
│   ├── nginx.conf
│   └── Dockerfile
├── docs/
│   ├── architecture.md
│   ├── database-design.md
│   └── ml-methodology.md
├── docker-compose.yml
├── .env.example
└── README.md
```

## 9. Prerequisites

- **Docker mode**: Docker Engine + Docker Compose v2
- **Non-Docker mode**: Python 3.11+ (tested on 3.12), Node.js 20+, PostgreSQL 15+ (or SQLite for local dev)

## 10. Installation Steps

1. Clone the repository and copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Review `.env` values (change `SECRET_KEY` and `DATABASE_URL` as needed).

## 11. Docker Execution

Start PostgreSQL, FastAPI backend (runs migrations + ML training + seed automatically), and React frontend:

```bash
docker compose up --build
```

- Frontend UI: `http://localhost:5173`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

## 12. Non-Docker Execution

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m app.ml.train
alembic upgrade head
python -m app.database.seed
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## 13. Environment Variables

| Variable | Description | Default / Example |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy DB connection string | `postgresql+psycopg2://nexus:nexus_password@localhost:5432/nexus_db` |
| `SECRET_KEY` | JWT signing key | Override with 32+ char random string |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime in minutes | `60` |
| `MODEL_PATH` | Path to persisted ML bundle | `app/ml/artifacts/model_bundle.joblib` |
| `LLM_API_KEY` | Optional OpenAI-compatible key (blank = rule-based fallback) | `""` |
| `LLM_MODEL` | LLM model name if `LLM_API_KEY` is set | `gpt-4o-mini` |
| `FRONTEND_URL` | Allowed CORS frontend origin | `http://localhost:5173` |

## 14. Database Migration Commands

```bash
cd backend
alembic upgrade head
```

## 15. ML Model Training Commands

```bash
cd backend
python -m app.ml.train
```

## 16. Sensor Simulator Commands

Run continuous simulation from CLI:
```bash
cd backend
python -m app.simulator.run --interval 15
```

Run a fixed number of cycles:
```bash
python -m app.simulator.run --cycles 3 --interval 5
```

Or trigger single/continuous simulation from the **Settings** or **Overview** UI.

## 17. API Documentation

Interactive OpenAPI / Swagger UI is served at:
- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

Key endpoints:
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `GET/POST /api/assets`, `GET/PUT/DELETE /api/assets/{id}`, `GET /api/assets/{id}/maintenance-history`
- `POST /api/sensors/ingest`, `POST /api/sensors/bulk`, `POST /api/sensors/upload-csv`, `GET /api/sensors/{asset_id}`, `GET /api/sensors/{asset_id}/history`
- `GET /api/predictions`, `GET /api/predictions/{asset_id}`, `POST /api/predictions/{asset_id}/run`, `GET /api/predictions/model-metrics`
- `GET /api/alerts`, `POST /api/alerts/{id}/acknowledge`, `POST /api/alerts/{id}/resolve`
- `GET/POST /api/work-orders`, `PUT /api/work-orders/{id}`, `POST /api/work-orders/{id}/assign`, `POST /api/work-orders/{id}/complete`
- `GET /api/dashboard/summary`, `/health-distribution`, `/health-trends`, `/failure-risk-distribution`, `/maintenance-activity`
- `POST /api/simulator/start`, `/stop`, `/run-once`, `GET /api/simulator/status`

## 18. Demo Accounts

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@nexus.io` | `Admin@123!` |
| **Maintenance Manager** | `manager@nexus.io` | `Manager@123!` |
| **Maintenance Manager (Facilities)** | `ops.manager@nexus.io` | `Manager@123!` |
| **Technician 1** | `tech1@nexus.io` | `Tech@123!` |
| **Technician 2** | `tech2@nexus.io` | `Tech@123!` |
| **Technician 3** | `tech3@nexus.io` | `Tech@123!` |

## 19. Testing Instructions

### Backend Tests (Pytest — isolated temporary test DB)
```bash
cd backend
pytest
```

### Frontend Component Tests (Vitest)
```bash
cd frontend
npm test
```

## 20. Edge Cases Handled

- **Missing or Delayed Sensor Readings**: Flags late readings (`is_late=true`), detects stale telemetry past per-asset `stale_threshold_minutes`, displays `last_sensor_at`, creates `stale_sensor` alerts, and avoids treating old readings as live.
- **Invalid Sensor Values**: Rejects non-finite, missing, malformed CSV, duplicate timestamp, and physically impossible readings (e.g., negative temperature on a running Chiller) and persists rejected entries in `rejected_sensor_readings`.
- **New Asset With No History**: Assets like seeded `PUMP-004` (or newly created assets) show `insufficient_data` with `null` health/probability/RUL instead of inventing predictions until minimum readings arrive.
- **Duplicate Alerts & Work Orders**: Unresolved alerts are grouped by `(asset_id, issue_key)` incrementing `occurrence_count`; critical alerts create at most one active work order per unresolved alert; simultaneous work order updates are guarded via optimistic `version` checks (`409 Conflict`).

## 21. ML Methodology and Evaluation Metrics

See [docs/ml-methodology.md](docs/ml-methodology.md). On the held-out 1,500-sample leak-free grouped episode test split (`GroupShuffleSplit` by `asset_episode_id` over correlated asset trajectories):
- **GradientBoostingClassifier (Selected)**: Accuracy `90.07%`, Precision `0.4545`, Recall `0.1379`, F1 `0.2116`, ROC-AUC `0.6520`.
- **RandomForestClassifier**: Accuracy `89.53%`, Precision `0.4118`, Recall `0.1931`, F1 `0.2629`, ROC-AUC `0.6341`.
- **RandomForestRegressor (RUL)**: MAE `6.24 days`, RMSE `7.73 days`, R² `0.9906`.

> Note: Dataset is synthetic; evaluation metrics reflect held-out synthetic episodes and are not validated real-world industrial performance.

## 22. AI Recommendation Methodology

Recommendations combine asset type, current sensor values, health score, failure probability, SHAP/deviation contributing factors, and recent maintenance history. When `LLM_API_KEY` is configured, NEXUS queries the OpenAI-compatible chat endpoint; otherwise (or upon any API error), it falls back seamlessly to a deterministic asset-and-sensor-specific rule engine and clearly labels the source (`llm` vs `rule_based`).

## 23. Assumptions

- Core telemetry consists of `temperature`, `vibration`, `pressure`, `power_consumption`, and `runtime_hours`.
- Minimum prediction requirement defaults to 3 readings across at least 3 distinct core sensors.

## 24. Known Limitations

- The bundled ML model is trained on synthetic degradation physics rather than proprietary plant failure logs.
- Background simulator runs in-process via a daemon thread; for multi-worker production deployments, run `python -m app.simulator.run` as a dedicated worker process.

## 25. Future Improvements

- Real-time WebSocket / SSE telemetry streaming to the dashboard.
- Online model retraining pipeline from confirmed maintenance root-cause feedback.
- Multi-tenant organization isolation and MQTT / OPC-UA industrial gateway adapters.
=======
# NEXUS-Intelligent-Asset-Health-and-Predictive-Maintenance-System
