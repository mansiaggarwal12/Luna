# LUNA Modeling Dataset Specification & Validation Strategy

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Target Variable**: `target_next_cycle_length`  
**Dataset Source**: `data/processed/luna_ml_ready.csv` (1,490 rows, 45 columns, 148 unique participants)  
**Specification Date**: September 2026  
**Document Status**: Formal Modeling Contract & Validation Design (Pre-Training)  

---

## 1. Feature Contract & Column Taxonomy

Every column in `data/processed/luna_ml_ready.csv` is classified under strict information availability criteria at prediction time ($t$):

### 1.1 Summary Matrix

| Category | Column Count | Columns Included |
| :--- | :---: | :--- |
| **Target** | 1 | `target_next_cycle_length` |
| **Grouping / Traceability Only** | 2 | `ClientID`, `CycleNumber` |
| **Model Features ($X$)** | 34 | 12 Historical Numerical, 15 Historical Reproductive/Physiological, 7 Baseline Demographic/Protocol |
| **Dropped Features** | 8 | `client_height`, `client_weight`, `client_living_children`, `client_abortions`, `client_miscarriages`, `client_marital_status`, `client_education_years`, `prev_reproductive_category` |
| **Total** | **45** | |

---

### 1.2 Model Features ($X$ Candidate Pool)
These 34 features represent information **legitimately available before cycle $t+1$ begins**:

#### A. Longitudinal & Autoregressive Features (12 features)
1. `cycle_history_count`: Integer ($1 \dots 44$). Represents the depth/maturity of the participant's historical data at prediction time.
2. `prev_cycle_length`: Lag 1 duration in days ($LOC_t$). Completed immediately prior to target cycle. Primary autoregressive anchor ($r = +0.468$).
3. `prev_cycle_length_lag2`: Lag 2 duration in days ($LOC_{t-1}$). Available if history $\ge 2$ ($r = +0.500$).
4. `prev_cycle_length_lag3`: Lag 3 duration in days ($LOC_{t-2}$). Available if history $\ge 3$ ($r = +0.498$).
5. `rolling_mean_cycle_length`: Cumulative expanding mean of cycle lengths up to cycle $t$. Strongest individual predictive baseline ($r = +0.605$).
6. `rolling_median_cycle_length`: Cumulative expanding median of cycle lengths up to cycle $t$. Robust to anomalous single-cycle outliers ($r = +0.586$).
7. `rolling_std_cycle_length`: Expanding standard deviation up to cycle $t$. Quantifies individual cycle irregularity ($r = +0.347$).
8. `rolling_min_cycle_length`: Expanding minimum cycle length observed up to cycle $t$. Represents individual physiological floor ($r = +0.418$).
9. `rolling_max_cycle_length`: Expanding maximum cycle length observed up to cycle $t$. Represents individual physiological ceiling ($r = +0.529$).
10. `cycle_length_range`: Difference in days between rolling max and rolling min up to cycle $t$ ($r = +0.242$).
11. `cycle_length_variability`: Coefficient of variation ($\text{std} / \text{mean}$) of historical cycle length up to cycle $t$ ($r = +0.269$).
12. `recent_cycle_trend`: Recent cycle deviation from baseline ($LOC_t - \text{rolling\_mean}$). Captures physiological rebound dynamics (e.g., whether a delayed cycle is followed by a shorter rebound cycle).

#### B. Physiological & Biomarker Features of Recent Cycle (15 features)
13. `prev_ovulation_day`: Day of monitor-detected LH peak in cycle $t$. Critical determinant of cycle length ($r = +0.449$).
14. `rolling_mean_ovulation_day`: Expanding mean ovulation day up to cycle $t$ ($r = +0.519$).
15. `prev_luteal_phase_length`: Duration in days from ovulation to menses in cycle $t$ ($r = +0.096$).
16. `rolling_mean_luteal_phase`: Expanding mean luteal phase length up to cycle $t$. Measures luteal consistency ($r = +0.120$).
17. `prev_menses_length`: Bleeding duration in days of cycle $t$ ($r = +0.131$).
18. `rolling_mean_menses_length`: Expanding mean menses length up to cycle $t$ ($r = +0.144$).
19. `prev_total_menses_score`: Cumulative bleeding intensity score of cycle $t$ ($r = +0.122$).
20. `prev_first_day_of_high`: First day of monitor-detected elevated urinary estrogen in cycle $t$ ($r = +0.322$).
21. `prev_total_high_days`: Days of high estrogen prior to peak in cycle $t$ ($r = +0.071$).
22. `prev_total_peak_days`: Peak LH days detected by monitor in cycle $t$ ($r = +0.078$).
23. `prev_total_fertile_days`: Total fertile window days determined in cycle $t$ ($r = +0.110$).
24. `prev_had_peak`: Binary flag indicating whether LH peak was detected in cycle $t$ (separates ovulatory vs. anovulatory cycles).
25. `prev_unusual_bleeding`: Binary flag indicating mid-cycle spotting or abnormal bleeding in cycle $t$.
26. `prev_intercourse_days`: Total intercourse frequency during cycle $t$.
27. `prev_intercourse_fertile_window`: Binary flag indicating intercourse during the estimated fertile window of cycle $t$.

