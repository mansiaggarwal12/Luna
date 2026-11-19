# LUNA Experiment 01: Leakage-Safe Ridge Regression Report

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Experiment**: 01 – Regularized Linear Baseline (Ridge Regression)  
**Date**: September 2026  
**Status**: COMPLETE  

---

## 1. Objective

The primary objective of Experiment 01 is to determine whether a simple regularized linear model (`Ridge`, $\alpha = 1.0$) can outperform LUNA's strongest non-ML benchmark: the **Participant Historical Mean** baseline ($\text{MAE} = 2.212 \pm 0.276$ days). 

This is the first machine-learning model trained in the LUNA project. It tests whether combining engineered historical autoregressive features, physiological markers, and baseline intake demographics linearly adds predictive value beyond a user's personal historical average.

---

## 2. Dataset

| Property | Value |
| :--- | :--- |
| File | `data/processed/luna_ml_ready.csv` |
| Observations | 1,490 cycle transitions |
| Unique Participants | 148 (tracked across 1–40 cycles) |
| Total Columns | 45 |
| Target Missing Values | 0 |

The processed dataset was verified before and after execution. **Zero rows or values in `data/processed/luna_ml_ready.csv` were modified.**

---

## 3. Target Definition

* **Target Column**: `target_next_cycle_length`
* **Definition**: The total length in days of cycle $t+1$ (`LengthofCycle` at cycle $t+1$).
* **Prediction Time**: End of cycle $t$ (after menses, ovulation, and luteal phases of cycle $t$ are fully completed and observed).
* **Missingness**: 0 nulls across all 1,490 rows.

---

## 4. Temporal Semantics & Feature Naming Clarification

As established in the pre-training methodology review, the dataset uses a naming convention where `prev_*` refers to the **current completed cycle $t$** (the cycle previous to the target cycle $t+1$):

```text
prev_cycle_length               = LOC_t (current completed cycle length)
target_next_cycle_length        = LOC_(t+1) (prediction target)
prev_cycle_length_lag2          = LOC_(t-1)
prev_cycle_length_lag3          = LOC_(t-2)
rolling_mean_cycle_length       = mean(LOC_1 ... LOC_t)
rolling_median_cycle_length     = median(LOC_1 ... LOC_t)
```

No feature contains information from cycle $t+1$. All column names were preserved exactly as defined in the processed CSV.

---

## 5. Feature Contract

From the approved 34-feature modeling contract, features are divided into model features, grouping variables, and excluded features.

### Grouping / Traceability (Excluded from Feature Matrix $X$)
* `ClientID` (Grouping variable for `GroupKFold` only)
* `CycleNumber` (Temporal index)
* `cycle_history_count` (Used for maturity stratification; kept as model feature)
* `row_index` (Unique row identifier)
* `fold` (Canonical validation fold assignment)

### Previously Excluded Demographics (Intake Survey Noise / Sparsity)
* `client_height`, `client_weight` (Redundant with `client_bmi`)
* `client_living_children`, `client_abortions`, `client_miscarriages` (Redundant/sparse relative to `client_pregnancies`)
* `client_marital_status`, `client_education_years` (Socioeconomic confounders with near-zero variance)
* `prev_reproductive_category` (Sparse protocol indicator)

---

## 6. Features Excluded Specifically for Ridge (Redundancy Handling)

To prevent severe multicollinearity in a linear model (which destabilizes inversion and distorts coefficient attribution), 5 features from the 34-feature contract were dropped specifically for Ridge:

| Excluded Feature | Reason | Exact Relationship |
| :--- | :--- | :--- |
| `recent_cycle_trend` | Exact linear dependency | $\equiv \texttt{prev\_cycle\_length} - \texttt{rolling\_mean\_cycle\_length}$ |
| `cycle_length_range` | Exact linear dependency | $\equiv \texttt{rolling\_max\_cycle\_length} - \texttt{rolling\_min\_cycle\_length}$ |
| `cycle_length_variability` | Exact ratio dependency | $\equiv \texttt{rolling\_std\_cycle\_length} / \texttt{rolling\_mean\_cycle\_length}$ |
| `rolling_median_cycle_length` | Severe collinearity ($r = 0.979$) | Collinear with primary signal `rolling_mean_cycle_length` |
| `prev_luteal_phase_length` | Near-exact physiological identity | $\texttt{prev\_ovulation\_day} + \texttt{prev\_luteal\_phase\_length} \approx \texttt{prev\_cycle\_length}$ (99.0% exact match) |

