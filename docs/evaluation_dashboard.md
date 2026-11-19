# LUNA Phase 9: Evaluation & Performance Dashboard

## 1. System Overview & Architecture

The **LUNA Evaluation & Performance Dashboard** is a dedicated, authenticated observability and statistical evaluation layer built on top of the persisted historical records in Project LUNA. It operates strictly on stored data from the `predictions` (Phase 3) and `prediction_feedback` (Phase 8) tables.

```text
PostgreSQL (predictions + prediction_feedback)
                         ↓
  backend/app/services/evaluation_service.py (Pure Read-Only SQL & Math)
                         ↓
  GET /api/v1/evaluation/{user_id} (FastAPI + JWT Bearer Auth + 403 Authorization)
                         ↓
  frontend/src/features/evaluation/EvaluationDashboard.tsx (React + TypeScript + SVG)
```

### Critical Non-Negotiables & System Invariants

1. **Read-Only Invariant**: The evaluation layer performs zero database mutations (no `INSERT`, `UPDATE`, or `DELETE`) and zero ML inference calls. The frozen ML inference engine (`ml/inference.py`) is never invoked during evaluation.
2. **Zero Online Learning / Recalibration**: No automatic retraining, parameter updates, online learning, or dynamic recalibration occur. Models, coefficients, and conformal quantiles remain frozen at Experiments 00–10.
3. **Strict Authorization**: Multi-tenant isolation is strictly enforced. User A cannot access User B's evaluation data (`HTTP 403 Forbidden`).
4. **Clinical Neutrality**: All outputs use strictly neutral statistical terminology. Evaluative, judgmental, or clinical labels such as "accurate/inaccurate", "correct/incorrect", "good/bad", and "healthy/abnormal" are strictly prohibited.
5. **No Medical Claims**: Explicit disclaimers communicate that empirical performance metrics represent retrospective statistical summaries and not guarantees of individual accuracy, clinical efficacy, or contraceptive safety.

---

## 2. Mathematical Metrics & Derivation

All calculations are performed server-side in `EvaluationService` using standard statistical definitions over completed prediction-feedback pairs:

### 2.1 Cycle Length Metrics ($n$ evaluated cycle records)

Given predicted cycle lengths $\hat{c}_i$, actual cycle lengths $c_i$, and conformal interval bounds $[c_{\text{lower}, i}, c_{\text{upper}, i}]$:

* **Mean Absolute Error (MAE)**:
  $$\text{MAE}_c = \frac{1}{n} \sum_{i=1}^{n} |c_i - \hat{c}_i|$$
* **Root Mean Squared Error (RMSE)**:
  $$\text{RMSE}_c = \sqrt{\frac{1}{n} \sum_{i=1}^{n} (c_i - \hat{c}_i)^2}$$
* **Mean Signed Error (Bias)**:
  $$\text{Bias}_c = \frac{1}{n} \sum_{i=1}^{n} (c_i - \hat{c}_i)$$
  Preserves the Phase 8 convention $\text{error} = \text{actual} - \text{predicted}$. Positive values indicate that observed values were, on average, higher than predicted values. Negative values indicate the opposite.
* **Median Absolute Error**:
  $$\text{MedAE}_c = \text{median}\left(\{|c_1 - \hat{c}_1|, \dots, |c_n - \hat{c}_n|\}\right)$$
* **Empirical Interval Coverage**:
  $$\text{Coverage}_c = \frac{1}{n} \sum_{i=1}^{n} \mathbf{1}\left\{c_{\text{lower}, i} \le c_i \le c_{\text{upper}, i}\right\}$$
* **Mean Interval Width**:
  $$\bar{W}_c = \frac{1}{n} \sum_{i=1}^{n} (c_{\text{upper}, i} - c_{\text{lower}, i})$$

### 2.2 Ovulation Day (EDO) Metrics ($m$ evaluated ovulation records)

Ovulation metrics are evaluated exclusively over prediction feedback records where `actual_ovulation_day` is observed ($m \le n$). When actual ovulation day is not recorded, the record is excluded from ovulation metrics without dropping or invalidating the cycle length evaluation.

Given predicted ovulation day $\hat{e}_i$, actual ovulation day $e_i$, and conformal interval bounds $[e_{\text{lower}, i}, e_{\text{upper}, i}]$:

* **Ovulation MAE**:
  $$\text{MAE}_e = \frac{1}{m} \sum_{i=1}^{m} |e_i - \hat{e}_i|$$
