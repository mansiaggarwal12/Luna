# LUNA Experiment 09: Joint Conformal Phase Calibration

## 1. Executive Summary & Scientific Question

* **Experiment ID**: 09
* **Date**: September 2026
* **Status**: **PARTIAL** (Near-nominal empirical simultaneous coverage of 89.91% at 90% nominal; rectangular region leaves corner phase incoherence unresolved; 09C serves as an empirical coherence-constrained modification; efficiency cost of +29.6% region area).
* **Research Question**:
  > *Can a genuinely joint conformal prediction region for next-cycle length and next-cycle estimated ovulation day achieve near-nominal simultaneous coverage while improving mathematical phase coherence, without excessive loss of efficiency?*

### Decision: PARTIAL
* **Simultaneous Coverage**: The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort, improving empirical simultaneous coverage from 87.04% under the independent marginal control (09A) by **+2.87 percentage points** (empirical gap of only -0.09% vs -2.96% in 09A).
* **Fold Stability**: High cross-fold stability (mean simultaneous coverage 89.87% ± 3.46% across 5 outer folds).
* **Rectangular Region and Phase-Coherence Tradeoff**: Standard max-normalized joint conformal prediction induces an axis-aligned rectangular region $[\hat{y}_c \pm q s_c] \times [\hat{y}_e \pm q s_e]$. Because the 09B region is axis-aligned, its lower-cycle/upper-EDO corner can imply a smaller luteal duration than the point predictions, including non-positive values. In 09B, the rate of evaluated prediction regions with $L_{\min} \le 0$ was 4.57% (62 cycles) at 90% nominal, and 50.88% (691 cycles) at 95% nominal.
* **Coherence-Constrained Modification (09C)**: 09C is an empirically evaluated geometric modification that intersects the 09B rectangular region with the dataset's phase constraint $c - e \ge 1.0$. It removes the non-coherent portion of the prediction region satisfying $c - e < 1$, resulting in zero evaluated prediction regions with $L_{\min} \le 0$. In this evaluated cohort, the coherence constraint did not exclude any observed true target pair (since actual $y_c - y_e \ge 4.0$ days in all evaluated ovulatory cycles), so empirical simultaneous coverage remained unchanged at 89.91%.
* **Efficiency Cost of Joint Construction**: Mean rectangular prediction region area increased by approximately 29.6% from 80.10 $d^2$ (09A) to 103.80 $d^2$ (09B).

---

## 2. Dataset & Frozen Point Predictors

### Usable Population
* **Cohort**: Exact ovulatory subset established in Experiments 06–08.
* **Cycles**: 1,358 matched cycle observations.
* **Participants**: 144 unique participants.
* **Actual Cohort Luteal Duration**: Range $[4.0, 41.0]$ days, median 12.0 days.

### Frozen Point Predictors
1. **Next-Cycle Length ($y_c$)**: Experiment 04B-A Parametric History-Adaptive Shrinkage:
   $$\hat{y}_{c} = w(n) H_c + (1 - w(n)) \mu_c, \quad w(n) = \frac{n}{n + k}$$
   where $k$ is optimized on training folds via grid search.
2. **Next-Cycle Estimated Ovulation Day ($y_e$, EDO)**: Experiment 06 Participant Historical Mean:
   $$\hat{y}_{e} = \text{rolling\_mean\_ovulation\_day}$$
   with fallback to training-fold mean $\mu_e$ for cold-start ($n=0$).

---

## 3. Validation Architecture & Leakage Safeguards

1. **Outer 5-fold GroupKFold by ClientID**:
   * Complete participant isolation between outer training and validation sets (zero participant overlap).
2. **Inner 5-fold GroupKFold by ClientID**:
   * Within each outer training partition, an inner 5-fold cross-validation is performed to generate genuine out-of-fold predictions:
     $$\hat{y}_{c, i}^{\text{inner}}, \quad \hat{y}_{e, i}^{\text{inner}}$$
