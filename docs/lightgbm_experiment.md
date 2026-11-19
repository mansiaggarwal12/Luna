# LUNA Experiment 02: Controlled LightGBM Regression Report

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Experiment**: 02 – Controlled Nonlinear Gradient-Boosted Trees (`LightGBM`)  
**Date**: September 2026  
**Status**: COMPLETE  

---

## 1. Objective

The primary objective of Experiment 02 is to answer a single controlled research question:

> **Can a nonlinear gradient-boosting model improve next-cycle-length prediction beyond LUNA's strongest non-ML baseline, the Participant Historical Mean?**

In Experiment 01, Ridge regression ($\alpha = 1.0$) failed to beat the Participant Historical Mean ($\text{MAE} = 2.291$ vs. $2.212$), because linear combinations perturbed the stable personal average with cross-sectional noise. Experiment 02 tests whether tree-based gradient boosting can capture nonlinear interactions (e.g., distinguishing anovulatory cycles, or routing cold-start vs. mature cycles to different feature sets) without hyperparameter search.

---

## 2. Dataset

| Property | Value |
| :--- | :--- |
| File | `data/processed/luna_ml_ready.csv` |
| Observations | 1,490 cycle transitions |
| Unique Participants | 148 (tracked across 1–40 cycles) |
| Total Columns in CSV | 45 |
| Target Missing Values | 0 |

The processed dataset was verified before and after execution. **Zero rows, columns, or values in `data/processed/luna_ml_ready.csv` were modified.**

---

## 3. Prediction Target

* **Target Column**: `target_next_cycle_length`
* **Definition**: Total length in days of cycle $t+1$ (`LengthofCycle` at cycle $t+1$).
* **Prediction Time**: End of completed cycle $t$ (after menses, ovulation, and luteal phases of cycle $t$ are fully completed and observed).
* **Target Statistics**: Mean = 29.25 days, Median = 29.0 days, Std = 3.88 days, Min = 14.0 days, Max = 54.0 days.

---

## 4. Temporal Semantics & Feature Naming Clarification

As established in the pre-training methodology review, the dataset uses a naming convention where `prev_*` refers to the **current completed cycle $t$** (the cycle preceding target cycle $t+1$):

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

From the approved 34-feature modeling contract:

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

### Final LightGBM Feature Set (34 Features)
1. `cycle_history_count`
2. `prev_cycle_length`
3. `prev_cycle_length_lag2`
4. `prev_cycle_length_lag3`
5. `rolling_mean_cycle_length`
6. `rolling_median_cycle_length`
7. `rolling_std_cycle_length`
8. `rolling_min_cycle_length`
9. `rolling_max_cycle_length`
10. `cycle_length_range`
11. `cycle_length_variability`
12. `recent_cycle_trend`
13. `prev_ovulation_day`
14. `rolling_mean_ovulation_day`
15. `prev_luteal_phase_length`
16. `rolling_mean_luteal_phase`
17. `prev_menses_length`
18. `rolling_mean_menses_length`
19. `prev_total_menses_score`
20. `prev_first_day_of_high`
21. `prev_total_high_days`
22. `prev_total_peak_days`
23. `prev_total_fertile_days`
24. `prev_had_peak`
25. `prev_unusual_bleeding`
26. `prev_intercourse_days`
27. `prev_intercourse_fertile_window`
28. `client_age`
29. `client_bmi`
30. `client_pregnancies`
31. `client_breastfeeding`
32. `client_method_nfp`
33. `client_ethnicity`
34. `study_group`

---

## 6. Why Ridge-Specific Exclusions Were Not Applied

In Experiment 01 (Ridge), five features were dropped:
* `recent_cycle_trend`
* `cycle_length_range`
* `cycle_length_variability`
* `rolling_median_cycle_length`
* `prev_luteal_phase_length`

These were excluded in Experiment 01 because linear models rely on matrix inversion ($X^T X + \lambda I)^{-1}$, where exact and near-exact collinearity inflates coefficient variance and causes numerical instability.

For LightGBM, all five features were re-introduced because:
1. Decision trees evaluate split points on one feature at a time (axis-aligned orthogonal partitions).
2. Tree models do not perform matrix inversion and are generally less sensitive to redundant correlated predictors for predictive splitting than linear coefficient-based models.
3. Engineered features such as `recent_cycle_trend` or `cycle_length_range` provide explicit pre-computed differences that trees might otherwise require multiple hierarchical splits to approximate.

*(Note: We do not claim tree models are "immune" to collinearity; collinear features can split tree importance across correlated duplicates, but they do not destabilize optimization).*

