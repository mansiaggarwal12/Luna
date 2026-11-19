# LUNA Machine Learning Dataset Audit Report

**Dataset Audited**: `data/processed/luna_ml_ready.csv`  
**Date**: September 2026  
**Auditor**: Antigravity AI Coding Assistant  
**Target Variable**: `target_next_cycle_length`  
**Objective**: Comprehensive data integrity, distribution, longitudinal coherence, and leakage audit prior to model training.

---

## 1. Dataset Overview & Dimensions

* **Total Observations (Rows)**: 1,490
* **Total Columns**: 45
* **Data Types**:
  * `object` / `str`: 1 (`ClientID`)
  * `int64`: 1 (`cycle_history_count`)
  * `float64`: 43
* **Duplicate Rows (All Columns)**: 0 (No duplicate rows exist)
* **Duplicate Keys (`ClientID`, `CycleNumber`)**: 0 (Every participant-cycle observation is unique)
* **Unique Participants (`ClientID`)**: 148 women
  *(Note: Out of 159 women in the raw cohort, 11 participants had only 1 cycle recorded and therefore had no subsequent cycle $t+1$ to serve as a target. The remaining 148 participants contribute valid training pairs).*
* **Cycles Observed per Participant**:
  * Min: 1 cycle
  * Max: 44 cycles
  * Mean: 10.07 cycles
  * Median: 11.0 cycles
  * 25th Percentile: 5.0 cycles
  * 75th Percentile: 13.0 cycles
* **Cycle Number Range**:
  * Min: `1.0`
  * Max: `44.0`
* **Target Statistics (`target_next_cycle_length`)**:
  * Min: `18.0` days
  * Max: `54.0` days
  * Mean: `29.246` days
  * Median: `28.0` days
  * Standard Deviation: `3.879` days
  * Nulls: `0` (100% complete)

---

## 2. Feature Classification & Inventory

Every column in `data/processed/luna_ml_ready.csv` is categorized by its functional and domain role:

