# LUNA Backend API Documentation

## 1. Overview & Architecture

The LUNA Backend Phase 1 provides the production FastAPI web service exposing the frozen LUNA menstrual-cycle prediction engine. It acts as a clean, stateless HTTP layer between external clients (e.g., web frontend, mobile applications) and the validated ML inference pipeline.

```
HTTP Request
    │
    ▼
FastAPI Routing & CORS Middleware (backend.app.main)
    │
    ▼
Request Schema Validation (backend.app.schemas.predictions.PredictionRequest)
    │
    ▼
Prediction Service Layer (backend.app.services.prediction_service)
    │
    ▼
Frozen ML Inference API (ml.inference.generate_prediction)
    │
    ▼
Structured Response Serialization (backend.app.schemas.predictions.PredictionResponse)
    │
    ▼
HTTP 200 Response
```

### Key Architectural Principles
* **Stateless & Dependency-Light**: No database queries, background tasks, or caching layers are executed during inference.
* **ML Isolation**: The backend contains zero ML equations, zero calibration logic, and zero parameter adjustments. All predictions are generated exclusively by the frozen `ml.inference` package.
* **Strict Backward-Looking Isolation**: Only completed historical cycles strictly preceding the target cycle are accepted.

---

## 2. API Endpoints

### 2.1 Health Check

* **Route**: `GET /health`
* **Purpose**: Application liveness verification. Does not run ML inference.
* **Response Status**: `200 OK`
* **Response Body**:
  ```json
  {
    "status": "ok"
  }
  ```

---

### 2.2 Prediction Generation

* **Route**: `POST /api/v1/predictions`
* **Purpose**: Generates next-cycle length, estimated ovulation day (EDO), and joint phase prediction region from completed user cycles.
* **Response Status**: `200 OK` (or `422 Unprocessable Content` on validation failure)

#### Request Schema (`PredictionRequest`)

| Field | Type | Required | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `cycles` | `List[CycleInput]` | No | `[]` | Chronological list of completed past cycles. An empty list denotes cold start ($n=0$). |
| `confidence_level` | `float` | No | `0.90` | Nominal coverage level. Restricted strictly to `[0.80, 0.90, 0.95]`. |

Each `CycleInput` object accepts:

| Field | Type | Required | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `cycle_number` | `int` | Yes | - | Sequential 1-based index of the cycle. Must be monotonically increasing without duplicates. |
| `cycle_length` | `float` | Yes | - | Total duration of completed cycle in days ($14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$). |
| `ovulation_day` | `float` | No | `null` | Monitor-estimated day of ovulation in days from cycle onset ($\ge 5.0\text{d}$ and $< \text{cycle\_length}$). |
| `menses_length` | `float` | No | `null` | Duration of menses bleeding in days ($1.0\text{d} \le \text{menses\_length} \le 15.0\text{d}$). |
| `start_date` | `str` | No | `null` | Optional ISO date string (`YYYY-MM-DD`) for cycle onset. |

#### Example Request Body
```json
{
  "cycles": [
    {
      "cycle_number": 1,
      "cycle_length": 28.0,
      "ovulation_day": 14.0,
      "menses_length": 5.0,
      "start_date": "2026-01-01"
    },
    {
      "cycle_number": 2,
      "cycle_length": 29.0,
      "ovulation_day": 15.0,
      "menses_length": 5.0,
      "start_date": "2026-01-29"
    },
    {
      "cycle_number": 3,
      "cycle_length": 30.0,
      "ovulation_day": 16.0,
      "menses_length": 6.0,
      "start_date": "2026-02-27"
    },
    {
      "cycle_number": 4,
      "cycle_length": 28.0,
      "ovulation_day": 14.0,
      "menses_length": 5.0,
      "start_date": "2026-03-29"
    },
    {
      "cycle_number": 5,
      "cycle_length": 29.0,
      "ovulation_day": 15.0,
      "menses_length": 5.0,
      "start_date": "2026-04-26"
    }
  ],
  "confidence_level": 0.90
}
```