#### C. Baseline Demographics & Protocol Attributes (7 features)
28. `client_age`: Participant age at enrollment. Demonstrates a negative correlation with cycle length ($r = -0.205$), capturing physiological follicular decline.
29. `client_bmi`: Body Mass Index ($\text{kg/m}^2$) at enrollment. Established endocrine regulator affecting follicular development.
30. `client_pregnancies`: Total prior pregnancies (gravidity). Significant biological correlate of reproductive maturity ($r = -0.165$).
31. `client_breastfeeding`: Baseline lactation status. Prolactin elevation suppresses ovarian function and alters follicular phase duration.
32. `client_method_nfp`: Prior family planning method. Captures history of synthetic hormonal contraception vs. natural tracking.
33. `client_ethnicity`: Baseline demographic background.
34. `study_group`: Binary protocol assignment (`0.0`: ClearBlue Monitor arm, `1.0`: Cervical Mucus arm). Captures measurement instrumentation differences.

---

### 1.3 Grouping & Traceability Columns (NOT in $X$)
1. `ClientID`: String subject code. Must be excluded from $X$ to prevent identity memorization and cross-subject leakage. Retained exclusively as the `groups` array for `GroupKFold`.
2. `CycleNumber`: Longitudinal cycle sequence index ($1 \dots 44$). Strictly collinear with `cycle_history_count` in this dataset ($r = 1.0$). Excluded from $X$; retained exclusively as `cycle_order` for temporal split validation.

---

### 1.4 Excluded Features (DROP from Model)
1. `client_height`: **Dropped** due to severe multicollinearity and redundancy. Height alone does not predict cycle length ($r = -0.088$) and is already mathematically integrated into `client_bmi` ($\text{BMI} = \text{weight} / \text{height}^2$).
2. `client_weight`: **Dropped** due to severe collinearity with `client_bmi` ($r = 0.924$). Including both weight and BMI destabilizes linear models and splits feature importance unnecessarily in tree models.
3. `client_living_children`: **Dropped** due to near-perfect collinearity with `client_pregnancies` ($r = 0.936$). `client_pregnancies` is the broader biological indicator.
4. `client_abortions`: **Dropped** due to near-zero variance. 97.5% of non-null records are zero (mean: $0.03$, std: $0.18$), providing virtually zero predictive signal.
5. `client_miscarriages`: **Dropped** due to low variance and high missingness at baseline (859 of non-null records are 0.0, mean: $0.44$).
6. `client_marital_status`: **Dropped** because it is a non-physiological demographic artifact of the NFP study cohort (95.3% married among non-null records). Marital status has no biological mechanism determining menstrual follicular/luteal duration.
7. `client_education_years`: **Dropped** as a socioeconomic indicator with no biological causal link to cycle length ($r = 0.032$).
8. `prev_reproductive_category`: **Dropped** due to extreme imbalance (96.71% category `0.0` [Regular]). Furthermore, it is a discretized derivative of cycle length ($<25$, $25-35$, $>35$), which is already continuously represented by `prev_cycle_length`.

---

## 2. Formal Mathematical Definition of $X$ and $y$

