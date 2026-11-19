# LUNA Project Changelog

All notable changes, milestones, and empirical experiments for the LUNA Menstrual Cycle Prediction project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [Unreleased] - Next Steps
### Planned
- Time-varying dynamic conformal calibration incorporating daily mid-cycle monitor readings to mitigate tail undercoverage on delayed cycles.
- Multi-dimensional non-rectangular conformal sets for physiological joint boundary conditioning.
### Enacted
- **Project Documentation & Architecture Specifications (Phase 13D)** (`docs/`, `README.md`):
  - Created root `README.md` documenting project purpose, architecture, stack, setup, testing, API, and non-clinical limitations.
  - Authored `docs/architecture.md` detailing frontend, backend, database models, auth flows, prediction pipelines, and Docker topology with Mermaid diagrams.
  - Authored `docs/ml_methodology.md` capturing research Experiments 00–10, empirical-Bayes shrinkage, conformal prediction, phase coherence, and subgroup error stratification.
  - Authored `docs/setup.md` providing step-by-step Windows PowerShell and Docker setup, migrations, and test database isolation guidelines.
  - Updated master changelog with complete chronological project milestones.
- **Independent Git Repository Initialization (Phase 13C)** (`.git/`):
  - Initialized independent Git repository directly at `C:\Users\mansi\OneDrive\Desktop\luna`, decoupling LUNA from the uncommitted parent repository at `C:\Users\mansi`.
  - Verified `git rev-parse --show-toplevel` resolves strictly to the LUNA project root.
  - Verified `git status` displays only valid project source files as untracked while completely excluding all protected files (`.env`, `.venv`, `node_modules`, datasets, scratch).
- **Repository Protection Setup (Phase 13B)** (`.gitignore`, `.dockerignore`, `frontend/.dockerignore`, `.gitattributes`):
  - Created root `.gitignore` protecting secrets (`.env`, `.env.*` with `!.env.example` allowlist), `.venv/`, `node_modules/`, `data/`, SPSS datasets (`*.sav`), `scratch/`, logs, and OS files.
  - Created root `.dockerignore` and `frontend/.dockerignore` protecting build contexts from secret leakage, local virtual environments, and host dependency directories.
  - Created `.gitattributes` enforcing consistent LF line endings on Linux/Docker/source files and CRLF on Windows scripts without mutating binary files.
  - Validated all rules via `git check-ignore -v`.
- **Repository and Git Audit (Phase 13A)**:
  - Conducted read-only audit of host repository structure, identifying Git resolution to `C:\Users\mansi` and absence of independent `.git/` or root `.gitignore`.
  - Audited sensitive credential risks and cataloged missing project documentation.
- **PostgreSQL Connection ResourceWarning Remediation**:
  - Identified root cause of `ResourceWarning: psycopg.Connection object was deleted while still open`: test fixtures in `backend/tests/` created duplicate engines where `cls.SessionFactory` bound to a separate un-disposed engine pool.
  - Unified engine reference across all 7 test fixtures (`cls.engine = cls.SessionFactory.kw["bind"]`) and added safe pool disposal in `tearDownClass`.
  - Validated that all 99 backend integration tests pass with zero warnings, zero failures, and zero leaks.
- **Isolated Test Database Preparation & Safety Verification (Phase 12B)**:
  - Audited Docker Desktop and PostgreSQL port 5432 status, verified persistent named volume (`luna_pg_data`).
  - Confirmed development database `luna_db` remained 100% untouched while `luna_test` was prepared for integration testing.
- **Backend Test Database Isolation Hardening (Phase 12A)** (`backend/tests/`):
  - Created `backend/tests/db_guard.py` with `validate_test_database_url` and `truncate_test_tables`, enforcing that tests can only execute against `luna_test` and aborting before any SQL execution if targeting `luna_db`.
  - Added unit test suite `backend/tests/test_db_guard.py` (9 tests) verifying guard invariants.
  - Remediated `test_security.py` and `test_observability.py` to override `app.dependency_overrides[get_db]` and clean up in `tearDown()`.
- **Safe Backend Verification Audit (Phase 11)**:
  - Audited all 9 backend test files for database mutation risks and isolated test database dependencies.
- **Frontend Multi-Page Redesign**:
  - Refactored frontend from a single-page long dashboard into a responsive multi-page application shell with a persistent top navigation bar (`/`, `/cycles`, `/predict`, `/feedback`, `/evaluation`).
- **Production Hardening, Observability & Deployment Readiness (Phase 10)** (`backend/`, `frontend/`, `alembic/`, `docs/`): Hardened application infrastructure, observability, error handling, and deployment configuration:
  - Configuration hardening: environment separation (`APP_ENV` / `ENVIRONMENT`), startup secret validation failing fast in production if `JWT_SECRET_KEY` is default or shorter than 32 characters, and prohibition of wildcard CORS origins.
  - Observability & correlation: `RequestIdMiddleware` generating/propagating `X-Request-ID` across all requests, responses, and error handlers; structured operational logging with automatic sensitive data redaction filter.
  - Health & readiness probes: preserved liveness probe `GET /health` (`{"status": "ok"}`), added database readiness probe `GET /health/ready` and `GET /ready` executing fast `SELECT 1` queries (200 on success, 503 on failure without credential leakage).
  - Error handling: generic HTTP 500 handler masking stack traces and internal errors in responses while providing request correlation tokens; all custom exception handlers echoing `X-Request-ID`.
  - Database optimization: Alembic migration `003_prediction_timestamp_idx` adding composite index on `predictions(user_id, prediction_timestamp)`; connection pooling configured with `pool_pre_ping=True` and 30-minute recycling.
  - Frontend resilience: application-level React `ErrorBoundary` displaying accessible recovery UI without exposing technical stack traces; client-side request timeout handling (15s abort controller); explicit suppression of mutation retries (`mutations: { retry: false }`) in TanStack Query.
  - Containerization: multi-stage production `Dockerfile` (FastAPI + Uvicorn non-reload), `frontend/Dockerfile` (Node.js build + Nginx Alpine SPA server), and `docker-compose.yml` with PostgreSQL healthcheck and persistent volume storage.
  - Test suites: added `backend/tests/test_observability.py` (9 tests), `backend/tests/test_security.py` (8 tests), and `frontend/src/test/error_boundary.test.tsx` (2 tests). Full backend suite expanded to 101/101 tests passing; frontend suite expanded to 88/88 tests passing.
  - Operations manual: created [docs/production_readiness.md](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/production_readiness.md) with configuration, security, database backup/recovery, and deployment documentation.
  - Frozen ML integrity: zero modifications to `ml/`, frozen parameters, or Experiments 00–10; Experiment 11 remains NOT STARTED.