| Column Name | Dtype | Category | Role in Modeling |
| :--- | :---: | :--- | :--- |
| `ClientID` | `str` | **Identifier** | Keep only for participant-level splitting / GroupKFold |
| `CycleNumber` | `float64` | **Temporal / Order** | Sequence tracking / Chronological split validation |
| `cycle_history_count` | `int64` | **Historical Numerical** | Historical data depth indicator ($1 \dots t$) |
| `prev_cycle_length` | `float64` | **Historical Numerical** | Autoregressive Lag 1 cycle length |
| `prev_cycle_length_lag2` | `float64` | **Historical Numerical** | Autoregressive Lag 2 cycle length |
| `prev_cycle_length_lag3` | `float64` | **Historical Numerical** | Autoregressive Lag 3 cycle length |
| `rolling_mean_cycle_length` | `float64` | **Historical Numerical** | Expanding historical mean cycle length |
| `rolling_median_cycle_length` | `float64` | **Historical Numerical** | Expanding historical median cycle length |
| `rolling_std_cycle_length` | `float64` | **Historical Numerical** | Expanding historical cycle length std dev |
| `rolling_min_cycle_length` | `float64` | **Historical Numerical** | Expanding minimum historical cycle length |
| `rolling_max_cycle_length` | `float64` | **Historical Numerical** | Expanding maximum historical cycle length |
| `cycle_length_range` | `float64` | **Historical Numerical** | Range (max - min) of historical cycles |
| `cycle_length_variability` | `float64` | **Historical Numerical** | Coefficient of variation (`std / mean`) |
| `recent_cycle_trend` | `float64` | **Historical Numerical** | Current cycle deviation from baseline (`LOC - mean`) |
| `prev_menses_length` | `float64` | **Historical Reproductive** | Bleeding duration in days of cycle $t$ |
| `rolling_mean_menses_length` | `float64` | **Historical Reproductive** | Expanding mean menses duration |
| `prev_ovulation_day` | `float64` | **Historical Reproductive** | Monitor-estimated ovulation day in cycle $t$ |
| `rolling_mean_ovulation_day` | `float64` | **Historical Reproductive** | Expanding mean ovulation day |
| `prev_luteal_phase_length` | `float64` | **Historical Reproductive** | Luteal phase length in days of cycle $t$ |
| `rolling_mean_luteal_phase` | `float64` | **Historical Reproductive** | Expanding mean luteal phase duration |
| `prev_total_menses_score` | `float64` | **Historical Reproductive** | Bleeding intensity score of cycle $t$ |
| `prev_intercourse_days` | `float64` | **Historical Reproductive** | Number of intercourse days in cycle $t$ |
| `prev_intercourse_fertile_window` | `float64` | **Historical Reproductive** | Binary flag: intercourse during fertile window |
| `prev_unusual_bleeding` | `float64` | **Historical Reproductive** | Binary flag: mid-cycle spotting in cycle $t$ |
| `prev_had_peak` | `float64` | **Historical Reproductive** | Binary flag: LH peak detected in cycle $t$ |
| `prev_reproductive_category` | `float64` | **Historical Reproductive** | Category classification of cycle $t$ |
| `prev_first_day_of_high` | `float64` | **Historical Reproductive** | Day monitor detected elevated estrogen |
| `prev_total_high_days` | `float64` | **Historical Reproductive** | Total high estrogen days recorded |
| `prev_total_peak_days` | `float64` | **Historical Reproductive** | Total LH peak days recorded |
| `prev_total_fertile_days` | `float64` | **Historical Reproductive** | Total calculated fertile days |
| `client_age` | `float64` | **Demographic / Static** | Participant age at baseline |
| `client_bmi` | `float64` | **Demographic / Static** | Participant BMI at baseline |
| `client_height` | `float64` | **Demographic / Static** | Participant height in inches |
| `client_weight` | `float64` | **Demographic / Static** | Participant weight in pounds |
| `client_pregnancies` | `float64` | **Demographic / Static** | Total previous pregnancies prior to study |
| `client_living_children` | `float64` | **Demographic / Static** | Number of living biological children |
| `client_miscarriages` | `float64` | **Demographic / Static** | Number of prior spontaneous miscarriages |
| `client_abortions` | `float64` | **Demographic / Static** | Number of prior induced abortions |
| `client_breastfeeding` | `float64` | **Demographic / Static** | Baseline breastfeeding category |
| `client_method_nfp` | `float64` | **Demographic / Static** | Baseline family planning method code |
| `client_marital_status` | `float64` | **Demographic / Static** | Baseline marital status code |
| `client_ethnicity` | `float64` | **Demographic / Static** | Baseline ethnicity code |
| `client_education_years` | `float64` | **Demographic / Static** | Baseline education category code |
| `study_group` | `float64` | **Demographic / Static** | Protocol arm (`0`: Monitor, `1`: Mucus) |
| `target_next_cycle_length` | `float64` | **Target** | Prediction target: length of cycle $t+1$ |

---

## 3. Rigorous Data Leakage Verification

Audit of every feature confirms **zero target leakage**:

### 3.1 Mathematical Independence
* We tested whether `target_next_cycle_length` could be reconstructed from any mathematical or linear combination of the 44 feature columns.
* A multi-variable Ordinary Least Squares (OLS) linear model across all 44 features yielded an $R^2$ of only **0.3806**. No deterministic equation or linear dependency exists.

### 3.2 Verification of Rolling and Historical Windows
* **Backward-looking verification**: For every row $i$ of every client, we computed the exact cumulative average of cycle lengths:
  $$\mu_{i} = \frac{1}{i+1}\sum_{k=0}^{i} \text{prev\_cycle\_length}_k$$
  In all 1,490 rows, `rolling_mean_cycle_length` matched $\mu_i$ with zero deviation ($0.000$ error).
