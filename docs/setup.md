# LUNA Installation & Setup Guide

This guide provides step-by-step instructions for configuring, migrating, running, and testing Project LUNA on Windows (PowerShell) and Docker.

---

## 1. Prerequisites

Before setting up LUNA, ensure you have the following installed on your machine:
* **Operating System**: Windows 10/11 (or macOS / Linux).
* **Python**: Version `3.12` or `3.13` (64-bit).
* **Node.js**: Version `20.x` or higher (LTS recommended) with `npm`.
* **PostgreSQL**: Version 16 (local installation or via Docker Desktop).
* **Git**: Version `2.x`.

---

## 2. Environment Configuration

LUNA reads environment variables from `.env` in the project root. A safe template is provided in `.env.example`.

### 2.1 Create Your `.env` File
Run in Windows PowerShell from the project root:

```powershell
Copy-Item .env.example .env
```

### 2.2 Configure Variables

Open `.env` in your text editor and customize the values:

```env
# Application Environment Mode (development | test | production)
APP_ENV=development
ENVIRONMENT=development
PROJECT_NAME="LUNA Menstrual Cycle Prediction Backend"

# CORS Configuration (comma-separated list of allowed origins)
LUNA_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# PostgreSQL Database Connections
# Format: postgresql+psycopg://<username>:<password>@<host>:<port>/<dbname>
DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@127.0.0.1:5432/luna_db
TEST_DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@127.0.0.1:5432/luna_test

# Database Connection Pool Tuning
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_RECYCLE=1800

# JWT Authentication Configuration
# In production, must be an explicit, secure random string of at least 32 characters:
# python -c "import secrets; print(secrets.token_urlsafe(32))"
JWT_SECRET_KEY=replace-with-a-secure-random-secret-key-minimum-32-chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

> [!CAUTION]
> **Security Notice**:
> 1. The default placeholder credentials (`postgres:password`) in `.env.example` are meant strictly for local development and **must be replaced** with strong credentials before deploying to any production or publicly accessible environment.
> 2. In `production` mode (`ENVIRONMENT=production`), the application will immediately fail at startup if `JWT_SECRET_KEY` uses the default development secret or is shorter than 32 characters.
> 3. Wildcard `*` in `LUNA_ALLOWED_ORIGINS` is prohibited in production.

---

## 3. Local Setup (Without Docker)

### 3.1 Python Backend Environment

1. **Create and Activate Virtual Environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Python Dependencies**:
   ```powershell
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

### 3.2 Database Initialization & Migrations

Ensure local PostgreSQL is running on port 5432.

1. **Create Development and Test Databases**:
   Using `psql`:
   ```sql
   CREATE DATABASE luna_db;
   CREATE DATABASE luna_test;
   ```
2. **Apply Alembic Migrations to `luna_db`**:
   ```powershell
   alembic upgrade head
   ```
   *This applies all migrations up to revision `003_prediction_timestamp_idx`.*

3. **Verify Database Readiness**:
   ```powershell
   python -c "
   from backend.app.config import settings
   from backend.app.db.database import get_engine
   from sqlalchemy import text
   engine = get_engine(settings.DATABASE_URL)
   with engine.connect() as conn:
       print('Connected successfully:', conn.execute(text('SELECT 1')).scalar())
   "
   ```

### 3.3 Start the FastAPI Backend Server
```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
* **Interactive API Documentation (Swagger)**: `http://127.0.0.1:8000/docs`
* **Alternative Documentation (ReDoc)**: `http://127.0.0.1:8000/redoc`
* **Liveness Probe**: `http://127.0.0.1:8000/health`
* **Readiness Probe**: `http://127.0.0.1:8000/health/ready`

### 3.4 Frontend Setup & Startup

In a separate PowerShell window:

1. **Navigate to the frontend directory**:
   ```powershell
   cd frontend
   ```
2. **Install Node Packages**:
   ```powershell
   npm install
   ```
3. **Start the Vite Development Server**:
   ```powershell
   npm run dev
   ```
* **Frontend Application**: `http://127.0.0.1:5173`

---

## 4. Docker Deployment Setup

The repository provides full multi-container orchestration via `docker-compose.yml`.

### 4.1 Architecture of Services
* **`db`**: PostgreSQL 16 Alpine with `pg_isready` healthcheck and a persistent named volume (`luna_pg_data`).
* **`backend`**: Multi-stage Python 3.12 container running Uvicorn with 2 workers on port `8000`.
* **`frontend`**: Multi-stage Node.js build container producing an optimized static SPA served via Nginx on port `80`.

### 4.2 Starting the Stack
Run from the project root:

```powershell
docker compose up -d --build
```

### 4.3 Applying Migrations in Docker
Apply database migrations inside the backend container:

```powershell
docker compose exec backend alembic upgrade head
```

### 4.4 Verifying Service Health
```powershell
# Probe application readiness
curl http://127.0.0.1:8000/health/ready
# Output: {"status": "ready", "database": "connected"}

# Check container status
docker compose ps
```

### 4.5 Stopping Services Safely
```powershell
docker compose down
```

> [!WARNING]
> **CRITICAL DATA SAFETY RULE**:  
> **NEVER** run `docker compose down -v`.  
> The `-v` flag permanently destroys all Docker volumes, including `luna_pg_data` which holds your application database tables and user records. Always use `docker compose down` without flags.

---

## 5. Test Database Setup & Safety Restrictions

LUNA enforces strict isolation between development and test environments.

### 5.1 Critical Isolation Rules
* **Development Database**: `luna_db` (holds user cycle histories and production data).
* **Test Database**: `luna_test` (used exclusively for automated integration tests).
* **Guaranteed Zero-Mutation on `luna_db`**:
  * Integration tests are guarded by `backend/tests/db_guard.py`.
  * If `TEST_DATABASE_URL` targets `luna_db` or anything other than `luna_test`, `validate_test_database_url()` raises an immediate `RuntimeError` before establishing connections.
  * `truncate_test_tables()` inspects the active session's database name and refuses to execute `DELETE` queries on any database other than `luna_test`.

### 5.2 Preparing the Test Database
Before running integration tests for the first time, apply Alembic migrations to `luna_test`:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_test"
alembic upgrade head
$env:DATABASE_URL = ""
```

---

## 6. Running Verification & Test Suites

### 6.1 ML Inference Tests (Pure Python, In-Memory)
Requires no database connection. Verifies point predictions, conformal quantiles, and coherence constraints:

```powershell
python -m unittest discover -s ml/tests
# Result: 11 tests pass in ~0.003s
```

### 6.2 Backend Integration Test Suite
Executes all 99 integration, security, observability, and persistence tests against `luna_test`:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_db"
$env:TEST_DATABASE_URL = "postgresql+psycopg://<username>:<password>@127.0.0.1:5432/luna_test"
python -m unittest discover -s backend/tests
# Result: 99 tests pass with zero warnings, zero failures, and zero leaks
```

### 6.3 Frontend Unit & Integration Tests
```powershell
cd frontend
npm test -- --run
# Result: 88 tests pass
```

### 6.4 Frontend Production Build Verification
```powershell
cd frontend
npm run build
# Result: Clean build output generated in frontend/dist/
```