- **Signed Error Convention Audit & Phase 9 Freeze (Phase 9.1)** (`backend/app/`, `frontend/src/`, `docs/`): Audited signed-error calculation semantics across Phase 8 feedback, Phase 9 aggregation, frontend display, and documentation:
  - Verified backend source of truth: `EvaluationService` and Phase 8 `feedback_service` consistently compute $\text{error} = \text{actual} - \text{predicted}$ ($\text{positive} \rightarrow \text{observed higher than predicted}$, $\text{negative} \rightarrow \text{observed lower than predicted}$). Implementation was confirmed already correct.
  - Corrected documentation formula typo in `docs/evaluation_dashboard.md` from $\hat{y} - y$ to $y - \hat{y}$.
  - Added explanatory convention text to the frontend evaluation dashboard: *"Positive values indicate that observed values were, on average, higher than predicted values. Negative values indicate the opposite."*
  - Replaced residual "Accuracy" section headers in UI with neutral "Metrics" terminology.
  - Verified simple known examples ($28 \rightarrow 30 \implies +2$, $30 \rightarrow 28 \implies -2$) against live PostgreSQL.
  - Added dedicated regression tests: backend suite expanded to 84/84 tests; frontend suite expanded to 86/86 tests.
- **Evaluation & Performance Dashboard (Phase 9)** (`backend/app/`, `frontend/src/`): Implemented read-only statistical evaluation dashboard:
  - Evaluation aggregation service (`backend/app/services/evaluation_service.py`) computing server-side metrics: Cycle MAE, RMSE, signed bias, median absolute error, empirical interval coverage, mean interval width, and corresponding ovulation metrics (excluding missing ovulation records without dropping cycle evaluations).
  - Empirical coverage grouped by nominal confidence level (0.80, 0.90, 0.95) and history maturity strata (`cold_start`, `t=1`, `t=2`, `t=3`, `t>=4`) with small-sample caution indicators ($n < 3$).
  - REST endpoint `GET /api/v1/evaluation/{user_id}` enforcing Bearer authentication and strict cross-user rejection (`HTTP 403 Forbidden`).
  - Read-only guarantee: zero calls to ML inference, zero database mutations, zero dynamic recalibration or retraining.
  - Interactive React dashboard with accessible SVG Prediction vs Actual scatter plot and Error Distribution histogram.
  - Strict neutral non-clinical terminology and prominent educational/clinical disclaimer.
  - 7 backend integration tests (`backend/tests/test_evaluation.py`) and 12 frontend component/integration tests (`frontend/src/test/evaluation.test.tsx`) passing 100%. Total backend suite: 83/83, total frontend suite: 85/85.
- **Prediction Feedback & Actual Outcome Tracking (Phase 8)** (`backend/app/`, `frontend/src/`): Implemented post-prediction feedback loop linking historical predictions to observed cycle outcomes:
  - Persistent feedback storage (`backend/app/db/models/prediction_feedback.py`) and schema validation (`backend/app/schemas/feedback.py`).
  - Service layer computing retrospective cycle and ovulation errors without modifying frozen ML models.
  - Endpoints `POST /api/v1/predictions/{prediction_id}/feedback` and `GET /api/v1/predictions/{prediction_id}/feedback`.
  - Frontend feedback recording modal and outcome display integrated into cycle history.
- **Prediction Generation & Results Display (Phase 7)** (`frontend/src/`): Connected frontend to backend prediction generation:
  - Cycle requirement validation and confidence level selection (`80%`, `90%`, `95%`).
  - Prediction results card rendering point estimates, conformal prediction intervals, joint regions, and maturity badges.
- **Cycle Entry & History (Phase 6)** (`frontend/src/`): Implemented cycle logging and chronological history table:
  - Form validation for cycle lengths ($14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$) and start dates.
  - Chronological cycle history table with summary statistics.
- **React Foundation & Authentication Flow (Phase 5)** (`frontend/src/`): Initialized React 19 + TypeScript frontend with Vite:
  - Client state management, token persistence, and authenticated Axios interceptor.
  - Registration, Login, and responsive App Shell with dark theme.