#### Example Response Body (`PredictionResponse`)
```json
{
  "cycle_length": {
    "point": 28.8705,
    "lower": 24.3646,
    "upper": 29.3764,
    "width": 9.0118,
    "confidence_level": 0.9,
    "maturity_tier": "t>=4",
    "model_version": "luna-cycle-04BA",
    "calibration_version": "luna-cycle-conformal-05B"
  },
  "ovulation_day": {
    "point": 14.8,
    "lower": 10.9473,
    "upper": 18.6527,
    "width": 7.7054,
    "confidence_level": 0.9,
    "is_fallback": false,
    "maturity_tier": "t>=4",
    "model_version": "luna-edo-histmean-06",
    "calibration_version": "luna-edo-conformal-07B"
  },
  "joint_prediction": {
    "cycle_lower": 23.4175,
    "cycle_upper": 34.3235,
    "ovulation_lower": 10.039,
    "ovulation_upper": 19.561,
    "area": 103.8447,
    "min_implied_luteal": 3.8565,
    "coherence_constraint_applied": false,
    "confidence_level": 0.9,
    "model_version": "luna-joint-conformal-09B",
    "calibration_version": "luna-coherence-constrained-09C"
  },
  "metadata": {
    "model_version": "luna-cycle-04BA+luna-edo-histmean-06",
    "calibration_version": "luna-cycle-conformal-05B+luna-edo-conformal-07B+luna-coherence-constrained-09C",
    "prediction_timestamp": "2026-09-20T11:58:30.000000+00:00",
    "maturity_level": "t>=4",
    "history_count": 5,
    "edo_history_count": 5,
    "is_cold_start": false,
    "disclaimer": "Statistical prediction interval for personal tracking information only. Not intended for diagnostic use, pregnancy prediction, or contraception."
  }
}
```

---

## 3. Input Validation & Error Handling

### 3.1 Application-Level Data-Quality Constraints
The inference layer applies application-level input validation constraints to reject malformed or unsupported observations. These bounds are engineering/data-quality rules and are not clinical diagnostic thresholds or claims about biological normality:
* **Cycle length bound**: Must satisfy $14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$.
* **Ovulation precedence**: `ovulation_day` must be strictly less than `cycle_length`.
* **Cycle-to-ovulation separation**: The $\ge 1.0$-day cycle-to-ovulation separation is an application-level consistency constraint aligned with the frozen 09C prediction-region post-processing rule. It is not presented as a clinically validated biological threshold.
* **Sequential ordering & duplicate rejection**: Historical cycles must be strictly sorted in ascending order of `cycle_number` with zero duplicate cycle numbers.

### 3.2 Error Responses
* **HTTP 422 Unprocessable Content**:
  - Returned when Pydantic encounters schema invalidity (e.g. `confidence_level` is `0.85` instead of `0.80`, `0.90`, or `0.95`).
  - Returned when domain validation rules in `ml.validation.ValidationError` trigger (e.g. duplicate cycle numbers, cycle length < 14d).
  - Format: `{"detail": "<clear descriptive validation error message>"}`
* **HTTP 500 Internal Server Error**:
  - Returned on unexpected exceptions. Logs the exception internally and returns `{"detail": "Internal prediction service error."}` without leaking stack traces or internal filesystem paths.

---

## 4. CORS & Environment Configuration

CORS middleware is configured via [`backend/app/config.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/backend/app/config.py):
* **Allowed Origins**: Configured via the `LUNA_ALLOWED_ORIGINS` environment variable. Defaults to `["http://localhost:5173", "http://127.0.0.1:5173"]` (matching standard local Vite frontend development).
* `allow_origins=["*"]` is strictly avoided.

---

## 5. Health-Safety Boundaries & Explicit Non-Claims

The LUNA prediction backend provides statistical point and interval estimates for informational personal cycle tracking only:
1. **No Medical Diagnosis**: The API does not diagnose luteal phase defect, polycystic ovary syndrome, anovulation, or any medical condition.
2. **No Contraception Guidance**: Predictions and prediction intervals must never be used for natural family planning, fertile window contraception avoidance, or pregnancy prevention.
3. **No Fertile Window Guarantee**: Estimated ovulation day represents statistical uncertainty under the Marquette urinary monitor dataset convention, not ultrasound-confirmed biological ovulation.
4. **No Individual Certainty**: Calibrated prediction intervals represent empirical marginal coverage under participant-grouped cross-validation; they do not constitute individual or unconditional future-cycle coverage guarantees.

---

## 6. What is Not Yet Implemented (Phase Boundary)

In accordance with Phase 1 constraints:
* **PostgreSQL / Database Persistence**: No database connection, ORM models, or storage exist. Predictions are computed purely in memory.
* **Authentication & Authorization**: No user registration, login, JWT tokens, or API keys are implemented yet.
* **Frontend Integration**: React frontend integration will be conducted in a subsequent milestone.
