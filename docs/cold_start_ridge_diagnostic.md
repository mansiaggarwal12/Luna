# Pre-Experiment 04A Diagnostic: Explaining the Cold-Start Ridge Improvement

**Status**: TESTED / COMPLETED  
**Diagnostic Script**: [`scripts/analyze_cold_start_ridge.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/analyze_cold_start_ridge.py)  
**Artifacts Generated**:
* [`experiments/cold_start_ridge_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_ridge_diagnostic.csv)
* [`experiments/cold_start_subgroup_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_subgroup_diagnostic.csv)
* [`experiments/cold_start_ablation_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_ablation_diagnostic.csv)

---

## 1. Objective

In Experiment 01 and Experiment 03, Ridge regression demonstrated an apparent improvement of **0.1819 days** over the Participant Historical Mean baseline at cold start ($t=1$, `cycle_history_count == 1`, $n=148$):
* **Participant Historical Mean MAE**: 2.7905 days
* **Ridge Regression MAE**: 2.6086 days
* **Observed Improvement**: +0.1819 days

The purpose of this diagnostic is to determine **why** Ridge improves cold-start predictions before proceeding with Experiment 04A. Specifically, we investigate whether this improvement is driven by genuine predictive signal in participant intake and demographic variables (`client_age`, `client_bmi`, `client_pregnancies`, `study_group`, `client_breastfeeding`, `client_method_nfp`, `client_ethnicity`), or whether it is an artifact of autoregressive shrinkage of Cycle 1 outliers toward the population mean, categorical instability, or sampling noise.

---

## 2. Data and Cold-Start Definition

In LUNA's processed dataset ([`data/processed/luna_ml_ready.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/data/processed/luna_ml_ready.csv)), each observation represents a prediction made at the completion of cycle $t$ for the duration of cycle $t+1$ (`target_next_cycle_length`):
* **Cold-Start Cohort ($t=1$)**: Rows where `cycle_history_count == 1` ($n=148$, exactly one row per participant).
* **Information State at $t=1$ in the Existing Dataset**:
  * The user has completed **Cycle 1** (`prev_cycle_length` $= LOC_1$, `prev_menses_length`, `prev_ovulation_day`, etc.).
  * The target being predicted is **Cycle 2** duration (`target_next_cycle_length` $= LOC_2$).
  * The Participant Historical Mean baseline at $t=1$ evaluates `rolling_mean_cycle_length`, which with $N=1$ observation is identically equal to `prev_cycle_length` ($LOC_1$). Therefore, **at $t=1$, the Participant Historical Mean baseline is pure Naive Persistence** ($\hat{y}_{t=2} = LOC_1$).
* **True Onboarding Distinction**: In a deployed application at day 0 (before Cycle 1 begins), no cycle observations exist. However, in the existing modeling contract, $t=1$ models the transition from completed Cycle 1 to Cycle 2.

---

## 3. Existing Ridge vs. Historical Mean Results

Using the canonical 5-fold `GroupKFold` predictions from Experiment 01 and Experiment 03:
* **Canonical $t=1$ Observations**: Exactly 148 rows.
* **Participant Historical Mean MAE**: $2.7905$ days
* **Ridge Regression MAE**: $2.6086$ days
* **Net Difference ($\text{MAE}_{\text{hist}} - \text{MAE}_{\text{ridge}}$)**: $+0.1820$ days (reproduced to $10^{-5}$ tolerance).

---

## 4. Intake Feature Availability Audit

All 45 columns in `luna_ml_ready.csv` were classified by their true onboarding status:

### A. Genuine Intake Variables (Available Prior to First Cycle)
1. **Included in Ridge Model**:
   * `client_age`: Age at study enrollment (years).
   * `client_bmi`: Body Mass Index ($\text{kg/m}^2$) at intake.
   * `client_pregnancies`: Self-reported prior pregnancies.
   * `study_group`: Study protocol assignment (0: Monitor, 1: Mucus).
   * `client_breastfeeding`: Breastfeeding status code at intake.
   * `client_method_nfp`: Prior family planning method at intake.
   * `client_ethnicity`: Self-reported ethnicity code.