```python
import pandas as pd

# Load processed dataset
df = pd.read_csv("data/processed/luna_ml_ready.csv")

# 1. Target Vector (y)
y = df["target_next_cycle_length"].copy()

# 2. Grouping and Temporal Tracking (Separate from X)
groups = df["ClientID"].copy()
cycle_order = df["CycleNumber"].copy()

# 3. Model Feature Matrix (X) - 34 validated features
feature_columns = [
    # Historical Numerical (12)
    "cycle_history_count",
    "prev_cycle_length",
    "prev_cycle_length_lag2",
    "prev_cycle_length_lag3",
    "rolling_mean_cycle_length",
    "rolling_median_cycle_length",
    "rolling_std_cycle_length",
    "rolling_min_cycle_length",
    "rolling_max_cycle_length",
    "cycle_length_range",
    "cycle_length_variability",
    "recent_cycle_trend",
    # Historical Reproductive / Physiological (15)
    "prev_ovulation_day",
    "rolling_mean_ovulation_day",
    "prev_luteal_phase_length",
    "rolling_mean_luteal_phase",
    "prev_menses_length",
    "rolling_mean_menses_length",
    "prev_total_menses_score",
    "prev_first_day_of_high",
    "prev_total_high_days",
    "prev_total_peak_days",
    "prev_total_fertile_days",
    "prev_had_peak",
    "prev_unusual_bleeding",
    "prev_intercourse_days",
    "prev_intercourse_fertile_window",
    # Baseline Demographic / Protocol (7)
    "client_age",
    "client_bmi",
    "client_pregnancies",
    "client_breastfeeding",
    "client_method_nfp",
    "client_ethnicity",
    "study_group",
]

X = df[feature_columns].copy()

# Verification of shapes
assert X.shape == (1490, 34), f"Unexpected X shape: {X.shape}"
assert y.shape == (1490,), f"Unexpected y shape: {y.shape}"
assert len(groups) == 1490
assert len(cycle_order) == 1490
```

---

## 3. Missing-Value Analysis & Recommended Strategy

### 3.1 Inventory of Missingness in $X$

| Feature | Missing Count | Missing Pct | Root Cause |
| :--- | :---: | :---: | :--- |
| `prev_cycle_length_lag2` | 148 | 9.93% | **Structural**: First cycle recorded for each participant ($N=1$) |
| `prev_cycle_length_lag3` | 282 | 18.93% | **Structural**: First two cycles recorded for each participant ($N \le 2$) |
| `rolling_std_cycle_length` | 148 | 9.93% | **Structural**: Sample variance requires $N \ge 2$; undefined at Cycle 1 |
| `cycle_length_variability` | 148 | 9.93% | **Structural**: Ratio ($\text{std}/\text{mean}$) undefined at Cycle 1 |
| `prev_first_day_of_high` | 224 | 15.03% | **Biological/Protocol**: No high days detected or Mucus-only arm |
| `prev_ovulation_day` | 125 | 8.39% | **Biological**: Anovulatory cycle (no monitor LH peak detected) |
| `prev_luteal_phase_length` | 125 | 8.39% | **Biological**: Ovulation not detected; luteal phase undefined |
| `prev_total_fertile_days` | 27 | 1.81% | **Biological/Protocol**: Monitoring anomalies |
| `prev_unusual_bleeding` | 18 | 1.21% | **Observational**: Unrecorded spotting status |
| `rolling_mean_ovulation_day` | 15 | 1.01% | **Biological**: Participant had no prior ovulatory cycles |
| `rolling_mean_luteal_phase` | 15 | 1.01% | **Biological**: Participant had no prior ovulatory cycles |
| `prev_total_peak_days` | 12 | 0.81% | **Protocol**: Monitor peak recording gap |
| `prev_total_high_days` | 10 | 0.67% | **Protocol**: Monitor high recording gap |
| `prev_menses_length` | 3 | 0.20% | **Observational**: Rare unrecorded menses duration |
| `prev_total_menses_score` | 3 | 0.20% | **Observational**: Rare unrecorded bleeding score |
| `client_bmi` | 315 | 21.14% | **Intake Survey**: 21 clients did not report intake height/weight |
| `client_ethnicity` | 256 | 17.18% | **Intake Survey**: Unreported ethnicity |
| `client_age` | 245 | 16.44% | **Intake Survey**: 21 clients did not complete intake survey |
| `client_pregnancies` | 245 | 16.44% | **Intake Survey**: 21 clients did not complete intake survey |
| `client_breastfeeding` | 245 | 16.44% | **Intake Survey**: 21 clients did not complete intake survey |
| `client_method_nfp` | 245 | 16.44% | **Intake Survey**: 21 clients did not complete intake survey |

---

### 3.2 Recommended Imputation Architecture

We recommend tailoring imputation to model family:

#### A. Tree-Based Models (LightGBM, XGBoost, CatBoost, HistGradientBoosting)
* **Strategy**: **Native Missing-Value Handling (No Manual Imputation)**.
* **Technical Justification**: Tree algorithms treat missing values as informative signals. At every split, instances with missing values are directed to the branch that minimizes training loss. 
  * For structural lag missingness, tree algorithms naturally separate cold-start users (Cycle 1) from experienced trackers.
  * For biological missingness (`prev_ovulation_day`), the missingness itself indicates an anovulatory cycle, which the model pairs with `prev_had_peak == 0`. Imputing an artificial number (like 14 or 0) would inject physiological falsehoods.

