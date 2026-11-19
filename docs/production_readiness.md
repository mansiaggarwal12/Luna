# LUNA Phase 10: Production Hardening, Observability & Deployment Readiness Manual

## 1. Overview & Architectural Hardening

Project LUNA combines a frozen Machine Learning inference layer (Experiments 00–10) with a production-grade FastAPI REST API, PostgreSQL relational persistence, and a modern React + TypeScript single-page application.

Phase 10 hardens the system against operational failures, security vulnerabilities, and deployment misconfigurations without altering the underlying prediction or evaluation mathematics.

```text
               ┌──────────────────────────────────────────────┐
               │           React Frontend (Nginx SPA)         │
               │  • ErrorBoundary (Graceful render recovery)  │
               │  • Client-side Request Timeout (15s)         │
               │  • Mutation Retry Prohibited (No duplicates) │
               └──────────────────────┬───────────────────────┘
                                      │  HTTPS / API (X-Request-ID)
               ┌──────────────────────▼───────────────────────┐
               │            FastAPI Backend Engine            │
               │  • Production Secret Validation (Fail-fast)  │
               │  • Request ID Correlation Middleware         │
               │  • Structured Operational Logging & Redaction│
               │  • Liveness (/health) & Readiness (/ready)   │
               │  • Safe Exception Handlers (No stack leaks)  │
               └──────────────────────┬───────────────────────┘
                                      │  SQLAlchemy 2.x (Connection Pool)
               ┌──────────────────────▼───────────────────────┐
               │              PostgreSQL 16 Database          │
               │  • Composite Index: (user_id, timestamp)     │
               │  • Alembic Migrations: 001 -> 002 -> 003     │
               │  • Pool Pre-Ping & 30m Pool Recycle          │
               └──────────────────────────────────────────────┘
```

---

## 2. Configuration & Environment Separation

Configuration is centralized in `backend/app/config.py` and driven exclusively through environment variables.

### Environment Modes
The application supports three operational modes via `APP_ENV` (or `ENVIRONMENT`):
1. **`development`**: Permissive defaults for local development.
2. **`test`**: Ephemeral database targeting and testing configurations.
3. **`production`**: Strict security enforcement; startup fails fast if security criteria are not satisfied.

### Production Secret Validation Rules
When `APP_ENV=production`:
* **`JWT_SECRET_KEY`**: Must be explicitly set, must not equal the insecure development placeholder, and must be at least 32 characters in length. The application raises an immediate fatal `ValueError` on startup if this requirement is violated.
* **`LUNA_ALLOWED_ORIGINS`**: Wildcards (`*`) are strictly prohibited in production. Explicit frontend origins must be declared.

---

## 3. Observability & Correlation

### 3.1 Request Correlation (`X-Request-ID`)
Every incoming HTTP request is assigned a unique 32-character hexadecimal correlation ID via `RequestIdMiddleware`:
* If an incoming `X-Request-ID` header is present, it is sanitized and adopted.
* If absent, a new UUID4 hex token is generated.
* The ID is stored in `request.state.request_id`, bound to a `contextvars.ContextVar`, and echoed back in the response headers (`X-Request-ID`).
* In the event of an unhandled HTTP 500 exception, the error response body includes `{"detail": "Internal prediction service error.", "request_id": "<id>"}` to facilitate log correlation without leaking internal exception messages.

### 3.2 Structured Operational Logging & Privacy Redaction
Application logging is managed by `backend/app/core/logging.py`:
* Format: `%(iso_timestamp)s [%(levelname)s] [%(name)s] [req:%(request_id)s] %(message)s`
* **Sensitive Data Filter (`SensitiveDataFilter`)**: Automatically scrubs passwords, password hashes, JWT Bearer tokens, JWT secret keys, and database connection strings from log records before stdout emission.

### 3.3 Health & Readiness Probes
The API provides two distinct probe endpoints:
* **Liveness Probe (`GET /health`)**:
  * Returns `HTTP 200 OK` with `{"status": "ok"}`.
  * Verifies that the Uvicorn process is responsive.
  * Does not run database queries or ML inference.
* **Readiness Probe (`GET /health/ready` and `GET /ready`)**:
  * Executes a fast `SELECT 1` query against PostgreSQL using connection pooling.
  * Returns `HTTP 200 OK` with `{"status": "ready", "database": "connected"}` when PostgreSQL is reachable.
  * Returns `HTTP 503 Service Unavailable` with `{"status": "not_ready", "database": "disconnected"}` when database connectivity fails, without leaking connection strings or credentials.

---

## 4. Database Architecture & Maintenance

### 4.1 Connection Pool Settings
The engine in `backend/app/db/database.py` is configured with resilient pooling parameters:
* `pool_pre_ping=True`: Tests connection liveness before checking it out of the pool to discard dead connections.
* `pool_size=5`: Base number of permanent connections in the pool.
* `max_overflow=10`: Maximum temporary burst connections.
* `pool_recycle=1800`: Recycles connections after 30 minutes to prevent database timeout drops.