### Final Ridge Feature Set (29 Features)

#### Numerical Features (26)
1. `cycle_history_count`
2. `prev_cycle_length`
3. `prev_cycle_length_lag2`
4. `prev_cycle_length_lag3`
5. `rolling_mean_cycle_length`
6. `rolling_std_cycle_length`
7. `rolling_min_cycle_length`
8. `rolling_max_cycle_length`
9. `prev_menses_length`
10. `rolling_mean_menses_length`
11. `prev_ovulation_day`
12. `rolling_mean_ovulation_day`
13. `rolling_mean_luteal_phase`
14. `prev_total_menses_score`
15. `prev_intercourse_days`
16. `prev_intercourse_fertile_window`
17. `prev_unusual_bleeding`
18. `prev_had_peak`
19. `prev_first_day_of_high`
20. `prev_total_high_days`
21. `prev_total_peak_days`
22. `prev_total_fertile_days`
23. `client_age`
24. `client_bmi`
25. `client_pregnancies`
26. `study_group`

#### Categorical Features (3)
1. `client_breastfeeding` (Lactation status at intake)
2. `client_method_nfp` (Prior family planning method)
3. `client_ethnicity` (Demographic background)

---

## 7. Validation Strategy

* **Strategy**: Reused the official canonical 5-fold `GroupKFold` on `ClientID` from `experiments/baseline_oof_predictions.csv`.
* **Zero Participant Overlap**: Verified programmatically across all 5 folds ($|\text{train\_clients} \cap \text{val\_clients}| = 0$).
* **Folds**: Exactly 5 folds, each containing 298 validation rows (1,192 training rows).
* **Fair Comparison**: Identical validation partitions ensure direct, row-for-row comparability with all previous and future experiments.

---

## 8. Preprocessing Strategy

All preprocessing was encapsulated in an `sklearn.compose.ColumnTransformer` within a fold-specific `sklearn.pipeline.Pipeline`:

```text
Training Fold Data Only
       ↓
[ColumnTransformer]
  ├── Numerical Pipeline:
  │     SimpleImputer(strategy="median", add_indicator=True)
  │     StandardScaler()
  └── Categorical Pipeline:
        SimpleImputer(strategy="most_frequent")
        OneHotEncoder(handle_unknown="ignore", sparse_output=False)
       ↓
[Ridge(alpha=1.0)]
       ↓
Validation Fold Prediction
```

### Key Preprocessing Decisions
1. **Fold-Strict Imputation**: Medians, modes, means, and scaling standard deviations were learned **exclusively on the training fold**. Validation rows were never seen during fitting.
2. **Missing Indicators**: `SimpleImputer(add_indicator=True)` was enabled for numerical features. In cold-start or early cycles, missing lags (e.g. `prev_cycle_length_lag2`) are structurally informative of low cycle history, allowing the linear model to distinguish missingness from median values.
3. **Standardization**: `StandardScaler()` ensures all features contribute equally to the $L_2$ regularization penalty ($\lambda \sum \beta_j^2$).
4. **Categorical Handling**: `OneHotEncoder(handle_unknown="ignore")` ensures rare intake survey categories not present in a training fold are encoded safely without crashing.

---

## 9. Model Configuration

* **Estimator**: `sklearn.linear_model.Ridge`
* **Regularization Strength ($\alpha$)**: `1.0` (fixed predetermined default; no tuning)
* **Solver**: Auto (scikit-learn default, Cholesky / lsqr)
* **Random State**: 42 (deterministic)

---

## 10. Leakage Safeguards

1. **No Global Statistics**: All imputers and scalers were fitted exclusively inside the cross-validation loop.
2. **Zero ClientID Overlap**: No participant data spanned train and validation sets.
3. **No Target-Derived Features**: Features use only cycle $1 \dots t$; target is cycle $t+1$.
4. **Independent OOF Prediction Storage**: All out-of-fold predictions were computed strictly on held-out validation folds.

---

## 11. Overall Results

