# LUNA Experiment 04A: Fixed Shrinkage Cycle Predictor

**Status**: TESTED / COMPLETED  
**Script**: [`scripts/run_shrinkage_04a.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/run_shrinkage_04a.py)  
**Prediction Artifacts**:
* [`experiments/shrinkage_04a_oof_predictions.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/shrinkage_04a_oof_predictions.csv)
* [`experiments/shrinkage_04a_results.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/shrinkage_04a_results.csv)

---

## 1. Research Question

> **Can explicitly shrinking the participant's observed historical mean toward the population mean improve next-cycle prediction compared with using the participant historical mean directly?**

We evaluate two distinct prospective shrinkage variants:
1. **04A-1 (Global Fixed Shrinkage)**: A single fixed shrinkage weight $w \in [0, 1]$ is estimated from each training fold and applied to all observations in the validation fold.
2. **04A-2 (Cold-Start-Only Shrinkage)**: Shrinkage is applied exclusively at cold start ($t=1$, `cycle_history_count == 1`), while retaining the raw Participant Historical Mean unperturbed for mature cycles ($t \ge 2$).

---

## 2. Motivation from Previous Experiments

1. **Experiment 01 & 02**: Ridge regression and LightGBM failed to beat the Participant Historical Mean overall, but showed lower MAE in the cold-start regime ($t=1$).
2. **Pre-Experiment 04A Diagnostic**: Counterfactual prediction ablation revealed that **96.7% of Ridge's cold-start improvement was driven by autoregressive shrinkage of Cycle 1 outliers toward the population mean**, while demographic intake features contributed an insignificant 0.006 days (~8.6 minutes).
3. **Engineering Opportunity**: Rather than maintaining a complex 29-feature pipeline with imputation, scaling, and categorical one-hot encoding, Experiment 04A tests whether a simple, closed-form shrinkage estimator can reproduce or exceed Ridge's benefit without feature engineering or black-box modeling.

---

## 3. Mathematical Formulation

The fixed shrinkage estimator takes the convex combination:

$$\hat{y}_i = w H_i + (1 - w) \mu_{\text{train}}$$

where:
* $H_i = \text{rolling\_mean\_cycle\_length}_i$ (the participant's empirical average of completed cycles through cycle $t$).
  * Note: At $t=1$, $H_i \equiv LOC_1$ (the duration of completed Cycle 1).
* $\mu_{\text{train}} = \frac{1}{N_{\text{train}}} \sum_{j \in \text{train}} y_j$ (the unconditioned mean target of the training fold).
* $w \in [0, 1]$ is the trust parameter:
  * $w = 1.0 \implies$ full trust in personal history (Participant Historical Mean).
  * $w = 0.0 \implies$ ignore personal history (Population Mean).
  * $0 < w < 1 \implies$ shrinkage toward the population baseline.

### Variant Rules:
* **Variant 04A-1 (Global)**:
  $$\hat{y}_i = w_{\text{glob}} H_i + (1 - w_{\text{glob}}) \mu_{\text{train}} \quad \forall i$$
* **Variant 04A-2 (Cold-Start Only)**:
  $$\hat{y}_i = \begin{cases} w_{\text{cold}} H_i + (1 - w_{\text{cold}}) \mu_{\text{train}}, & \text{if } \text{cycle\_history\_count}_i = 1 \\ H_i, & \text{if } \text{cycle\_history\_count}_i \ge 2 \end{cases}$$

---

## 4. Data and Validation Protocol

* **Dataset**: [`data/processed/luna_ml_ready.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/data/processed/luna_ml_ready.csv) (1,490 rows, 148 participants).
* **Validation Standard**: Exact canonical 5-fold `GroupKFold(ClientID)` partitions from `experiments/baseline_oof_predictions.csv`.
* **Fold Isolation**: Zero participant overlap ($\text{Train} \cap \text{Val} = \emptyset$).
* **No Temporal Leakage**: Target `target_next_cycle_length` ($LOC_{t+1}$) is strictly unseen; only historical summaries through cycle $t$ are accessible.