### 4.2 Query Index Optimization
Database migrations are tracked via Alembic:
* `001_initial_schema`: Initial schema for users, cycles, predictions, and prediction feedback.
* `002_add_auth_fields_to_users`: Adds unique indexed email and password_hash columns.
* `003_prediction_timestamp_idx`: Adds composite index `ix_predictions_user_prediction_timestamp` on `predictions(user_id, prediction_timestamp)` to accelerate chronological prediction retrieval and evaluation joins.

### 4.3 Backup & Recovery Procedure

#### Logical Backup (`pg_dump`)
Run a daily logical backup using PostgreSQL's custom archive format:
```bash
pg_dump -h 127.0.0.1 -U postgres -d luna_db -Fc -f /backups/luna_db_$(date +%Y%m%d_%H%M%S).dump
```

#### Restoration Procedure (`pg_restore`)
To restore from a backup:
```bash
# 1. Terminate active backend connections
# 2. Restore database
pg_restore -h 127.0.0.1 -U postgres -d luna_db --clean --if-exists /backups/luna_db_20260920.dump
```
> [!TIP]
> Keep database passwords in `~/.pgpass` or pass via `PGPASSWORD` environment variable. Never write passwords into backup scripts or version control.

---

## 5. Frontend Hardening & Security

### 5.1 React Error Boundary
The frontend wraps the application tree in `frontend/src/components/ErrorBoundary.tsx`. If an uncaught React render error occurs:
* The error is intercepted without crashing the entire browser page into a blank screen.
* An accessible, neutral recovery card is presented: *"Something went wrong while displaying this page. Please try again."* with a Reload button.
* Technical stack traces, file paths, and internal error strings are strictly hidden from users.

### 5.2 API Client Timeout & Abort Control
The API client in `frontend/src/api/client.ts`:
* Implements a configurable client-side timeout (default: 15,000ms) using `AbortController`.
* If a request exceeds the timeout threshold, it fails with a clear network timeout message rather than hanging indefinitely.

### 5.3 Mutation Retry Protection
In `frontend/src/App.tsx`, TanStack Query is configured with:
```typescript
mutations: { retry: false }
```
This ensures that mutations (`POST /api/v1/predictions`, `POST /api/v1/cycles`, `POST /api/v1/predictions/{id}/feedback`) are never automatically retried upon network failure, preventing the creation of duplicate database records.

### 5.4 Token Storage Security Tradeoff
LUNA currently persists JWT access tokens in browser `localStorage`.
* **Advantage**: Simplicity, zero cookie-domain CSRF complexity, straightforward decoupled deployment.
* **Tradeoff / Limitation**: Vulnerable to theoretical Cross-Site Scripting (XSS).
* **Mitigation**: Content Security Policy (CSP), strict React output encoding, input sanitization, and short token lifespans (30 minutes).

---

## 6. Containerization & Deployment

### 6.1 Docker Architecture
* **`Dockerfile`**: Production Python 3.12 slim image running FastAPI with Uvicorn (2 worker processes, non-reload mode, non-root user `appuser`).
* **`frontend/Dockerfile`**: Multi-stage build (Node.js 20 builder $\rightarrow$ Nginx Alpine runner) with SPA routing and security response headers.
* **`docker-compose.yml`**: Full-stack definition with PostgreSQL 16 container, healthchecks, internal network, and persistent named volume `luna_pg_data`.

### 6.2 Deployment Sequence
To deploy LUNA to a new environment:
1. **Prepare Environment**: Copy `.env.example` to `.env` and supply a secure 32+ character `JWT_SECRET_KEY` and database credentials.
2. **Start Database**: Start PostgreSQL and wait for the service healthcheck to pass.
3. **Run Migrations**:
   ```bash
   alembic upgrade head
   ```
4. **Start Backend**: Start the FastAPI container and verify readiness probe (`GET /health/ready` returns 200).
5. **Start Frontend**: Start the Nginx container and verify UI accessibility.

---

## 7. Operational Limitations & Infrastructure Scope

The following items are implemented and tested within the application code:
- [x] Application-level configuration hardening and secret validation.
- [x] Request ID correlation and tracing headers.
- [x] Structured operational logging and sensitive data redaction.
- [x] Liveness and readiness endpoints.
- [x] Database pooling, connection pre-ping, and query indexes.
- [x] Frontend Error Boundary, request timeouts, and mutation retry suppression.
- [x] Dockerfile and Docker Compose orchestration.

The following items are cloud/infrastructure-level concerns that depend on the production hosting provider:
- **Managed Database & Automated Backups**: Cloud providers (e.g. AWS RDS, GCP Cloud SQL) should be configured for automated WAL archiving and point-in-time recovery.
- **TLS/HTTPS Termination**: SSL/TLS certificates should be terminated at the reverse proxy or cloud load balancer (e.g., Cloudflare, AWS ALB, Nginx ingress).
- **Centralized Log Aggregation**: Container stdout should be shipped to centralized logging (e.g. Datadog, CloudWatch, Grafana Loki).
- **Secrets Management**: In cloud production, environment variables should be injected from a secret manager (e.g. AWS Secrets Manager, HashiCorp Vault) rather than static `.env` files.