- **Authentication & Authorization (Phase 4)** (`backend/app/`): Built production JWT bearer authentication and horizontal authorization boundary:
  - Extended `User` model with `email` (unique, indexed) and `password_hash` via Alembic migration `002_add_auth_fields_to_users`.
  - Implemented secure password hashing and constant-time verification using `bcrypt`.
  - Implemented signed access token issuance and decoding using PyJWT with HMAC-SHA256 (`HS256`).
  - Created authentication endpoints: `POST /api/v1/auth/register` (201 Created with duplicate 409 rejection), `POST /api/v1/auth/login` (200 OK with generic error preventing account enumeration), and `GET /api/v1/auth/me` (200 OK).
  - Implemented `get_current_user` FastAPI dependency validating Bearer tokens, signature, expiration, and database user presence (401 Unauthorized for invalid/expired tokens).
  - Protected cycle logging (`POST /api/v1/cycles`, `GET /api/v1/cycles/{user_id}`) and prediction retrieval (`GET /api/v1/predictions/{user_id}`, `GET /api/v1/predictions/{user_id}/{prediction_id}`) against cross-user access, strictly rejecting cross-user requests with `HTTP 403 Forbidden`.
  - Secured prediction generation (`POST /api/v1/predictions`) to enforce authenticated persistence under `current_user.id`, rejecting client spoofing with `HTTP 403 Forbidden` while preserving backward-compatible stateless in-memory execution without persistence.
  - 13 integration tests in `backend/tests/test_auth.py` passing 100% (total suite: 65/65).
  - Zero modifications to frozen ML research or ML inference layer.
- **Cycle & Prediction Persistence (Phase 3)** (`backend/app/`): Implemented cycle observation logging, chronological retrieval, and transactional prediction persistence:
  - Cycle endpoints (`POST /api/v1/cycles`, `GET /api/v1/cycles/{user_id}`) enforcing duplicate rejection (`HTTP 409`) and application data-quality constraints ($14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$).
  - Database-backed prediction generation (`POST /api/v1/predictions`) retrieving stored historical cycles strictly ordered by `cycle_number ASC`, executing frozen ML inference, and persisting structured prediction records.
  - Prediction history and single-record retrieval (`GET /api/v1/predictions/{user_id}`, `GET /api/v1/predictions/{user_id}/{prediction_id}`) with strict ownership scoping to prevent cross-user data leakage and returning persisted values without re-running inference.
  - Transaction safety: failed inference creates zero prediction rows; persistence failure executes rollback.
  - Audit & Governance Pass:
    - Corrected coverage semantics: clarified that 0.90 represents the nominal calibration confidence level evaluated under participant-grouped cross-validation, not an individual, clinical, or future-user coverage guarantee.
    - Audited temporal semantics: confirmed that the endpoint uses completed cycles available at prediction-request time and does not support arbitrary historical "as-of" reconstruction.
    - Audited provenance: verified that `v1.0.0` represents application engine release versioning, while underlying frozen research model and calibration identifiers (`luna-cycle-04BA`, `luna-cycle-conformal-05B`, `luna-edo-histmean-06`, `luna-edo-conformal-07B`, `luna-joint-conformal-09B`, `luna-coherence-constrained-09C`) are preserved immutably.
    - Audited feature snapshot: confirmed that `metadata_json["feature_snapshot"]` is a partial audit summary representation derived from ML inference, not a second feature-engineering pipeline.
    - Audited input linkage: verified input cycle ID list in `metadata_json["input_cycle_ids"]` matches chronological completed cycles used.
  - 23 integration tests in `backend/tests/test_persistence.py` passing 100% (total suite: 52/52).
  - Zero modifications to frozen research or ML inference layer.
- **PostgreSQL Database Foundation & Persistence Architecture (Phase 2)** (`backend/app/db/`): Built production relational persistence layer with modern SQLAlchemy 2.x declarative models and Alembic migrations:
  - Models: `User` (UUID identity without auth/passwords), `Cycle` (with application-level data-quality check constraints and composite uniqueness), `Prediction` (structured numeric column persistence for points, intervals, and provenance), and `PredictionFeedback` (retrospective actual-outcome tracking without automatic recalibration).
  - Lazy connection engine with connection pooling (`backend/app/db/database.py`).
  - Full Alembic migration suite (`alembic/versions/001_initial_schema.py`) verified through upgrade, downgrade, and re-upgrade cycles.
  - 8 integration tests against PostgreSQL (`backend/tests/test_database.py`) passing 100%.
  - Zero modifications to frozen ML research layer or Phase 1 API behavior.
- **FastAPI Backend Integration (Phase 1)** (`backend/app/`): Built production REST API exposing the frozen LUNA ML inference layer:
  - Application entry point (`backend/app/main.py`) with environment-driven CORS configuration (`backend/app/config.py`).
  - Health check endpoint: `GET /health` returning service liveness status.
  - Prediction endpoint: `POST /api/v1/predictions` delegating to `prediction_service.py` and `ml.inference.generate_prediction`.
  - Pydantic v2 schemas (`backend/app/schemas/predictions.py`) enforcing completed historical cycle records and restricting confidence levels to frozen supported quantiles (`[0.80, 0.90, 0.95]`).
  - Controlled error translation mapping `ml.validation.ValidationError` to HTTP 422 and unhandled exceptions to HTTP 500 without stack leakage.
  - 10 integration tests in `backend/tests/test_predictions.py` passing 100%.
  - Zero modifications to frozen research or ML inference layer.
- **Production ML Inference Layer (`ml/inference.py`)**: Operationalized frozen Experiments 00–10 into clean, testable prediction interface:
  - Consumes static frozen parameters (`ml/artifacts/frozen_inference_parameters.json`) without runtime training.
  - Cycle point prediction: Experiment 04B-A history-adaptive shrinkage ($k=0.94$).
  - Cycle uncertainty: Experiment 05B maturity-conditional split conformal prediction.
  - EDO point prediction: Experiment 06 historical mean with population fallback ($\mu_e = 15.8711$d).
  - EDO uncertainty: Experiment 07B maturity-conditional split conformal prediction.
  - Joint region: Experiment 09B max-normalized joint conformal bounds with Experiment 09C coherence-constrained clipping ($c - e \ge 1.0$d).
  - Defensive validation (`ml/validation.py`) and temporal feature extraction (`ml/feature_engineering.py`).
  - 11 unit tests in `ml/tests/test_inference.py` passing 100%.