2. **Excluded from Ridge Model** (retained in raw survey):
   * `client_height`, `client_weight`, `client_living_children`, `client_miscarriages`, `client_abortions`, `client_marital_status`, `client_education_years`.

### B. Cycle Observation Variables (NOT Intake Information)
* `prev_cycle_length`, `prev_cycle_length_lag2`, `prev_cycle_length_lag3`, `rolling_mean_cycle_length`, `rolling_median_cycle_length`, `rolling_std_cycle_length`, `rolling_min_cycle_length`, `rolling_max_cycle_length`, `cycle_length_range`, `cycle_length_variability`, `recent_cycle_trend`, `prev_menses_length`, `rolling_mean_menses_length`, `prev_ovulation_day`, `rolling_mean_ovulation_day`, `prev_luteal_phase_length`, `rolling_mean_luteal_phase`, `prev_total_menses_score`, `prev_intercourse_days`, `prev_intercourse_fertile_window`, `prev_unusual_bleeding`, `prev_had_peak`, `prev_first_day_of_high`, `prev_total_high_days`, `prev_total_peak_days`, `prev_total_fertile_days`, `prev_reproductive_category`.

*Finding*: In Experiment 01, Ridge was **not** an intake-only model at $t=1$. It had access to Cycle 1's completed length, menses duration, ovulation day, intercourse patterns, and monitor readings.

---

## 5. Ridge Coefficient Analysis

Analysis of Ridge coefficients across the 5 validation folds reveals that coefficients assigned to intake features exhibit severe instability or minimal magnitude:

| Feature Name | Feature Type | Fold Mean Coef | Fold Std | Cold-Start Miss % | Interpretation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `cat__client_breastfeeding_3.0` | One-Hot Categorical | -1.9125 | 0.0926 | 13.5% | Severe sparsity ($n=1$ in cold-start cohort; absent in Fold 5 training). |
| `cat__client_ethnicity_1.0` | One-Hot Categorical | +1.1808 | 1.0115 | 14.2% | Unstable ($n=2$ in cold start; coef ranges from -0.41 to +2.77). |
| `cat__client_breastfeeding_2.0` | One-Hot Categorical | +0.9967 | 0.2492 | 13.5% | Small subgroup ($n=9$). |
| `cat__client_ethnicity_2.0` | One-Hot Categorical | -0.8429 | 0.2832 | 14.2% | Small subgroup ($n=2$). |
| `cat__client_method_nfp_6.0` | One-Hot Categorical | -0.7260 | 1.0141 | 13.5% | Severe instability ($n=2$; coef ranges from -2.64 to +0.24). |
| `cat__client_ethnicity_0.0` | One-Hot Categorical | -0.6998 | 0.4056 | 14.2% | Dominant reference category ($n=111$). |
| `cat__client_method_nfp_0.0` | One-Hot Categorical | +0.5763 | 0.1700 | 13.5% | Small subgroup ($n=6$). |
| `num__study_group` | Continuous Numeric | +0.1406 | 0.0463 | 0.0% | Stable across folds, but modest magnitude. |
| `num__client_age` | Continuous Numeric | -0.0738 | 0.1156 | 13.5% | **Unstable**: Sign flips across folds (neg in Folds 1, 3, 4; pos in Folds 2, 5). |
| `num__client_bmi` | Continuous Numeric | +0.0371 | 0.0683 | 19.6% | **Negligible**: Near zero, sign flips across folds. |
| `num__client_pregnancies` | Continuous Numeric | -0.0143 | 0.0945 | 13.5% | **Negligible**: Near zero, sign flips across folds. |

**Key Takeaways**:
1. All three continuous client demographic variables (`age`, `bmi`, `pregnancies`) received negligible coefficients ($|\beta| < 0.08$) and their signs flip between positive and negative across folds.
2. The largest demographic coefficients are attached to rare, sparse categorical levels ($n=1$ or $n=2$ in the cold-start cohort) that exhibit extreme cross-validation variance ($\sigma > 1.0$).

