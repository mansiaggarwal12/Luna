# LUNA Experiment 10: Calibration Stress Testing and Error Stratification

## 1. Executive Summary

* **Experiment ID**: 10
* **Date**: September 2026
* **Status**: **VALIDATED / AUDITED**
* **Primary Objective**: Experiment 10 characterized where the frozen LUNA prediction and uncertainty systems perform well and where they exhibit systematic degradation across tracking maturity tiers, cycle-length strata, and EDO timing bins.
* **Frozen Cohort**: 1,358 matched ovulatory cycles across 144 unique participants (GroupKFold by ClientID preserved).
* **Cohort Distinction Note**: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics (which reported MAE = 2.1660d).
* **Frozen Point Predictors**:
  - Cycle Length: Experiment 04B-A Parametric History-Adaptive Shrinkage ($\hat{y}_c$, MAE = 2.0825d, RMSE = 2.9163d).
  - EDO: Experiment 06 Participant Historical Mean ($\hat{y}_e$, MAE = 1.8665d, RMSE = 2.5791d).
* **Frozen Uncertainty Architectures**:
  - Cycle Marginal: Experiment 05B Maturity-Conditional Conformal
  - EDO Marginal: Experiment 07B Maturity-Conditional Conformal
  - Joint Prediction Region: Experiment 09B Max-Normalized Joint Conformal Region & 09C Coherence-Constrained Modification

---

## 2. Decision Framework Summary

| Subgroup / Dimension | Evaluation | Classification | Empirical Finding |
| :--- | :---: | :---: | :--- |
| **Mature Tracking ($t \ge 4$)** | Point & Coverage | **PASS** | MAE is lowest (Cycle: 2.00d, EDO: 1.76d); 90% simultaneous coverage is robust at **91.68%** with lowest incoherence (2.13%). |
| **Typical Cycles ($26-32$d)** | Point & Coverage | **PASS** | MAE is lowest (1.51d); marginal coverage is 96.58%; 90% simultaneous coverage is well-calibrated at **94.77%**. |
| **Typical Ovulation ($15-17$d)** | Point & Coverage | **PASS** | MAE is 1.66d; 90% simultaneous coverage is **94.18%**. |
| **Early Ovulation ($\le 14$d)** | Point & Coverage | **PASS** | MAE is 1.58d; 90% simultaneous coverage is **92.76%**; systematic over-prediction shift (+1.23d signed error). |
| **Short Cycles ($<26$d)** | Point & Coverage | **WATCH** | MAE is 2.90d; 100% of predictions are over-predicted (+2.90d shift); 90% simultaneous coverage remains 92.86% due to wide bounds. |
| **Cold-Start ($t=1$)** | Global Joint Calibration | **LIMITATION** | Elevated MAE (Cycle: 2.53d, EDO: 2.46d); global joint 09B undercovers at **77.44%** (-12.56% gap) due to lack of maturity conditioning. |
| **Later Ovulation ($\ge 18$d)** | Tail Coverage | **LIMITATION** | MAE elevates to 2.53d; 65.3% of predictions are under-predicted (-1.41d shift); 90% simultaneous coverage drops to **80.65%** (-9.35% gap). |
| **Long Cycles ($\ge 33$d)** | Tail Coverage | **LIMITATION** | Substantial degradation: MAE rises to 4.19d, RMSE to 5.18d; 92.9% under-predicted (-4.05d shift); 90% simultaneous coverage drops to **64.76%** (-25.24% gap). |
| **Width vs. Error Coupling** | Uncertainty Structure | **LIMITATION** | Conformal interval widths exhibit virtually zero linear correlation with absolute errors ($r = 0.0127$ for Cycle, $r = 0.0866$ for EDO). |

---

## 3. Experiment 10A & 10B: Point-Prediction Error Stratification

### Cycle Length Point Prediction (04B-A)
*Evaluated on 1,358 matched ovulatory cycles across 144 participants. Methodological Note: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics.*

