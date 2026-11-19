# LUNA ML Methodology Review (Pre-Training Gate)

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Reviewer Role**: Critical methodology gate before any model training  
**Date**: September 2026  
**Status**: BLOCKING – Must be reviewed before model training begins  

---

## 0. Review Scope

This document is a skeptical, independent methodology review of the modeling contract defined in `docs/modeling_dataset.md`. Every assumption, feature, validation strategy, and baseline is scrutinized for scientific validity, leakage risk, and statistical soundness. Findings that contradict the existing contract are explicitly flagged.

---

## 1. Target Validity

### 1.1 Target Definition
`target_next_cycle_length` at row $t$ equals `LengthofCycle` at cycle $t+1$ for the same participant. This was verified programmatically:
* For every consecutive pair of rows within a participant, `target_next_cycle_length[t]` exactly equals `prev_cycle_length[t+1]`. **Zero mismatches across all 1,490 rows.**
* The target has **zero null values**. Every row in the dataset has a valid, observed future cycle.

> [!NOTE]
> **Target is valid.** It represents a genuinely future outcome that is not known at prediction time.

### 1.2 Temporal Semantics of "prev_" Features

> [!WARNING]
> **Critical Naming Issue Discovered.** The prefix `prev_` is misleading. Features labeled `prev_cycle_length`, `prev_ovulation_day`, `prev_luteal_phase_length`, etc. do NOT contain data from the previous cycle ($t-1$). They contain data from the **current** cycle ($t$). Specifically:
> * At row with `CycleNumber = 1`: `prev_cycle_length = 27.0` matches `LengthofCycle` at cycle 1 in the raw data.
> * At row with `CycleNumber = 2`: `prev_cycle_length = 31.0` matches `LengthofCycle` at cycle 2 in the raw data.
>
> **This is NOT data leakage** because:
> * The prediction target is `LengthofCycle` at cycle $t+1$.
> * All data from cycle $t$ is fully observed and available before cycle $t+1$ begins.
> * The feature `prev_cycle_length` at row $t$ = $LOC_t$, and the target = $LOC_{t+1}$. These are different cycles.
>
> **However, the naming will cause confusion in interviews and code reviews.** The correct semantic name would be `current_cycle_length`, not `prev_cycle_length`. We recommend documenting this naming convention prominently but NOT renaming columns at this stage (to avoid breaking the existing pipeline).

