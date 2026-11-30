# LUNA — Empirical Menstrual Cycle & Ovulation Prediction Engine

[![CI](https://github.com/mansiaggarwal12/Luna/actions/workflows/ci.yml/badge.svg)](https://github.com/mansiaggarwal12/Luna/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)
[![Node.js 20](https://img.shields.io/badge/node-20.x-green.svg)](https://nodejs.org/)
[![React 19](https://img.shields.io/badge/react-19.2-cyan.svg)](https://react.dev/)

> **Non-Clinical Disclaimer**  
> LUNA is a personal cycle tracking and statistical estimation engine. Predictions and intervals are empirical estimates based on historical observations and population priors. **LUNA is not a medical device, diagnostic system, fertility guarantee, or contraceptive method.** Never use LUNA for family planning, natural contraception, or medical decision-making.

---

## Live Demonstration

* **Live Frontend Web Application**: [https://luna-frontend.onrender.com](https://luna-frontend.onrender.com) *(Configure your Render URL)*
* **Interactive OpenAPI Documentation**: [https://luna-backend.onrender.com/docs](https://luna-backend.onrender.com/docs)
* **Backend Health Check**: [https://luna-backend.onrender.com/health](https://luna-backend.onrender.com/health)

---

## 1. Project Overview & Purpose

LUNA is a production-hardened full-stack platform designed to predict menstrual cycle length and ovulation timing with rigorous uncertainty quantification. Instead of relying on over-parameterized black-box models or assuming fixed 28-day cycles, LUNA employs empirical-Bayes adaptive shrinkage, distribution-free split conformal prediction intervals, and physiological phase-coherence constraints validated on real longitudinal cycle data.

### Key Highlights
* **Frozen ML Inference Pipeline**: Research experiments (00–10) are permanently frozen into a deterministic inference engine (`ml/`).
* **Calibrated Uncertainty**: Multi-level conformal prediction intervals (80%, 90%, 95%) with adaptive maturity conditioning ($t=1$, $t=2$, $t=3$, $t \ge 4$).
* **Joint Phase Coherence**: Simultaneous cycle-ovulation prediction regions constrained by the physiological day-count identity ($\text{cycle\_length} - \text{ovulation\_day} \ge 1.0\text{d}$).
* **Hardened Multi-Tenant Security**: FastAPI backend with short-lived JWT access tokens, HttpOnly/SameSite refresh cookie rotation, instant revocation, and `slowapi` rate limiting.
* **Continuous Feedback & Read-Only Observability**: Post-prediction retrospective outcome tracking and an evaluation dashboard computing empirical coverage and error metrics without online retraining.
* **Automated CI/CD**: End-to-end GitHub Actions workflow validating ML inference, database migrations, backend integration tests with PostgreSQL, frontend tests, and production builds.

---

## 2. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite, TailwindCSS, TanStack Query v5, Lucide React, Zod |
| **Frontend Testing** | Vitest, React Testing Library, JSDOM (8 suites, 98 test cases) |
| **Backend** | Python 3.12 / 3.13, FastAPI, Uvicorn, Pydantic v2, PyJWT, Passlib (Bcrypt), Slowapi |
| **Persistence** | PostgreSQL 16, SQLAlchemy 2.0 (declarative), Psycopg 3, Alembic |
| **Backend Testing** | Python `unittest`, FastAPI `TestClient`, Starlette Test Suite, db_guard (15 suites, 158 test cases incl. ML) |
| **ML & Data** | NumPy, SciPy, Scikit-learn, LightGBM (research exploration) |
| **Infrastructure & CI** | Docker, Docker Compose, Nginx Alpine, GitHub Actions, Render Blueprint (`render.yaml`) |

---

## 3. Architecture Overview

```
                                 ┌──────────────────────────────────────────────┐
                                 │                 React 19 SPA                 │
                                 │       (Multi-Page App Shell & Routing)       │
                                 └──────────────────────┬───────────────────────┘
                                                        │ HTTP / JSON
                                                        │ Bearer JWT + HttpOnly Cookie
                                                        ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                       FastAPI Backend Layer                                      │
│                                                                                                  │
│   RequestId ──► CORS Middleware ──► Slowapi Limiter ──► Structured Logs ──► Exception Handlers   │
│                                                                                                  │
│   API Routes:                                                                                    │
│   ├── /api/v1/auth         (Register, Login, Refresh, Logout, Me, Export)                        │
│   ├── /api/v1/cycles       (Create, Get History, Single Fetch, Update, Delete)                    │
│   ├── /api/v1/predictions  (Generate Prediction, Get History, Single Fetch, Submit Feedback)     │
│   ├── /api/v1/evaluation   (Aggregate Read-Only Accuracy & Empirical Coverage)                  │
│   └── /health, /health/ready, /ready (Liveness & PostgreSQL Readiness Probes)                    │
└───────────────────────────────┬──────────────────────────────────────────┬───────────────────────┘
                                │                                          │
                 SQLAlchemy 2.x │ Engine Pool               Frozen Import  │ (Pure In-Memory)
                                ▼                                          ▼
                ┌───────────────────────────────┐          ┌───────────────────────────────┐
                │     PostgreSQL 16 Database    │          │    Frozen ML Inference Layer  │
                │                               │          │           (`ml/`)             │
                │  - users                      │          │  - Adaptive Shrinkage (04B-A) │
                │  - cycles                     │          │  - Conformal Quantiles (05B)  │
                │  - predictions                │          │  - Historical EDO Mean (06C)  │
                │  - prediction_feedback        │          │  - Phase Coherence (09C)      │
                │  - refresh_tokens             │          │  - Frozen JSON Artifacts      │
                │  - alembic_version            │          └───────────────────────────────┘
                └───────────────────────────────┘
```

---

## 4. Repository Structure

```text
luna/
├── .github/                       # GitHub Actions CI/CD workflows
│   └── workflows/ci.yml           # Automated ML, backend (Postgres 16), and frontend verification
├── alembic/                       # Database migration scripts and environment
│   ├── versions/                  # Revision versions (001_schema, 002_auth, 003_idx, 004_refresh_tokens)
│   └── env.py                     # Dynamic migration connection configuration
├── backend/                       # FastAPI application & test suites
│   ├── app/
│   │   ├── api/routes/            # REST endpoints (auth, cycles, predictions, evaluation, health)
│   │   ├── core/                  # Security (bcrypt, JWT), slowapi rate limiter, logging, middleware
│   │   ├── db/                    # SQLAlchemy models, session lifecycle, connection pooling
│   │   ├── schemas/               # Pydantic v2 validation models
│   │   └── services/              # Domain logic (prediction, auth, cycle, evaluation)
│   └── tests/                     # Integration, regression, and security tests (db_guard isolated)
├── docs/                          # In-depth architectural, deployment, security & empirical documentation
│   ├── architecture.md            # Complete multi-tier architecture & data flows
│   ├── deployment.md              # Cloud deployment guide (Render, Railway, VPS)
│   ├── security.md                # Threat model, token rotation, rate limiting, data privacy
│   ├── testing.md                 # Full test suite execution & isolation guide
│   └── environment_variables.md   # Exhaustive configuration reference
├── experiments/                   # Jupyter notebooks and outputs for Experiments 00–10
├── frontend/                      # React 19 + TypeScript SPA
│   ├── src/                       # Components, pages, hooks, services, context, tests (88 Vitest tests)
│   ├── Dockerfile                 # Multi-stage production Nginx container build
│   └── package.json               # NPM dependency manifests
├── ml/                            # Frozen ML research models & inference engine
│   ├── artifacts/                 # Frozen parameters and calibration quantiles (JSON)
│   ├── inference.py               # Frozen prediction orchestration entry point
│   ├── feature_engineering.py     # Deterministic expanding historical features
│   └── tests/                     # 11 ML inference unit tests
├── .dockerignore                  # Docker build context exclusion rules
├── .env.example                   # Sanitized configuration template (safe placeholders)
├── .gitattributes                 # Cross-platform line ending normalization (LF/CRLF)
├── .gitignore                     # Git tracking exclusions
├── alembic.ini                    # Alembic migration configuration
├── docker-compose.yml             # Local production orchestration (DB, API, SPA)
├── Dockerfile                     # Multi-stage production FastAPI container build
├── render.yaml                    # One-click Render Infrastructure as Code Blueprint
└── requirements.txt               # Backend Python dependencies
```

---

## 5. Prerequisites

* **Operating System**: Windows 10/11, macOS, or Linux.
* **Python**: `3.12` or `3.13`.
* **Node.js**: `20.x` or higher (with `npm`).
* **PostgreSQL**: Version 16 (or Docker Desktop with Docker Compose).

---

## 6. Environment Configuration

Copy the provided environment template to `.env`:

```powershell
Copy-Item .env.example .env
```

Configure your environment variables in `.env`:

```env
# Application Mode
APP_ENV=development
ENVIRONMENT=development
PROJECT_NAME="LUNA Menstrual Cycle Prediction Backend"

# CORS Allowed Origins (Comma-separated)
LUNA_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# Database Connections
DATABASE_URL=postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_db
TEST_DATABASE_URL=postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_test

# Connection Pool Tuning
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_RECYCLE=1800

# Authentication (Minimum 32 characters in production)
JWT_SECRET_KEY=your-secure-random-secret-key-minimum-32-chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

> [!CAUTION]
> Never commit `.env` to source control. The default placeholder credentials (`postgres:password`) must be replaced before deploying to any production environment.

---

## 7. Local Setup Instructions (Without Docker)

### 7.1 Backend Setup

1. **Create and Activate Python Virtual Environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Dependencies**:
   ```powershell
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. **Run Database Migrations**:
   Ensure PostgreSQL is running and `luna_db` is created, then apply migrations:
   ```powershell
   alembic upgrade head
   ```
4. **Start the FastAPI Development Server**:
   ```powershell
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   * Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`
   * Health Check: `http://127.0.0.1:8000/health`

### 7.2 Frontend Setup

1. **Navigate and Install Packages**:
   ```powershell
   cd frontend
   npm install
   ```
2. **Run Vite Development Server**:
   ```powershell
   npm run dev
   ```
   * Web Application: `http://127.0.0.1:5173`

---

## 8. Docker Deployment Instructions

The project provides full container orchestration via `docker-compose.yml`:

1. **Start the Services**:
   ```powershell
   docker compose up -d --build
   ```
   This orchestrates:
   * `db`: PostgreSQL 16 Alpine with health check and persistent named volume (`luna_pg_data`).
   * `backend`: FastAPI + Uvicorn production container (port `8000`).
   * `frontend`: Multi-stage built React SPA served via Nginx (port `80`).

2. **Apply Migrations Inside Container**:
   ```powershell
   docker compose exec backend alembic upgrade head
   ```

3. **Check Service Health**:
   ```powershell
   curl http://127.0.0.1:8000/health/ready
   # Response: {"status": "ready", "database": "connected"}
   ```

4. **Stop Services Safely**:
   ```powershell
   docker compose down
   ```
   > [!WARNING]
   > Do **NOT** run `docker compose down -v`. That would permanently erase the `luna_pg_data` volume containing your application database.

---

## 9. Verification & Test Suites

The repository contains 110 automated tests verifying ML inference, API endpoints, authentication, database persistence, and observability.

### 9.1 Run ML Inference Tests (Pure Python, In-Memory)
```powershell
python -m unittest discover -s ml/tests
# Result: 11 tests passed in ~0.003s
```

### 9.2 Run Backend Integration & Security Tests
Ensure `luna_test` database is configured and isolated:
```powershell
$env:DATABASE_URL = "postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_db"
$env:TEST_DATABASE_URL = "postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_test"
python -m unittest discover -s backend/tests
# Result: 99 tests passed in ~8.5s
```

### 9.3 Run Frontend Unit & Component Tests
```powershell
cd frontend
npm test -- --run
# Result: 88 tests passed
```

### 9.4 Verify Frontend Production Build
```powershell
cd frontend
npm run build
# Result: Generates optimized static bundle in frontend/dist/
```

---

## 10. API Overview

All protected endpoints require HTTP Header `Authorization: Bearer <token>`. Session endpoints utilize HttpOnly, SameSite cookies.

| Method | Endpoint | Description | Auth / Security |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Application liveness probe | Public |
| `GET` | `/health/ready`, `/ready` | Database connection readiness probe | Public |
| `POST` | `/api/v1/auth/register` | Create account (`email`, `password`) | Public (Rate limited: 3/min) |
| `POST` | `/api/v1/auth/login` | Authenticate user, receive JWT & HttpOnly refresh cookie | Public (Rate limited: 5/min) |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token & issue new access token | HttpOnly Cookie |
| `POST` | `/api/v1/auth/logout` | Revoke session in database & clear cookie | HttpOnly Cookie |
| `GET` | `/api/v1/auth/me` | Fetch authenticated user profile | Bearer JWT |
| `GET` | `/api/v1/auth/export` | Export complete personal data archive (GDPR compliance) | Bearer JWT |
| `DELETE` | `/api/v1/auth/me` | Permanently delete account and cascade all data | Bearer JWT |
| `POST` | `/api/v1/cycles` | Log completed cycle observation | Bearer JWT |
| `GET` | `/api/v1/cycles/{user_id}` | Fetch cycle history ordered by cycle number | Bearer JWT |
| `POST` | `/api/v1/predictions` | Generate & persist next-cycle prediction | Optional* |
| `GET` | `/api/v1/predictions/{user_id}` | Fetch historical prediction records | Bearer JWT |
| `GET` | `/api/v1/predictions/{user_id}/{prediction_id}` | Fetch specific prediction record | Bearer JWT |
| `POST` | `/api/v1/predictions/{prediction_id}/feedback` | Log actual observed cycle outcome | Bearer JWT |
| `GET` | `/api/v1/evaluation/{user_id}` | Retrieve aggregated metrics & scatter data | Bearer JWT |

*\*`POST /api/v1/predictions` supports both authenticated database-backed execution and stateless in-memory execution.*

---

## 11. Security Considerations

* **Credential Protection**: Passwords hashed with `bcrypt` (work factor 12) using constant-time comparison. Password hashes are excluded from all API responses and schemas.
* **Token Authentication**: Signed JWT tokens (`HS256`) with strict expiration (default 30 min) and signature validation.
* **Horizontal Authorization**: Users can only access, predict, or evaluate their own resources. Cross-user ID access returns `403 Forbidden`.
* **Zero Credential Leaks**: Health and readiness failure responses return generic statuses without leaking connection strings, stack traces, or PostgreSQL host addresses.
* **Correlation & Observability**: Every incoming request receives or propagates an `X-Request-ID` header, correlated across structured logs.
* **Strict Test Database Isolation**: Backend test fixtures strictly enforce `luna_test` and abort before executing any SQL if pointed to `luna_db`.

---

## 12. Known Limitations

* **Biological Tail Undercoverage**: Conformal prediction intervals exhibit conditional undercoverage on extended cycles ($\ge 33$ days) and delayed ovulation ($\ge 18$ days).
* **Pre-Cycle Static Predictor**: Estimates are generated prior to cycle onset. Mid-cycle physiological observations (e.g. basal body temperature shifts, LH surge detection) are not incorporated into online dynamic updates.
* **Non-Clinical Design**: Designed for personal tracking and statistical reflection only.