#### B. Linear / Regularized Models (Ridge, Lasso, ElasticNet, SVR, MLP)
Linear models crash on `NaN`. We recommend a domain-aware two-step pipeline:
1. **Structural Lags**:
   * For `prev_cycle_length_lag2`: Impute with `prev_cycle_length` (the most recent historical proxy) and add a binary indicator `missing_lag2`.
   * For `prev_cycle_length_lag3`: Impute with `prev_cycle_length_lag2` (or `rolling_mean_cycle_length`) and add `missing_lag3`.
   * For `rolling_std_cycle_length` and `cycle_length_variability`: Impute with the cohort median ($1.92$ days, $0.07$) and add `is_first_cycle`.
2. **Biological & Clinical Features**:
   * Median imputation across valid cycles (`prev_ovulation_day`: Day 15; `prev_luteal_phase_length`: 13 days; `client_age`: 32.0; `client_bmi`: 24.36; `client_pregnancies`: 3.0).
   * Preserve missingness indicators (`SimpleImputer(strategy='median', add_indicator=True)`).
3. **Categorical Baseline Fields**:
   * Impute missing categorical survey responses with a dedicated `"Missing" / -1` class.

---

## 4. Categorical Feature Encoding Strategy

The 7 non-continuous / categorical features in $X$ fall into three distinct types:

| Feature Name | Native State | Recommended Encoding Strategy |
| :--- | :--- | :--- |
| `study_group` | Binary (`0.0`: Monitor, `1.0`: Mucus) | **Pass-Through**: Already numeric binary 0/1. |
| `prev_had_peak` | Binary (`0.0`: No Peak, `1.0`: Peak) | **Pass-Through**: Already numeric binary 0/1. |
| `prev_intercourse_fertile_window` | Binary (`0.0`: No, `1.0`: Yes) | **Pass-Through**: Already numeric binary 0/1. |
| `prev_unusual_bleeding` | Binary (`0.0`: No, `1.0`: Yes, `NaN`) | **Binary with NaN as 0**: Spotting is rare (6%); absence of record is treated as no unusual bleeding. |
| `client_breastfeeding` | Multi-class (6 levels + `NaN`) | **One-Hot Encoding** (`is_breastfeeding_yes`, `is_breastfeeding_partial`, `breastfeeding_unknown`) or Native Categorical in CatBoost/LightGBM. |
| `client_method_nfp` | Multi-class (7 levels + `NaN`) | **One-Hot Encoding** for major classes (NFP: 65.7%, None: 5.2%, Abstinence: 4.8%, Barrier: 2.5%, Other/Unknown: 21.8%) or Native Categorical. |
| `client_ethnicity` | Multi-class (5 levels + `NaN`) | **One-Hot Encoding** or **Native Categorical**. |

---

## 5. Dual Validation Strategy Design

Because the dataset comprises repeated, longitudinal cycles recorded from 148 women, naive random cross-validation (e.g. standard `KFold` or random `train_test_split`) is **strictly prohibited**. Shuffling rows across folds guarantees that cycles from the same woman appear in both train and test sets, causing severe group data leakage.

We design two complementary validation strategies to evaluate distinct deployment conditions:

```
                          LUNA VALIDATION STRATEGY
                                     │
         ┌───────────────────────────┴───────────────────────────┐
         ▼                                                       ▼
   STRATEGY A: GroupKFold                                  STRATEGY B: Temporal Walk-Forward
  [Participant-Held-Out]                                  [Personalized Longitudinal]
         │                                                       │
  • Evaluates UNSEEN women                                • Evaluates RETURNING users
  • Cold-Start Onboarding                                • Personalization curve over time
  • 5-Fold split on ClientID                             • Train on t <= K; test on t > K
  • Zero participant overlap                              • Zero temporal leakage
```

---

### 5.1 Strategy A: Participant-Held-Out Evaluation (`GroupKFold` on `ClientID`)

#### Implementation
* Use `sklearn.model_selection.GroupKFold(n_splits=5)` grouping on `groups = df['ClientID']`.
* In each of the 5 folds:
  * **Train Set**: ~1,192 cycle records from 118–119 participants.
  * **Validation Set**: ~298 cycle records from 29–30 participants.
  * **Participant Overlap**: Exactly **0**. No woman in validation has ever been seen by the training algorithm.

#### Mathematical Guarantee
$$\text{Clients}(\text{Train}_k) \cap \text{Clients}(\text{Val}_k) = \emptyset \quad \forall k \in \{1, \dots, 5\}$$