* **Ovulation RMSE**:
  $$\text{RMSE}_e = \sqrt{\frac{1}{m} \sum_{i=1}^{m} (e_i - \hat{e}_i)^2}$$
* **Ovulation Mean Signed Error (Bias)**:
  $$\text{Bias}_e = \frac{1}{m} \sum_{i=1}^{m} (e_i - \hat{e}_i)$$
  Preserves the Phase 8 convention $\text{error} = \text{actual} - \text{predicted}$. Positive values indicate that observed values were, on average, higher than predicted values. Negative values indicate the opposite.
* **Ovulation Median Absolute Error**:
  $$\text{MedAE}_e = \text{median}\left(\{|e_1 - \hat{e}_1|, \dots, |e_m - \hat{e}_m|\}\right)$$
* **Ovulation Empirical Coverage**:
  $$\text{Coverage}_e = \frac{1}{m} \sum_{i=1}^{m} \mathbf{1}\left\{e_{\text{lower}, i} \le e_i \le e_{\text{upper}, i}\right\}$$
* **Ovulation Mean Interval Width**:
  $$\bar{W}_e = \frac{1}{m} \sum_{i=1}^{m} (e_{\text{upper}, i} - e_{\text{lower}, i})$$

---

## 3. Stratifications & Groupings

### 3.1 Empirical Coverage Grouped by Nominal Confidence Level

Predictions may be generated at nominal calibration confidence levels (e.g., 0.80, 0.90, 0.95). The evaluation service groups records by `prediction.confidence_level` and computes:
* Evaluated sample count $n_k$
* Empirical cycle coverage fraction and mean cycle interval width
* Empirical ovulation coverage fraction and mean ovulation interval width (for observed ovulation records)

### 3.2 Subgroup Breakdown by User History Maturity Strata

To monitor performance across different stages of user history maturity, metrics are broken down into the 5 frozen strata:
1. `cold_start`: 0 completed cycles prior to prediction
2. `t=1`: 1 completed cycle
3. `t=2`: 2 completed cycles
4. `t=3`: 3 completed cycles
5. `t>=4`: 4 or more completed cycles

**Small Sample Warning**: If any subgroup has $n < 3$ evaluated records, a visible caveat indicator (`small_sample_warning: true`) is displayed to caution that sample size is too limited for stable statistical inference.

---

## 4. Visualizations

The dashboard provides two accessible, responsive SVG visualizations without external charting dependencies:

1. **Prediction vs Actual Plot (`PredictionVsActual.tsx`)**:
   - Compares predicted values vs actual recorded outcomes.
   - Includes a 45-degree reference line ($y = x$) representing perfect alignment.
   - Individual points are styled to indicate whether the actual outcome fell within the prediction interval (interval inclusion).
   - Fully accessible with SVG titles, descriptions, and ARIA roles.
2. **Error Residual Distribution (`ErrorDistribution.tsx`)**:
   - Binned histogram of signed prediction residuals ($\hat{y} - y$).
   - Displays distribution centering around 0 to visually assess over- or under-prediction bias.
   - Accompanied by accessible screen-reader data summaries.

---

## 5. Security & Multi-Tenant Authorization

* **Endpoint**: `GET /api/v1/evaluation/{user_id}`
* **Authentication**: Requires valid Bearer JWT access token via `get_current_user`.
* **Authorization**: The endpoint enforces that `current_user.id == requested_user_id`. Any request targeting another user's UUID is rejected with `HTTP 403 Forbidden` (`{"detail": "Not authorized to access evaluation for another user"}`).
* **Empty State Handling**: If a user has generated predictions but logged zero actual outcomes, or has no predictions at all, the endpoint returns a valid schema with 0 counts and null metric fields, rendering an educational empty state rather than an error.

---

## 6. Regulatory & Clinical Disclaimer

> **IMPORTANT CLINICAL & REGULATORY NOTICE**:
> The LUNA Evaluation & Performance Dashboard provides retrospective statistical summaries of historical model outputs compared to recorded cycle observations. It is intended solely for personal information, transparency, and statistical observability.
>
> 1. **Not Medical or Diagnostic Advice**: LUNA is not a medical device, clinical diagnostic tool, or contraceptive method.
> 2. **No Guarantee of Future Cycles**: Empirical coverage and error metrics reflect past observations and do not guarantee future cycle lengths, ovulation timing, or prediction interval bounds.
> 3. **Biological Variability**: Menstrual cycles exhibit natural biological variability influenced by stress, travel, illness, hormonal fluctuations, and reproductive health factors.
