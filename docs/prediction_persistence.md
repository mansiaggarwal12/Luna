# LUNA Prediction & Cycle Persistence Architecture

## 1. Overview & Objectives

LUNA Backend Phase 3 connects the application layers established across previous phases:

```
HTTP Client
    │
    ▼
FastAPI Routing & Schema Validation (backend.app.api)
    │
    ▼
PostgreSQL Relational Layer (backend.app.db)
    │
    ▼
Historical Cycle Chronological Retrieval (ORDER BY cycle_number ASC)
    │
    ▼
Frozen ML Inference Engine (ml.inference.generate_prediction)
    │
    ▼
Structured Prediction Record Persistence & Transaction Commit
    │
    ▼
HTTP 200 / 201 Response
```

Phase 3 introduces end-to-end cycle logging, chronological retrieval, and automatic persistence of generated prediction intervals and point estimates into PostgreSQL.

---

## 2. Development User Identity Boundary

> [!IMPORTANT]
> **Authentication and authorization are NOT implemented in Phase 3.**
> The current `user_id` mechanism is an explicit development and testing integration boundary. Client requests supply `user_id` directly to associate records with an identity in PostgreSQL. This must NOT be treated as production authentication or authorization. Dedicated user authentication (passwords, JWT tokens, secure session management) is scheduled for a subsequent milestone.

---

## 3. Endpoints & API Contracts

### 3.1 Cycle Observation Endpoints

#### `POST /api/v1/cycles`
Persists a single completed historical cycle observation for a user.

* **Request Payload (`CycleCreateRequest`)**:
  ```json
  {
    "user_id": "38cc2635-5e95-4a6b-871f-f102f865cf2e",
    "cycle_number": 1,
    "cycle_length": 28.0,
    "ovulation_day": 14.0,
    "menses_length": 5.0,
    "start_date": "2026-01-01"
  }
  ```
* **Validation & Data-Quality Constraints**:
  - `cycle_number > 0`.
  - Application-level cycle length bounds: $14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$ (engineering data-quality rule, not clinical diagnostic threshold).
  - Ovulation precedence: $\text{ovulation\_day} \ge 5.0\text{d}$ and $\text{ovulation\_day} < \text{cycle\_length}$.
  - Menses bounds: $1.0\text{d} \le \text{menses\_length} \le 15.0\text{d}$.
* **Error Behaviors**:
  - `HTTP 404 Not Found`: If `user_id` does not exist in PostgreSQL.
  - `HTTP 409 Conflict`: If `(user_id, cycle_number)` already exists for that user.
  - `HTTP 422 Unprocessable Content`: If values violate application data-quality constraints.
* **Response**: `HTTP 201 Created` returning `CycleResponse`.

#### `GET /api/v1/cycles/{user_id}`
Retrieves all completed cycles for a user in **strict chronological order** (`ORDER BY cycle_number ASC`).

---

### 3.2 Prediction Generation & Persistence Endpoints

#### `POST /api/v1/predictions`
Generates next-cycle predictions and persists the structured result in PostgreSQL.

* **Request Payload (`PredictionRequest`)**:
  ```json
  {
    "user_id": "38cc2635-5e95-4a6b-871f-f102f865cf2e",
    "confidence_level": 0.90
  }
  ```
* **Execution Flow**:
  1. Retrieve user's stored completed cycles from PostgreSQL: `WHERE user_id = :user_id ORDER BY cycle_number ASC`.
  2. Convert DB `Cycle` entities to frozen `ml.schemas.UserCycleHistory`.
  3. Execute `ml.inference.generate_prediction(history, confidence_level)`.
  4. Instantiate SQLAlchemy `Prediction` entity with all point estimates, conformal interval bounds, joint region metrics, and model provenance.
  5. Commit transaction atomically and return `PredictionResponse` with persisted `id`.
* **Stateless Backward Compatibility**:
  If `user_id` is omitted and explicit `cycles: [...]` are provided, runs stateless in-memory prediction without persistence (preserving Phase 1 behavior).

#### `GET /api/v1/predictions/{user_id}`
Retrieves a user's historical predictions ordered newest first (`ORDER BY created_at DESC`).

