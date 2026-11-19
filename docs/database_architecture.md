# LUNA Database Architecture Documentation

## 1. Overview & Technology Stack

The LUNA persistence layer provides a structured relational foundation for user menstrual cycle histories, model prediction logs, and retrospective outcome comparisons.

* **RDBMS**: PostgreSQL 18+
* **ORM**: SQLAlchemy 2.0+ (Modern Declarative Mapping with `Mapped` and `mapped_column`)
* **Driver**: `psycopg` (v3 with C/binary optimizations)
* **Migrations**: Alembic 1.20+
* **Session Management**: Scoped connection pooling with lazy initialization to prevent application import crashes during disconnected testing.

---

## 2. Relational Schema Design

```
 users
 ├── id (UUID, PK)
 ├── created_at (TIMESTAMPTZ)
 └── updated_at (TIMESTAMPTZ)
      │
      ├──< cycles
      │    ├── id (UUID, PK)
      │    ├── user_id (UUID, FK -> users.id ON DELETE CASCADE)
      │    ├── cycle_number (INT)
      │    ├── cycle_length (FLOAT)
      │    ├── ovulation_day (FLOAT, NULLABLE)
      │    ├── menses_length (FLOAT, NULLABLE)
      │    ├── start_date (DATE, NULLABLE)
      │    ├── created_at (TIMESTAMPTZ)
      │    └── updated_at (TIMESTAMPTZ)
      │
      └──< predictions
           ├── id (UUID, PK)
           ├── user_id (UUID, FK -> users.id ON DELETE CASCADE, NULLABLE)
           ├── prediction_timestamp (TIMESTAMPTZ)
           │
           │   # Cycle Point & Calibrated Bounds
           ├── cycle_point (FLOAT)
           ├── cycle_lower (FLOAT)
           ├── cycle_upper (FLOAT)
           ├── cycle_width (FLOAT)
           ├── cycle_confidence_level (FLOAT)
           ├── cycle_maturity_tier (VARCHAR(32))
           │
           │   # Ovulation Point & Calibrated Bounds
           ├── ovulation_point (FLOAT)
           ├── ovulation_lower (FLOAT)
           ├── ovulation_upper (FLOAT)
           ├── ovulation_width (FLOAT)
           ├── ovulation_confidence_level (FLOAT)
           ├── ovulation_is_fallback (BOOLEAN)
           ├── ovulation_maturity_tier (VARCHAR(32))
           │
           │   # Joint Phase Region & 09C Coherence
           ├── joint_cycle_lower (FLOAT)
           ├── joint_cycle_upper (FLOAT)
           ├── joint_ovulation_lower (FLOAT)
           ├── joint_ovulation_upper (FLOAT)
           ├── joint_area (FLOAT)
           ├── joint_min_implied_luteal (FLOAT)
           ├── coherence_constraint_applied (BOOLEAN)
           ├── joint_confidence_level (FLOAT)
           │
           │   # Model Provenance
           ├── model_version (VARCHAR(128))
           ├── calibration_version (VARCHAR(128))
           ├── history_count (INT)
           ├── edo_history_count (INT)
           ├── is_cold_start (BOOLEAN)
           ├── disclaimer (TEXT)
           ├── metadata_json (JSONB, NULLABLE)
           └── created_at (TIMESTAMPTZ)
                │
                └──< prediction_feedback
                     ├── id (UUID, PK)
                     ├── prediction_id (UUID, FK -> predictions.id ON DELETE CASCADE)
                     ├── actual_cycle_id (UUID, FK -> cycles.id ON DELETE SET NULL, NULLABLE)
                     ├── feedback_timestamp (TIMESTAMPTZ)
                     ├── actual_cycle_length (FLOAT, NULLABLE)
                     ├── actual_ovulation_day (FLOAT, NULLABLE)
                     ├── cycle_length_error (FLOAT, NULLABLE)
                     ├── ovulation_day_error (FLOAT, NULLABLE)
                     ├── notes (TEXT, NULLABLE)
                     ├── metadata_json (JSONB, NULLABLE)
                     └── created_at (TIMESTAMPTZ)
```

---

## 3. Key Architectural Decisions

### 3.1 Structured Column Storage vs. Serialized JSON Blobs
Prediction outputs are stored in **dedicated, strongly-typed numeric columns** (`cycle_point`, `cycle_lower`, `ovulation_point`, `joint_area`, etc.) rather than purely inside a serialized JSON blob:
1. **Queryability & Performance**: Enables direct indexing, efficient filtering (e.g. finding predictions with `coherence_constraint_applied = True`), and SQL aggregations without JSON unpack overhead.
2. **Type Safety & Constraints**: Database-level numeric types enforce precision and reject invalid data structures.
3. **Auxiliary JSON Field**: An optional `metadata_json` column is retained solely for non-critical extensible metadata.