| Metric | Participant Historical Mean (Benchmark) | Ridge ($\alpha = 1.0$) | Difference (Base - Ridge) |
| :--- | :---: | :---: | :---: |
| **OOF Aggregate MAE** | **2.212** | 2.291 | **-0.079** (Ridge is worse) |
| **OOF Aggregate RMSE** | **3.164** | 3.216 | **-0.052** (Ridge is worse) |
| **OOF Aggregate R²** | **0.334** | 0.312 | **-0.022** (Ridge is worse) |
| **Fold Mean MAE** | **2.212 ± 0.276** | 2.291 ± 0.240 | **-0.079** |
| **Fold Mean RMSE** | **3.139 ± 0.436** | 3.196 ± 0.406 | **-0.057** |
| **Fold Mean R²** | **0.307 ± 0.171** | 0.284 ± 0.154 | **-0.023** |

*Note: Positive difference means Ridge has lower error. Negative difference means Ridge has higher error.*

---

## 12. Fold-Level Results

| Fold | Train / Val Obs | Val Users | Baseline MAE | Ridge MAE | MAE Diff (Base - Ridge) | Ridge RMSE | Ridge R² |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | 1,192 / 298 | 29 | **1.811** | 1.937 | -0.125 | 2.627 | 0.382 |
| **2** | 1,192 / 298 | 29 | **2.467** | 2.497 | -0.031 | 3.617 | 0.053 |
| **3** | 1,192 / 298 | 30 | **2.373** | 2.409 | -0.036 | 3.241 | 0.225 |
| **4** | 1,192 / 298 | 30 | **2.041** | 2.152 | -0.111 | 2.972 | 0.449 |
| **5** | 1,192 / 298 | 30 | **2.368** | 2.459 | -0.091 | 3.521 | 0.310 |

### Fold Consistency Observation
* **Ridge failed to beat the baseline in every single fold.** In all 5 folds, the Participant Historical Mean achieved lower MAE than Ridge.
* The difference was smallest in Fold 2 (-0.031) and Fold 3 (-0.036), and largest in Fold 1 (-0.125).
* Fold-level standard deviation for Ridge MAE was $\pm 0.240$, reflecting substantial between-subject variance across folds.

---

## 13. Maturity-Stratified Results

Evaluating OOF predictions across cycle maturity tiers reveals a critical nuance:

| Maturity Tier | Observation Count ($n$) | HistMean MAE | Ridge MAE | MAE Diff (Base - Ridge) | Outcome |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Cold Start (`chc == 1`)** | 148 | 2.791 | **2.609** | **+0.182** | **Ridge Wins (+0.182 days)** |
| **Early History (`chc in [2, 3]`)** | 260 | **2.389** | 2.471 | -0.082 | Baseline Wins (-0.082 days) |
| **Mature History (`chc >= 4`)** | 1,082 | **2.090** | 2.204 | -0.114 | Baseline Wins (-0.114 days) |

### Granular Breakdown by Cycle History Count

| `cycle_history_count` | Sample Size ($n$) | Baseline MAE | Ridge MAE | Difference |
| :---: | :---: | :---: | :---: | :---: |
| **1** | 148 | 2.791 | **2.609** | **+0.182** |
| **2** | 134 | **2.257** | 2.282 | -0.024 |
| **3** | 126 | **2.529** | 2.672 | -0.143 |
| **$\ge 4$** | 1,082 | **2.090** | 2.204 | -0.114 |

---

## 14. Comparison Against Historical Mean Baseline

### Did Ridge Beat the Baseline?
* **Overall: NO.** Across the full dataset, Ridge MAE is 2.291 vs Baseline 2.212 (+0.079 days higher error).
* **Mature Cycles: NO.** For users with 4+ cycles, the personal historical average is superior to Ridge by 0.114 days.
* **Cold Start: YES.** For a user's first tracked cycle, where personal history does not exist, Ridge outperforms the baseline by **0.182 days** (2.609 vs 2.791).