* **Quarantine check**: No rolling metric incorporates the target outcome $LOC_{t+1}$. Instances where a rolling mean numerically coincided with an expanded window including the target occurred solely when the target cycle happened by physiological chance to equal the historical average.

### 3.3 Quarantine of Cycle $t+1$ Physiological Markers
* Cycle $t+1$ physiological markers (such as ovulation day, luteal phase length, menses length, and bleeding score of cycle $t+1$) are **completely absent** from row $t$.
* Features in row $t$ describe cycle $t$ and preceding cycles ($t-1, t-2, \dots$), representing information known to the user before cycle $t+1$ begins.

### 3.4 Raw Aggregate Leakage Elimination
* Raw study-wide summary variables (`MeanCycleLength`, `MeanMensesLength`, `MeanBleedingIntensity`), which were computed across all cycles including future ones, were completely excluded from the dataset.

---

## 4. Participant & Longitudinal Structure Analysis

* **Participant Identification**: `ClientID` uniquely designates each woman/couple. Across the 1,490 observations, the 148 unique participants contribute an average of 10.07 cycles each.
* **Chronological Sequence**: Within every `ClientID`, `CycleNumber` is strictly monotonically increasing ($1, 2, 3, \dots, N$).
  * Chronological ordering errors: **0**
  * Gaps or skipped cycle numbers: **0**
* **Duplicate Keys**: Zero duplicate `(ClientID, CycleNumber)` instances exist in the processed dataset.
* **Data Splitting Guidance**:
  > [!IMPORTANT]
  > Because multiple rows belong to the same woman, **standard random train/test splitting will cause severe data leakage** across the participant dimension (group leakage). Train/validation/test splits must use `GroupKFold` or `GroupShuffleSplit` on `ClientID`. `ClientID` must never be supplied as an input feature to the regression algorithm.

---

## 5. Categorical Variable Distributions

Six categorical variables were audited in their raw coded representations:

### 1. `prev_reproductive_category` (0 missing)
* `0.0` (Regular 25–35 days): 1,441 (96.71%)
* `1.0` (Long >35 days): 43 (2.89%)
* `2.0` (Short <25 days): 3 (0.20%)
* `9.0` (Other): 3 (0.20%)
* *Audit Insight*: Heavily imbalanced (96.7% regular). Low variance limits its predictive power.

### 2. `client_breastfeeding` (245 missing [16.44%])
* `0.0` (No): 1,129 (75.77%)
* `2.0` (Partial): 88 (5.91%)
* `6.0` (Postpartum / Other): 12 (0.81%)
* `3.0` (Total): 9 (0.60%)
* `4.0` (N/A): 7 (0.47%)
* `NaN` (Unrecorded at intake): 245 (16.44%)

### 3. `client_method_nfp` (245 missing [16.44%])
* `9.0` (Natural Family Planning): 979 (65.70%)
* `0.0` (None): 78 (5.23%)
* `8.0` (Abstinence): 71 (4.77%)
* `7.0` (Withdrawal): 47 (3.15%)
* `4.0` (Barrier): 38 (2.55%)
* `10.0` (Other): 19 (1.28%)
* `6.0` (Breastfeeding): 13 (0.87%)
* `NaN` (Unrecorded at intake): 245 (16.44%)

### 4. `client_marital_status` (245 missing [16.44%])
* `0.0` (Married): 1,187 (79.66%)
* `2.0` (Engaged): 43 (2.89%)
* `1.0` (Single): 15 (1.01%)
* `NaN` (Unrecorded at intake): 245 (16.44%)

### 5. `client_ethnicity` (256 missing [17.18%])
* `0.0` (Euro-American): 1,102 (73.96%)
* `5.0` (Other): 58 (3.89%)
* `3.0` (Hispanic-American): 37 (2.48%)
* `1.0` (Asian-American): 24 (1.61%)
* `2.0` (Native-American): 13 (0.87%)
* `NaN` (Unrecorded at intake): 256 (17.18%)