3. **Training-Only Normalization Scales**:
   * Calibration residuals: $r_{c, i} = |y_{c, i} - \hat{y}_{c, i}|$, $r_{e, i} = |y_{e, i} - \hat{y}_{e, i}|$.
   * Robust Median Absolute Deviation (MAD) computed strictly inside the inner fold:
     $$s_c = \text{MAD}(r_c), \quad s_e = \text{MAD}(r_e)$$
   * Deterministic fallback: If MAD is zero, fallback to mean absolute deviation (and unit scale fallback) is implemented. In the evaluated calibration partitions, no degenerate MAD scale occurred:
     * $s_c \in [0.9703, 1.0130]$ days
     * $s_e \in [0.8000, 0.9580]$ days
4. **Joint Conformity Score**:
   $$S_i = \max\left(\frac{r_{c, i}}{s_c}, \frac{r_{e, i}}{s_e}\right)$$
5. **Finite-Sample Conservative Conformal Quantile**:
   $$k = \lceil (m + 1)(1 - \alpha) \rceil, \quad q = S_{(k)}$$
6. **Prediction Region Construction**:
   $$[\hat{y}_c - q s_c, \hat{y}_c + q s_c] \times [\hat{y}_e - q s_e, \hat{y}_e + q s_e]$$
   This is an axis-aligned rectangular joint prediction region induced by the max-normalized conformity score. It is not an optimal, minimum-volume, elliptical, or biologically coherent region.

---

## 4. Main Results: 09A vs. 09B vs. 09C

| Confidence Level | Method | Cycle Cov | EDO Cov | Simultaneous Cov | Cov Gap | Indep Prod Ref | Cycle Width | EDO Width | Mean Area | Med Area | $L_{\min} \le 0$ Rate | Fold Sim Mean $\pm$ SD |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **80%** | **09A: Marginal Control** | 81.15% | 80.56% | **73.05%** | -6.95% | 65.37% | 6.84d | 6.17d | 42.84 $d^2$ | 37.89 $d^2$ | 0.74% (10) | 73.02% ± 5.63% |
| | **09B: Joint Conformal** | 87.33% | 84.61% | **79.82%** | **-0.18%** | 73.89% | 7.98d | 6.97d | 55.62 $d^2$ | 55.11 $d^2$ | 0.37% (5) | 79.83% ± 3.67% |
| | **09C: Coherence Constrained** | 87.33% | 84.61% | **79.82%** | **-0.18%** | 73.89% | 7.98d | 6.97d | 55.61 $d^2$ | 55.11 $d^2$ | **0.00% (0)** | 79.83% ± 3.67% |
| **90%** (Primary) | **09A: Marginal Control** | 91.38% | 90.28% | **87.04%** | -2.96% | 82.50% | 9.66d | 8.19d | 80.10 $d^2$ | 71.18 $d^2$ | 4.27% (58) | 87.01% ± 3.23% |
| | **09B: Joint Conformal** | 93.52% | 92.64% | **89.91%** | **-0.09%** | 86.63% | 10.91d | 9.52d | 103.80 $d^2$ | 102.94 $d^2$ | 4.57% (62) | 89.87% ± 3.46% |
| | **09C: Coherence Constrained** | 93.52% | 92.64% | **89.91%** | **-0.09%** | 86.63% | 10.91d | 9.52d | 103.68 $d^2$ | 102.94 $d^2$ | **0.00% (0)** | 89.87% ± 3.46% |
| **95%** | **09A: Marginal Control** | 95.95% | 94.92% | **93.30%** | -1.70% | 91.08% | 12.47d | 10.37d | 130.45 $d^2$ | 118.06 $d^2$ | 18.41% (250) | 93.29% ± 2.55% |
| | **09B: Joint Conformal** | 97.35% | 97.20% | **95.51%** | **+0.51%** | 94.62% | 13.97d | 12.19d | 170.26 $d^2$ | 174.91 $d^2$ | 50.88% (691) | 95.50% ± 2.03% |
| | **09C: Coherence Constrained** | 97.35% | 97.20% | **95.51%** | **+0.51%** | 94.62% | 13.97d | 12.19d | 168.59 $d^2$ | 174.91 $d^2$ | **0.00% (0)** | 95.50% ± 2.03% |

*Note: All evaluated levels (80% $\to$ 79.82%, 90% $\to$ 89.91%, 95% $\to$ 95.51%) demonstrate near-nominal empirical simultaneous coverage on this cohort under participant-grouped validation.*

---

## 5. Outer Fold Stability (90% Level)

