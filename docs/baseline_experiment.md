# LUNA Baseline Experiment Report

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Experiment**: Leakage-Safe Non-ML Baseline Evaluation  
**Date**: September 2026  
**Status**: COMPLETE  

---

## 1. Experiment Objective

Establish trustworthy, non-ML baselines for predicting `target_next_cycle_length` before training any machine learning model. These baselines define the minimum performance bar that any ML model must demonstrably beat to justify its complexity.

---

## 2. Dataset

| Property | Value |
| :--- | :--- |
| File | `data/processed/luna_ml_ready.csv` |
| Rows | 1,490 |
| Participants | 148 (unique ClientIDs) |
| Columns | 45 |
| Target missing values | 0 |

The dataset was **not modified** during this experiment. All features were read directly from the preprocessed file.

---

## 3. Target Definition

| Item | Detail |
| :--- | :--- |
| **Target column** | `target_next_cycle_length` |
| **Meaning** | `LengthofCycle` for cycle $t+1$ (the next cycle) |
| **Prediction time** | End of cycle $t$ (the current completed cycle) |
| **Range** | Observed cycle lengths in days |

---

## 4. Feature Naming Clarification

> [!IMPORTANT]
> All `prev_*` features contain data from the **current** completed cycle ($t$), not from the previous cycle ($t-1$). This was verified during the methodology review.
>
> | Feature Name | Actual Semantic | Time Reference |
> | :--- | :--- | :--- |
> | `prev_cycle_length` | $LOC_t$ (current cycle length) | Cycle $t$ |
> | `prev_cycle_length_lag2` | $LOC_{t-1}$ | Cycle $t-1$ |
> | `rolling_mean_cycle_length` | $\text{mean}(LOC_1 \dots LOC_t)$ | Cycles $1 \dots t$ |
> | `rolling_median_cycle_length` | $\text{median}(LOC_1 \dots LOC_t)$ | Cycles $1 \dots t$ |
>
> The target is $LOC_{t+1}$. No feature contains information from cycle $t+1$.

---

## 5. Validation Design

### GroupKFold Cross-Validation

| Parameter | Value |
| :--- | :--- |
| **Strategy** | `GroupKFold` from scikit-learn |
| **Number of folds** | 5 |
| **Grouping variable** | `ClientID` |
| **Participant overlap** | **Zero** (verified programmatically with assertions) |

### Fold Statistics

| Fold | Train Rows | Train Participants | Val Rows | Val Participants | Overlap |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 1,192 | 119 | 298 | 29 | 0 |
| 2 | 1,192 | 119 | 298 | 29 | 0 |
| 3 | 1,192 | 118 | 298 | 30 | 0 |
| 4 | 1,192 | 118 | 298 | 30 | 0 |
| 5 | 1,192 | 118 | 298 | 30 | 0 |

Each fold has exactly 298 validation rows. No participant appears in both the train and validation partitions of any fold.

---

## 6. Baseline Definitions

### A. Population Mean

$$\hat{y}_{t+1} = \bar{y}_{\text{train fold}}$$

The mean of `target_next_cycle_length` computed **exclusively** from the training fold's targets. Each fold has a different population mean because the training set changes. This baseline represents what a model with no individual or temporal information would predict.

### B. Naive Persistence

$$\hat{y}_{t+1} = LOC_t = \texttt{prev\_cycle\_length}$$

Predicts that the next cycle will be the same length as the most recently completed cycle. This is read directly from the validation row. No training is required.

### C. Participant Historical Mean

$$\hat{y}_{t+1} = \texttt{rolling\_mean\_cycle\_length}$$

The expanding mean of all completed cycle lengths for this participant through cycle $t$. This feature was computed during preprocessing and verified in the methodology review to use only cycles $1 \dots t$, excluding cycle $t+1$.

### D. Participant Historical Median

$$\hat{y}_{t+1} = \texttt{rolling\_median\_cycle\_length}$$

The expanding median of all completed cycle lengths for this participant through cycle $t$. Same temporal safety as Baseline C.

---

## 7. Leakage Prevention

| Baseline | Leakage Safeguard |
| :--- | :--- |
| **Population Mean** | Mean computed from **training targets only**. Validation targets are never included. |
| **Naive Persistence** | Uses `prev_cycle_length` ($LOC_t$) directly from the validation row. Does not use `target_next_cycle_length`. |
| **Participant Hist Mean** | Uses `rolling_mean_cycle_length`, a precomputed expanding mean of $LOC_1 \dots LOC_t$. Does NOT include $LOC_{t+1}$. Not recomputed from `target_next_cycle_length`. |
| **Participant Hist Median** | Uses `rolling_median_cycle_length`, same temporal safety as hist mean. Not recomputed from `target_next_cycle_length`. |

