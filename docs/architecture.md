# LUNA System Architecture

This document provides a comprehensive technical overview of the Project LUNA software architecture, detailing data flow, design patterns, persistence, security, and deployment infrastructure.

---

## 1. High-Level System Architecture

```mermaid
graph TD
    subgraph Client ["Client Browser"]
        SPA["React 19 SPA (Vite + TS)"]
        TC["TanStack Query Cache"]
        LS["LocalStorage (JWT Token)"]
    end

    subgraph ReverseProxy ["Edge / Gateway"]
        NGX["Nginx Alpine (Port 80)"]
    end

    subgraph BackendApp ["FastAPI Application (Port 8000)"]
        MID["Middleware (RequestId, CORS, Logging)"]
        AUTH["Auth Service (Bcrypt + JWT)"]
        ROUTERS["API Routers (/auth, /cycles, /predictions, /evaluation)"]
        SERVICES["Domain Services (Prediction, Cycle, Feedback, Evaluation)"]
        EXC["Generic 500 & Domain Exception Handlers"]
    end

    subgraph InferenceEngine ["Frozen ML Engine (ml/)"]
        FEAT["Expanding Feature Engineering"]
        MODEL["04B-A Adaptive Shrinkage Model"]
        CONF["05B & 07B Conformal Quantiles"]
        COH["09C Coherence Constraint"]
    end

    subgraph PersistenceLayer ["Database Infrastructure"]
        SQLA["SQLAlchemy 2.0 Engine & Session Pool"]
        PG[("PostgreSQL 16 (luna_db / luna_pg_data)")]
    end

    SPA -->|HTTP / SPA Bundle| NGX
    SPA -->|REST API Requests + X-Request-ID| MID
    MID --> ROUTERS
    ROUTERS --> AUTH
    ROUTERS --> SERVICES
    SERVICES --> SQLA
    SERVICES -->|Import In-Memory| InferenceEngine
    SQLA --> PG
```

---

## 2. React Frontend Architecture

The frontend is a single-page application (SPA) built with React 19, TypeScript, and Vite.

### 2.1 Multi-Page Routing & Layout
* **App Shell Layout**: A responsive top navigation bar provides persistent navigation across five distinct functional pages:
  * **Dashboard (`/`)**: High-level status, recent cycle summary, latest prediction card, quick action buttons.
  * **Cycles (`/cycles`)**: Chronological cycle entry form and historical cycle table with statistics.
  * **Predictions (`/predict`)**: Confidence level selection (80%, 90%, 95%), prediction generation, interactive prediction card.
  * **Feedback & Outcomes (`/feedback`)**: Retrospective cycle outcome logging modal and observed error ledger.
  * **Evaluation (`/evaluation`)**: Read-only statistical performance dashboard with SVG prediction-actual scatter plots and error distribution histograms.
  * **Authentication (`/login`, `/register`)**: Login and account registration forms.

### 2.2 Client State & API Interception
* **Authentication Context (`AuthContext`)**: Manages current user state, token storage in `localStorage`, login/logout handlers, and token expiry decoding.
* **Axios HTTP Client**:
  * Request Interceptor automatically injects `Authorization: Bearer <token>` and client-side `X-Request-ID` headers.
  * Response Interceptor catches HTTP 401 Unauthorized responses to clear invalid sessions and redirect to login.
* **Server State Management (TanStack Query v5)**:
  * Manages cache invalidation upon cycle creation, prediction generation, and feedback submission.
  * Mutation retries are explicitly disabled (`mutations: { retry: false }`) to avoid duplicate submissions on transient network errors.
  * 15-second abort controller timeouts protect against stalled connections.
* **Resilience (Error Boundary)**:
  * Root `ErrorBoundary` component catches uncaught React rendering crashes and renders an accessible fallback UI without leaking technical stack traces.

---

## 3. FastAPI Backend Architecture

The backend is built with FastAPI, using asynchronous route handlers and dependency injection.

### 3.1 Middleware Pipeline
1. **`RequestIdMiddleware`**:
   * Inspects incoming HTTP requests for `X-Request-ID`.
   * If missing or malformed, generates a 32-character hex UUID.
   * Attaches the ID to `request.state.request_id` and injects it into every HTTP response header.
2. **`CORSMiddleware`**:
   * Configured via `LUNA_ALLOWED_ORIGINS` (defaults to `http://localhost:5173,http://127.0.0.1:5173`).
   * Wildcard `*` origins are strictly prohibited in production mode.
