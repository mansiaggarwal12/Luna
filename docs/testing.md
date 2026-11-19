# LUNA Testing & Quality Assurance Guide

This document explains the test suites, execution procedures, isolation guards, and continuous integration workflows for the LUNA platform.

---

## 1. Test Architecture Overview

LUNA enforces automated test coverage across three distinct layers:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. Frontend Test Suite (Vitest + Testing Library)          │
│    - 7 test files, 88 test cases                            │
│    - Component rendering, forms, routing, session handling  │
└─────────────────────────────────────────────────────────────┘
                               ▲
                               │
┌─────────────────────────────────────────────────────────────┐
│ 2. Backend Integration Suite (Python unittest + TestClient) │
│    - Authentication, authorization, session rotation        │
│    - Cycle CRUD, prediction persistence, evaluation engine  │
│    - Enforced isolation via db_guard.py against luna_test   │
└─────────────────────────────────────────────────────────────┘
                               ▲
                               │
┌─────────────────────────────────────────────────────────────┐
│ 3. ML Inference Unit Suite (Pure Python unittest)           │
│    - 11 deterministic tests                                 │
│    - Shrinkage estimation, conformal intervals, coherence   │
│    - Zero external database or network dependencies         │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Running ML Inference Tests

The ML inference test suite validates that statistical calculations, shrinkage weighting, empirical quantiles, and phase coherence constraints remain mathematically invariant.

### Command
```bash
python -m unittest discover -s ml/tests -v
```

### Coverage
- `test_frozen_inference.py`: Validates point prediction shrinkage formulas (04B-A), historical ovulation estimation (06C), asymmetric intervals (08B), split conformal bounds (05B, 07B), joint elliptical regions (09B), and non-crossing phase constraints (09C).

---

## 3. Running Backend Integration & Security Tests

Backend integration tests verify the FastAPI HTTP layer, SQLAlchemy ORM models, Alembic migrations, session management, and cross-user authorization.

### Prerequisites
PostgreSQL must be running with the dedicated `luna_test` database created:
```sql
CREATE DATABASE luna_test;
```

### Command
```bash
# Set environment variables targeting luna_test
DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/luna_test \
TEST_DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/luna_test \
python -m unittest discover -s backend/tests -v
```

### Safety Guard (`backend/tests/db_guard.py`)
All backend integration tests are protected by `validate_test_database_url` and `truncate_test_tables`:
- **Strict Target Validation**: Tests immediately abort if `TEST_DATABASE_URL` targets `luna_db` or any database other than `luna_test`.
- **Credential Masking**: Passwords and secrets are masked from all test logs and failure traces.
- **Ordered Cleanup**: Cleans tables in reverse foreign-key dependency order before each test.

---

## 4. Running Frontend Unit & Component Tests

The frontend test suite is executed using **Vitest** in a JSDOM environment with React Testing Library.

### Commands
```bash
cd frontend

# Run test suite once
npm test -- --run

# Run in watch mode during development
npm test

# Run a specific test file
npx vitest run src/test/auth.test.tsx
```

### Coverage
- `auth.test.tsx`: Zod form schema validation, login/register flows, 401 redirect handling, session bootstrap, and logout.
- `cycles.test.tsx`: Cycle logging forms, historical data tables, and client-side validation.
- `predictions.test.tsx`: Prediction generation, point estimates, confidence intervals, and visualization displays.
- `feedback.test.tsx`: Ground truth outcome submission and residual evaluation.
- `evaluation.test.tsx`: Empirical residual calculation and metric cards.
- `api.test.ts`: Centralized API client error parsing and authorization header attachment.
- `error_boundary.test.tsx`: Graceful React error boundary recovery.

---

## 5. Automated CI/CD Pipeline

Every push and pull request to `main` or `master` triggers the automated GitHub Actions workflow defined in `.github/workflows/ci.yml`.

The workflow runs three parallel and sequential jobs:
1. **`ml-tests`**: Sets up Python 3.12 and runs `ml/tests`.
2. **`backend-tests`**: Boots a dedicated `postgres:16-alpine` service container, runs `alembic upgrade head`, and executes all backend integration tests against `luna_test`.
3. **`frontend-tests`**: Sets up Node.js 20, installs dependencies via `npm ci`, runs the 88 Vitest tests, and validates the production bundle build (`npm run build`).