### 6. `study_group` (0 missing)
* `0.0` (Fertility Monitor Arm): 920 (61.74%)
* `1.0` (Cervical Mucus Arm): 570 (38.26%)

---

## 6. Numerical Feature Distributions & Outliers

Comprehensive descriptive statistics across all numerical features:

| Feature Name | Count | Missing | Min | Median | Mean | Max | Std | IQR | Outlier / Integrity Assessment |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `CycleNumber` | 1,490 | 0 (0.0%) | 1.00 | 7.00 | 7.84 | 44.00 | 6.51 | 7.00 | Clean sequence index. |
| `cycle_history_count` | 1,490 | 0 (0.0%) | 1.00 | 7.00 | 7.84 | 44.00 | 6.51 | 7.00 | Clean cumulative count. |
| `prev_cycle_length` | 1,490 | 0 (0.0%) | 18.00 | 29.00 | 29.30 | 51.00 | 3.89 | 4.00 | Plausible clinical bounds. |
| `prev_cycle_length_lag2` | 1,342 | 148 (9.9%) | 18.00 | 28.00 | 29.24 | 51.00 | 3.83 | 4.00 | Nulls only at Cycle 1. |
| `prev_cycle_length_lag3` | 1,208 | 282 (18.9%) | 18.00 | 28.00 | 29.22 | 51.00 | 3.78 | 4.00 | Nulls only at Cycles 1–2. |
| `rolling_mean_cycle_length` | 1,490 | 0 (0.0%) | 24.00 | 28.86 | 29.42 | 48.00 | 3.02 | 4.50 | Strongest predictor ($r = 0.605$). |
| `rolling_median_cycle_length` | 1,490 | 0 (0.0%) | 23.00 | 29.00 | 29.31 | 48.00 | 3.05 | 4.00 | Robust baseline metric. |
| `rolling_std_cycle_length` | 1,342 | 148 (9.9%) | 0.00 | 1.92 | 2.26 | 11.31 | 1.40 | 1.61 | Nulls only at Cycle 1 ($N=1$). |
| `rolling_min_cycle_length` | 1,490 | 0 (0.0%) | 18.00 | 26.00 | 26.76 | 48.00 | 3.12 | 3.00 | Historical floor. |
| `rolling_max_cycle_length` | 1,490 | 0 (0.0%) | 24.00 | 31.00 | 32.39 | 51.00 | 4.46 | 6.00 | Historical ceiling. |
| `cycle_length_range` | 1,490 | 0 (0.0%) | 0.00 | 5.00 | 5.63 | 32.00 | 4.39 | 5.00 | Range increases with cycle count. |
| `cycle_length_variability` | 1,342 | 148 (9.9%) | 0.00 | 0.07 | 0.08 | 0.36 | 0.04 | 0.05 | Relative coefficient of variation. |
| `recent_cycle_trend` | 1,490 | 0 (0.0%) | -11.00 | 0.00 | -0.12 | 18.43 | 2.38 | 2.09 | Centered at 0; oscillation signal. |
| `prev_menses_length` | 1,487 | 3 (0.2%) | 2.00 | 5.00 | 5.24 | 15.00 | 1.26 | 2.00 | 15d is long bleeding; plausible. |
| `rolling_mean_menses_length` | 1,490 | 0 (0.0%) | 2.00 | 5.20 | 5.34 | 15.00 | 1.07 | 1.25 | Steady physiological setpoint. |
| `prev_ovulation_day` | 1,365 | 125 (8.4%) | 8.00 | 15.00 | 15.94 | 29.00 | 3.53 | 4.00 | Missing in anovulatory cycles. |
| `rolling_mean_ovulation_day` | 1,475 | 15 (1.0%) | 10.50 | 15.60 | 16.20 | 29.00 | 3.09 | 4.14 | Missing only if no prior peak. |
| `prev_luteal_phase_length` | 1,365 | 125 (8.4%) | 1.00 | 13.00 | 13.29 | 41.00 | 2.60 | 2.00 | 41d is extreme; likely early loss. |
| `rolling_mean_luteal_phase` | 1,475 | 15 (1.0%) | 5.00 | 13.00 | 13.16 | 23.90 | 1.81 | 2.11 | High individual stability. |
| `prev_total_menses_score` | 1,487 | 3 (0.2%) | 2.00 | 10.00 | 9.85 | 24.00 | 2.78 | 3.00 | Normal bell curve. |
| `prev_intercourse_days` | 1,490 | 0 (0.0%) | 0.00 | 4.00 | 4.16 | 20.00 | 2.99 | 4.00 | Behavioral tracking; clean. |
| `prev_intercourse_fertile_window` | 1,490 | 0 (0.0%) | 0.00 | 0.00 | 0.37 | 1.00 | 0.48 | 1.00 | Binary 0/1. |
| `prev_unusual_bleeding` | 1,472 | 18 (1.2%) | 0.00 | 0.00 | 0.06 | 1.00 | 0.24 | 0.00 | 6% prevalence of spotting. |
| `prev_had_peak` | 1,490 | 0 (0.0%) | 0.00 | 1.00 | 0.92 | 1.00 | 0.27 | 0.00 | 92% ovulatory peak detection. |
| `prev_first_day_of_high` | 1,266 | 224 (15.0%) | 5.00 | 11.00 | 11.75 | 26.00 | 3.23 | 3.00 | Monitor marker; clean. |
| `prev_total_high_days` | 1,480 | 10 (0.7%) | 0.00 | 3.00 | 4.25 | 22.00 | 3.51 | 3.00 | Monitor marker; clean. |
| `prev_total_peak_days` | 1,478 | 12 (0.8%) | 0.00 | 2.00 | 1.94 | 13.00 | 1.21 | 0.00 | Peaks clustered tightly at 2. |
| `prev_total_fertile_days` | 1,463 | 27 (1.8%) | 0.00 | 7.00 | 8.01 | 24.00 | 3.21 | 3.50 | Fertile window duration. |
| `client_age` | 1,245 | 245 (16.4%) | 21.00 | 32.00 | 32.11 | 43.00 | 5.45 | 8.00 | Normal reproductive adult range. |
| `client_bmi` | 1,175 | 315 (21.1%) | 18.01 | 24.36 | 25.17 | 49.92 | 5.03 | 6.20 | $49.92$ is severe obesity; valid. |
| `client_height` | 1,189 | 301 (20.2%) | 59.00 | 65.00 | 65.04 | 72.00 | 2.44 | 4.00 | $4'11"$ to $6'0"$; clean. |
| `client_weight` | 1,189 | 301 (20.2%) | 104.00 | 145.00 | 151.08 | 300.00 | 29.78 | 40.00 | 104 to 300 lbs; clean. |
| `client_pregnancies` | 1,245 | 245 (16.4%) | 0.00 | 3.00 | 2.97 | 10.00 | 2.32 | 4.00 | Parity: 0 to 10; plausible. |
| `client_living_children` | 1,245 | 245 (16.4%) | 0.00 | 3.00 | 2.55 | 8.00 | 1.88 | 3.00 | Parity: 0 to 8; plausible. |
| `client_miscarriages` | 1,229 | 261 (17.5%) | 0.00 | 0.00 | 0.44 | 4.00 | 0.80 | 1.00 | 0 to 4; plausible. |
| `client_abortions` | 1,229 | 261 (17.5%) | 0.00 | 0.00 | 0.03 | 2.00 | 0.18 | 0.00 | 96.3% zero; rare event. |
| `client_education_years` | 1,201 | 289 (19.4%) | 2.00 | 9.00 | 8.35 | 9.00 | 0.80 | 1.00 | Coded 2 to 9 (college/grad). |

