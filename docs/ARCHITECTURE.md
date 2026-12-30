# Architecture

## System (Docker)

```mermaid
flowchart LR
  subgraph web network
    F[frontend: nginx] -->|/api| B[backend: FastAPI]
  end
  subgraph data network
    B --> D[(database: PostgreSQL)]
  end
  U[Browser] -->|127.0.0.1:8080| F
  D --- V[(volume pgdata)]
  B --- M[model baked into the image]
```

## Backend layers

```mermaid
flowchart TD
  R[api/routes] --> S[api/services: rules and transactions]
  R --> DEP[dependencies: login, roles, session, model]
  S --> RP[database/repositories] --> T[database/models]
  S --> ML[ml: validation, prediction, explanation]
```

## Submitting a reading

```mermaid
sequenceDiagram
  Browser->>API: POST /machines/{id}/readings
  API->>API: login, role, input validation
  API->>PostgreSQL: lock machine row
  API->>Model: predict
  API->>PostgreSQL: reading + prediction + alert (one transaction)
  API-->>Browser: result
  Browser->>API: POST /predictions/explain
```

## ML pipeline

```mermaid
flowchart LR
  R[AI4I 2020<br/>10,000 rows] --> C[clean, drop IDs and leakage flags] --> SP{80/20 split}
  SP -->|8,000| CV[features, baselines,<br/>nested CV tuning, thresholds] --> P[packaged model v1.0.1<br/>features + encoder + forest]
  SP -->|2,000 held out| E[final evaluation]
  P --> E
  P --> API[prediction engine]
```

## Folder structure

```
├── src/
│   ├── api/            FastAPI application
│   ├── database/       models, repositories, session, password hashing
│   ├── ml/             packaged prediction engine used by the API
│   └── preprocessing/, models/, evaluation/, optimization/, explainability/   training code
├── frontend/           React application, nginx config, Dockerfile
├── alembic/            database migrations
├── artifacts/          production model and recorded experiment results
├── data/  notebooks/  visualizations/
├── tests/              pytest (ML, API, database)
├── scripts/            end-to-end check, one-time test confirmation
├── docker/             container start script
├── docs/
├── Dockerfile  docker-compose.yml  create_user.py
└── requirements*.txt   development (requirements.txt) and pinned image (requirements-backend.txt)
```