- **Error Stratification & Subgroup Diagnosis**: Completed Experiment 10, establishing that near-nominal aggregate coverage (90%) hides severe conditional undercoverage on long cycles ($\ge 33$d: 64.76%) and delayed ovulation ($\ge 18$d: 80.65%).

---

## [Experiment 10] - 2026-09-20
### Added
- **Calibration Stress Testing and Error Stratification** (`scripts/run_calibration_stress_10.py`):
  - Experiment 10A: Cycle length point-prediction error stratification (maturity, cycle duration, error magnitude).
  - Experiment 10B: EDO point-prediction error stratification (maturity, timing strata, $\pm 1$d and $\pm 2$d accuracy).
  - Experiment 10C: Calibration stress testing across 80%, 90%, 95% nominal levels for 05B, 07B, 09A, 09B, 09C.
  - Experiment 10D: Width vs. absolute error correlation analysis (Pearson & Spearman) and quartile breakdown.
  - Experiment 10E: Joint-region stress testing (simultaneous coverage, area, $L_{\min} \le 0$, $L_{\min} < 1$).
  - Experiment 10F: Error directionality analysis (% over-predicted, % under-predicted, signed error).
  - Main results table saved to `experiments/calibration_stress_10_results.csv` (24 rows).
  - Stratification table saved to `experiments/calibration_stress_10_stratification.csv` (165 rows).
  - Diagnostics table saved to `experiments/calibration_stress_10_diagnostics.csv` (28 rows).
  - 6 publication figures generated in `experiments/figures/calibration_stress_10_*.png`.
  - Comprehensive documentation created at `docs/calibration_stress_10.md`.
### Results
- **Cohort Distinction**: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics.
- **Mature & Typical Strata (PASS)**: Robust point accuracy and well-calibrated coverage for mature users ($t \ge 4$: Cycle MAE 2.00d, EDO MAE 1.76d, 91.68% joint coverage) and typical cycles ($26-32$d: Cycle MAE 1.51d, 94.77% joint coverage).
- **Substantial Conditional Under-Coverage (LIMITATION)**: The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles:
  - Long cycles ($\ge 33$d, N=210): Joint coverage drops to **64.76%** (-25.24% gap), with 92.86% under-prediction bias (-4.05d signed error) and 4.19d MAE.
  - Delayed ovulation ($\ge 18$d, N=372): Joint coverage drops to **80.65%** (-9.35% gap), with 65.32% under-prediction bias (-1.41d signed error) and 2.53d MAE.
  - Cold-start joint calibration ($t=1$, N=133): Covers at **77.44%** (-12.56% gap) under global joint calibration (09B/09C), with Cycle MAE = 2.53d and EDO MAE = 2.46d.
- **Uncoupling of Uncertainty from Error (LIMITATION)**: Conformal interval widths exhibit virtually zero linear correlation with absolute error ($r = 0.0127$ for Cycle Length, $r = 0.0866$ for EDO, and $r = -0.0635$ for joint region area vs combined error).
- **Directional Bias (DESCRIPTIVE)**: The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers: short cycles are 100% over-predicted (+2.90d shift), while long cycles are 92.86% under-predicted (-4.05d shift).
- **Consumer-Facing Uncertainty Communication**: Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO.
- **Conformal Guarantee Boundary**: The reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees.

---

## [Experiment 09] - 2026-09-20

### Added
- **Joint Conformal Phase Calibration** (`scripts/run_joint_conformal_phase_09.py`):
  - Architecture 09A: Independent Marginal Control replicating frozen 05B cycle length and 07B EDO maturity-conditional prediction intervals on the matched 1,358 ovulatory cycles across 144 participants.
  - Architecture 09B: Max-normalized joint conformal prediction region induced by $S = \max(r_c/s_c, r_e/s_e)$, where $s_c = \text{MAD}(r_c)$ and $s_e = \text{MAD}(r_e)$ from inner out-of-fold calibration, forming rectangular regions $[\hat{y}_c \pm q s_c] \times [\hat{y}_e \pm q s_e]$.
  - Architecture 09C: Coherence-constrained joint region intersecting the 09B rectangle with the physiological phase identity $c - e \ge 1.0$.
  - Evaluated confidence levels at 80%, 90%, and 95%.
  - Full OOF predictions saved to `experiments/joint_conformal_phase_09_oof_predictions.csv` (1,358 rows).
  - Summary results saved to `experiments/joint_conformal_phase_09_results.csv` (9 rows).
  - Stratified diagnostics saved to `experiments/joint_conformal_phase_09_diagnostics.csv` (60 rows).
  - High-resolution figures saved to `experiments/figures/joint_conformal_09_*.png`.
  - Comprehensive technical documentation created at `docs/joint_conformal_phase_09.md`.
