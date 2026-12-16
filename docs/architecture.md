# NEXUS System Architecture

## Overview

NEXUS follows a layered, modular architecture separating presentation, REST API routing, authentication/authorization, domain business logic, machine learning inference, telemetry simulation, and relational persistence.

```mermaid
flowchart TB
    UI["React + TypeScript SPA (Vite + Tailwind + Recharts)"]
    API["FastAPI REST Layer (/api/*, Swagger /docs)"]
    AUTH["JWT + RBAC Security Layer (bcrypt + RevokedToken check)"]

    subgraph Services["Backend Domain Services"]
        ASSET["Asset Service"]
        SENSOR["Sensor Validation & Ingestion Service"]
        PRED["Prediction Orchestrator"]
        ALERT["Alert Deduplication & Escalation Service"]
        WO["Work Order & Maintenance Service"]
        REC["AI Recommendation Service (LLM + Rule-Based Fallback)"]
        SIM["Sensor Simulation Service"]
    end

    subgraph ML["Machine Learning Engine"]
        FEAT["Asset-Normalized Feature Builder"]
        RFC["Random Forest Classifier (Failure Probability)"]
        RFR["Random Forest Regressor (RUL Days)"]
        HS["Deterministic Health Score (0-100)"]
        SHAP["SHAP TreeExplainer / Deviation Fallback"]
    end

    DB[("PostgreSQL / SQLAlchemy + Alembic")]
    LLM["Optional External LLM API"]

    UI -->|REST / Bearer JWT| API
    API --> AUTH
    API --> Services
    SENSOR --> PRED
    SIM --> SENSOR
    PRED --> ML
    PRED --> REC
    PRED --> ALERT
    ALERT --> WO
    REC -.->|Optional when LLM_API_KEY set| LLM
    Services --> DB
```

## Key Architectural Decisions

1. **Strict Backend RBAC Enforcement**: Permissions for `admin`, `maintenance_manager`, and `technician` are enforced via FastAPI dependency guards (`require_roles`) and service-level ownership checks (e.g., technicians can only view/modify/complete work orders assigned to them).
2. **Asset-Specific Validation Pipeline**: Incoming readings (REST single, bulk, CSV, simulator) are validated against per-`(asset_type, sensor_type)` physical limits stored in `sensor_configurations`. Invalid values are rejected and persisted in `rejected_sensor_readings` for auditability.
3. **Explainable ML Decoupled from LLM**: Numerical failure probability, health score, and RUL are computed strictly by deterministic engineering rules and Scikit-learn Random Forest models. The optional LLM is strictly scoped to natural-language maintenance recommendations, with a reliable deterministic rule-based fallback.
4. **Alert Deduplication & Optimistic Concurrency**: Unresolved alerts are deduplicated by `(asset_id, issue_key)` to prevent alert storms; work orders use an integer `version` field to detect concurrent modifications (`409 Conflict`).