---

## 6. Univariate Descriptive Analysis

Univariate associations between genuine intake variables and `target_next_cycle_length` ($LOC_2$) among the 148 cold-start participants:

### Numerical Intake Features
| Variable | Valid $n$ | Missing $n$ (%) | Pearson $r$ | Pearson $p$ | Spearman $\rho$ | Spearman $p$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `client_age` | 128 | 20 (13.5%) | -0.2084 | 0.0182 | -0.2285 | 0.0094 |
| `client_bmi` | 119 | 29 (19.6%) | +0.1141 | 0.2166 | +0.0391 | 0.6727 |
| `client_pregnancies` | 128 | 20 (13.5%) | -0.1942 | 0.0280 | -0.2253 | 0.0105 |
| `study_group` | 148 | 0 (0.0%) | +0.0952 | 0.2505 | +0.0899 | 0.2780 |
| *`client_living_children`* (excl.) | 128 | 20 (13.5%) | -0.1794 | 0.0425 | -0.2102 | 0.0173 |
| *`client_education_years`* (excl.) | 122 | 26 (17.6%) | +0.0845 | 0.3541 | +0.1737 | 0.0553 |
| *`client_miscarriages`* (excl.) | 125 | 23 (15.5%) | -0.1502 | 0.0943 | -0.1701 | 0.0580 |
| *`client_weight`* (excl.) | 121 | 27 (18.2%) | +0.1165 | 0.2029 | +0.0439 | 0.6323 |
| *`client_height`* (excl.) | 121 | 27 (18.2%) | +0.0328 | 0.7214 | +0.0464 | 0.6133 |

*Observation*: While older age and higher parity exhibit modest negative correlations with subsequent cycle length ($r \approx -0.20$), correlation alone does not mean these variables drove Ridge's improvement in the multivariate model.

---

## 7. Counterfactual Decomposition (The Core Finding)

To determine what actually drove Ridge's 0.1819-day improvement, we performed exact counterfactual ablations on the fitted Ridge models at $t=1$ ($n=148$):

$$\hat{y} = \text{Intercept} + \text{Contribution}_{\text{Cycle 1}} + \text{Contribution}_{\text{Intake}} + \text{Contribution}_{\text{Indicators}}$$

| Prediction Configuration | OOF MAE (days) | $\Delta$ vs. Hist Mean | % of Ridge Improvement |
| :--- | :---: | :---: | :---: |
| **1. Participant Historical Mean** (Cycle 1 Naive Persistence) | 2.7905 | 0.0000 | 0.0% |
| **2. Training Population Mean** (Intercept only) | 2.9360 | -0.1455 (worse) | -80.0% |
| **3. Ridge WITHOUT Intake** (Intercept + Cycle 1 Features) | **2.6146** | **+0.1759** | **96.7%** |
| **4. Full Ridge (Exp 01)** (Intercept + Cycle 1 + Intake) | **2.6086** | **+0.1820** | **100.0%** |
| **5. Ridge Intake Only** (Intercept + Intake, NO Cycle 1) | **2.9618** | **-0.1713 (worse)** | **-94.1%** |

### Decomposition Breakdown
$$\text{Total Ridge Improvement} = +0.1820 \text{ days (100.0\%)}$$
$$\text{Cycle 1 Autoregression + Mean Shrinkage} = +0.1759 \text{ days (\textbf{96.7\%})}$$
$$\text{Incremental Demographic/Intake Contribution} = +0.0060 \text{ days (\textbf{3.3\%})}$$

### Critical Analytical Discovery
1. **96.7% of the cold-start improvement comes from Cycle 1 autoregression and shrinkage toward the population mean.** The Participant Historical Mean at $t=1$ predicts $LOC_2 = LOC_1$ (persistence). When $LOC_1$ is an outlier (e.g., 48 days), persistence makes massive errors. Ridge shrinks $LOC_1$ toward the population mean (~29 days), eliminating large outlier residuals.
2. **Intake features contributed only 0.0060 days (~8.6 minutes) of incremental improvement.**
3. **Intake features alone without Cycle 1 perform WORSE than the population mean.** An intake-only model achieves $\text{MAE} = 2.9618$ days, which is worse than predicting the unconditioned training population mean ($2.9360$ days).