#### `GET /api/v1/predictions/{user_id}/{prediction_id}`
Retrieves a single persisted prediction record by ID.
* **Ownership Scoping**: Queries `WHERE id = :prediction_id AND user_id = :user_id`. Returns `HTTP 404 Not Found` if the record does not exist or belongs to another user, strictly preventing cross-user data leakage.
* **Historical Immutability**: Returns the stored record directly from PostgreSQL; **never recalculates inference**.

---

## 4. Temporal Safety & Provenance

### 4.1 Temporal Semantics
* **Request-Time Historical Cycles**: The current prediction endpoint retrieves completed cycle observations available to the user at prediction-request time (`WHERE user_id = :user_id`) and orders them strictly by `cycle_number ASC` before inference.
* **No Arbitrary "As-Of" Cutoff**: The current implementation does not provide an explicit historical as-of cutoff parameter for reconstructing predictions at an arbitrary earlier point in time. All completed cycle observations recorded prior to the request are consumed.
* **Leakage Prevention**: Future cycle outcomes, uncompleted cycles, or post-prediction feedback cannot leak into feature extraction because queries strictly filter for recorded completed cycles.

### 4.2 Provenance & Application Release Versioning
* **Application / Service Version**: `v1.0.0` represents the application release and inference-engine service version, recorded under `metadata_json["application_version"]`. It is NOT a newly trained ML model.
* **Underlying Frozen Research Provenance**: Preserved immutably using the exact frozen artifact identifiers established across Experiments 00–10:
  - Cycle-length point predictor: `luna-cycle-04BA`
  - Cycle-length conformal calibration: `luna-cycle-conformal-05B`
  - Ovulation point predictor: `luna-edo-histmean-06`
  - Ovulation conformal calibration: `luna-edo-conformal-07B`
  - Joint conformal calibration: `luna-joint-conformal-09B`
  - Phase-coherence constraint: `luna-coherence-constrained-09C`

### 4.3 Input Cycle Linkage & Audit Feature Snapshot
* **Input Linkage**: Persisted predictions store an immutable ordered list of input cycle UUIDs in `metadata_json["input_cycle_ids"]` along with `input_cycles_count`. Cycle ordering preserves the chronological order (`cycle_index`). Deleting an input cycle from the database does not corrupt or invalidate historical prediction records.
* **Audit Feature Snapshot**: Persisted `metadata_json["feature_snapshot"]` captures `history_count`, `edo_history_count`, `maturity_tier`, and `is_cold_start`. This is a partial audit summary representation derived directly from frozen ML inference, not a second feature-engineering implementation or a claim of full feature-vector reconstruction.

---

## 5. Coverage Level & Calibration Semantics

* **Confidence Level**: The parameter `0.90` (or `0.80`, `0.95`) represents the nominal confidence level requested and associated with the frozen calibrated interval.
* **Empirical Validation Boundary**: Evaluated empirically for marginal coverage under the participant-grouped cross-validation framework across Experiments 05, 07, 09, and 10.
* **No Individual or Future Guarantee**: Conformal calibration results establish empirical marginal coverage across the validation cohort; they do NOT constitute a mathematical, individual, clinical, or future-user coverage guarantee.

---

## 6. Transaction Safety & Error Handling

All prediction persistence operations follow strict atomic transactional semantics:
1. **Inference Failure**: If input observations violate domain constraints during inference, zero `Prediction` rows are created, and an `HTTP 422` response is returned.
2. **Database Failure**: If database insertion or commit fails, `db.rollback()` is executed immediately, leaving no orphaned or corrupted rows, and an `HTTP 500` error is returned without leaking internal database internals.

---

## 7. Health-Safety Boundaries

LUNA predictions are statistical estimates for personal cycle tracking:
* **No Diagnostic Claims**: Does not diagnose polycystic ovary syndrome, luteal phase defects, or oligomenorrhea.
* **No Contraception Guidance**: Predictions must never be used for contraception avoidance or family planning.
* **No Fertile Window Guarantee**: Estimated ovulation day represents statistical uncertainty under urinary monitor conventions, not confirmed biological ovulation.
* **No Individual Guarantee**: Calibrated prediction intervals represent empirical marginal coverage under participant-grouped cross-validation; they do not constitute individual or unconditional future-cycle coverage guarantees.