---

## 7. LightGBM Configuration (Controlled & Fixed)

To isolate model family capability from hyperparameter search, a conservative, predetermined parameter set was enforced with **zero tuning**:

```python
LGBMRegressor(
    objective="regression",
    n_estimators=200,
    learning_rate=0.05,
    num_leaves=15,
    max_depth=4,
    min_child_samples=20,
    subsample=1.0,
    colsample_bytree=1.0,
    reg_alpha=0.0,
    reg_lambda=0.0,
    random_state=42,
    verbosity=-1
)
```

No early stopping, grid search, or learning rate annealing was permitted.

---

## 8. Validation Strategy

* **Canonical Fold Reuse**: Reused the exact fold assignments from `experiments/baseline_oof_predictions.csv`.
* **Zero Participant Overlap**: Verified programmatically across all 5 folds ($|\text{train\_clients} \cap \text{val\_clients}| = 0$).
* **Fold Sizes**: Exactly 5 folds, each containing 298 validation rows (1,192 training rows).
* **Reproducibility**: Every row was joined via `row_index` to guarantee row-for-row alignment with previous experiments.

---

## 9. Missing-Value Handling

LightGBM natively handles numerical `NaN` values by learning an optimal default branch direction (left or right) for missing entries at each split point.
* **Numerical Features (31)**: Passed directly to LightGBM with native `NaN` values intact. **Zero imputation was performed.**
* This preserves structural missingness (e.g. lag2/lag3 being `NaN` for cold-start cycles, or ovulation day being `NaN` for anovulatory cycles) without distorting distributions with mean or median substitutes.

---

## 10. Categorical Handling

Three intake survey variables are non-continuous categoricals:
* `client_breastfeeding`
* `client_method_nfp`
* `client_ethnicity`

### Fold-Safe Categorical Strategy
1. For each training fold, categories were extracted strictly from `X_train[c].dropna().unique()`.
2. A `pd.CategoricalDtype(categories=train_cats)` was constructed per fold.
3. Any category present in the validation fold that was not observed in the training fold was safely masked to `np.nan`.
4. Both training and validation partitions were cast to pandas `category` dtype.
5. LightGBM utilized its native Fisher optimal split algorithm (`categorical_feature`) on these three columns.

---

## 11. Leakage Safeguards

1. **Participant Isolation**: Zero participant overlap between train and validation partitions.
2. **Feature Isolation**: `ClientID`, `CycleNumber`, `row_index`, and `fold` were strictly excluded from $X$.
3. **Target Isolation**: Target `target_next_cycle_length` was excluded from $X$ and never used to derive feature encodings.
4. **Fold-Specific Categorical Encoding**: Categorical vocabularies were learned strictly on training partitions.
5. **Post-Run Integrity**: Pre-run and post-run dataset hashes and shapes confirmed `data/processed/luna_ml_ready.csv` was 100% untouched.

---

## 12. Fold-Level Results

| Fold | Train / Val Obs | Val Users | HistMean MAE | Ridge MAE | LightGBM MAE | LGB vs Base | LGB vs Ridge | LGB RMSE | LGB R² |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | 1,192 / 298 | 29 | **1.811** | 1.937 | 1.971 | -0.160 | -0.035 | 2.606 | 0.392 |
| **2** | 1,192 / 298 | 29 | 2.467 | 2.497 | **2.414** | **+0.053** | **+0.084** | 3.544 | 0.091 |
| **3** | 1,192 / 298 | 30 | **2.373** | 2.409 | 2.418 | -0.045 | -0.009 | 3.307 | 0.193 |
| **4** | 1,192 / 298 | 30 | **2.041** | 2.152 | 2.104 | -0.063 | **+0.048** | 3.088 | 0.405 |
| **5** | 1,192 / 298 | 30 | **2.368** | 2.459 | 2.424 | -0.056 | **+0.036** | 3.507 | 0.316 |

### Fold-Level Consistency Findings
* **Fold 2 Success**: LightGBM outperformed both the Historical Mean (+0.053 days) and Ridge (+0.084 days) in Fold 2.
* **Folds 1, 3, 4, 5**: LightGBM was outperformed by the Participant Historical Mean in 4 out of 5 folds.
* **Comparison with Ridge**: LightGBM beat Ridge in 3 out of 5 folds (Folds 2, 4, 5).

---

## 13. OOF Aggregate Results (All 1,490 Observations)