---

## 7. Target Variable Analysis (`target_next_cycle_length`)

### 7.1 Distribution & Summary Statistics
* **Count**: 1,490
* **Missing**: 0 (0.00%)
* **Min**: 18.0 days
* **Max**: 54.0 days
* **Mean**: 29.246 days
* **Median**: 28.0 days
* **Standard Deviation**: 3.879 days
* **Skewness**: +1.32 (mild positive right skew, typical of biological duration data)
* **Kurtosis**: 3.45 (light tail, no pathological infinities)

### 7.2 Percentile Table
| Percentile | Value (Days) | Clinical Interpretation |
| :---: | :---: | :--- |
| **1st** | 23.0 | Very short cycle (polymenorrhea threshold) |
| **5th** | 25.0 | Lower bound of clinical normal range |
| **10th** | 25.0 | Lower normal |
| **25th (Q1)** | 27.0 | Median normal follicular development |
| **50th (Median)** | 28.0 | Exact textbook human cycle median |
| **75th (Q3)** | 31.0 | Upper quartile |
| **90th** | 34.0 | Upper bound of clinical regular range (35d) |
| **95th** | 37.0 | Mildly prolonged cycle (oligomenorrhea) |
| **99th** | 42.0 | Prolonged cycle (delayed ovulation) |