| Stratum | N | MAE (Days) | 95% Participant Bootstrap CI | RMSE (Days) | Mean Signed Error ($\hat{y}-y$) | Median Abs. Error | 90% Marginal Coverage |
| :--- | -: | -: | :---: | -: | -: | -: | -: |
| **Overall** | 1,358 | 2.0825 | [1.8840, 2.3018] | 2.9163 | +0.0964 | 1.5142 | 91.38% |
| **$t = 1$ (Cold-Start)** | 133 | 2.5300 | [2.1628, 2.8924] | 3.3267 | -0.0675 | 2.0237 | 90.98% |
| **$t = 2$** | 124 | 1.9769 | [1.6562, 2.3197] | 2.8032 | -0.0639 | 1.4511 | 93.55% |
| **$t = 3$** | 115 | 2.3844 | [2.0063, 2.7685] | 3.1762 | +0.0454 | 1.7836 | 92.17% |
| **$t \ge 4$ (Established)** | 986 | 2.0002 | [1.7940, 2.2471] | 2.8383 | +0.1446 | 1.4366 | 91.08% |
| **Short ($< 26$d)** | 154 | 2.8970 | [2.4878, 3.4060] | 3.5243 | +2.8970 | 2.5549 | 89.61% |
| **Typical ($26-32$d)** | 994 | 1.5113 | [1.3832, 1.6656] | 2.0092 | +0.5388 | 1.1707 | 96.58% |
| **Long ($\ge 33$d)** | 210 | 4.1890 | [3.7675, 4.7586] | 5.1751 | -4.0514 | 3.5758 | 68.10% |

### Estimated Ovulation Day (EDO) Point Prediction (Exp 06 Baseline)
*Evaluated on 1,358 matched ovulatory cycles across 144 participants.*

| Stratum | N | MAE (Days) | 95% Participant Bootstrap CI | RMSE (Days) | Mean Signed Error ($\hat{y}-y$) | Median Abs. Error | $\pm 1$d Accuracy | $\pm 2$d Accuracy | 90% Marginal Coverage |
| :--- | -: | -: | :---: | -: | -: | -: | -: | -: | -: |
| **Overall** | 1,358 | 1.8665 | [1.6873, 2.0671] | 2.5791 | +0.2510 | 1.3333 | 42.64% | 68.78% | 90.28% |
| **$t = 1$ (Cold-Start)** | 133 | 2.4560 | [2.0746, 2.8686] | 3.3859 | -0.0009 | 2.0000 | 42.86% | 61.65% | 93.23% |
| **$t = 2$** | 124 | 1.7564 | [1.4540, 2.0935] | 2.5772 | +0.1677 | 1.0000 | 54.84% | 76.61% | 91.13% |
| **$t = 3$** | 115 | 2.2203 | [1.8130, 2.6356] | 3.1875 | +0.0435 | 1.5000 | 34.78% | 66.96% | 86.96% |
| **$t \ge 4$ (Established)** | 986 | 1.7596 | [1.5809, 1.9702] | 2.3653 | +0.3196 | 1.3333 | 41.99% | 68.97% | 90.16% |
| **Early ($\le 14$d)** | 539 | 1.5828 | [1.3490, 1.8551] | 2.2936 | +1.2320 | 1.2000 | 47.68% | 76.99% | 92.95% |
| **Typical ($15-17$d)** | 447 | 1.6582 | [1.4485, 1.9263] | 2.1949 | +0.4472 | 1.3333 | 45.41% | 71.14% | 94.41% |
| **Later ($\ge 18$d)** | 372 | 2.5280 | [2.2487, 2.8150] | 3.2973 | -1.4063 | 2.0000 | 31.99% | 54.03% | 81.45% |

---

## 4. Experiment 10C & 10E: Calibration & Joint-Region Stress Testing

### 90% Primary Confidence Level Stress Table