**Additional safeguards in the experiment script:**
- `ClientID` is used **only** as the grouping variable for `GroupKFold`, never as a feature.
- Zero-overlap assertions are evaluated for every fold before any baseline runs.
- No global statistics from the full dataset are used in any baseline calculation.

---

## 8. Metrics

All metrics are computed using scikit-learn functions:

| Metric | Formula | Interpretation |
| :--- | :--- | :--- |
| **MAE** | $\frac{1}{n}\sum_{i=1}^{n}\|y_i - \hat{y}_i\|$ | Average absolute prediction error in days |
| **RMSE** | $\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}$ | Root mean squared error; penalizes large errors |
| **R²** | $1 - \frac{\sum(y_i - \hat{y}_i)^2}{\sum(y_i - \bar{y})^2}$ | Proportion of variance explained (can be negative for baselines worse than the validation fold mean) |

---

## 9. Overall Results

### Per-Fold Results

#### Population Mean Baseline

| Fold | MAE | RMSE | R² |
| :---: | :---: | :---: | :---: |
| 1 | 3.058 | 3.637 | -0.184 |
| 2 | 2.625 | 3.761 | -0.024 |
| 3 | 2.845 | 3.856 | -0.097 |
| 4 | 3.108 | 4.045 | -0.021 |
| 5 | 2.984 | 4.250 | -0.005 |

#### Naive Persistence Baseline

| Fold | MAE | RMSE | R² |
| :---: | :---: | :---: | :---: |
| 1 | 2.352 | 3.245 | 0.057 |
| 2 | 3.101 | 4.492 | -0.461 |
| 3 | 3.020 | 4.088 | -0.233 |
| 4 | 2.564 | 3.715 | 0.139 |
| 5 | 2.933 | 4.358 | -0.057 |

#### Participant Historical Mean Baseline

| Fold | MAE | RMSE | R² |
| :---: | :---: | :---: | :---: |
| 1 | 1.811 | 2.498 | 0.441 |
| 2 | 2.467 | 3.611 | 0.056 |
| 3 | 2.373 | 3.256 | 0.218 |
| 4 | 2.041 | 2.928 | 0.465 |
| 5 | 2.368 | 3.403 | 0.356 |

#### Participant Historical Median Baseline

| Fold | MAE | RMSE | R² |
| :---: | :---: | :---: | :---: |
| 1 | 1.846 | 2.572 | 0.407 |
| 2 | 2.406 | 3.557 | 0.084 |
| 3 | 2.438 | 3.401 | 0.147 |
| 4 | 2.020 | 2.969 | 0.450 |
| 5 | 2.399 | 3.563 | 0.294 |

### Aggregate Results (Mean ± Std Across 5 Folds)

| Baseline | MAE | RMSE | R² |
| :--- | :---: | :---: | :---: |
| **Population Mean** | 2.924 ± 0.194 | 3.910 ± 0.241 | -0.066 ± 0.075 |
| **Naive Persistence** | 2.794 ± 0.321 | 3.979 ± 0.507 | -0.111 ± 0.240 |
| **Participant Hist Mean** | **2.212 ± 0.276** | **3.139 ± 0.436** | **0.307 ± 0.171** |
| **Participant Hist Median** | 2.222 ± 0.271 | 3.212 ± 0.432 | 0.276 ± 0.159 |

---

## 10. Maturity-Stratified Results

Observations are stratified by `cycle_history_count` using the same OOF predictions (no additional validation splits created).

### Group Sizes

| Group | Definition | n |
| :--- | :--- | :---: |
| Cold Start | `cycle_history_count == 1` | 148 |
| Early History | `cycle_history_count in [2, 3]` | 260 |
| Mature History | `cycle_history_count >= 4` | 1,082 |

### MAE by Maturity Group

| Baseline | Cold Start (n=148) | Early History (n=260) | Mature History (n=1,082) |
| :--- | :---: | :---: | :---: |
| Population Mean | 2.943 | 3.104 | 2.878 |
| Naive Persistence | 2.791 | 2.885 | 2.773 |
| **Participant Hist Mean** | **2.791** | **2.389** | **2.090** |
| **Participant Hist Median** | **2.791** | **2.483** | **2.081** |

### Temporal Analysis: MAE by Individual cycle_history_count

| cycle_history_count | n | Pop Mean MAE | Persistence MAE | Hist Mean MAE | Hist Median MAE |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 148 | 2.943 | 2.791 | 2.791 | 2.791 |
| 2 | 134 | 2.941 | 2.784 | 2.257 | 2.257 |
| 3 | 126 | 3.279 | 2.992 | 2.529 | 2.722 |
| ≥4 | 1,082 | 2.878 | 2.773 | 2.090 | 2.081 |