3. **Operational Logging Middleware**:
   * Logs method, path, status code, and latency in milliseconds.
   * Automatically suppresses high-frequency polling on `/health` from verbose logs.

### 3.2 Service Layer & Dependency Injection
* **`get_db` Dependency**: Yields a request-scoped SQLAlchemy `Session` from the session factory and guarantees `db.close()` in a `finally` block.
* **`get_current_user` Dependency**: Decodes and verifies the Bearer JWT token, ensures user existence in the database, and injects the authenticated `User` model into route handlers.

---

## 4. PostgreSQL Database & SQLAlchemy 2.0 Persistence

Persistence is managed using SQLAlchemy 2.0 declarative models and Alembic migrations.

### 4.1 Data Model Relationships

```mermaid
erDiagram
    User ||--o{ Cycle : "records"
    User ||--o{ Prediction : "receives"
    Prediction ||--o{ PredictionFeedback : "evaluated by"
    Cycle ||--o{ PredictionFeedback : "provides actuals for"

    User {
        uuid id PK
        string email UK
        string password_hash
        datetime created_at
        datetime updated_at
    }

    Cycle {
        uuid id PK
        uuid user_id FK
        int cycle_number
        float cycle_length
        float ovulation_day
        float menses_length
        date start_date
        datetime created_at
        datetime updated_at
    }

    Prediction {
        uuid id PK
        uuid user_id FK
        datetime prediction_timestamp
        float cycle_point
        float cycle_lower
        float cycle_upper
        float cycle_width
        float cycle_confidence_level
        string cycle_maturity_tier
        float ovulation_point
        float ovulation_lower
        float ovulation_upper
        float ovulation_width
        float ovulation_confidence_level
        boolean ovulation_is_fallback
        string ovulation_maturity_tier
        float joint_cycle_lower
        float joint_cycle_upper
        float joint_ovulation_lower
        float joint_ovulation_upper
        float joint_area
        float joint_min_implied_luteal
        boolean coherence_constraint_applied
        float joint_confidence_level
        string model_version
        string calibration_version
        int history_count
        int edo_history_count
        boolean is_cold_start
        string disclaimer
        json metadata_json
        datetime created_at
    }

    PredictionFeedback {
        uuid id PK
        uuid prediction_id FK
        uuid actual_cycle_id FK
        float actual_cycle_length
        float actual_ovulation_day
        float cycle_length_error
        float ovulation_day_error
        string notes
        datetime created_at
    }
```

### 4.2 Data Integrity & Indexing
* **Composite Uniqueness**: `uq_cycles_user_cycle_number` enforces unique `(user_id, cycle_number)`.
* **Validation Check Constraints**:
  * `ck_cycles_cycle_length`: $14.0 \le \text{cycle\_length} \le 70.0$
  * `ck_cycles_ovulation_day`: $5.0 \le \text{ovulation\_day} \le 50.0$
  * `ck_cycles_menses_length`: $1.0 \le \text{menses\_length} \le 15.0$
* **Performance Index**: Composite index `ix_predictions_user_prediction_timestamp` on `(user_id, prediction_timestamp DESC)` optimizes historical pagination and evaluation aggregation.

---

## 5. Authentication & Authorization Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Client Browser
    participant API as FastAPI Backend
    participant AuthSvc as AuthService
    participant DB as PostgreSQL

    Note over User,DB: Registration Flow
    User->>API: POST /api/v1/auth/register {email, password}
    API->>AuthSvc: Hash password with bcrypt (rounds=12)
    AuthSvc->>DB: INSERT INTO users (id, email, password_hash)
    DB-->>API: User Record Created
    API-->>User: 201 Created {id, email, created_at} (No password_hash)

    Note over User,DB: Login & Token Issuance Flow
    User->>API: POST /api/v1/auth/login {email, password}
    API->>AuthSvc: Verify password_hash constant-time
    AuthSvc->>AuthSvc: Generate JWT (HS256, sub=user.id, exp=30m)
    API-->>User: 200 OK {access_token, token_type: "bearer"}

    Note over User,DB: Authenticated Protected Route Flow
    User->>API: GET /api/v1/cycles/{user_id} (Header: Bearer JWT)
    API->>AuthSvc: Decode JWT, verify signature & exp
    AuthSvc->>DB: SELECT * FROM users WHERE id = sub
    API->>API: Check user_id == current_user.id
    alt Unauthorized User (Token user != requested user)
        API-->>User: 403 Forbidden ("Access denied to requested resource")
    else Authorized User
        API->>DB: SELECT * FROM cycles WHERE user_id = current_user.id ORDER BY cycle_number ASC
        DB-->>API: Cycle Records
        API-->>User: 200 OK [CycleResponse, ...]
    end