### Results
- **Simultaneous Coverage (09B)**: The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort, improving by **+2.87 percentage points** over the independent marginal control (87.04%), with high fold consistency ($89.87\% \pm 3.46\%$). Decision Gate: **PARTIAL: Joint Conformal Candidate**.
- **Efficiency Cost**: Increased mean rectangular prediction-region area by approximately 29.6% from 80.10 $d^2$ to 103.80 $d^2$, expanding cycle interval width by +1.25d and EDO interval width by +1.33d.
- **Rectangular Region and Phase-Coherence Tradeoff**: Because the 09B region is axis-aligned, its lower-cycle/upper-EDO corner produced non-positive minimum implied luteal durations ($L_{\min} \le 0$) in 4.57% of evaluated cycles at 90% nominal and 50.88% at 95% nominal.
- **Coherence-Constrained Modification (09C)**: Intersecting with $c - e \ge 1.0$ removed the non-coherent portion of the prediction region, resulting in zero evaluated prediction regions with $L_{\min} \le 0$ (**0.00%** rate), while preserving **89.91% empirical simultaneous coverage** on this cohort (since all observed ovulatory cycles satisfy $y_c - y_e \ge 4.0$ days). Decision Gate: **PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant**.
- **Subgroup Limitations**: Near-nominal aggregate simultaneous coverage does not imply near-nominal subgroup conditional coverage: substantial empirical under-coverage remained in cold-start cycles ($t=1$: 77.44%), Later EDO ($\ge 18$d: 80.65%), and long cycles ($\ge 33$d: 64.76%).

---



## [Experiment 08] - 2026-09-20
### Added
- **Asymmetric Conformal Calibration & Phase-Coherence Analysis** (`scripts/run_ovulation_asymmetric_08.py`):
  - Primary Objective A: Directional conformity scores separating lower ($|r_i|$ for $r_i < 0$) and upper ($r_i$ for $r_i > 0$) prediction residuals around Participant Historical Mean baseline.
  - Architecture 08A: Symmetric baseline control replicating Experiment 07B.
  - Architecture 08B: Global asymmetric conformal calibration ($q_{\text{low}}, q_{\text{high}}$).
  - Architecture 08C: Maturity-conditional asymmetric conformal calibration ($t=1, 2, 3, \ge 4$) with $m_{\text{sub, dir}} \ge 100$ deterministic fallback.
  - Primary Objective B: Phase/cycle-length coherence diagnostic evaluating implied luteal duration ranges ($\text{CycleLength} = \text{EDO} + \text{LLUTEAL}$) from independently calibrated 05B cycle-length and 07B/08 ovulation intervals.
  - Evaluated nominal confidence levels at 80%, 90%, and 95%.
  - Full OOF prediction intervals saved to `experiments/ovulation_asymmetric_08_oof_predictions.csv` (12,222 rows).
  - Comprehensive summary metrics exported to `experiments/ovulation_asymmetric_08_results.csv` (9 rows).
  - Stratified diagnostics exported to `experiments/ovulation_asymmetric_08_diagnostics.csv` (63 rows).
  - Publication figures saved to `experiments/figures/ovulation_asymmetric_08_*.png` and `experiments/figures/ovulation_phase_coherence_08.png`.
  - Detailed technical documentation created at `docs/ovulation_asymmetric_08.md`.
### Results
- **Point Predictor Integrity**: Exact match with Experiment 06 baseline metrics ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
- **Control Replication (08A)**: Replicated Experiment 07B control within floating precision (90% coverage = 90.28%, mean width = 8.19d). Decision Gate: **PASS: Benchmark Control**.
- **Global Asymmetric (08B)**:
  - The calibrated positive-residual scale was larger than the negative-residual scale ($q_{\text{low}} \approx 4.08\text{d}, q_{\text{high}} \approx 4.58\text{d}$ at 90%).
  - Increases Later EDO ($\ge 18$d) coverage from **81.45% to 83.06%** (+1.61% vs 08A, +2.68% vs 07A).
  - Reduces Later EDO upper misses from 58 to 50.
  - Retains nominal aggregate coverage (**90.65%**) with modest width expansion (+0.46d to 8.65d) and high fold stability ($0.9064 \pm 0.0147$).
  - Decision Gate: **PARTIAL: Candidate for Right-Tail Mitigation** (partially reduces observed under-coverage, but leaves 6.94% gap on Later EDO cycles).
- **Maturity Asymmetric (08C)**: Sample-size limitations in early tiers ($m_{\text{sub, dir}} < 100$) trigger fallback. The maturity-conditioned directional calibration produced narrower intervals in the mature stratum (8.01d), which was accompanied by lower Later EDO coverage (80.38%). Decision Gate: **REJECTED**.
- **Phase Coherence Diagnostic**:
  - Independent 90% intervals produce mathematical inconsistencies ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$) under the dataset's day-count identity in **4.27% of cycles** (worst-case -6.63d).
  - Strict incompatibilities ($\text{Luteal}_{\min} < 1\text{d}$) in 6.63% of cycles.
  - Empirical simultaneous coverage under the participant-grouped outer validation framework was **87.04%** (below 90% nominal).
  - Motivates evaluation of dedicated **Joint Conformal Calibration** in future work.

> **Experiment 09 has NOT been started.**

---

## [Experiment 07] - 2026-09-20
### Added
- **Conformal Uncertainty for Ovulation Timing** (`scripts/run_ovulation_conformal_07.py`):
  - Primary Method (07A): Nested Group-Aware Split Conformal Prediction around Participant Historical Mean baseline.
  - Secondary Method (07B): Maturity-Conditional Conformal Calibration ($t=1, t=2, t=3, t \ge 4$) with deterministic fallback rule ($m_t < 100$).
  - Evaluated nominal confidence levels at 80%, 90%, and 95%.
  - Full OOF prediction intervals saved to `experiments/ovulation_conformal_07_oof_predictions.csv`.
  - Comprehensive results exported to `experiments/ovulation_conformal_07_results.csv`.
  - Diagnostic stratification exported to `experiments/ovulation_conformal_07_diagnostics.csv`.
  - Analytical figures saved to `experiments/figures/ovulation_conformal_07_*.png`.
  - Technical documentation in `docs/ovulation_conformal_07.md`.
