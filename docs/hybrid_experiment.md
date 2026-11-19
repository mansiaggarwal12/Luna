# LUNA Experiment 03: Prospective Hybrid Cycle Predictor Report

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Experiment**: 03 – Prospective Maturity-Gated Hybrid Predictor  
**Date**: September 2026  
**Status**: COMPLETE  

---

## 1. Objective & Motivation

The objective of Experiment 03 is to test whether combining:
1. **Ridge regression** ($\alpha = 1.0$) for cold-start prediction ($t = 1$, where a user has no personal history), and
2. **Participant Historical Mean** (`rolling_mean_cycle_length`) for established users ($t \ge 2$)

can improve overall cycle-length prediction without sacrificing methodological rigor.

### Motivation from Prior Experiments
* **Experiment 01 (Ridge)** showed that global regularized linear regression failed to beat the Participant Historical Mean overall ($\text{MAE} = 2.291$ vs. $2.212$), but **outperformed the baseline at cold start** ($2.609$ vs. $2.791$, a gain of $+0.182$ days).
* **Experiment 02 (LightGBM)** showed that gradient-boosted trees also failed to beat the Participant Historical Mean overall ($\text{MAE} = 2.266$ vs. $2.212$), while also showing cold-start advantage ($2.697$ vs. $2.791$).
* **The OOF Error Analysis** revealed the root cause: menstrual cycle data has strong between-subject clustering ($\text{ICC} = 0.523$). For users with established tracking ($\ge 2$ cycles), their own historical mean is a remarkably stable individualized personal baseline ($\text{MAE} = 2.090$ for $t \ge 4$). Cross-sectional ML models fit global population mappings that perturb this baseline with cross-sectional noise.
* Therefore, instead of searching for another model family (e.g. CatBoost or neural networks), Experiment 03 evaluates a **maturity-aware hybrid architecture** that routes cold-start cycles to Ridge and established cycles to personal historical tracking.

---

## 2. Methodology Status Classification

To maintain scientific integrity across documentation:

* **IMPLEMENTED**: Prospective fold-specific hybrid pipeline routing validation rows strictly by `cycle_history_count == 1` $\to$ Ridge and `cycle_history_count >= 2` $\to$ `rolling_mean_cycle_length`.
* **TESTED**: Evaluated on the canonical 5-fold `GroupKFold` split (zero participant overlap) across MAE, RMSE, $R^2$, fold consistency, maturity tiers, and 95% bootstrap confidence intervals.
* **OBSERVED**: 
  * Hybrid achieved overall $\text{MAE} = 2.194$ days, improving upon the Historical Mean ($2.212$), Ridge ($2.291$), and LightGBM ($2.266$).
  * Hybrid improved upon the Historical Mean in **4 out of 5 folds**.
  * The paired improvement is $+0.0181$ days overall, with a 95% bootstrap confidence interval of $[-0.0088, +0.0454]$ days.
* **REJECTED**: The assumption that a single monolithic ML model should be applied identically across all history depths.
* **NOT FINAL**: The hybrid model is **not** declared the final LUNA production architecture; it represents the first validated maturity-gated baseline.

---

## 3. Architecture & Routing Specification

For every validation row:

$$\hat{y}_{t+1} = \begin{cases} \hat{y}_{\text{Ridge}}(\mathbf{x}_t) & \text{if } \texttt{cycle\_history\_count} = 1 \\ \texttt{rolling\_mean\_cycle\_length}_t & \text{if } \texttt{cycle\_history\_count} \ge 2 \end{cases}$$

### Cold-Start Component ($t = 1$)
* **Model**: `sklearn.linear_model.Ridge(alpha=1.0, random_state=42)`
* **Features (29)**: 26 numerical + 3 categorical from the approved Ridge feature contract.
* **Preprocessing Pipeline**: Fold-isolated `ColumnTransformer` with `SimpleImputer(strategy="median", add_indicator=True)` + `StandardScaler()` for numericals, and `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore")` for categoricals.
* **Leakage Isolation**: Ridge is fitted strictly on the training partition of that fold. Zero validation participant data is accessed during training.