---

## 5. Parameter Estimation Procedure

All parameters are estimated **strictly inside each training fold**:
1. $\mu_{\text{train}}$ is computed exclusively on training fold targets.
2. For candidate weights $w \in \{0.00, 0.01, 0.02, \dots, 1.00\}$:
   * For **04A-1**: $w_{\text{glob}} = \arg\min_w \frac{1}{N_{\text{train}}} \sum_{j \in \text{train}} |y_j - (w H_j + (1-w)\mu_{\text{train}})|$.
   * For **04A-2**: $w_{\text{cold}} = \arg\min_w \frac{1}{N_{\text{train}}} \sum_{j \in \text{train}} |y_j - \hat{y}_j(w)|$ where $\hat{y}_j(w)$ shrinks only $t=1$ rows.
3. The chosen $w$ is frozen and applied to validation participants out-of-fold.

### Learned Training-Fold Parameters
| Fold | Training $\mu$ | Global $w_{\text{glob}}$ | Cold-Start $w_{\text{cold}}$ |
| :---: | :---: | :---: | :---: |
| **Fold 1** | 29.5327 days | 0.79 | 0.43 |
| **Fold 2** | 29.1300 days | 0.83 | 0.52 |
| **Fold 3** | 29.0168 days | 0.80 | 0.50 |
| **Fold 4** | 29.3616 days | 0.77 | 0.54 |
| **Fold 5** | 29.1871 days | 0.79 | 0.59 |
| **Mean $\pm$ Std** | **29.2456 $\pm$ 0.1982** | **0.7960 $\pm$ 0.0219** | **0.5160 $\pm$ 0.0594** |

*Finding*: Parameters are remarkably stable across folds. Global shrinkage converges to approximately $80\%$ personal history / $20\%$ population prior. Cold-start shrinkage converges to approximately $52\%$ personal history / $48\%$ population prior.

---

## 6. Results & Benchmark Comparison

| Model / Architecture | OOF MAE (days) | OOF RMSE (days) | OOF $R^2$ | Mean Fold MAE $\pm$ Std |
| :--- | :---: | :---: | :---: | :---: |
| **Population Mean Baseline** | 2.9237 | 3.9156 | -0.0198 | 2.9237 $\pm$ 0.1942 |
| **Participant Historical Mean (Primary Benchmark)** | 2.2120 | 3.1637 | 0.3343 | 2.2120 $\pm$ 0.2760 |
| **Ridge Regression (Exp 01)** | 2.2908 | 3.2163 | 0.3120 | 2.2908 $\pm$ 0.2396 |
| **LightGBM (Exp 02)** | 2.2660 | 3.2287 | 0.3066 | 2.2660 $\pm$ 0.2138 |
| **Hybrid Predictor (Exp 03)** | 2.1940 | 3.1040 | 0.3592 | 2.1940 $\pm$ 0.2328 |
| **04A-1 Global Fixed Shrinkage ($w \approx 0.80$)** | **2.1737** | **3.0996** | **0.3610** | **2.1737 $\pm$ 0.2233** |
| **04A-2 Cold-Start Shrinkage ($w_{\text{cold}} \approx 0.52$)** | **2.1893** | **3.0915** | **0.3643** | **2.1893 $\pm$ 0.2310** |

Both 04A variants outperform Participant Historical Mean, Ridge, and LightGBM across all three primary accuracy metrics (MAE, RMSE, $R^2$). 
Furthermore, **04A-2 (pure mathematical shrinkage at $t=1$) achieves MAE = 2.1893 days, outperforming Experiment 03 Hybrid (2.1940 days)** with zero machine learning dependencies.

---

## 7. Fold-Level Results