### 7.3 Binned Frequency Histogram
```text
Range (Days)  Count    Pct    ASCII Distribution
[15, 20)          3   0.2%   | 
[20, 25)         71   4.8%   | #######
[25, 28)        461  30.9%   | ##############################################
[28, 30)        383  25.7%   | ######################################
[30, 32)        239  16.0%   | #######################
[32, 35)        193  13.0%   | ###################
[35, 40)        105   7.0%   | ##########
[40, 45)         29   1.9%   | ##
[45, 55)          6   0.4%   | 
```

### 7.4 Regression Suitability Assessment
* **Suitability**: **Highly Suitable for Regression**.
* The distribution is unimodal, continuous, bounded within physiological reality, and free of extreme artificial spikes.
* **Transformation Recommendation**: Regression models can directly optimize on raw cycle days using standard loss functions (Mean Absolute Error [MAE] or Root Mean Squared Error [RMSE]). A log transformation ($\log(LOC)$) is an optional experiment for linear/ridge baselines to mitigate the slight right skew ($+1.32$), but is not required for gradient boosted trees.

---

## 8. Longitudinal Integrity Verification

We evaluated the sequential integrity of features across all 148 participants:

1. **Lag Alignment Consistency**:
   * `prev_cycle_length_lag2`:
     * Missing on Cycle 1: Exactly 148 instances (100% of Cycle 1 rows).
     * Missing on Cycles 2+: **0** instances.
   * `prev_cycle_length_lag3`:
     * Missing on Cycles 1–2: Exactly 282 instances (100% of Cycles 1–2 rows).
     * Missing on Cycles 3+: **0** instances.
2. **Rolling Statistics Stability**:
   * `rolling_std_cycle_length` and `cycle_length_variability`: Missing on Cycle 1 only (148 rows) because sample variance cannot be computed on $N=1$. Present and continuous for all subsequent cycles.
3. **Sequential Target Match**:
   * For every client and consecutive cycle $t$, we verified:
     $$\text{target\_next\_cycle\_length}_t == \text{prev\_cycle\_length}_{t+1}$$
   * Target alignment mismatches: **0** across all 1,490 rows.

---

## 9. Final Modeling Recommendations

### A. KEEP (Recommended Input Features)
These columns provide leak-free, physiologically validated predictive signals:
1. **Autoregressive Lags**:
   * `prev_cycle_length` ($r = +0.468$)
   * `prev_cycle_length_lag2` ($r = +0.500$)
   * `prev_cycle_length_lag3` ($r = +0.498$)