### 3.2 Retrospective Feedback without Automatic Online Recalibration
The `prediction_feedback` table persists actual observed outcomes to calculate prediction errors retrospectively.
* **Analytical Purpose**: Designed exclusively for longitudinal evaluation, cohort tracking, and diagnostic research.
* **No Online Learning / No Recalibration**: The system does **NOT** automatically update model weights or conformal quantiles upon receiving feedback. Automatic parameter updates risk catastrophic forgetting, validation leakage, and violation of the frozen research foundation established in Experiments 00–10.

### 3.3 Application-Level Data-Quality Constraints vs. Biological Claims
Database check constraints on the `cycles` table enforce:
* `14.0d <= cycle_length <= 70.0d`
* `ovulation_day >= 5.0d AND ovulation_day < cycle_length`
* `1.0d <= menses_length <= 15.0d`

**Explicit Scientific Distinction**:
These bounds are **application-level data-quality / input-validation constraints** designed to prevent corrupted, fragmented, or impossible user entries from entering the feature pipeline. They are **not** clinical diagnostic thresholds, medical normality boundaries, or biological truths.

---

## 4. Constraints & Indexes

| Table | Constraint / Index Name | Type | Definition / Columns |
| :--- | :--- | :---: | :--- |
| `cycles` | `uq_cycles_user_cycle_number` | Unique Constraint | `(user_id, cycle_number)` |
| `cycles` | `ix_cycles_user_cycle_number` | Index | `(user_id, cycle_number)` |
| `cycles` | `ck_cycles_cycle_length_bounds` | Check Constraint | `cycle_length >= 14.0 AND cycle_length <= 70.0` |
| `cycles` | `ck_cycles_ovulation_precedence` | Check Constraint | `ovulation_day IS NULL OR (ovulation_day >= 5.0 AND ovulation_day < cycle_length)` |
| `cycles` | `ck_cycles_menses_bounds` | Check Constraint | `menses_length IS NULL OR (menses_length >= 1.0 AND menses_length <= 15.0)` |
| `predictions` | `ix_predictions_user_created_at` | Index | `(user_id, created_at)` |
| `prediction_feedback` | `ix_prediction_feedback_prediction_id` | Index | `(prediction_id)` |
| `prediction_feedback` | `ix_prediction_feedback_actual_cycle_id` | Index | `(actual_cycle_id)` |

---

## 5. Migrations & Alembic Strategy

* **Alembic Environment**: Configured in [`alembic.ini`](file:///c:/Users/mansi/OneDrive/Desktop/luna/alembic.ini) and [`alembic/env.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/alembic/env.py).
* **Dynamic Connection**: `env.py` dynamically resolves the database connection string from environment variables (`DATABASE_URL`), ensuring seamless switching between local development, staging, and automated test databases.
* **Initial Migration**: [`alembic/versions/001_initial_schema.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/alembic/versions/001_initial_schema.py) provides reproducible forward (`upgrade()`) and backward (`downgrade()`) schema transitions.

---

## 6. Testing Strategy

Database tests in [`backend/tests/test_database.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/backend/tests/test_database.py) execute directly against an isolated PostgreSQL test database (`luna_test`):
1. **User Insertion**: Validates UUID primary key generation and timestamp assignment.
2. **Cycle Insertion**: Confirms field mapping and foreign key assignment.
3. **Uniqueness Enforcement**: Confirms composite `(user_id, cycle_number)` raises `IntegrityError` on duplicates.
4. **Prediction Persistence**: Confirms all structured prediction columns and user relationships store correctly.
5. **Provenance Tracking**: Verifies queryability of predictions via `model_version`, `is_cold_start`, and metadata.
6. **Prediction Feedback**: Confirms linking predictions with actual cycle outcomes and computing error residuals.
7. **Cascade Deletions**: Verifies deleting a user cascades through cycles, predictions, and prediction feedback.
8. **Alembic Schema Audit**: Uses `sqlalchemy.inspect` to verify table presence, column definitions, and constraint creation.

---

## 7. Scope & Phase Boundary

In accordance with Backend Phase 2 milestones:
* **No Authentication**: The `users` table contains zero password hashes, salt values, JWT claims, or session tokens.
* **Disconnected Prediction API**: The `POST /api/v1/predictions` endpoint remains stateless in Phase 2 and is not yet wired to auto-persist prediction records.
* **Frontend Isolation**: React frontend components remain untouched.