| Metric | Participant Historical Mean (Benchmark) | Ridge ($\alpha = 1.0$) | LightGBM (Controlled) | LGB vs Base | LGB vs Ridge |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **OOF MAE** | **2.212** | 2.291 | **2.266** | -0.054 (Base wins) | **+0.025** (LGB wins) |
| **OOF RMSE** | **3.164** | **3.216** | 3.229 | -0.065 (Base wins) | -0.013 (Ridge wins) |
| **OOF R²** | **0.334** | **0.312** | 0.307 | -0.028 (Base wins) | -0.005 (Ridge wins) |
| **Fold Mean MAE** | **2.212 ± 0.276** | 2.291 ± 0.240 | **2.266 ± 0.191** | -0.054 | **+0.025** |
| **Fold Mean RMSE** | **3.139 ± 0.436** | 3.196 ± 0.406 | 3.210 ± 0.395 | -0.071 | -0.014 |
| **Fold Mean R²** | **0.307 ± 0.171** | 0.284 ± 0.154 | 0.281 ± 0.134 | -0.026 | -0.003 |

---

## 14. Comparison with Historical Mean Benchmark

* **Did LightGBM beat the Historical Mean overall?** **NO.** Overall OOF MAE for LightGBM is 2.266 days vs. 2.212 days for the Participant Historical Mean (0.054 days higher error).
* **RMSE and R²**: Historical Mean achieved lower RMSE (3.164 vs 3.229) and higher R² (0.334 vs 0.307).
* **Takeaway**: The Participant Historical Mean remains the reigning primary benchmark for LUNA.

---

## 15. Comparison with Ridge Regression

* **Did LightGBM beat Ridge?** **YES, on MAE.** Overall OOF MAE dropped from 2.291 (Ridge) to 2.266 (LightGBM), an improvement of **+0.025 days**.
* LightGBM also achieved a narrower fold-to-fold error standard deviation ($\pm 0.191$ vs. $\pm 0.240$ for Ridge), indicating improved cross-fold stability.

---

## 16. Maturity-Stratified Results

| Maturity Tier | Sample Size ($n$) | HistMean MAE | Ridge MAE | LightGBM MAE | LGB vs Base | LGB vs Ridge | Winning Model |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cold Start (`chc == 1`)** | 148 | 2.791 | **2.609** | 2.697 | **+0.094** | -0.088 | **Ridge (2.609)** |
| **Early History (`chc in [2, 3]`)** | 260 | **2.389** | 2.471 | 2.410 | -0.021 | **+0.061** | **HistMean (2.389)** |
| **Mature History (`chc >= 4`)** | 1,082 | **2.090** | 2.204 | 2.173 | -0.082 | **+0.032** | **HistMean (2.090)** |

### Granular Breakdown by History Count

| `cycle_history_count` | $n$ | HistMean MAE | Ridge MAE | LightGBM MAE | LGB vs Base | LGB vs Ridge |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | 148 | 2.791 | **2.609** | 2.697 | **+0.094** | -0.088 |
| **2** | 134 | **2.257** | 2.282 | 2.341 | -0.084 | -0.059 |
| **3** | 126 | 2.529 | 2.672 | **2.482** | **+0.047** | **+0.189** |
| **$\ge 4$** | 1,082 | **2.090** | 2.204 | 2.173 | -0.082 | **+0.032** |

### Key Observations Across Maturity
1. **Cold Start**: Both ML models outperformed the Historical Mean (which degrades to naive persistence at $t=1$). Ridge performed best here (2.609 vs 2.697 for LightGBM), because global linear regularization acts as an effective shrinkage prior when zero personal history is available.
2. **Mature Cycles**: LightGBM outperformed Ridge (2.173 vs 2.204), but neither ML model surpassed the user's personal historical average (2.090).
3. **Transition at $t=3$**: LightGBM outperformed both Ridge and the baseline at $t=3$ (2.482 vs 2.529 base, 2.672 Ridge).

---

## 17. Feature Importance Analysis

Feature importances were averaged across the 5 folds and saved to `experiments/lightgbm_feature_importance.csv`.

### Top 10 Predictors by Importance Gain