2. **Personalized Historical Baselines**:
   * `rolling_mean_cycle_length` ($r = +0.605$)
   * `rolling_median_cycle_length` ($r = +0.586$)
   * `rolling_min_cycle_length` ($r = +0.418$)
   * `rolling_max_cycle_length` ($r = +0.529$)
   * `cycle_length_range` ($r = +0.242$)
   * `rolling_std_cycle_length` ($r = +0.347$)
   * `cycle_length_variability` ($r = +0.269$)
   * `recent_cycle_trend` ($r = -0.004$)
   * `cycle_history_count`
3. **Physiological Markers of Recent Cycle**:
   * `prev_ovulation_day` ($r = +0.449$)
   * `rolling_mean_ovulation_day` ($r = +0.519$)
   * `prev_luteal_phase_length` ($r = +0.096$)
   * `rolling_mean_luteal_phase` ($r = +0.120$)
   * `prev_menses_length` ($r = +0.131$)
   * `rolling_mean_menses_length` ($r = +0.144$)
   * `prev_total_menses_score` ($r = +0.122$)
   * `prev_first_day_of_high` ($r = +0.322$)
   * `prev_total_high_days` ($r = +0.071$)
   * `prev_total_peak_days` ($r = +0.078$)
   * `prev_total_fertile_days` ($r = +0.110$)
   * `prev_had_peak`
   * `prev_unusual_bleeding`
   * `prev_intercourse_days`
   * `prev_intercourse_fertile_window`
4. **Key Baseline Demographics**:
   * `client_age` ($r = -0.205$, captures ovarian reserve decline)
   * `client_bmi`
   * `client_pregnancies` ($r = -0.165$)
   * `client_living_children` ($r = -0.173$)
   * `study_group`

---

### B. DROP FROM MODEL (Do Not Use as Input Features)
1. `ClientID`: Alphanumeric subject code. Must be excluded from features to prevent identity memorization.
2. `CycleNumber`: Collinear with `cycle_history_count` ($r = 1.0$).
3. `client_height`, `client_weight`: Redundant with `client_bmi`.
4. `prev_reproductive_category`: 96.7% one category (`0.0`), adding negligible variance.
5. `client_abortions`: 96.3% zero, mean 0.03; degenerate signal.
6. `client_miscarriages`: Mean 0.44; high missingness with negligible feature importance.
7. `client_marital_status`: 79.7% one category; demographic artifact of NFP study.
8. `client_education_years`: Socioeconomic marker with weak physiological link.

---

### C. KEEP ONLY FOR SPLITTING & TRACEABILITY
1. **`ClientID`**: Required for `GroupKFold` / `GroupShuffleSplit`. Ensures all cycles from a given participant reside exclusively in Train or Test, preventing group leakage.
2. **`CycleNumber`**: Useful for temporal backtesting (e.g. training on first $K$ cycles and evaluating on future cycles).

---

### D. TARGET
* **`target_next_cycle_length`**: Continuous prediction target (18.0 to 54.0 days).

---

### E. NEEDS REVIEW (Strategy Decisions for Modeling Phase)
1. **Cold-Start Imputation vs. Native Tree Handling**:
   * `prev_cycle_length_lag2`, `prev_cycle_length_lag3`, and `rolling_std_cycle_length` have structural `NaN` values for the first 1–2 cycles of any participant. Gradient boosted trees (LightGBM/XGBoost/CatBoost) can handle these missing values natively. If evaluating linear or neural models, a dedicated cold-start imputation strategy will be required.
2. **Anovulatory Cycles**:
   * 125 cycles (8.4%) have missing `prev_ovulation_day` and `prev_luteal_phase_length` because ovulation was not detected. A binary indicator `prev_had_peak` is already present to denote ovulatory status.
3. **Categorical Encoding Strategy**:
   * `client_method_nfp`, `client_ethnicity`, and `client_breastfeeding` will require either one-hot encoding or target/frequency encoding once modeling begins.
