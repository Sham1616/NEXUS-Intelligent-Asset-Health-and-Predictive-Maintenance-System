# NEXUS Database Design

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ work_orders : "assigned_to / created_by"
    users ||--o{ maintenance_records : "performed_by"
    users ||--o{ audit_logs : "actor"

    assets ||--o{ sensor_readings : "emits"
    assets ||--o{ rejected_sensor_readings : "rejects"
    assets ||--o{ predictions : "evaluated_by"
    assets ||--o{ alerts : "triggers"
    assets ||--o{ work_orders : "requires"
    assets ||--o{ maintenance_records : "logs"

    alerts ||--o{ work_orders : "generates"
    work_orders ||--o{ maintenance_records : "produces"

    users {
        int id PK
        string email UK
        string full_name
        string hashed_password
        string role
        boolean is_active
        datetime created_at
    }

    assets {
        int id PK
        string asset_code UK
        string name
        string asset_type
        string serial_number UK
        string operational_status
        float health_score
        float failure_probability
        float predicted_rul_days
        string prediction_status
        datetime last_sensor_at
    }

    sensor_configurations {
        int id PK
        string asset_type
        string sensor_type
        float min_valid
        float max_valid
        float normal_min
        float normal_max
        float warning_max
        float critical_max
        int stale_threshold_minutes
    }

    sensor_readings {
        int id PK
        int asset_id FK
        string sensor_type
        float value
        string unit
        datetime timestamp
        string data_source
        boolean is_anomaly
        boolean is_late
    }

    rejected_sensor_readings {
        int id PK
        int asset_id FK
        string asset_code
        string sensor_type
        string raw_value
        string rejection_reason
        datetime created_at
    }

    predictions {
        int id PK
        int asset_id FK
        float health_score
        string health_status
        float failure_probability
        float predicted_rul_days
        string explanation_method
        json contributing_factors
        text recommendation_text
        string recommendation_source
        boolean is_stale
        datetime predicted_at
    }

    alerts {
        int id PK
        int asset_id FK
        string alert_type
        string issue_key
        string severity
        int occurrence_count
        string status
        datetime last_triggered_at
    }

    work_orders {
        int id PK
        string work_order_number UK
        int asset_id FK
        int alert_id FK
        int assigned_technician_id FK
        string priority
        string status
        int version
        text completion_report
    }

    maintenance_records {
        int id PK
        int asset_id FK
        int work_order_id FK
        int performed_by_id FK
        string maintenance_type
        text summary
        float downtime_hours
        datetime performed_at
    }

    audit_logs {
        int id PK
        int user_id FK
        string action
        string entity_type
        string entity_id
        json details
        datetime created_at
    }
```

## Key Integrity Constraints

- `assets.asset_code` and `assets.serial_number` have unique constraints.
- `sensor_configurations` enforces `UNIQUE(asset_type, sensor_type)`.
- `sensor_readings` enforces `UNIQUE(asset_id, sensor_type, timestamp)` to prevent duplicate submissions and indexes `(asset_id, sensor_type, timestamp)` for fast historical queries.
- `work_orders.work_order_number` is unique and includes `version` for optimistic concurrency control.
- `revoked_tokens.jti` ensures logged-out JWTs cannot be reused before expiration.