### Results
- **Empirical Calibration**:
  - 07A Global 80% achieved **81.37%** coverage (width 6.00 days).
  - 07A Global 90% achieved **90.13%** coverage (width 8.31 days, fold consistency $0.9010 \pm 0.0223$).
  - 07A Global 95% achieved **95.07%** coverage (width 10.73 days).
  - 07B Maturity-Conditional 90% achieved **90.28%** aggregate coverage:
    - Mature tracking ($t \ge 4$, 986 cycles, 72.6% of cohort): sharpens interval width from 8.31 to **7.71 days** while preserving exact nominal coverage (**90.16%**).
    - Cold start ($t=1$, 133 cycles): widens interval width to **11.62 days** (achieving 93.23% empirical coverage).
- **Point Predictor Invariance**: Replicated Experiment 06 baseline metrics exactly ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
- **Diagnostic Findings**:
  - Target-bin analysis (07C): Coverage is >93% on Early ($\le 14$d) and Typical ($15–17$d) ovulation, but drops to **80.38%** on Later ovulation ($\ge 18$d).
  - Tail analysis (07D): 79.7% of all 90% upper misses occur on later-ovulating cycles, motivating asymmetric conformal calibration as a future hypothesis.
- **Decision Gate**: **PASS** on 07A and 07B; 07B adopted as candidate uncertainty architecture for ovulation timing.

---

## [Experiment 06] - 2026-09-20
### Added
- **Physiological Phase Duration & Ovulation Estimation Audit & Models** (`scripts/run_phase_06_audit.py`, `scripts/run_phase_06_model.py`):
  - Comprehensive feasibility and leakage audit of physiological variables in Marquette dataset (`experiments/phase_06_target_audit.csv`).
  - Descriptive variance decomposition showing EDO had substantially greater observed variance than LLUTEAL in this cohort ($12.19\text{ d}^2$ vs. $7.16\text{ d}^2$), with observed LLUTEAL of $13.31 \pm 2.68$ days in this cohort.
  - Validation of biological formula $EDO + LLUTEAL = LOC$ (holds on 98.97% of observations).
  - Evaluated leakage-safe baselines: Population Mean, Naive Persistence, Participant Historical Mean, Participant Historical Median, and Cycle-Length-Derived Physiological Heuristic ($\hat{y}_{04B-A} - 13.3$).
  - Evaluated prospective ML models (Ridge Regression $\alpha=1.0$, conservative LightGBM Regressor) on canonical 5-fold GroupKFold by `ClientID` on 1,358 ovulatory cycles.
  - Formally deferred biological fertile window prediction because the available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target.
  - Complete OOF predictions saved to `experiments/phase_06_oof_predictions.csv`.
  - Comprehensive results exported to `experiments/phase_06_results.csv`.
  - Maturity and diagnostic stratification exported to `experiments/phase_06_diagnostics.csv`.
  - Diagnostic figures saved to `experiments/figures/phase_06_*.png`.
  - Technical documentation in `docs/phase_06.md`.
### Results
- **Benchmark Performance**:
  - Participant Historical Mean achieved **OOF MAE = 1.8665 days**, RMSE = 2.5791 days, $R^2 = 0.4539$ ($\pm 1$d accuracy: 42.6%, $\pm 2$d accuracy: 68.8%).
  - Participant Historical Median achieved **OOF MAE = 1.8569 days**, RMSE = 2.6119 days, $R^2 = 0.4399$ ($\pm 1$d: 52.7%, $\pm 2$d: 73.0%).
  - Ridge Regression achieved OOF MAE = 1.9068 days ($R^2 = 0.4531$).
  - LightGBM Regressor achieved OOF MAE = 1.8668 days ($R^2 = 0.4666$).
- **Maturity Findings**:
  - Cold start ($t=1$): LightGBM achieved 2.3735 days vs. baseline 2.5186 days.
  - Established cycles ($t \ge 2$): Once participants accumulated at least two ovulatory cycles, Participant Historical Mean had lower MAE than LightGBM in each reported maturity group ($t=2$: 1.8217 vs. 1.8465 d; $t=3$: 1.7661 vs. 1.7770 d; $t \ge 4$: 1.7941 vs. 1.7972 d).
- **Model Selection Decision**: Consistent with LUNA methodology, **the hypothesis that additional ML complexity improves physiological timing prediction was REJECTED**. Participant Historical Mean retained as primary benchmark.
- **Methodology Correction Audit**: Numerical outputs unchanged; no models retrained; causal variance language replaced with descriptive variance ratios; luteal phase framed as cohort distribution; biological setpoint claims removed.
- **Decision Gate**: **PASS** on audit & benchmark; **REJECTED** ML complexity upgrade; **DEFERRED** fertile window prediction.

---

## [Experiment 05] - 2026-09-20
### Added
- **Calibrated Prediction Intervals for Next Cycle Length** (`scripts/run_conformal_05.py`):
  - Primary Method (05A): Nested Group-Aware Split Conformal Prediction.
  - Secondary Method (05B): Maturity-Conditional Conformal Calibration ($t=1, t=2, t=3, t\ge 4$) with deterministic fallback rule ($m_t < 100$).
  - Finite-sample conservative conformal quantile formula: $q = \text{Quantile}_{\lceil (m+1)(1-\alpha) \rceil / m}(s)$.
  - Generated out-of-fold intervals across 80%, 90%, and 95% confidence levels.
  - Full OOF predictions saved to `experiments/conformal_05_oof_predictions.csv`.
  - Comprehensive results exported to `experiments/conformal_05_results.csv`.
  - Detailed diagnostic stratification exported to `experiments/conformal_05_diagnostics.csv`.
  - Calibration and diagnostic figures saved to `experiments/figures/`.
  - Technical documentation in `docs/conformal_05.md`.