---

## 11. Interpretation

### Key Finding 1: Personal history is the strongest baseline signal

The participant historical mean (MAE = 2.212) and median (MAE = 2.222) substantially outperform both the population mean (MAE = 2.924) and naive persistence (MAE = 2.794). This confirms that **individual cycle patterns are highly informative** and that a participant's historical average cycle length is a strong predictor of their next cycle.

### Key Finding 2: Cold-start is the hardest regime

At `cycle_history_count == 1`, the participant historical mean degrades to exactly match naive persistence (MAE = 2.791). This is expected: with only one observed cycle, the expanding mean equals the single observation, which is the same as naive persistence. The cold-start regime represents the **upper bound on difficulty** for any model.

### Key Finding 3: Prediction quality improves with history accumulation

As history deepens:
- **Cold start (t=1)**: Historical mean MAE = 2.791 (=persistence)
- **Early history (t=2–3)**: Historical mean MAE = 2.389 (15% improvement)
- **Mature history (t≥4)**: Historical mean MAE = 2.090 (25% improvement vs cold start)

This pattern confirms that menstrual cycles have a stable individual baseline that becomes more precisely estimated with more observations.

### Key Finding 4: Naive persistence is NOT a strong baseline

Despite being a common baseline in time-series forecasting, naive persistence (predict that the next cycle equals the current one) performs worse than the population mean on RMSE (3.979 vs 3.910) and has highly variable R² across folds (-0.111 ± 0.240). This is because individual cycles fluctuate around a personal mean — predicting the personal mean is more robust than predicting the most recent value.

### Key Finding 5: High fold-to-fold variance

R² varies substantially across folds (e.g., participant hist mean R² ranges from 0.056 to 0.465). This reflects the small effective sample size (~30 participants per validation fold) and the heterogeneous between-subject variance. ML models should be evaluated with the same fold assignments to ensure fair comparison.

### Key Finding 6: Population mean R² is consistently negative

Negative R² for the population mean confirms that using a single number for all participants is worse than predicting each fold's own mean. This is expected in a dataset where 52.3% of target variance is between-subjects (ICC = 0.523).

---

## 12. Limitations

1. **Fold variance**: Each validation fold contains only ~30 participants. Metrics can shift substantially depending on which participants land in each fold. Do not over-interpret small differences between baselines or between ML models and baselines.

2. **Not a temporal validation**: This experiment uses GroupKFold (participant-level), not time-series walk-forward. It evaluates generalization to **new participants**, not personalization improvement over time within a single participant.

3. **Cohort bias**: The Marquette dataset consists predominantly of married, Catholic, Euro-American women aged 21–43 using natural family planning. Baseline performance may not generalize to a broader population.

4. **Cold-start participants only have 1 cycle**: At `cycle_history_count == 1`, only demographic features and the current cycle length are available. No rolling or lag features exist. ML models face the same limitation.

5. **Historical mean = expanding mean, not windowed**: The `rolling_mean_cycle_length` is an expanding mean (all cycles 1..t), not a recent-window mean. For participants with very long histories and biological changes (e.g., approaching menopause), the expanding mean may be slower to adapt than a windowed mean.

---

## 13. What This Means for the Next ML Experiment

### The ML Benchmark

Any ML model must demonstrably beat:

| Metric | Benchmark (Participant Historical Mean) |
| :--- | :---: |
| **MAE** | **2.212 ± 0.276 days** |
| **RMSE** | **3.139 ± 0.436 days** |
| **R²** | **0.307 ± 0.171** |

### Practical Significance Threshold

An ML model that achieves MAE = 2.15 (improvement of 0.06 days) is not meaningfully better. A clinically significant improvement would be at least **0.3–0.5 days MAE reduction** (to ~1.7–1.9 days), which would need to be consistent across folds and maturity groups.

### Where ML Can Add Value

The maturity-stratified results suggest ML has the most room to improve in:
- **Cold start (t=1)**: Where personal history is unavailable and the model must rely on demographics + current cycle.
- **Early history (t=2–3)**: Where limited personal history exists but pattern detection may help.

At **mature history (t≥4)**, the historical mean already achieves MAE = 2.09. ML gains here will be marginal unless the model captures nonlinear cycle dynamics that a simple mean misses.

### Reusable Validation Framework

The fold assignments are saved in `experiments/baseline_oof_predictions.csv` (column `fold`). All future ML experiments **must use these exact same folds** to ensure fair comparison.