### Established History Component ($t \ge 2$)
* **Predictor**: `rolling_mean_cycle_length` directly from the row.
* **Properties**: Pre-computed expanding mean of completed cycles $LOC_1 \dots LOC_t$. Contains zero information from cycle $t+1$. No separate model fitting is required.

---

## 4. Overall Results

| Approach | OOF MAE | OOF RMSE | OOF R² | Fold Mean MAE | $\Delta$ MAE vs. HistMean | $\Delta$ RMSE vs. HistMean | $\Delta$ R² vs. HistMean |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Participant Hist Mean (Benchmark)** | 2.2120 | 3.1637 | 0.3343 | 2.2120 ± 0.276 | 0.0000 | 0.0000 | 0.0000 |
| **Ridge Regression (Exp 01)** | 2.2908 | 3.2163 | 0.3120 | 2.2908 ± 0.240 | -0.0788 | -0.0526 | -0.0223 |
| **LightGBM (Exp 02)** | 2.2660 | 3.2287 | 0.3066 | 2.2660 ± 0.191 | -0.0540 | -0.0650 | -0.0277 |
| **Prospective Hybrid (Exp 03)** | **2.1940** | **3.1040** | **0.3592** | **2.1940 ± 0.231** | **+0.0181** | **+0.0596** | **+0.0249** |

*Note: Positive $\Delta$ indicates improvement (lower error for MAE/RMSE, higher for $R^2$).*

---

## 5. Fold-by-Fold Results

| Fold | Train / Val Obs | Val Users | Overlap | HistMean MAE | Ridge MAE | LightGBM MAE | Hybrid MAE | Hybrid vs. HistMean |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Fold 1** | 1,192 / 298 | 29 | 0 | **1.8114** | 1.9365 | 1.9711 | 1.8655 | -0.0541 |
| **Fold 2** | 1,192 / 298 | 29 | 0 | 2.4667 | 2.4973 | 2.4135 | **2.4218** | **+0.0448** |
| **Fold 3** | 1,192 / 298 | 30 | 0 | 2.3730 | 2.4089 | 2.4179 | **2.3361** | **+0.0369** |
| **Fold 4** | 1,192 / 298 | 30 | 0 | 2.0414 | 2.1523 | 2.1040 | **2.0392** | **+0.0022** |
| **Fold 5** | 1,192 / 298 | 30 | 0 | 2.3677 | 2.4592 | 2.4237 | **2.3072** | **+0.0605** |

### Fold Consistency Highlights
* **4 of 5 Folds Won**: Hybrid produced lower MAE than the Participant Historical Mean in Folds 2, 3, 4, and 5.
* **Fold 1 Deficit**: In Fold 1, Historical Mean achieved 1.8114 vs. 1.8655 for Hybrid (a deficit of -0.0541), because Cold Start users in Fold 1 had slightly higher Ridge error.
* **Fold Stability**: Hybrid reduced fold-level MAE standard deviation from $\pm 0.276$ (Historical Mean) to $\pm 0.231$.

---

## 6. Maturity Tier Breakdown

| Tier | Observation Count ($n$) | Model | MAE (days) | RMSE (days) | R² | Comparison vs. HistMean |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| **$t = 1$** | 148 | HistMean (Persistence) | 2.7905 | 3.9652 | -0.1119 | — |
| | | Ridge | **2.6086** | 3.4583 | 0.1542 | **+0.1819** |
| | | LightGBM | 2.6968 | **3.4493** | **0.1586** | **+0.0937** |
| | | **Hybrid** | **2.6086** | 3.4583 | 0.1542 | **+0.1819** |
| **$t = 2$** | 134 | **HistMean** | **2.2575** | 3.1943 | 0.2958 | — |
| | | Ridge | 2.2817 | **3.1670** | **0.3077** | -0.0242 |
| | | LightGBM | 2.3412 | 3.2360 | 0.2773 | -0.0837 |
| | | **Hybrid** | **2.2575** | 3.1943 | 0.2958 | **0.0000** |
| **$t = 3$** | 126 | HistMean | 2.5291 | 3.5294 | 0.2807 | — |
| | | Ridge | 2.6719 | 3.6620 | 0.2257 | -0.1428 |
| | | LightGBM | **2.4825** | **3.4372** | **0.3178** | **+0.0466** |
| | | **Hybrid** | 2.5291 | 3.5294 | 0.2807 | **0.0000** |
| **$t \ge 4$** | 1,082 | **HistMean** | **2.0904** | **2.9863** | **0.4015** | — |
| | | Ridge | 2.2041 | 3.1314 | 0.3419 | -0.1137 |
| | | LightGBM | 2.1726 | 3.1710 | 0.3252 | -0.0822 |
| | | **Hybrid** | **2.0904** | **2.9863** | **0.4015** | **0.0000** |