| Rank | Feature | Average Gain | Average Splits | Interpretation |
| :---: | :--- | :---: | :---: | :--- |
| **1** | `rolling_mean_cycle_length` | **64,721.06** | 129.2 | **Dominant predictor**: Accounted for over 50% of total model gain across all folds. |
| **2** | `prev_cycle_length_lag2` | 4,409.52 | 88.0 | Captures autoregressive persistence beyond the most recent cycle. |
| **3** | `rolling_mean_ovulation_day` | 4,119.99 | 81.6 | Stable biological marker of follicular phase length. |
| **4** | `rolling_std_cycle_length` | 4,070.72 | 100.0 | Measures individual cycle irregularity. |
| **5** | `recent_cycle_trend` | 3,442.04 | 109.8 | Detects directional cycle length shifts ($LOC_t - \text{mean}$). |
| **6** | `prev_luteal_phase_length` | 3,322.46 | 57.8 | Luteal consistency marker. |
| **7** | `rolling_max_cycle_length` | 3,254.39 | 41.8 | Biological ceiling. |
| **8** | `prev_first_day_of_high` | 3,042.42 | 60.6 | Early follicular estrogen rise. |
| **9** | `cycle_length_variability` | 2,992.71 | 84.0 | Coefficient of variation. |
| **10** | `client_bmi` | 2,789.67 | 74.8 | Strongest intake demographic predictor. |

### Least Influential Features
* `client_ethnicity` (gain = 74.3, 6.8 splits)
* `prev_unusual_bleeding` (gain = 69.5, 3.0 splits)
* `client_method_nfp` (gain = 33.0, 1.8 splits)
* `client_breastfeeding` (gain = 6.4, 0.4 splits)
* `prev_had_peak` (gain = 0.0, 0.0 splits — unused in splitting)

### Scientific Interpretation
* The model relied overwhelmingly on **`rolling_mean_cycle_length`** according to its gain-based feature importance.
* Physiological markers (`rolling_mean_ovulation_day`, `prev_first_day_of_high`, `prev_luteal_phase_length`) provided secondary predictive refinement.
* Intake categorical surveys (`client_breastfeeding`, `client_method_nfp`, `client_ethnicity`) contributed negligible split gain.
* **Important**: Feature importance measures predictive contribution within the fitted trees, not biological causation.

---

## 18. Limitations

1. **Untuned Hyperparameters**: Conservative defaults (`num_leaves=15`, `max_depth=4`, `learning_rate=0.05`) were fixed deliberately. Optimal regularization (`reg_alpha`, `reg_lambda`), feature subsampling, or deeper trees were not explored.
2. **Small Cohort ($N = 148$)**: GroupKFold folds contain only ~30 participants each, leading to substantial fold-level variance (MAE ranged from 1.971 to 2.424).
3. **Signal Ceiling on Longitudinal Panel**: When between-subject variance is high ($\text{ICC} = 0.523$), a user's own historical average is difficult to surpass with tabular cross-sectional data.

---

## 19. What Was Observed

* **IMPLEMENTED**: Fully reproducible, leakage-safe LightGBM 5-fold cross-validation pipeline with native numerical `NaN` handling and fold-isolated categorical encoding.
* **TESTED**: Evaluated `LGBMRegressor` on the official 5 GroupKFold partitions with zero ClientID overlap across MAE, RMSE, R², fold consistency, and maturity tiers.
* **OBSERVED**:
  1. LightGBM achieved **$\text{MAE} = 2.266$ days**, outperforming Ridge ($\text{MAE} = 2.291$, $+0.025$ days improvement).
  2. LightGBM did **NOT beat the Participant Historical Mean** benchmark overall ($\text{MAE} = 2.212$ days, $+0.054$ days deficit).
  3. LightGBM beat the Historical Mean on **Cold Start** ($t=1$) by **+0.094 days** ($2.697$ vs $2.791$), but was outperformed by Ridge ($2.609$).
  4. `rolling_mean_cycle_length` accounted for the vast majority of tree split gain.
* **NOT YET TESTED**: Hyperparameter optimization, CatBoost, XGBoost, feature selection, or hierarchical cold-start switching models.

---

## 20. Recommended Next Experiment

### Experiment 03: Controlled CatBoost / XGBoost Comparison or Hyperparameter Optimization
Now that both a regularized linear model (Ridge) and a default gradient-boosted tree model (LightGBM) have been established under identical validation folds, the next logical research directions are:
1. **Model Family Comparison (CatBoost / XGBoost)**: Test whether CatBoost's ordered boosting (specifically designed to prevent target shift in small tabular datasets) handles between-subject panel data better than LightGBM.
2. **Hierarchical / Maturity-Gated Model**: Because ML consistently outperforms the Historical Mean at Cold Start ($t=1$), but the Historical Mean outperforms ML on Mature cycles ($t \ge 4$), a hybrid rule or gated architecture could route cold-start cycles to the ML model and mature cycles to personal historical tracking.