| Fold | Val Rows | Hist Mean MAE | 04A-1 Global MAE | Global $\Delta$ vs Hist | 04A-2 Cold MAE | Cold $\Delta$ vs Hist |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Fold 1** | 298 | **1.8114** | 1.8328 | -0.0214 | 1.8663 | -0.0549 |
| **Fold 2** | 298 | 2.4667 | **2.3548** | **+0.1118** | 2.4164 | **+0.0502** |
| **Fold 3** | 298 | 2.3730 | **2.2658** | **+0.1072** | 2.3144 | **+0.0586** |
| **Fold 4** | 298 | 2.0414 | 2.0666 | -0.0252 | **2.0308** | **+0.0106** |
| **Fold 5** | 298 | 2.3677 | 2.3483 | **+0.0194** | **2.3184** | **+0.0494** |

* **04A-1 (Global)** beats Historical Mean in **3 of 5 folds** (Folds 2, 3, 5).
* **04A-2 (Cold-Start)** beats Historical Mean in **4 of 5 folds** (Folds 2, 3, 4, 5).

---

## 8. Maturity Analysis

| Maturity Strata | History Count ($n_i$) | Rows ($n$) | Hist Mean MAE | Ridge MAE | Hybrid MAE | 04A-1 Global MAE | 04A-2 Cold MAE |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **$t = 1$ (Cold Start)** | 1 | 148 | 2.7905 | 2.6086 | 2.6086 | 2.6198 | **2.5611** |
| **$t = 2$** | 2 | 134 | 2.2575 | 2.2817 | 2.2575 | **2.1519** | 2.2575 |
| **$t = 3$** | 3 | 126 | **2.5291** | 2.6719 | 2.5291 | 2.5455 | **2.5291** |
| **$t \ge 4$ (Mature)** | $\ge 4$ | 1,082 | 2.0904 | 2.2041 | 2.0904 | **2.0721** | 2.0904 |

### Critical Takeaways:
1. **04A-2 achieves MAE = 2.5611 days at cold start ($t=1$)**, improving upon Ridge (2.6086 days) by an additional **0.0475 days** without using any intake features.
2. **04A-1 improves early history ($t=2$) from 2.2575 to 2.1519 days (+0.1056 days)**, demonstrating that shrinking a 2-cycle personal average slightly toward the population mean provides valuable stabilization.

---

## 9. Paired Error Analysis

We evaluated the paired row-level difference:
$$\Delta \text{AE}_i = |\text{actual}_i - \hat{y}_{\text{HistMean}, i}| - |\text{actual}_i - \hat{y}_{\text{Model}, i}|$$
*(Positive values indicate the shrinkage model is closer to the true outcome).*

| Metric | 04A-1 Global Fixed Shrinkage | 04A-2 Cold-Start Shrinkage |
| :--- | :---: | :---: |
| **Mean Paired Difference** | **+0.0384 days** (~55 mins) | **+0.0228 days** (~33 mins) |
| **Median Paired Difference** | **+0.0303 days** | **0.0000 days** (1,342 rows identical) |
| **Standard Deviation** | 0.6115 days | 0.5894 days |
| **Interquartile Range [p25, p75]** | [-0.4267, +0.4655] | [0.0000, 0.0000] |
| **Min / Max Range** | [-1.8831, +3.2079] | [-4.8264, +9.0576] |
| **Wins / Losses / Ties** | **766 / 724 / 0** | **77 / 71 / 1,342** |

---

## 10. Bootstrap Uncertainty (10,000 Resamples, Seed=42)

* **04A-1 Global Fixed Shrinkage**:
  $$\text{95\% Exploratory Bootstrap CI} = \mathbf{[+0.0078, +0.0692]} \text{ days}$$
  *Notice*: The exploratory row-level paired bootstrap produced a 95% confidence interval of $[+0.0078, +0.0692]$ days, which did not cross zero. Because observations are longitudinally clustered within participants, this interval should be interpreted as exploratory rather than as definitive inferential evidence.
* **04A-2 Cold-Start Shrinkage**:
  $$\text{95\% Exploratory Bootstrap CI} = \mathbf{[-0.0074, +0.0529]} \text{ days}$$
  *Notice*: Because 90.1% of observations ($t \ge 2$) have zero difference, the exploratory interval spans zero across the full dataset.

---

## 11. Prediction-Behavior Case Studies