---

## 7. Paired Row-Level Error & Uncertainty Analysis

The paired row-level absolute error difference was calculated across all 1,490 cycles:

$$\delta_i = |y_i - \hat{y}_{\text{HistMean}, i}| - |y_i - \hat{y}_{\text{Hybrid}, i}|$$

A positive difference means the Hybrid model had smaller absolute prediction error for observation $i$.

### Paired Statistics
* **Mean paired improvement**: **$+0.0181$ days**
* **Median paired difference**: **$0.0000$ days** (for the 1,342 cycles with $t \ge 2$, Hybrid and Historical Mean are mathematically identical)
* **Standard deviation of paired difference**: **$0.5304$ days**

### Bootstrap Confidence Interval (10,000 rounds, seed=42)
* **95% Bootstrap Confidence Interval**: **$[-0.0088, +0.0454]$ days**

> [!IMPORTANT]
> **Exploratory Uncertainty Interpretation**: The 95% bootstrap confidence interval spans zero ($[-0.0088, +0.0454]$ days). While the point estimate shows an improvement (+0.0181 days MAE, +0.0596 days RMSE), we **do not claim formal statistical significance**. The improvement is concentrated entirely in the 148 cold-start cycles ($n = 148$, where improvement is $+0.1819$ days).

---

## 8. Scientific Interpretation

1. **Why the Hybrid Works**:
   * At Cold Start ($t = 1$), a user's historical mean does not exist (it equals naive persistence, $LOC_1$). If cycle 1 happened to be an atypical outlier (e.g. an anovulatory 42-day cycle), persistence carries that full error forward. Ridge regression uses baseline demographics (`client_age`, `client_bmi`) and cycle-1 physiological markers (`prev_ovulation_day`) to shrink the prediction toward the population mean, reducing MAE from 2.791 to 2.609 days.
   * For established cycles ($t \ge 2$), a user's personal expanding mean captures their individual set-point without cross-sectional noise distortion ($\text{MAE} = 2.090$ at $t \ge 4$).
2. **First Benchmark Surpassed**:
   * The Hybrid architecture is the **first model in project LUNA to surpass the Participant Historical Mean** on overall OOF MAE (2.194 vs 2.212), RMSE (3.104 vs 3.164), and $R^2$ (0.359 vs 0.334).
3. **Model Simplicity**:
   * It achieves this without adding complex non-interpretable models. Ridge requires only 29 linear coefficients, and established cycles require zero model inference.

---

## 9. Limitations

1. **Bootstrap Interval Spans Zero**: The overall MAE improvement (+0.018 days) is modest when averaged over all 1,490 cycles because 90% of the observations ($t \ge 2$) have identical predictions.
2. **Sharp Boundary at $t = 1$**: The current architecture switches abruptly from Ridge at $t = 1$ to Historical Mean at $t = 2$. At $t = 2$ and $t = 3$, personal history has only 2 or 3 samples, which may still be noisy for high-variability users.
3. **Marquette Cohort Bias**: All results reflect natural family planning users with relatively regular cycles. The performance of this hybrid approach on highly irregular cohorts (e.g., PCOS) remains unverified.

---

## 10. Decision for Next Experiment

### Recommended Experiment 04: Soft-Gated / Bayesian Shrinkage Hybrid
Rather than a hard step-function switch ($t = 1 \to \text{Ridge}$, $t \ge 2 \to \text{Mean}$), test a **smooth shrinkage formulation**:

$$\hat{y}_t = w(t) \cdot \hat{y}_{\text{ML}} + (1 - w(t)) \cdot \bar{y}_{\text{personal}}$$

where $w(t)$ smoothly decays from $1.0$ at $t=1$ toward $0.0$ as $t \to \infty$, dynamically weighted by the individual participant's cycle length variance (`rolling_std_cycle_length`).
