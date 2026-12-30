# Database

PostgreSQL, SQLAlchemy 2.x models in `src/database/models.py`, migrations in `alembic/`.

## ER diagram

```mermaid
erDiagram
    machines ||--o{ sensor_readings : has
    sensor_readings ||--o| predictions : produces
    predictions ||--o| maintenance_alerts : opens
    machines ||--o{ maintenance_alerts : has
    users |o--o{ maintenance_alerts : "acknowledges or resolves"

    users {
        int id PK
        string name
        string email UK
        string password_hash
        string role "viewer, operator, admin"
        timestamptz created_at
    }
    machines {
        int id PK
        string machine_code UK
        string machine_name
        string machine_type "L, M, H"
        string location
        string status "active, maintenance, inactive, retired"
        date installation_date
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }
    sensor_readings {
        int id PK
        int machine_id FK
        string machine_type "value the model saw"
        float air_temperature_k
        float process_temperature_k
        float rotational_speed_rpm
        float torque_nm
        float tool_wear_min
        timestamptz recorded_at
        timestamptz created_at
    }
    predictions {
        uuid id PK
        int machine_id FK "null if ad hoc"
        int sensor_reading_id FK,UK "null if ad hoc"
        int predicted_failure
        float failure_probability
        string risk_level
        string model_version
        string objective
        float alert_threshold
        json warnings
        timestamptz created_at
    }
    maintenance_alerts {
        int id PK
        int machine_id FK
        uuid prediction_id FK,UK
        string alert_type
        string severity
        string message
        string status "open, acknowledged, resolved"
        int occurrence_count
        timestamptz created_at
        timestamptz last_seen_at
        int acknowledged_by FK
        int resolved_by FK
        timestamptz resolved_at
    }
```

## Relationships

- A machine has many readings. Each reading has at most one prediction.
- A prediction opens at most one alert. Later repeats of the same condition update that alert's count instead.
- `predictions.machine_id` and `maintenance_alerts.machine_id` repeat what could be found by joining, to make
  history queries simple. Composite foreign keys stop them from ever disagreeing with the parent row.
- Ad-hoc predictions (`POST /predictions`) have no machine or reading. Their input values are not stored.

## Rules enforced by the database

Foreign keys (`RESTRICT`, so history cannot be deleted by accident), unique machine codes and emails, value and
status checks, one prediction per reading, and at most one unresolved alert per machine and alert type.
Indexes cover machine + time, risk level + time, and alert status + time.

## Changes from the requested schema

Column names carry units (`air_temperature_k`). Added: `sensor_readings.machine_type`, `created_at`;
`predictions.objective`, `alert_threshold`, `warnings`; `machines.updated_at`, `deleted_at`;
alert `occurrence_count`, `last_seen_at`, `acknowledged_by`, `resolved_by`.

## Deletion

`DELETE /machines/{id}` is a soft delete: status `retired`, hidden from normal lists, history kept.
The machine code stays reserved. There is no restore endpoint.

## Setup and migrations

1. Install PostgreSQL (16 was used for testing).
2. As the PostgreSQL superuser (psql, or pgAdmin's Query Tool, one statement at a time):

```sql
CREATE ROLE pm_app LOGIN PASSWORD 'choose-a-password';
CREATE DATABASE predictive_maintenance OWNER pm_app;
CREATE DATABASE predictive_maintenance_test OWNER pm_app;
```

3. Copy `.env.example` to `.env` and put your password in both URLs.
4. From the project root:

```bash
alembic upgrade head          # create or update the tables
python create_user.py --email you@example.com --name "Your Name" --role admin
```

After changing a model: `alembic revision --autogenerate -m "describe change"`, review the file, then
`alembic upgrade head`. `alembic current` shows the applied version. `alembic downgrade -1` reverses one
migration; `alembic downgrade base` **deletes all tables and data**. Back up real data first (`pg_dump`).