### Why Did This Happen?
1. **Between-Subject Variance Dominance**: The Intraclass Correlation Coefficient is $\text{ICC} = 0.523$. Once a user has 4+ cycles, their own historical mean (`rolling_mean_cycle_length`) estimates their individualized personal mean with high accuracy.
2. **Linear Weight Distortion**: In a linear equation:
   $$\hat{y} = \beta_0 + \beta_{\text{mean}} \cdot \text{rolling\_mean} + \sum \beta_j X_j$$
   Because $\alpha = 1.0$ shrinks $\beta_{\text{mean}}$ away from 1.0, and assigns non-zero weights to noisy demographic/behavioral features, Ridge effectively perturbs a near-optimal personal average with cross-sectional noise.
3. **Cold-Start Utility**: At cycle 1, the historical mean is merely the single completed cycle $LOC_1$ (identical to naive persistence). Here, baseline demographic features (`client_age`, `client_bmi`, `study_group`) and physiological markers (`prev_ovulation_day`) provide genuine regularization toward the population mean, enabling Ridge to reduce error from 2.791 to 2.609.

---

## 15. Coefficient Analysis

Fold-specific coefficients were extracted from the fitted pipelines and saved to `experiments/ridge_coefficients.csv`. 

### Consistent Predictors Across Folds
* **`num__rolling_mean_cycle_length`**: By far the most stable positive continuous predictor across all 5 folds:
  * Fold 1: $+1.868$
  * Fold 2: $+2.617$
  * Fold 3: $+1.138$
  * Fold 4: $+1.639$
  * Fold 5: $+1.602$
* **`num__prev_ovulation_day`**: Consistently positive ($+0.35$ to $+0.67$), reflecting the biological reality that later ovulation directly extends cycle length.
* **`num__client_age`**: Weak negative coefficient ($-0.10$ to $-0.25$), consistent with physiological follicular phase shortening as women age.

### Coefficient Instability in Rare Categorical Levels
* Small sample categories showed high coefficient volatility across folds:
  * `cat__client_breastfeeding_3.0` received large negative coefficients ($-1.78$ to $-2.04$), but represents only 9 rows (1–2 clients).
  * `cat__client_method_nfp_6.0` was $-2.64$ in Fold 2, but near zero in other folds.
* **Caution**: Because variables are standardized and one-hot encoded, and sample sizes for minority categories are small, coefficient magnitudes reflect regularization artifacts and collinearity distribution, not causal biological effect sizes.

---

## 16. Limitations

1. **Linearity Assumption**: Menstrual cycles exhibit threshold and nonlinear dynamics (e.g. anovulatory cycles can jump from 28 to 45+ days). Ridge cannot model interactions between ovulation timing and menses duration without manual interaction terms.
2. **Untuned Hyperparameters**: $\alpha = 1.0$ was fixed predeterminedly. Stronger regularization might have preserved the personal mean better on mature cycles, while weaker regularization might have fit cold-start better.
3. **Small Sample Size ($N = 148$)**: High between-fold metric variance ($\text{std} = \pm 0.240$ MAE) means comparisons must be interpreted with caution.

---

## 17. Conclusion

* **IMPLEMENTED**: Fully leakage-safe Ridge regression pipeline with strict fold isolation, ColumnTransformer, SimpleImputer with missing indicators, StandardScaler, and OneHotEncoder.
* **TESTED**: 5 official GroupKFold folds with zero participant overlap, evaluated on MAE, RMSE, R², and maturity tiers.
* **OBSERVED**: 
  1. Overall OOF MAE = 2.291 vs Baseline 2.212.
  2. Ridge did NOT beat the historical-mean baseline on mature cycles.
  3. Ridge DID beat the baseline on cold-start cycles by 0.182 days MAE.
  4. Adding linear complexity to mature cycle prediction actually introduces regularized noise.
* **NOT YET TESTED**: Tree-based models (LightGBM, XGBoost, Random Forest), hyperparameter tuning, nonlinear feature interactions, or ensembling.

---

## 18. What Experiment Should Happen Next

The next logical step is **Experiment 02: Tree-Based Gradient Boosting (LightGBM)**:
1. Tree models do not assume linear additivity and can natively model step-functions (e.g., anovulatory vs ovulatory cycles).
2. Tree models handle missing values natively (via default split directions) without requiring linear imputation.
3. Tree models can learn to rely 100% on `rolling_mean_cycle_length` when `cycle_history_count >= 4`, while switching to demographic and physiological splits when `cycle_history_count == 1`.