| Architecture | Stratum | N | Empirical Coverage | Coverage Gap | Mean Width (Days) | Mean Region Area ($d^2$) | Incoherent Bounds ($L_{\min} \le 0$) |
| :--- | :--- | -: | -: | -: | -: | -: | -: |
| **05B Cycle Marginal** | Overall | 1,358 | 91.38% | +1.38% | 9.66 d | — | — |
| | $t=1$ (Cold-Start) | 133 | 90.98% | +0.98% | 11.71 d | — | — |
| | $t \ge 4$ (Established) | 986 | 91.08% | +1.08% | 9.02 d | — | — |
| | Short (<26d) | 154 | 89.61% | -0.39% | 9.76 d | — | — |
| | Typical (26-32d) | 994 | 96.58% | +6.58% | 9.63 d | — | — |
| | **Long ($\ge 33$d)** | 210 | **68.10%** | **-21.90%** | 9.71 d | — | — |
| **07B EDO Marginal** | Overall | 1,358 | 90.28% | +0.28% | 8.19 d | — | — |
| | $t=1$ (Cold-Start) | 133 | 93.23% | +3.23% | 11.62 d | — | — |
| | $t \ge 4$ (Established) | 986 | 90.16% | +0.16% | 7.71 d | — | — |
| | Early ($\le 14$d) | 539 | 92.95% | +2.95% | 8.12 d | — | — |
| | Typical (15-17d) | 447 | 94.41% | +4.41% | 8.19 d | — | — |
| | **Later ($\ge 18$d)** | 372 | **81.45%** | **-8.55%** | 8.29 d | — | — |
| **09B Joint Conformal** | Overall | 1,358 | 89.91% | -0.09% | 10.91 d | 103.80 $d^2$ | 4.57% (62) |
| | **$t=1$ (Cold-Start)** | 133 | **77.44%** | **-12.56%** | 10.91 d | 103.83 $d^2$ | 11.28% (15) |
| | $t \ge 4$ (Established) | 986 | 91.68% | +1.68% | 10.91 d | 103.78 $d^2$ | 2.13% (21) |
| | Early ($\le 14$d) | 539 | 92.76% | +2.76% | 10.94 d | 104.52 $d^2$ | 0.74% (4) |
| | Typical (15-17d) | 447 | 94.18% | +4.18% | 10.89 d | 103.53 $d^2$ | 5.82% (26) |
| | **Later ($\ge 18$d)** | 372 | **80.65%** | **-9.35%** | 10.88 d | 103.08 $d^2$ | 8.60% (32) |
| | Short (<26d) | 154 | 92.86% | +2.86% | 10.95 d | 105.64 $d^2$ | 9.74% (15) |
| | Typical (26-32d) | 994 | 94.77% | +4.77% | 10.90 d | 103.68 $d^2$ | 2.92% (29) |
| | **Long ($\ge 33$d)** | 210 | **64.76%** | **-25.24%** | 10.91 d | 103.00 $d^2$ | 8.57% (18) |
| **09C Coherence Constrained**| Overall | 1,358 | 89.91% | -0.09% | 10.91 d | 103.68 $d^2$ | **0.00% (0)** |
| | **$t=1$ (Cold-Start)** | 133 | **77.44%** | **-12.56%** | 10.91 d | 103.66 $d^2$ | **0.00% (0)** |
| | $t \ge 4$ (Established) | 986 | 91.68% | +1.68% | 10.91 d | 103.73 $d^2$ | **0.00% (0)** |
| | **Long ($\ge 33$d)** | 210 | **64.76%** | **-25.24%** | 10.91 d | 102.75 $d^2$ | **0.00% (0)** |

---

## 5. Experiment 10D: Width vs. Error Correlation Analysis

Investigated whether individual-observation uncertainty width reflects predictive difficulty.

### Correlation Analysis (OBSERVED)
* **Cycle Length**: Pearson $r = 0.0127$, Spearman $\rho = -0.0137$.
* **EDO**: Pearson $r = 0.0866$, Spearman $\rho = -0.0077$.
* **Joint Prediction Region Area**: Pearson $r = -0.0635$, Spearman $\rho = -0.0932$.
* **Empirical Finding (DESCRIPTIVE)**: Absolute error is virtually uncoupled from interval width. Conformal prediction intervals in 05B/07B are conditioned on tracking maturity tiers and training-partition residuals, not on cycle-specific covariates. Consequently, interval width within a stratum is essentially static and does not expand for atypical cycles.

### Quartile Breakdown Table (90% Nominal Level)

| Target / Architecture | Width Quartile | N | Width Range | Mean Width | Subgroup MAE (Days) | Empirical Coverage |
| :--- | :---: | -: | :---: | -: | -: | -: |
| **Cycle Length (05B)** | **Q1** | 379 | [8.66, 8.83] d | 8.76 d | 2.18 d | 89.18% |
| | **Q2** | 408 | [8.83, 9.27] d | 9.02 d | 2.13 d | 89.95% |
| | **Q3** | 234 | [9.27, 9.36] d | 9.34 d | 1.59 d | 95.30% |
| | **Q4** | 337 | [9.36, 12.74] d | 11.68 d | 2.26 d | 92.88% |
| **EDO (07B)** | **Q1** | 381 | [7.50, 7.55] d | 7.52 d | 1.81 d | 88.45% |
| | **Q2** | 321 | [7.55, 7.80] d | 7.72 d | 1.93 d | 89.10% |
| | **Q3** | 349 | [7.80, 8.00] d | 7.95 d | 1.64 d | 92.55% |
| | **Q4** | 307 | [8.00, 12.00] d | 9.78 d | 2.13 d | 91.21% |
| **Joint Region (09B Area)** | **Q1** | 355 | [98.55, 100.15] $d^2$ | 98.94 $d^2$ | 4.32 d (Combined) | 85.35% (Sim.) |
| | **Q2** | 447 | [100.15, 102.94] $d^2$ | 101.82 $d^2$ | 4.04 d (Combined) | 89.49% (Sim.) |
| | **Q3** | 218 | [107.23, 107.23] $d^2$ | 107.23 $d^2$ | 3.42 d (Combined) | 93.58% (Sim.) |
| | **Q4** | 338 | [107.23, 109.70] $d^2$ | 109.31 $d^2$ | 3.78 d (Combined) | 92.90% (Sim.) |