### Results
- **Empirical Coverage Verification**:
  - 05A Global 80% nominal achieved **80.00%** empirical coverage (width 6.75 days).
  - 05A Global 90% nominal achieved **90.13%** empirical coverage (width 9.51 days).
  - 05A Global 95% nominal achieved **95.17%** empirical coverage (width 12.50 days).
  - 05B Maturity-Conditional 90% achieved **90.47%** coverage, expanding cold-start ($t=1$) intervals to **11.73 days** (achieving 91.2% empirical coverage) and sharpening mature-cycle observations ($t \ge 4$, 1,082 of 1,490 cycles) to **9.01 days** (achieving 90.3% empirical coverage).
- **Point-Model Invariance**: Replicated 04B-A point predictions with zero deviation ($\text{MAE} = 2.1660$, $\text{RMSE} = 3.0556$, $R^2 = 0.3790$).
- **Diagnostic Finding**: 52 of 72 misses (72.2%) at the 95% level were right-tail longer-than-usual cycles ($>37$ days).
- **Decision Gate**: **PASS**. 05B adopted as current candidate uncertainty architecture (not clinically validated); Candidate 05C (quantile regression) deferred due to lack of evidence that added complexity yields practical benefits.

---

## [Experiment 04B] - 2026-09-19
### Added
- **History-Adaptive Shrinkage Cycle Predictor** (`scripts/run_shrinkage_04b.py`):
  - Parametric adaptive shrinkage architecture: $\hat{y}_i = \frac{n_i}{n_i + k} H_i + \left(1 - \frac{n_i}{n_i + k}\right) \mu_{\text{train}}$ (Empirical-Bayes-motivated formulation).
  - Learned $k \approx 0.94$ strictly within each training fold via grid search.
  - Empirical maturity lookup variant ($w_{t=1} \approx 0.52$, $w_{t=2} \approx 0.71$, $w_{t=3} \approx 0.89$, $w_{t \ge 4} \approx 0.83$).
  - Full OOF predictions saved to `experiments/shrinkage_04b_oof_predictions.csv`.
  - Summary metrics saved to `experiments/shrinkage_04b_results.csv`.
  - Detailed technical documentation in `docs/shrinkage_04b.md`.
  - Audited and formally rejected unpooled individual variance-aware shrinkage (Candidate C) due to undefined variance at $t=1$ and zero-variance singularities at $t=2$.
### Results
- **New Project Leaderboard Benchmark**: OOF MAE = **2.1660 days**, RMSE = **3.0556 days**, $R^2$ = **0.3790**.
- **Exploratory Statistical Uncertainty**: Exploratory 95% bootstrap CI on paired difference vs. Historical Mean is **$[+0.0089, +0.0838]$ days** (did not cross zero; interpreted as exploratory given longitudinal clustering within participants).
- Outperforms Participant Historical Mean in **4 out of 5 folds**; outperforms Experiment 03 Hybrid in all 5 folds.
- Decision Gate: **PASS**.

---

## [Experiment 04A] - 2026-09-19
### Added
- **Fixed Shrinkage Cycle Predictor** (`scripts/run_shrinkage_04a.py`):
  - Evaluated Global Fixed Shrinkage (04A-1, $w_{\text{glob}} \approx 0.80$) and Cold-Start Shrinkage (04A-2, $w_{\text{cold}} \approx 0.52$ at $t=1$, $w=1.0$ at $t \ge 2$).
  - Full OOF predictions saved to `experiments/shrinkage_04a_oof_predictions.csv`.
  - Summary metrics saved to `experiments/shrinkage_04a_results.csv`.
  - Detailed technical documentation in `docs/shrinkage_04a.md`.
### Results
- 04A-1 achieves OOF MAE = **2.1737 days** (95% bootstrap CI: $[+0.0078, +0.0692]$ days).
- 04A-2 achieves OOF MAE = **2.1893 days** (Cold-start MAE = **2.5611 days**, outperforming Ridge by 0.048 days with zero ML).
- Decision Gate: **PASS**.

---

## [Diagnostic 04A] - 2026-09-19
### Added
- **Pre-Experiment 04A Diagnostic: Cold-Start Ridge Deconstruction** (`scripts/analyze_cold_start_ridge.py`):
  - Deterministic evaluation of the 148 cold-start ($t=1$) observations.
  - Counterfactual ablation decomposing Ridge predictions into Intercept, Cycle 1 autoregression, and Demographic intake components.
  - Generated diagnostic artifacts: `experiments/cold_start_ridge_diagnostic.csv`, `experiments/cold_start_subgroup_diagnostic.csv`, `experiments/cold_start_ablation_diagnostic.csv`.
  - Comprehensive documentation in `docs/cold_start_ridge_diagnostic.md`.
### Key Findings
- **96.7% of Ridge's cold-start improvement (+0.1759 days out of +0.1820 days)** stems from **Cycle 1 autoregression and shrinkage toward the population mean** on biological outliers.
- Demographic / intake variables contribute a negligible **+0.0060 days (~8.6 minutes)** of incremental benefit.
- An intake-only model without Cycle 1 has MAE = 2.9618 days (worse than the population mean baseline of 2.9360 days).
- Historical Mean beats Ridge on 50.7% of cold-start rows; median paired improvement is -0.0128 days; 95% bootstrap CI ($[-0.0934, +0.4452]$ days) spans zero.
- **Decision Gate**: **Recommendation C (Do not pursue intake optimization yet)** adopted; future cold-start efforts reframed toward Bayesian autoregressive shrinkage.