| Outer Fold | N | 09A Sim Cov | 09B Sim Cov | 09C Sim Cov | 09A Mean Area | 09B Mean Area | 09B Incoherence ($L_{\min} \le 0$) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Fold 1** | 272 | 91.91% | 94.85% | 94.85% | 87.07 $d^2$ | 107.23 $d^2$ | 9.56% (26) |
| **Fold 2** | 267 | 85.77% | 85.77% | 85.77% | 77.19 $d^2$ | 98.55 $d^2$ | 4.12% (11) |
| **Fold 3** | 268 | 83.58% | 88.43% | 88.43% | 76.20 $d^2$ | 100.15 $d^2$ | 3.73% (10) |
| **Fold 4** | 284 | 88.38% | 91.55% | 91.55% | 82.51 $d^2$ | 109.70 $d^2$ | 3.87% (11) |
| **Fold 5** | 267 | 85.39% | 88.76% | 88.76% | 77.25 $d^2$ | 102.94 $d^2$ | 1.50% (4) |
| **Mean ± SD** | — | **87.01% ± 3.23%** | **89.87% ± 3.46%** | **89.87% ± 3.46%** | **80.04 ± 4.64** | **103.71 ± 4.70** | **4.56% ± 2.99%** |

---

## 6. Subgroup Stress Tests (90% Primary Level)

### Tracking Maturity Strata
* **t = 1 (N = 133)**:
  * 09A: 88.72% sim cov (Area: 136.06 $d^2$)
  * 09B: 77.44% sim cov (Area: 103.83 $d^2$, $L_{\min} \le 0$: 11.28%)
  * *Insight*: The global joint calibration is substantially undercovered in the cold-start subgroup within this cohort. 09A utilized maturity-conditional stratification (widening $t=1$ bounds to 136 $d^2$), whereas 09B utilized a global conformity score.
* **t = 2 (N = 124)**:
  * 09A: 87.90% sim cov (Area: 91.72 $d^2$)
  * 09B: 91.13% sim cov (Area: 103.95 $d^2$, $L_{\min} \le 0$: 12.90%)
* **t = 3 (N = 115)**:
  * 09A: 86.09% sim cov (Area: 93.80 $d^2$)
  * 09B: 87.83% sim cov (Area: 103.79 $d^2$, $L_{\min} \le 0$: 8.70%)
* **t >= 4 (N = 986, 72.6% of cohort)**:
  * 09A: 86.82% sim cov (Area: 69.49 $d^2$)
  * 09B: 91.68% sim cov (Area: 103.78 $d^2$, $L_{\min} \le 0$: 2.13%)
  * *Insight*: For established tracking, 09B exhibits simultaneous coverage above 91% on this cohort.

### EDO Timing Bins
* **Early ($\le 14$d, N = 539)**: 09A = 89.61% | 09B = 92.76% (Area: 104.52 $d^2$, $L_{\min} \le 0$: 0.74%)
* **Typical ($15-17$d, N = 447)**: 09A = 92.17% | 09B = 94.18% (Area: 103.53 $d^2$, $L_{\min} \le 0$: 5.82%)
* **Later ($\ge 18$d, N = 372)**: 09A = 77.15% | 09B = 80.65% (Area: 103.08 $d^2$, $L_{\min} \le 0$: 8.60%)
  * *Insight*: Substantial empirical under-coverage persists in the delayed ovulation subgroup under global joint calibration.

### Cycle Length Bins
* **Short ($<26$d, N = 154)**: 09A = 88.31% | 09B = 92.86% (Area: 105.64 $d^2$, $L_{\min} \le 0$: 9.74%)
* **Typical ($26-32$d, N = 994)**: 09A = 91.95% | 09B = 94.77% (Area: 103.68 $d^2$, $L_{\min} \le 0$: 2.92%)
* **Long ($\ge 33$d, N = 210)**: 09A = 62.86% | 09B = 64.76% (Area: 103.00 $d^2$, $L_{\min} \le 0$: 8.57%)
  * *Insight*: The joint construction exhibits substantial empirical under-coverage in the long-cycle subgroup.

---

## 7. What Experiment 09 Established