---

## 6. Experiment 10F: Error Directionality Analysis

Investigated systematic directional bias across target duration strata.

| Target | Stratum | N | Mean Signed Error ($\hat{y}-y$) | Median Signed Error | Over-Predicted ($\hat{y} > y$) | Under-Predicted ($\hat{y} < y$) | Exact ($\hat{y} = y$) |
| :--- | :--- | -: | -: | -: | -: | -: | -: |
| **Cycle Length** | **Overall** | 1,358 | +0.096 d | +0.324 d | 56.11% | 43.89% | 0.00% |
| | Short (<26d) | 154 | **+2.897 d** | +2.555 d | **100.00%** | **0.00%** | 0.00% |
| | Typical (26-32d) | 994 | +0.539 d | +0.382 d | 59.66% | 40.34% | 0.00% |
| | Long ($\ge 33$d) | 210 | **-4.051 d** | -3.572 d | **7.14%** | **92.86%** | 0.00% |
| **EDO** | **Overall** | 1,358 | +0.251 d | +0.333 d | 55.67% | 39.10% | 5.23% |
| | Early ($\le 14$d) | 539 | **+1.232 d** | +1.000 d | **76.25%** | **18.92%** | 4.82% |
| | Typical (15-17d) | 447 | +0.447 d | +0.286 d | 54.14% | 41.61% | 4.25% |
| | Later ($\ge 18$d) | 372 | **-1.406 d** | -1.250 d | **27.69%** | **65.32%** | 6.99% |

### Directional Analysis (DESCRIPTIVE)
The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers:
1. **Short cycles (<26d)**: 100.00% over-predicted (+2.897d mean signed error).
2. **Long cycles ($\ge 33$d)**: 92.86% under-predicted (-4.051d mean signed error).
3. **Early EDO ($\le 14$d)**: 76.25% over-predicted (+1.232d mean signed error).
4. **Later EDO ($\ge 18$d)**: 65.32% under-predicted (-1.406d mean signed error).

---

## 7. Implications for LUNA Architecture (LIMITATION)

1. **Substantial Conditional Under-Coverage**: The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles. Long cycles ($\ge 33$d) undercover by 25.24 percentage points (64.76% coverage), and late ovulation ($\ge 18$d) undercovers by 9.35 percentage points (80.65% coverage).
2. **Static Width Limitation**: Conformal intervals in LUNA are static within maturity tiers and do not expand during cycles that deviate from historical norms ($r \approx 0$).
3. **Consumer-Facing Uncertainty Communication**: Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO.

---

## 8. Explicit Limitations and Non-Claims (NOT ESTABLISHED)

* **No Biological or Pathological Causal Claims**: The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers; this experiment does NOT establish a demonstrated biological mechanism or pathological cause.
* **Conformal Guarantee Boundary**: The reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees.
* **Claims NOT Established by Experiment 10**:
  - Biological or hormonal mechanisms.
  - Pathological mechanisms.
  - Causal decompositions of prediction error.
  - Individual or instance-level prediction guarantees.
  - Universal conditional calibration across arbitrary cycle subsets.
  - Clinical efficacy.
  - Fertile-window accuracy (monitor-derived EDO $\neq$ biological ovulation).
  - No contraceptive or fertile window guidance: all intervals represent statistical uncertainty under the Marquette urinary monitor dataset convention, not clinical fertile windows.

---

## 9. Generated Artifacts

* Script: [`scripts/run_calibration_stress_10.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/run_calibration_stress_10.py)
* Main Results Table: [`experiments/calibration_stress_10_results.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/calibration_stress_10_results.csv)
* Stratification Table: [`experiments/calibration_stress_10_stratification.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/calibration_stress_10_stratification.csv)
* Diagnostics Table: [`experiments/calibration_stress_10_diagnostics.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/calibration_stress_10_diagnostics.csv)
* Figures:
  * [`experiments/figures/calibration_stress_10_cycle_mae_maturity.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_cycle_mae_maturity.png)
  * [`experiments/figures/calibration_stress_10_edo_mae_maturity.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_edo_mae_maturity.png)
  * [`experiments/figures/calibration_stress_10_coverage_subgroups.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_coverage_subgroups.png)
  * [`experiments/figures/calibration_stress_10_error_vs_width.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_error_vs_width.png)
  * [`experiments/figures/calibration_stress_10_signed_error_strata.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_signed_error_strata.png)
  * [`experiments/figures/calibration_stress_10_joint_area_subgroups.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/calibration_stress_10_joint_area_subgroups.png)