---

## [Experiment 03] - 2026-09-19
### Added
- **Prospective Hybrid Cycle Predictor** (`scripts/run_hybrid_experiment.py`):
  - Maturity-gated inference architecture routing cold-start observations ($t=1$, `cycle_history_count == 1`) to fold-fitted Ridge regression and mature observations ($t \ge 2$) to Participant Historical Mean (`rolling_mean_cycle_length`).
  - Strict prospective evaluation on canonical 5-fold `GroupKFold` partitions with zero participant overlap.
  - Complete OOF prediction logs saved to `experiments/hybrid_oof_predictions.csv` (1,490 rows).
  - Summary metrics saved to `experiments/hybrid_results.csv`.
  - Detailed experiment documentation created at `docs/hybrid_experiment.md`.
  - Exploratory 95% bootstrap confidence interval (10,000 iterations, seed=42) on row-level paired MAE difference.
### Changed
- Updated `docs/model_experiments.md` with Experiment 03 benchmark comparisons.
- Updated `docs/decisions_and_tradeoffs.md` with architectural rationale for hybrid maturity routing.
- Updated `docs/interview_notes.md` with technical talking points regarding cold start vs mature tracking and bootstrap uncertainty.
### Results
- Overall OOF MAE improved to **2.1940 days** (vs. Historical Mean 2.2120, Ridge 2.2908, LightGBM 2.2660).
- Overall OOF RMSE improved to **3.1040 days** (vs. Historical Mean 3.1637).
- Overall OOF $R^2$ improved to **0.3592** (vs. Historical Mean 0.3343).
- Beat Participant Historical Mean baseline in **4 of 5 folds**.
- Cold-start ($t=1$) MAE reduced by **0.1819 days** (2.6086 vs 2.7905).
- Paired difference 95% bootstrap CI: $[-0.0088, +0.0454]$ days (confirms exploratory uncertainty; no claim of universal statistical significance).

---

## [Analysis 02] - 2026-09-19
### Added
- Comprehensive OOF Error Analysis on Experiment 02 predictions:
  - Error distribution profiling by participant maturity ($t=1, 2, 3, \ge 4$).
  - Policy simulation evaluating maturity-based routing strategies.
  - Identification of structural dichotomy: ML models outperform baselines at cold start, while historical average dominates mature cycles.

---

## [Experiment 02] - 2026-09-19
### Added
- **Controlled LightGBM Regression** (`scripts/run_lightgbm_experiment.py`):
  - Evaluated gradient-boosted decision trees (`n_estimators=200`, `learning_rate=0.05`, `num_leaves=15`, `max_depth=4`, `min_child_samples=20`).
  - Native handling of missing numerical features; label encoding for categoricals.
  - Evaluated on canonical 5-fold `GroupKFold` partitions.
  - Saved OOF predictions to `experiments/lightgbm_oof_predictions.csv`.
  - Detailed documentation in `docs/lightgbm_experiment.md`.
### Results
- Overall OOF MAE: 2.2660 ± 0.1982 days (RMSE = 3.2287, $R^2 = 0.3066$).
- Did not outperform Participant Historical Mean baseline overall (2.2120 days).
- Split gain dominated by `rolling_mean_cycle_length` (64,721 gain units; >50% of total tree gain).

---

## [Experiment 01] - 2026-09-19
### Added
- **Leakage-Safe Ridge Regression** (`scripts/run_ridge_experiment.py`):
  - Regularized linear model baseline ($\alpha = 1.0$) with 29 engineered features.
  - Strict fold-isolated preprocessing via `sklearn.pipeline.Pipeline`: median imputation, missing indicators, `StandardScaler`, and `OneHotEncoder(handle_unknown="ignore")`.
  - Evaluated on canonical 5-fold `GroupKFold` partitions.
  - Saved OOF predictions to `experiments/ridge_oof_predictions.csv`.
  - Detailed documentation in `docs/ridge_experiment.md`.
### Results
- Overall OOF MAE: 2.2908 ± 0.2444 days (RMSE = 3.2163, $R^2 = 0.3120$).
- Did not outperform Participant Historical Mean baseline overall (2.2120 days).
- Outperformed baseline at cold start ($t=1$): MAE 2.6086 vs 2.7905 (+0.1819 days).

---

## [Experiment 00] - 2026-09-19
### Added
- **Leakage-Safe Non-ML Baselines** (`scripts/run_baselines.py`):
  - Implemented 4 canonical non-ML benchmarks: Population Mean, Naive Persistence, Participant Historical Mean, Participant Historical Median.
  - Created canonical 5-fold `GroupKFold` splits on `ClientID` (148 participants, 1,490 cycles).
  - Saved canonical fold assignments and baseline predictions to `experiments/baseline_oof_predictions.csv`.
  - Detailed documentation in `docs/baseline_experiment.md`.
### Results
- Established primary project benchmark: **Participant Historical Mean** achieves OOF MAE = **2.2120 ± 0.2764 days** (RMSE = 3.1637, $R^2 = 0.3343$).
- Established naive time-series benchmark: Naive Persistence achieves OOF MAE = 2.7940 ± 0.2192 days.

---

## [Preprocessing & Audits] - 2026-09-19
### Added
- Preprocessed clean dataset `data/processed/luna_ml_ready.csv` (1,490 rows, 45 columns, 148 participants).
- Comprehensive dataset audit documented in `docs/ml_dataset_audit.md`.
- Formal modeling feature contract documented in `docs/modeling_dataset.md`.
- Methodological leakage audit documented in `docs/ml_methodology_review.md`.