#### Why Strategy A is Necessary
Strategy A simulates the **new user onboarding experience**. When a new customer downloads LUNA, the app has zero historical tracked cycles for that individual. Strategy A answers:
> *"How accurately can LUNA predict next-cycle length for a brand-new user relying solely on population priors, baseline demographics, and initial survey responses?"*

---

### 5.2 Strategy B: Temporal / Personalization Walk-Forward Evaluation

#### Implementation
* For every participant in the cohort, cycle history is split along the temporal axis ($t$):
  * **Historical Training Partition**: Cycles $1 \dots K$ (e.g., $K=4$).
  * **Evaluation Partition**: Subsequent cycles $K+1 \dots N$.
* Alternatively, an expanding walk-forward split evaluates prediction performance stratified by cycle maturity:
  $$\text{Train on } \text{history} \le t \longrightarrow \text{Predict on } \text{history} = t+1$$

#### Temporal Guarantee
$$\max(\text{CycleNumber}_{\text{train}}) < \min(\text{CycleNumber}_{\text{test}}) \quad \text{within each participant}$$

#### Why Strategy B is Necessary
Strategy B simulates the **active, returning user experience**. In production, LUNA's core value proposition is that it learns each woman's personalized biological baseline over time. As a user charts month after month, her rolling mean, variance, and trend update. Strategy B answers:
> *"How much does prediction error decrease as a user logs 2, 3, 5, or 10 cycles in LUNA?"*

---

## 6. Primary Evaluation Benchmark Decision

### The Product Question
> **"How accurately can LUNA predict a future cycle for users based on information available before that cycle?"**

### Evaluation Hierarchy & Decision

We designate **Strategy A (`GroupKFold` on `ClientID`)** as the **Primary Model Selection Benchmark**, supported by **Strategy B (Temporal Personalization Analysis)** as the **Primary Product Metric**:

```text
PRIMARY SELECTION BENCHMARK:
Strategy A (5-Fold GroupKFold on ClientID)
  └── Role: Model Selection, Hyperparameter Tuning, and Leakage Gatekeeper.
  └── Justification: It provides the most mathematically rigorous, leak-free proof 
      that a model has learned true biological signals rather than memorizing individual quirks.

PRIMARY PRODUCT METRIC:
Strategy B (Longitudinal Personalization Curve)
  └── Role: Customer Value Reporting & Maturity Calibration.
  └── Justification: Quantifies MAE/RMSE stratified by cycle_history_count (t=1, t=2, t=3, t>=4).
```

### Why Strategy A Must Be the Primary Gatekeeper
1. **Prevents Overfitting to Subject Identity**: If an algorithm simply memorizes that user `nfp8020` has an average cycle of 27 days, it would score artificially high on random or un-grouped splits. Strategy A completely eliminates this illusion by testing on 100% unseen women.
2. **Clinical Reliability**: In women's reproductive healthcare, predicting for a newly registered user without prior data is the most critical and challenging scenario. If a model fails on unseen participants, it cannot be trusted in production.
3. **Industry Standard for Tabular Healthcare ML**: Medical regulators and peer reviewers require cross-subject validation to verify model generalizability.

### Stratified Metric Reporting Plan
When models are trained in the next phase, we will report:
* **Overall GroupKFold MAE and RMSE** (Cross-subject benchmark).
* **Maturity-Stratified MAE**:
  * Cold Start ($t = 1$, $N = 148$ cycles): Baseline population prediction error.
  * Early History ($t = 2 \dots 3$, $N = 260$ cycles): First personalization gain.
  * Mature History ($t \ge 4$, $N = 1,082$ cycles): Fully personalized longitudinal error.

---

## 7. Modeling Specification Summary

```text
=============================================================================
LUNA MODELING SPECIFICATION CONTRACT
=============================================================================
Target:                  target_next_cycle_length (Continuous, 18.0 - 54.0 days)
Feature Matrix X:        34 features (12 historical numerical, 15 reproductive, 7 baseline)
Grouping Array:          ClientID (148 unique women, GroupKFold only)
Temporal Order Array:    CycleNumber (1 to 44, walk-forward tracking only)
Observation Count:       1,490 valid training pairs

Missing Values Strategy: 
  - Tree Models:         Native handling (no manual imputation; preserves structural signals)
  - Linear Models:       Domain fallback (Lag2 <- Lag1, Lag3 <- Lag2, median imputation + indicators)

Categorical Strategy:    One-Hot Encoding or Native Categorical (study_group, breastfeeding, method, ethnicity)

Primary Validation:      5-Fold GroupKFold on ClientID (Zero participant leakage)
Secondary Validation:    Longitudinal Personalization Curve (Stratified by cycle_history_count)
=============================================================================
```