### 1.3 Rolling Feature Verification
All expanding/rolling features were verified to include cycles $1 \dots t$ (up to and including the current row's cycle), and to **exclude** cycle $t+1$:

| Feature | Verified Formula | Leakage Status |
| :--- | :--- | :--- |
| `rolling_mean_cycle_length` | $\text{mean}(LOC_1, \dots, LOC_t)$ | ✅ **No leakage** |
| `rolling_median_cycle_length` | $\text{median}(LOC_1, \dots, LOC_t)$ | ✅ **No leakage** |
| `rolling_std_cycle_length` | $\text{std}(LOC_1, \dots, LOC_t)$ | ✅ **No leakage** |
| `rolling_min_cycle_length` | $\min(LOC_1, \dots, LOC_t)$ | ✅ **No leakage** |
| `rolling_max_cycle_length` | $\max(LOC_1, \dots, LOC_t)$ | ✅ **No leakage** |
| `rolling_mean_ovulation_day` | $\text{mean}(EDO_1, \dots, EDO_t)$ | ✅ **No leakage** |
| `rolling_mean_luteal_phase` | $\text{mean}(LLP_1, \dots, LLP_t)$ | ✅ **No leakage** |
| `rolling_mean_menses_length` | $\text{mean}(LMEN_1, \dots, LMEN_t)$ | ✅ **No leakage** |

### 1.4 Derived Feature Redundancy (Exact Algebraic Dependencies)

> [!IMPORTANT]
> **Three features are exact deterministic functions of other features already in $X$:**
> 1. `recent_cycle_trend` $\equiv$ `prev_cycle_length` $-$ `rolling_mean_cycle_length` (verified: max deviation $< 10^{-14}$).
> 2. `cycle_length_range` $\equiv$ `rolling_max_cycle_length` $-$ `rolling_min_cycle_length` (verified: exact match).
> 3. `cycle_length_variability` $\equiv$ `rolling_std_cycle_length` $/$ `rolling_mean_cycle_length` (verified: max deviation $< 10^{-16}$).
>
> These features are **perfectly computable from their parent features**. Including them:
> * **For tree models**: Harmless but wasteful. Trees can learn these splits implicitly.
> * **For linear models**: Creates perfect multicollinearity, destabilizing coefficient estimates and inflating variance. Must be dropped.
>
> **Recommendation**: Keep for tree-based models (computational convenience). Drop for any linear or regularized model.

### 1.5 Near-Perfect Physiological Identity

In 99.0% of rows where both `prev_ovulation_day` and `prev_luteal_phase_length` are present:

$$\text{prev\_ovulation\_day} + \text{prev\_luteal\_phase\_length} = \text{prev\_cycle\_length}$$

This creates a near-perfect linear dependency among three features. For tree models this is harmless; for linear models, one of the three should be dropped.

---

## 2. Feature Contract – Individual Assessment

### 2.1 Final Feature-by-Feature Classification

| # | Feature | Verdict | Reason |
| :---: | :--- | :---: | :--- |
| 1 | `cycle_history_count` | **KEEP** | Genuinely available. Captures data maturity and cold-start vs. mature predictions. **Note**: Identical to `CycleNumber` ($r = 1.0$). Acts as a proxy for temporal position. |
| 2 | `prev_cycle_length` | **KEEP** | $LOC_t$ — the most recently completed cycle. Available before $t+1$ begins. Primary autoregressive signal. |
| 3 | `prev_cycle_length_lag2` | **KEEP** | $LOC_{t-1}$. Available when history $\ge 2$. Structural NaN for first cycle. |
| 4 | `prev_cycle_length_lag3` | **KEEP** | $LOC_{t-2}$. Available when history $\ge 3$. Structural NaN for cycles 1–2. |
| 5 | `rolling_mean_cycle_length` | **KEEP** | Expanding mean of $LOC_1 \dots LOC_t$. Strongest single predictor ($r = 0.605$). No leakage verified. |
| 6 | `rolling_median_cycle_length` | **CONDITIONAL** | Highly correlated with `rolling_mean` ($r = 0.979$). Keep for tree models (provides complementary split points); drop for linear models (multicollinearity). |
| 7 | `rolling_std_cycle_length` | **KEEP** | Captures individual cycle irregularity. Unique information not redundant with mean/median. |
| 8 | `rolling_min_cycle_length` | **KEEP** | Captures individual biological floor. Low correlation with max ($r = 0.40$). Unique signal. |
| 9 | `rolling_max_cycle_length` | **KEEP** | Captures individual biological ceiling. Complementary to min. |
| 10 | `cycle_length_range` | **CONDITIONAL** | Exactly $=$ `rolling_max` $-$ `rolling_min`. Algebraically redundant. Keep for tree convenience; drop for linear models. |
| 11 | `cycle_length_variability` | **CONDITIONAL** | Exactly $=$ `rolling_std` $/$ `rolling_mean`. Algebraically redundant. Keep for tree convenience; drop for linear models. |
| 12 | `recent_cycle_trend` | **CONDITIONAL** | Exactly $=$ `prev_cycle_length` $-$ `rolling_mean`. Algebraically redundant. Keep for tree convenience; drop for linear models. |
| 13 | `prev_ovulation_day` | **KEEP** | $EDO_t$. Available after cycle $t$ completes. Strong predictor ($r = 0.449$). |
| 14 | `rolling_mean_ovulation_day` | **KEEP** | Expanding mean of $EDO_1 \dots EDO_t$. Captures stable ovulation timing baseline ($r = 0.519$). |
| 15 | `prev_luteal_phase_length` | **CONDITIONAL** | $LLP_t$. Available. However, $LLP_t + EDO_t \approx LOC_t$, creating a near-perfect linear dependency with features 2 and 13. Keep for trees; consider dropping for linear models. |
| 16 | `rolling_mean_luteal_phase` | **KEEP** | Expanding mean of luteal phase. Captures individual luteal consistency. |
| 17 | `prev_menses_length` | **KEEP** | Bleeding duration of cycle $t$. Available. Physiologically relevant. |
| 18 | `rolling_mean_menses_length` | **KEEP** | Expanding mean menses duration. Captures baseline bleeding pattern. |
| 19 | `prev_total_menses_score` | **KEEP** | Bleeding intensity of cycle $t$. Available. Physiological signal. |
| 20 | `prev_first_day_of_high` | **KEEP** | Day of elevated estrogen in cycle $t$. Available. Signals follicular phase onset ($r = 0.322$). |
| 21 | `prev_total_high_days` | **KEEP** | Total pre-peak elevated estrogen days. Available. |
| 22 | `prev_total_peak_days` | **KEEP** | Peak LH days in cycle $t$. Available. |
| 23 | `prev_total_fertile_days` | **KEEP** | Total fertile window in cycle $t$. Available. Composite marker. |
| 24 | `prev_had_peak` | **KEEP** | Binary: LH peak detected. Available. Separates ovulatory from anovulatory cycles. Interacts with missingness in ovulation/luteal features. |
| 25 | `prev_unusual_bleeding` | **KEEP** | Binary: mid-cycle spotting. Available. Low prevalence (6%) but clinically informative. |
| 26 | `prev_intercourse_days` | **CONDITIONAL** | Intercourse frequency in cycle $t$. Available. However, intercourse does **not** physiologically determine cycle length. Weak correlation ($r = 0.098$). Risk of spurious signal. Keep for initial modeling; evaluate feature importance post-training for possible removal. |
| 27 | `prev_intercourse_fertile_window` | **CONDITIONAL** | Binary: intercourse during fertile window. Available. Same concern as #26 — no biological mechanism linking coital timing to follicular/luteal phase duration. However, weak correlation with longer cycles ($r = 0.14$) might reflect confounding (longer cycles $\to$ wider fertile windows $\to$ more opportunity for intercourse). Keep cautiously. |
| 28 | `client_age` | **KEEP** | Baseline age. Available before any cycle. Established biological determinant of follicular phase shortening ($r = -0.205$). |
| 29 | `client_bmi` | **KEEP** | Baseline BMI. Available. Established endocrine factor affecting ovulation timing. |
| 30 | `client_pregnancies` | **KEEP** | Gravidity. Available. Biological correlate of reproductive maturity. |
| 31 | `client_breastfeeding` | **CONDITIONAL** | Baseline lactation status. Available. Physiologically relevant (prolactin suppresses ovulation). However, lactation status can change cycle-to-cycle, but this feature reflects only intake status. Keep with caveat. |
| 32 | `client_method_nfp` | **CONDITIONAL** | Prior family planning method at intake. Available. May capture residual post-hormonal cycle disturbances. However, 65.7% of values are category 9 (NFP), limiting variance. Keep for initial modeling. |
| 33 | `client_ethnicity` | **CONDITIONAL** | Baseline demographic. Available. However: (a) 73.96% are Euro-American, limiting variance; (b) raises fairness/equity concerns if ethnicity drives predictions in a health application; (c) weak scientific mechanism linking ethnicity to cycle length independent of BMI, age, and parity. **Recommend including in initial models but evaluating whether removal degrades performance. If it does not, remove for ethical simplicity.** |
| 34 | `study_group` | **KEEP** | Protocol arm. Available. Captures measurement instrumentation differences between Monitor and Mucus arms. Important for interpretability. |

### 2.2 Summary Counts

| Classification | Count | Features |
| :--- | :---: | :--- |
| **KEEP** | 24 | cycle_history_count, prev_cycle_length, prev_cycle_length_lag2, prev_cycle_length_lag3, rolling_mean_cycle_length, rolling_std_cycle_length, rolling_min_cycle_length, rolling_max_cycle_length, prev_ovulation_day, rolling_mean_ovulation_day, rolling_mean_luteal_phase, prev_menses_length, rolling_mean_menses_length, prev_total_menses_score, prev_first_day_of_high, prev_total_high_days, prev_total_peak_days, prev_total_fertile_days, prev_had_peak, prev_unusual_bleeding, client_age, client_bmi, client_pregnancies, study_group |
| **CONDITIONAL** | 10 | rolling_median_cycle_length, cycle_length_range, cycle_length_variability, recent_cycle_trend, prev_luteal_phase_length, prev_intercourse_days, prev_intercourse_fertile_window, client_breastfeeding, client_method_nfp, client_ethnicity |
| **DROP** | 0 | *(none — conditional features are kept for tree models, dropped for linear)* |

---

## 3. Validation Strategy – Critical Evaluation

### 3.1 Strategy A: GroupKFold by ClientID

**Assessment: Sound but requires nuance.**

GroupKFold (5 folds) on `ClientID` was verified:
* Fold sizes: ~1,192 train / ~298 validation per fold.
* **Zero participant overlap** across all 5 folds. Confirmed computationally.

**Concern 1: Preprocessing leakage in baselines.**
If the population mean baseline is calculated globally ($\bar{y} = 29.25$) rather than per-fold, validation metrics are contaminated by information from the validation fold's targets. This applies to:
* Population mean baseline
* Any global statistics used during imputation (e.g., global median for missing `client_age`)

**Mitigation**: All preprocessing statistics (population mean, imputation medians, categorical frequency counts) must be computed **exclusively on each fold's training partition**.

**Concern 2: Feature computation is NOT contaminated.**
The rolling features (`rolling_mean_cycle_length`, etc.) are computed per-participant from that participant's own historical cycles. In Strategy A, the entire participant is either in train or in test. Therefore, the rolling features in the validation fold are computed entirely from that participant's own data — data that the training fold never sees. This is **not leakage**; it mirrors the real-world scenario where a returning user's own rolling statistics are available to the app.

**Verdict: Strategy A is valid** as long as baselines and imputation are fold-aware.

### 3.2 Strategy B: Temporal Walk-Forward

**Assessment: Conceptually valid but implementation is non-trivial.**

Strategy B trains on early cycles and tests on later cycles within each participant. This simulates how LUNA improves as a user logs more cycles.

**Concern 1: Mixing participants across temporal splits.**
If implemented naively (e.g., train on all rows where `CycleNumber <= K`, test on `CycleNumber > K`), participants with short histories will only appear in training and never in testing, creating selection bias.

**Concern 2: Not suitable for primary model selection.**
Strategy B evaluates a fundamentally different question (personalization over time) than Strategy A (generalization to new users). Using it for model selection would optimize for mature-user accuracy at the expense of onboarding accuracy.

**Verdict: Strategy B should be a secondary analysis tool**, not the primary model selection benchmark. Report maturity-stratified MAE by `cycle_history_count` bins.

### 3.3 Primary Evaluation Decision

> [!IMPORTANT]
> **Confirmed: Strategy A (GroupKFold on ClientID) should be the primary model selection benchmark.**
>
> Justification:
> 1. **Variance decomposition** reveals that 52.3% of target variance is between-subjects and 47.7% is within-subject. A model that memorizes participant identity captures half the variance without learning biology. GroupKFold is the only strategy that tests whether the model generalizes beyond memorization.
> 2. **ICC ≈ 0.52** means ungrouped cross-validation would systematically overestimate model performance by approximately 52% of the between-subject variance.
> 3. **Clinical deployment reality**: In a consumer health app, the majority of users will be new or have limited history. Strategy A directly evaluates this dominant use case.
>
> Strategy B should be reported alongside Strategy A as a **maturity-stratified analysis** (MAE at $t = 1$, $t = 2\text{–}3$, $t \ge 4$), not as a separate model selection criterion.

---

## 4. Baseline Design (Leakage-Safe)

Four baselines must be computed **inside each cross-validation fold** to be valid:

### Baseline 1: Population Mean
* **Inside each fold**: Compute $\bar{y}_{\text{train}}$ from training targets only.
* **Predict**: Every validation instance gets $\bar{y}_{\text{train}}$.
* **Interpretation**: What a model that knows nothing about any individual achieves.

### Baseline 2: Naive Persistence (Previous Cycle Length)
* **Predict**: $\hat{y}_{t+1} = LOC_t$ (= `prev_cycle_length` at row $t$).
* **No training needed**. This feature is already in the validation rows.
* **Interpretation**: "Tomorrow's cycle will be the same length as today's."

### Baseline 3: Participant Historical Mean
* **Predict**: $\hat{y}_{t+1} = \text{rolling\_mean\_cycle\_length}$ at row $t$.
* **No training needed**. This feature is already in the validation rows.
* **Interpretation**: "Tomorrow's cycle will equal this user's historical average."
* **Note for Strategy A**: This baseline uses the held-out participant's own rolling mean, which the training set never sees. This is legitimate — it mirrors the real-world deployment where the app has the user's own history.

### Baseline 4: Participant Historical Median
* **Predict**: $\hat{y}_{t+1} = \text{rolling\_median\_cycle\_length}$ at row $t$.
* **No training needed**. Same justification as Baseline 3.

### Preliminary Baseline Estimates (Full-Dataset, NOT Final)

| Baseline | MAE (days) | RMSE (days) |
| :--- | :---: | :---: |
| Population Mean | 2.888 | 3.877 |
| Naive Persistence ($LOC_t$) | 2.794 | 4.005 |
| Participant Rolling Mean | 2.212 | 3.164 |
| Participant Rolling Median | 2.222 | 3.235 |

> [!IMPORTANT]
> **The participant rolling mean already achieves MAE ≈ 2.2 days.** Any ML model must demonstrably beat this to justify its complexity. If gradient boosted trees achieve MAE = 2.1, the improvement is marginal (0.1 days) and may not be clinically meaningful. Set expectations accordingly.

---

## 5. Preprocessing Review

### 5.1 Missing Values – Leakage Risk Assessment

**Global imputation before cross-validation WILL cause leakage** if:
* Imputation statistics (median, mean, mode) are computed on the entire dataset including the validation fold.
* This applies to: `client_age`, `client_bmi`, `client_pregnancies`, `client_breastfeeding`, `client_method_nfp`, `client_ethnicity`.

**Safe Missing Values (No Imputation Needed for Trees)**:
* Structural lags (`prev_cycle_length_lag2`, `prev_cycle_length_lag3`): NaN correctly signals insufficient history.
* `rolling_std_cycle_length`, `cycle_length_variability`: NaN at Cycle 1 is informative.
* `prev_ovulation_day`, `prev_luteal_phase_length`, `prev_first_day_of_high`: NaN signals anovulatory or mucus-only cycles.

**Recommendation**:
1. **For tree-based models**: Use native NaN handling. Do NOT impute globally.
2. **For linear models**: Wrap imputation inside a `sklearn.pipeline.Pipeline` with the imputer fitted only on training data within each fold. Use `SimpleImputer(strategy='median', add_indicator=True)`.

### 5.2 Categorical Encoding – Leakage Risk Assessment

Target encoding (or frequency encoding computed globally) would leak information. One-hot encoding is safe because it does not depend on target statistics.

**Recommendation**: Use one-hot encoding for `client_breastfeeding`, `client_method_nfp`, `client_ethnicity`. If using LightGBM/CatBoost, use their native categorical support (specify feature indices; no pre-encoding needed).

---

## 6. Evaluation Metrics

### Primary Metrics

| Metric | Formula | Why |
| :--- | :--- | :--- |
| **MAE** | $\frac{1}{n}\sum\|y_i - \hat{y}_i\|$ | Clinically interpretable: "On average, predictions are off by X days." Most important metric for user-facing reporting. |
| **RMSE** | $\sqrt{\frac{1}{n}\sum(y_i - \hat{y}_i)^2}$ | Penalizes large errors more heavily. Important for identifying models that occasionally make catastrophic predictions. |
| **R²** | $1 - \frac{SS_{\text{res}}}{SS_{\text{tot}}}$ | Measures proportion of variance explained. Useful for model comparison but NOT for clinical communication. |

### Secondary / Future Metrics
* **Prediction Interval Coverage**: Eventually, LUNA should provide uncertainty bounds (e.g., "Your next cycle will likely be 27–31 days"). This requires quantile regression or conformal prediction, which should be explored **after** the initial point-prediction model is validated.
* **Within-3-Day Accuracy**: Proportion of predictions within $\pm 3$ days of truth. Clinically meaningful threshold.

---

## 7. Dataset-Size Constraint & Model Appropriateness

### Dimensionality Assessment
* **Observations**: 1,490 (but only 148 **independent** participants due to ICC = 0.52)
* **Proposed features**: 34 (24 unconditional + 10 conditional)
* **Effective degrees of freedom**: ~148 independent participants, not 1,490 rows
* **Feature-to-participant ratio**: 34 / 148 = 0.23

### Model Family Recommendations

| Model | Appropriate? | Reason |
| :--- | :---: | :--- |
| **Ridge Regression** | ✅ **Yes** | Start here. Handles multicollinearity gracefully. Strong regularization prevents overfitting on 148 participants. Must drop algebraically redundant features. |
| **Lasso / ElasticNet** | ✅ **Yes** | Built-in feature selection via L1 penalty. Useful for identifying which features actually matter. |
| **Random Forest** | ✅ **Yes (cautiously)** | Handles missing values (via surrogate splits), categoricals, and nonlinearity. Limit `max_depth` and `n_estimators` to prevent overfitting. |
| **LightGBM** | ✅ **Yes (primary candidate)** | Native NaN handling, native categorical support, early stopping. Most practical choice. Use conservative hyperparameters (`n_estimators` = 100–500, `max_depth` = 3–6, `min_child_samples` = 20+). |
| **XGBoost** | ✅ **Yes** | Similar to LightGBM. Slightly less convenient for categoricals. |
| **CatBoost** | ✅ **Yes** | Native categorical support. Built-in target leakage prevention via ordered boosting. |
| **Deep Neural Networks** | ❌ **No** | 148 independent participants is far too small for neural networks. Severe overfitting risk. No architectural advantage for tabular data of this size. |
| **SVR** | ⚠️ **Marginal** | Could work with RBF kernel + proper scaling but requires imputation and encoding. Lower priority. |

### Recommended Training Order

```text
Phase 1: Baselines (No Training Required)
  └── Population Mean, Naive Persistence, Rolling Mean, Rolling Median

Phase 2: Simple Linear Models
  └── Ridge Regression (with preprocessing pipeline)
  └── ElasticNet (for feature selection insight)

Phase 3: Gradient Boosted Trees
  └── LightGBM (primary candidate)
  └── XGBoost (comparison)

Phase 4: Ensemble / Stacking (only if Phases 2-3 show meaningful improvement over baselines)
```

---

## 8. Critical Issues & Required Changes

### 8.1 Critical Issues

> [!CAUTION]
> **Issue 1: `cycle_history_count` is perfectly identical to `CycleNumber`.**
> Both have correlation $r = 1.0$ and are verified to be elementwise identical. The modeling contract proposes dropping `CycleNumber` from $X$ but keeping `cycle_history_count`. This is logically equivalent to keeping `CycleNumber` under a different name. This is not harmful, but it must be documented transparently. The current contract gives the impression that `cycle_history_count` is an engineered feature when it is simply a rename.

> [!WARNING]
> **Issue 2: Feature naming is misleading.**
> All `prev_*` features contain data from the **current** cycle ($t$), not the previous cycle ($t-1$). `prev_cycle_length` at row $t$ equals $LOC_t$, not $LOC_{t-1}$. `prev_cycle_length_lag2` equals $LOC_{t-1}$, not $LOC_{t-2}$. This creates a naming offset that could cause confusion in code reviews and interviews. Document this prominently; do not rename now.

> [!WARNING]
> **Issue 3: Rolling feature matrix is near-singular.**
> The condition number of the 7-feature rolling matrix is $\sim 2.7 \times 10^{16}$, indicating catastrophic numerical instability for any linear algebra operation (OLS, Ridge without sufficient $\lambda$). Three features (`recent_cycle_trend`, `cycle_length_range`, `cycle_length_variability`) are exact algebraic functions of other features. For linear models, these three MUST be dropped.

### 8.2 Required Changes Before Training

1. **Baselines must be computed inside CV folds.** Population mean must use only training targets.
2. **Imputation must be fold-aware.** Global median/mean imputation before splitting is leakage.
3. **Document the `prev_*` naming offset** in `docs/modeling_dataset.md`. Add a clear note that `prev_cycle_length` = $LOC_t$ (the current row's cycle length), NOT $LOC_{t-1}$.
4. **For linear models**: Drop `recent_cycle_trend`, `cycle_length_range`, `cycle_length_variability`, and either `prev_luteal_phase_length` or `prev_cycle_length` (due to the $EDO + LLP = LOC$ identity).

### 8.3 Approved Features (24)

`cycle_history_count`, `prev_cycle_length`, `prev_cycle_length_lag2`, `prev_cycle_length_lag3`, `rolling_mean_cycle_length`, `rolling_std_cycle_length`, `rolling_min_cycle_length`, `rolling_max_cycle_length`, `prev_ovulation_day`, `rolling_mean_ovulation_day`, `rolling_mean_luteal_phase`, `prev_menses_length`, `rolling_mean_menses_length`, `prev_total_menses_score`, `prev_first_day_of_high`, `prev_total_high_days`, `prev_total_peak_days`, `prev_total_fertile_days`, `prev_had_peak`, `prev_unusual_bleeding`, `client_age`, `client_bmi`, `client_pregnancies`, `study_group`

### 8.4 Conditional Features (10)

| Feature | Condition |
| :--- | :--- |
| `rolling_median_cycle_length` | Keep for trees, drop for linear models ($r = 0.979$ with mean). |
| `cycle_length_range` | Keep for trees, drop for linear models (exact algebraic redundancy). |
| `cycle_length_variability` | Keep for trees, drop for linear models (exact algebraic redundancy). |
| `recent_cycle_trend` | Keep for trees, drop for linear models (exact algebraic redundancy). |
| `prev_luteal_phase_length` | Keep for trees, drop for linear models ($EDO + LLP = LOC$). |
| `prev_intercourse_days` | Keep initially; evaluate importance post-training. No physiological mechanism linking intercourse to cycle length. |
| `prev_intercourse_fertile_window` | Keep initially; evaluate importance post-training. Same concern. |
| `client_breastfeeding` | Keep; reflects intake-time lactation. Physiologically justified. |
| `client_method_nfp` | Keep cautiously; 65.7% one category (NFP). Low variance. |
| `client_ethnicity` | Keep initially; evaluate for fairness and importance post-training. Remove if non-contributory. |

### 8.5 Features to Remove from Model

| Feature | Reason |
| :--- | :--- |
| `ClientID` | Identifier; must not be a feature. Use only for `GroupKFold`. |
| `CycleNumber` | Identical to `cycle_history_count` ($r = 1.0$). Retain for temporal analysis only. |

*(The 8 features dropped in the original contract — `client_height`, `client_weight`, `client_living_children`, `client_abortions`, `client_miscarriages`, `client_marital_status`, `client_education_years`, `prev_reproductive_category` — remain correctly excluded for the reasons documented in `docs/modeling_dataset.md`.)*

---

## 9. Remaining Risks & Caveats

1. **Small effective sample size**: With ICC = 0.52 and 148 participants, the effective independent sample size is much closer to 148 than 1,490. GroupKFold validation folds contain only ~30 participants each. Expect high variance in fold-level metrics.

2. **Cohort selection bias**: The Marquette dataset consists exclusively of couples tracking fertility via natural family planning, predominantly married, Catholic, Euro-American women aged 21–43. Models trained here may not generalize to a broader consumer population.

3. **Marginal ML improvement ceiling**: The participant rolling mean baseline (MAE ≈ 2.2 days) is already a strong predictor. ML models may only achieve incremental improvement (0.1–0.5 days). This should be communicated as a realistic expectation, not a model failure.

4. **Static baseline demographics**: Age, BMI, and parity are recorded only at intake and forward-filled. For participants tracked over 3+ years, these values become stale. This is a data limitation, not a modeling error.

5. **Cold-start prediction quality**: For a participant's first tracked cycle, the model has no personal history. It can only rely on demographics and population priors. Expect significantly higher MAE at $t = 1$ compared to $t \ge 4$.