---

## 8. Stability Analysis & Residual Distribution

We examined the row-level paired difference ($\Delta \text{AE}_i = \text{AE}_{\text{hist}, i} - \text{AE}_{\text{ridge}, i}$) for the 148 cold-start observations:

* **Sample Size**: $n = 148$
* **Ridge Beats Historical Mean**: 73 rows (**49.3%**)
* **Historical Mean Beats Ridge**: 75 rows (**50.7%**)
* **Ties**: 0 rows
* **Mean Paired Difference**: $+0.1820$ days
* **Median Paired Difference**: **$-0.0128$ days**
* **Standard Deviation**: $1.6792$ days
* **25th Percentile**: $-0.6053$ days
* **75th Percentile**: $+1.1115$ days
* **95% Bootstrap Confidence Interval (10,000 resamples, seed=42)**:
  $$[-0.0934, +0.4452] \text{ days}$$

### Extreme Residual Inspection

#### Top 5 Largest Ridge Wins
| ClientID | Prev Cycle ($LOC_1$) | Actual ($LOC_2$) | Hist Pred | Ridge Pred | Paired Diff ($\Delta \text{AE}$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `nfp8085` | 48.0 | 32.0 | 48.0 | 41.34 | **+6.66 days** |
| `nfp8235` | 38.0 | 32.0 | 38.0 | 33.01 | **+4.99 days** |
| `nfp8238` | 39.0 | 23.0 | 39.0 | 35.03 | **+3.97 days** |
| `nfp8322` | 38.0 | 32.0 | 38.0 | 34.15 | **+3.85 days** |
| `nfp8188` | 36.0 | 29.0 | 36.0 | 32.92 | **+3.08 days** |

*Mechanism*: Every single major Ridge win was an **extreme long cycle 1** ($LOC_1 \in [36, 48]$ days) that regressed back toward normal length in cycle 2 ($LOC_2 \in [23, 32]$ days). Ridge won purely because it pulled the prediction inward from the outlier.

#### Top 5 Largest Ridge Regressions (Losses)
| ClientID | Prev Cycle ($LOC_1$) | Actual ($LOC_2$) | Hist Pred | Ridge Pred | Paired Diff ($\Delta \text{AE}$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `nfp8294` | 37.0 | 40.0 | 37.0 | 30.28 | **-6.72 days** |
| `nfp8133` | 33.0 | 34.0 | 33.0 | 28.34 | **-4.66 days** |
| `nfp8164` | 35.0 | 37.0 | 35.0 | 30.51 | **-4.49 days** |
| `nfp8177` | 26.0 | 25.0 | 26.0 | 30.38 | **-4.38 days** |
| `nfp8230` | 38.0 | 40.0 | 38.0 | 34.99 | **-3.01 days** |

*Mechanism*: Every single major Ridge loss occurred on **consistently long or short users** (e.g. `nfp8294` with consecutive cycles of 37 and 40 days). Naive persistence was accurate ($\text{AE} = 3.0$), but Ridge inappropriately pulled the prediction toward the population mean ($\sim 30$ days), causing a 10-day error.

---

## 9. Missingness Analysis

* **Missingness Prevalence**: Among the 148 cold-start participants, baseline survey variables are missing in **20 to 29 participants (13.5% to 19.6%)**:
  * `client_age`: 20 missing (13.5%)
  * `client_pregnancies`: 20 missing (13.5%)
  * `client_breastfeeding`: 20 missing (13.5%)
  * `client_method_nfp`: 20 missing (13.5%)
  * `client_ethnicity`: 21 missing (14.2%)
  * `client_bmi`: 29 missing (19.6%)
* **Mechanism**: Exactly 21 study participants did not complete the initial intake questionnaire. This missingness is an administrative / protocol artifact, not an informative biological signal.
* **Model Handling**: Ridge handled this via median imputation + missing indicators. The missing indicators received small positive coefficients ($\sim +0.05$), reflecting slight intercept adjustments for non-respondents.

---

## 10. Answer to the Core Diagnostic Question

> **What evidence do we have that the 0.1819-day cold-start Ridge improvement is actually coming from useful intake/demographic information rather than random variation or unstable categorical effects?**

**Answer: There is virtually NO empirical evidence that the cold-start Ridge improvement is driven by intake or demographic information.**

The quantitative evidence establishes that:
1. **96.7% of the improvement (+0.1759 days)** is explained by autoregressive shrinkage of Cycle 1 length toward the population mean.
2. Intake features contributed a trivial **+0.0060 days (~8.6 minutes)** of incremental benefit when added to Cycle 1 features.
3. An intake-only model (without Cycle 1) has an MAE of **2.9618 days**, performing **worse than a naive population mean** (2.9360 days).
4. The historical baseline actually beat Ridge on **more than half the rows (50.7%)**, yielding a **negative median paired difference (-0.0128 days)**.
5. The 95% bootstrap confidence interval on cold-start paired difference spans zero (**$[-0.0934, +0.4452]$ days**).
6. Continuous demographic variables (`age`, `bmi`, `pregnancies`) had coefficients near zero that flip signs across cross-validation folds, while large categorical coefficients belonged to single-participant or two-participant levels.

---

## 11. Limitations

1. **Cohort Sample Size**: Only 148 participants exist in the cold-start cohort (~30 per fold), limiting statistical power to detect subtle demographic interaction effects.
2. **Missing Intake Data**: ~14% of participants lack intake data entirely, forcing imputation for onboarding variables.
3. **No True Pre-Cycle Regularity Questionnaire**: The Marquette dataset lacks an intake survey question asking "What was your self-reported typical cycle length before joining the study?" Such a prior could have provided genuine cold-start value.

---

## 12. Final Decision Gate Recommendation

Based on rigorous empirical data, we evaluate the three prompt decision gates:

* **Recommendation A (Proceed with Experiment 04A as planned)**: **REJECTED**. The premise that intake variables drove the 0.1819-day improvement is disproven. Optimizing an intake-only feature model would be optimizing noise and would likely degrade cold-start performance toward 2.96 days.
* **Recommendation B (Proceed with a narrowly scoped Experiment 04A)**: **ACCEPTABLE ONLY IF RE-SCOPED**. If Experiment 04A is pursued, it must NOT be an intake feature-selection exercise. Instead, it must be an **Autoregressive Shrinkage / Empirical Bayes Experiment** evaluating how best to shrink the completed Cycle 1 observation toward the population mean.
* **Recommendation C (Do not pursue intake optimization yet)**: **RECOMMENDED**. Do not pursue demographic/intake feature optimization at cold start. The data proves intake features contain insufficient signal to justify dedicated model development on this cohort.

---

## 13. Project Status Classification

* **PLANNED**: Empirical Bayes shrinkage architecture for early cycles ($t=1$); physiological follicular/luteal sub-phase modeling for mature cycles ($t \ge 2$).
* **IMPLEMENTED**:
  * [`scripts/analyze_cold_start_ridge.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/analyze_cold_start_ridge.py): Deterministic diagnostic script.
  * [`experiments/cold_start_ridge_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_ridge_diagnostic.csv): Feature-level univariate and coefficient diagnostics.
  * [`experiments/cold_start_subgroup_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_subgroup_diagnostic.csv): Demographic subgroup error distributions.
  * [`experiments/cold_start_ablation_diagnostic.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/cold_start_ablation_diagnostic.csv): Counterfactual ablation metrics.
* **TESTED**: Replication of cold-start metrics, counterfactual prediction ablations, and 10,000-iteration bootstrap uncertainty estimation.
* **REJECTED**: The hypothesis that demographic intake variables drive the cold-start Ridge improvement; intake-only feature optimization for cold start.