### Case 1: Extreme Outlier Cycle 1 (Shrinkage Prevents Severe Errors)
* **Participant `nfp8085`**: Cycle 1 = 48.0 days, Actual Next Cycle = 32.0 days.
  * Baseline (Persistence): Predicts 48.0 days $\implies \text{AE} = 16.0$ days.
  * 04A-2 Shrinkage ($w=0.43, \mu=29.53$): Predicts $0.43(48) + 0.57(29.53) = \mathbf{37.47}$ days $\implies \text{AE} = 5.47$ days.
  * **Net Improvement**: **+10.53 days closer**.
* **Participant `nfp8238`**: Cycle 1 = 39.0 days, Actual Next Cycle = 23.0 days.
  * Baseline: Predicts 39.0 days $\implies \text{AE} = 16.0$ days.
  * 04A-2 Shrinkage: Predicts $\mathbf{34.01}$ days $\implies \text{AE} = 11.01$ days.
  * **Net Improvement**: **+4.99 days closer**.

### Case 2: Consistently Long/Short Personal Cycle (Shrinkage Inappropriately Pulls Inward)
* **Participant `nfp8230`**: Cycle 1 = 38.0 days, Actual Next Cycle = 40.0 days.
  * Baseline (Persistence): Predicts 38.0 days $\implies \text{AE} = 2.0$ days.
  * 04A-2 Shrinkage: Predicts $\mathbf{33.17}$ days $\implies \text{AE} = 6.83$ days.
  * **Net Regression**: **-4.83 days worse**.

---

## 12. Limitations

1. **Fixed Weight Across Heterogeneous Users**: Variant 04A-1 applies the exact same weight ($w \approx 0.80$) to a user with 1 cycle as to a user with 20 cycles.
2. **Abrupt Partitioning in 04A-2**: Variant 04A-2 arbitrarily drops shrinkage to zero at $t=2$, ignoring the fact that a 2-cycle average is still noisy.

---

## 13. Decision Gate Classification

### Experiment 04A Status: **PASS**
* **04A-1 Global Fixed Shrinkage** achieves OOF MAE = **2.1737 days**, beats Historical Mean in 3 of 5 folds, and yields a strictly positive 95% bootstrap CI ($[+0.0078, +0.0692]$ days).
* **04A-2 Cold-Start Shrinkage** achieves OOF MAE = **2.1893 days**, reduces cold-start error to **2.5611 days** (outperforming Ridge by 0.048 days), and beats Historical Mean in 4 of 5 folds.
* Shrinkage establishes an interpretable, reproducible mathematical alternative that outperforms ML models on this cohort without requiring feature engineering or complex pipelines.

---

## 14. Technical Interview Explanation

> "Why did LUNA move from Ridge and LightGBM to shrinkage?"
>
> *"In earlier experiments, Ridge appeared to beat the baseline at cold start by 0.18 days, but diagnostic ablation proved that 96.7% of this gain came from shrinking Cycle 1 outliers toward the population mean rather than from demographic features. When we replaced the entire 29-feature ML pipeline with an explicit, single-parameter shrinkage formula ($\hat{y} = w H + (1-w)\mu$), cold-start MAE improved to 2.56 days—beating Ridge's 2.61 days with zero feature engineering. This proved that the underlying statistical phenomenon was empirical regression to the mean, which is best handled by an explicit shrinkage estimator rather than an opaque regression model."*

---

## 15. Project Evidence State

* **PLANNED**: Experiment 04B (History-Adaptive Shrinkage $w(n)$).
* **IMPLEMENTED**:
  * [`scripts/run_shrinkage_04a.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/run_shrinkage_04a.py)
  * [`experiments/shrinkage_04a_results.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/shrinkage_04a_results.csv)
  * [`experiments/shrinkage_04a_oof_predictions.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/shrinkage_04a_oof_predictions.csv)
* **TESTED**: Prospective 5-fold GroupKFold validation, maturity stratification, and 10,000 bootstrap CI.
* **REJECTED**: The necessity of multivariable ML regression for cold-start cycle length prediction.