```

---

## 6. Prediction Request & Inference Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Authenticated Client
    participant Route as /api/v1/predictions
    participant Svc as PredictionService
    participant DB as PostgreSQL
    participant ML as ml.inference (Frozen)

    User->>Route: POST /api/v1/predictions {confidence_level: 0.90}
    Route->>Svc: generate_prediction(current_user, confidence_level)
    Svc->>DB: SELECT * FROM cycles WHERE user_id = current_user.id ORDER BY cycle_number ASC
    DB-->>Svc: Completed Cycle History

    Svc->>ML: generate_prediction(cycles, confidence_level=0.90)
    Note over ML: 1. Validate inputs (LOC in [14, 70])<br/>2. Compute expanding features<br/>3. Predict LOC via 04B-A shrinkage<br/>4. Predict EDO via 06C mean<br/>5. Apply 05B & 07B conformal quantiles<br/>6. Apply 09C joint coherence constraint
    ML-->>Svc: PredictionResult (Points, Intervals, Joint Region, Provenance)

    Svc->>DB: INSERT INTO predictions (...)
    DB-->>Svc: Persisted Record
    Svc->>DB: COMMIT Transaction
    Svc-->>Route: PredictionResponse
    Route-->>User: 200 OK (Point estimates, bounds, joint region, provenance)
```

---

## 7. Feedback & Evaluation Loop

LUNA establishes an empirical evaluation loop linking historical predictions to observed outcomes:

```mermaid
flowchart TD
    A["User Logs Completed Cycles"] --> B["Prediction Generated & Persisted"]
    B --> C["User Later Records Next Cycle Outcome"]
    C --> D["User Submits Feedback (actual_cycle_length, actual_ovulation_day)"]
    D --> E["PredictionFeedback Persisted"]
    E --> F["Signed Error Calculated: error = actual - predicted"]
    F --> G["Read-Only Evaluation Dashboard Aggregates Metrics"]
    G --> H["MAE, RMSE, Bias, Empirical Coverage Grouped by Nominal Tier"]
    H -.->|Strictly Read-Only| I["Zero Dynamic Retraining / No Online Learning"]
```

### 7.1 Signed Error Convention
* $\text{Cycle Length Error} = \text{actual\_cycle\_length} - \text{predicted\_cycle\_length}$
* $\text{Ovulation Day Error} = \text{actual\_ovulation\_day} - \text{predicted\_ovulation\_day}$
* **Positive value**: Observed cycle or ovulation was longer/later than predicted.
* **Negative value**: Observed cycle or ovulation was shorter/earlier than predicted.

---

## 8. Docker Deployment Architecture

```mermaid
graph LR
    subgraph HostPorts ["Host Network"]
        P80["Port 80 (HTTP)"]
        P8000["Port 8000 (API)"]
        P5432["Port 5432 (DB)"]
    end

    subgraph DockerNetwork ["Docker Bridge Network (luna-network)"]
        subgraph FrontContainer ["Frontend Container"]
            NGX["Nginx Alpine SPA Server"]
        end

        subgraph BackContainer ["Backend Container"]
            UVI["Uvicorn 2 Workers"]
            FAST["FastAPI App"]
        end

        subgraph DBContainer ["Database Container"]
            PG16["PostgreSQL 16 Alpine"]
            HEALTH["Healthcheck (pg_isready)"]
        end
    end

    subgraph Storage ["Host Storage"]
        VOL[("Persistent Volume: luna_pg_data")]
    end

    P80 --> NGX
    P8000 --> UVI
    P5432 --> PG16
    UVI --> FAST
    FAST -->|DATABASE_URL| PG16
    PG16 --- VOL
    BackContainer -.->|depends_on: condition_healthy| DBContainer
```

* **Healthcheck Readiness**: The backend container waits for `db` to pass `pg_isready -U postgres -d luna_db` before starting.
* **Storage Immutability**: All PostgreSQL tables and indexes reside in the named volume `luna_pg_data`. Container recreation (`docker compose up --build`) preserves all database records.