1. **Empirical Simultaneous Coverage**: Empirically demonstrated that the independently calibrated marginal intervals had lower-than-nominal simultaneous coverage on this cohort (87.04% at 90% nominal). The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level, improving simultaneous coverage by **+2.87 percentage points**.
2. **Efficiency Cost of Joint Construction**: The joint construction increased mean rectangular prediction-region area by approximately 29.6% relative to the independent marginal control (from 80.10 $d^2$ to 103.80 $d^2$).
3. **Rectangular Region and Phase-Coherence Tradeoff**: Because the 09B region is axis-aligned, its lower-cycle/upper-EDO corner can imply a smaller luteal duration than the point predictions, resulting in non-positive minimum implied luteal durations ($L_{\min} \le 0$) in 4.57% of evaluated cycles at 90% nominal and 50.88% at 95% nominal.
4. **Coherence-Constrained Geometric Modification (09C)**: Imposing the constraint $c - e \ge 1.0$ removes the non-coherent portion of the prediction region satisfying $c - e < 1$, resulting in zero evaluated prediction regions with $L_{\min} \le 0$. In this evaluated cohort, the constraint did not exclude any observed true target pairs (since actual $y_c - y_e \ge 4.0$ days), so empirical simultaneous coverage remained unchanged at 89.91%.
5. **Conditional Subgroup Limitations**: Near-nominal aggregate simultaneous coverage does not imply near-nominal subgroup conditional coverage. Substantial empirical under-coverage remained in cold-start cycles ($t=1$: 77.44%), Later EDO ($\ge 18$d: 80.65%), and long cycles ($\ge 33$d: 64.76%).

---

## 8. What Experiment 09 Did NOT Establish (Explicit Limitations)

* **No Universal Joint Coverage Guarantee**: The observed 89.91% coverage is an empirical result under participant-grouped validation, not an unconditional guarantee for unseen future populations.
* **No Individual-Cycle Coverage Guarantee**: Conformal calibration applies marginally across cycles; it does not guarantee coverage for any specific individual user or individual cycle.
* **No Exact Conditional Subgroup Coverage**: Global calibration does not guarantee conditional coverage across tracking tiers or target duration bins.
* **No Biological Mechanism**: The experiment evaluates error distributions under an empirical identity; it does not model ovarian follicular dynamics or endocrinological mechanisms.
* **No Clinical Validity or Diagnostic Efficacy**: The models cannot be used to diagnose menstrual disorders, luteal phase defect, or cycle pathology.
* **No Fertile Window Prediction**: The experiment evaluates pre-cycle estimated ovulation day; it does not predict the biological fertile window (sperm survival + ovum viability).
* **No Contraceptive or Pregnancy Efficacy**: These statistical prediction intervals must never be used for natural family planning or contraception.
* **No Infertility Diagnosis**: Interval widths reflect predictive uncertainty under the Marquette dataset convention, not clinical fecundity or subfertility.
* **No Universal Luteal-Duration Threshold**: The $c - e \ge 1.0$ constraint reflects the dataset's day-count definition; the cohort minimum (4.0 days) is an empirical diagnostic, not a universal biological limit.
* **No Minimum Volume Optimality**: The axis-aligned rectangular region is induced by max-normalization and is not an optimal or minimum-volume confidence set.

---

## 9. Generated Artifacts

* Script: [`scripts/run_joint_conformal_phase_09.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/run_joint_conformal_phase_09.py)
* Results CSV: [`experiments/joint_conformal_phase_09_results.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/joint_conformal_phase_09_results.csv)
* OOF Predictions CSV: [`experiments/joint_conformal_phase_09_oof_predictions.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/joint_conformal_phase_09_oof_predictions.csv)
* Diagnostics CSV: [`experiments/joint_conformal_phase_09_diagnostics.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/joint_conformal_phase_09_diagnostics.csv)
* Figures:
  * Coverage Comparison: [`experiments/figures/joint_conformal_09_coverage.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/joint_conformal_09_coverage.png)
  * Region Size & Efficiency: [`experiments/figures/joint_conformal_09_region_size.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/joint_conformal_09_region_size.png)
  * Phase Coherence Analysis: [`experiments/figures/joint_conformal_09_coherence.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/joint_conformal_09_coherence.png)
  * Subgroup Simultaneous Coverage: [`experiments/figures/joint_conformal_09_subgroup_coverage.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/joint_conformal_09_subgroup_coverage.png)
