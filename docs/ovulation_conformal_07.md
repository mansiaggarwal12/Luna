# LUNA Experiment 07: Conformal Uncertainty for Ovulation Timing

## Executive Summary

Following the completion and methodology audit of Experiments 00–06, Project LUNA closed the ovulation point-prediction competition. Experiment 06 established that the simple, interpretable **Participant Historical Mean** baseline (`rolling_mean_ovulation_day`) achieved out-of-fold performance ($\text{MAE} = 1.8665\text{ days}$, $\text{RMSE} = 2.5791\text{ days}$, $R^2 = 0.4539$) that multi-feature machine learning (Ridge $\text{MAE} = 1.9068\text{ days}$, LightGBM $\text{MAE} = 1.8668\text{ days}$) failed to improve upon under participant-grouped validation.

**Experiment 07** shifts inquiry from single-scalar point forecasting to **uncertainty quantification for ovulation timing**:
> *Can nested, participant-grouped conformal prediction provide empirically calibrated prediction intervals for next-cycle estimated ovulation day ($EDO_{t+1}$) without assuming normally distributed residuals and while maintaining strict longitudinal validation isolation?*

### Core Quantitative Findings (N = 1,358 Ovulatory Cycles Across 144 Participants)

#### 07A: Global Conformal Calibration Around Historical Mean Baseline

| Nominal Level | Empirical Coverage | Coverage Gap | Mean Width (Days) | Median Width (Days) | Fold Coverage (Mean ± SD) | Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **80%** | **81.37%** | $+1.37\%$ | 6.00 d | 6.00 d | $0.8137 \pm 0.0382$ | **PASS** |
| **90%** | **90.13%** | $+0.13\%$ | 8.31 d | 8.36 d | $0.9010 \pm 0.0223$ | **PASS** |
| **95%** | **95.07%** | $+0.07\%$ | 10.73 d | 10.77 d | $0.9507 \pm 0.0165$ | **PASS** |

#### 07B: Maturity-Conditional Conformal Calibration (90% Nominal Level)

| Tracking Stratum | Usable Cycles ($N$) | Empirical Coverage (90%) | Coverage Gap | Mean Interval Width | Median Interval Width | Fallback Policy |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **$t = 1$ (Cold Start)** | 133 | **93.23%** | $+3.23\%$ | 11.62 d | 12.00 d | Calibrated ($m \ge 100$) |
| **$t = 2$ (Early Tracking)** | 124 | **91.13%** | $+1.13\%$ | 8.25 d | 8.15 d | Calibrated / Fallback |
| **$t = 3$ (Early Tracking)** | 115 | **86.96%** | $-3.04\%$ | 8.31 d | 8.36 d | Deterministic Fallback ($m < 100$) |
| **$t \ge 4$ (Mature Tracking)** | 986 | **90.16%** | $+0.16\%$ | **7.71 d** | **7.68 d** | Calibrated ($m \approx 790$) |
| **Aggregate 07B** | **1,358** | **90.28%** | $+0.28\%$ | **8.19 d** | **7.68 d** | **Candidate Architecture** |

* **Point Predictor Invariance**: The underlying point predictor reproduced Experiment 06 baseline metrics exactly ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
* **Decision Gate**: **PASS**. Both Global (07A) and Maturity-Conditional (07B) achieve near-exact aggregate empirical coverage. 07B is adopted as the **Candidate Uncertainty Architecture for Ovulation Timing** because it sharpens intervals on mature users ($7.71\text{ days}$) while expanding uncertainty appropriately at cold start ($11.62\text{ days}$).
* **Diagnostic Finding (07C & 07D)**: Positive skewness in EDO leads to under-coverage on later-than-usual cycles ($\ge 18\text{ days}$, 80.38% coverage at 90% nominal), motivating **asymmetric conformal calibration as a future hypothesis**.

---

## 1. Scientific Question & Objective

In menstrual health applications, providing a single integer day for estimated ovulation (e.g. "Day 16") creates a false sense of physiological certainty. Because follicular development varies from cycle to cycle within the same individual, users require an honest, calibrated range of uncertainty (e.g. "Day 16, range Day 12 to Day 20").

**Research Questions**:
1. Can nested, group-aware split conformal prediction produce empirically calibrated prediction intervals for monitor-derived ovulation timing on held-out participants?
2. Does tracking maturity ($t=1, 2, 3, \ge 4$) justify conditional calibration intervals, and does it preserve aggregate coverage?
3. How does coverage behave across early, typical, and later ovulation timing bins?
4. Do positive skewness and delayed ovulation create systematic upper-side interval misses?

---

## 2. Methodology & Leakage Isolation

### A. Point Predictor Specification
The point predictor is the **Participant Historical Mean** established in Experiment 06:
$$\hat{y}_{i, t+1} = \bar{EDO}_{1\dots t}$$
* **Feature Used**: `rolling_mean_ovulation_day` computed strictly from cycles completed prior to cycle $t+1$.
* **Cold-Start Fallback**: For $t=1$ where personal history is absent, $\hat{y}$ falls back strictly to the training fold mean $\mu_{\text{train}}$.

### B. Nested Group-Aware Split Conformal (07A)
To guarantee strict participant-level isolation during calibration:
1. **Outer Split**: Canonical 5-fold `GroupKFold` by `ClientID` on 1,358 ovulatory cycles across 144 unique participants.
2. **Inner Calibration**: Within each outer training set (~1,080 cycles, ~115 participants), an inner 5-fold `GroupKFold` by `ClientID` generates out-of-fold predictions.
3. **Conformity Scores**:
   $$s_i = |y_i - \hat{y}_i|$$
   computed exclusively on inner held-out validation participants. Outer validation participants never enter conformity score calculations.
4. **Finite-Sample Conservative Quantile**:
   $$q = \text{Quantile}_{\lceil (m+1)(1-\alpha) \rceil / m}(s)$$
   using sorted rank index $k = \lceil (m+1)(1-\alpha) \rceil$.
5. **Outer Evaluation**: For each outer held-out participant, the symmetric interval is $[\hat{y} - q, \hat{y} + q]$.

### C. Maturity-Conditional Calibration (07B)
Uncertainty differs between a user's first cycle and established tracking.
* Strata: $t=1$, $t=2$, $t=3$, and $t \ge 4$.
* **Deterministic Fallback Rule**: If an inner calibration stratum contains $m_{\text{sub}} < 100$ observations, or if $\lceil (m_{\text{sub}} + 1)(1-\alpha) \rceil > m_{\text{sub}}$, the stratum deterministically falls back to the global quantile $q_{\text{glob}}$.
* *Audit Result*: Across folds, $t=1$ ($m \approx 105–108$) and $t \ge 4$ ($m \approx 780–794$) consistently exceeded 100 observations. Strata $t=2$ ($m \approx 97–101$) and $t=3$ ($m \approx 91–93$) triggered fallbacks when $m < 100$, preventing sample-starved overfitting.

---

## 3. Detailed Results & Diagnostics

### A. 07A Global Conformal Calibration

Across all 1,358 ovulatory cycles evaluated on outer folds:

| Nominal Level | Alpha ($\alpha$) | Quantile Half-Width ($q$) | Mean Interval Width | Median Interval Width | Empirical Coverage | Coverage Gap | Fold Mean ± SD |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **80%** | 0.20 | $3.00\text{ days}$ | 6.00 d | 6.00 d | **81.37%** | $+1.37\%$ | $0.8137 \pm 0.0382$ |
| **90%** | 0.10 | $4.00\text{–}4.33\text{ days}$ | 8.31 d | 8.36 d | **90.13%** | $+0.13\%$ | $0.9010 \pm 0.0223$ |
| **95%** | 0.05 | $5.33\text{–}5.38\text{ days}$ | 10.73 d | 10.77 d | **95.07%** | $+0.07\%$ | $0.9507 \pm 0.0165$ |

*Observation*: Global conformal calibration achieved empirical coverage within **0.13%** of nominal at the 90% level and within **0.07%** of nominal at the 95% level. Fold-to-fold standard deviation was tight ($\pm 0.0223$ at 90%).

### B. 07B Maturity-Conditional Calibration

Evaluating how interval width and empirical coverage redistribute across tracking maturity:

| Confidence Level | Tracking Stratum | Usable Cycles ($N$) | Mean Width (Days) | Median Width (Days) | Empirical Coverage | Coverage Gap |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **80%** | $t=1$ (Cold Start) | 133 | 7.92 d | 8.00 d | 84.21% | $+4.21\%$ |
| | $t=2$ (Early History) | 124 | 5.96 d | 6.00 d | 83.87% | $+3.87\%$ |
| | $t=3$ (Early History) | 115 | 6.00 d | 6.00 d | 76.52% | $-3.48\%$ |
| | $t \ge 4$ (Mature Tracking) | 986 | 5.98 d | 6.00 d | 80.53% | $+0.53\%$ |
| | **Overall 80%** | **1,358** | **6.17 d** | **6.00 d** | **80.56%** | **+0.56%** |
| **90%** | $t=1$ (Cold Start) | 133 | 11.62 d | 12.00 d | 93.23% | $+3.23\%$ |
| | $t=2$ (Early History) | 124 | 8.25 d | 8.15 d | 91.13% | $+1.13\%$ |
| | $t=3$ (Early History) | 115 | 8.31 d | 8.36 d | 86.96% | $-3.04\%$ |
| | $t \ge 4$ (Mature Tracking) | 986 | **7.71 d** | **7.68 d** | **90.16%** | **+0.16%** |
| | **Overall 90%** | **1,358** | **8.19 d** | **7.68 d** | **90.28%** | **+0.28%** |
| **95%** | $t=1$ (Cold Start) | 133 | 14.50 d | 15.00 d | 96.24% | $+1.24\%$ |
| | $t=2$ (Early History) | 124 | 10.66 d | 10.77 d | 95.16% | $+0.16\%$ |
| | $t=3$ (Early History) | 115 | 10.73 d | 10.77 d | 90.43% | $-4.57\%$ |
| | $t \ge 4$ (Mature Tracking) | 986 | **9.81 d** | **9.78 d** | **95.23%** | **+0.23%** |
| | **Overall 95%** | **1,358** | **10.37 d** | **9.78 d** | **94.92%** | **-0.08%** |

*Core Insight*: For mature tracking cycles ($t \ge 4$, representing 72.6% of all ovulatory cycles), 07B sharpens the 90% interval by **0.60 days** (from 8.31 days to 7.71 days) while preserving exact nominal coverage (**90.16%**). Conversely, for first-time cold-start users ($t=1$), the interval expands to **11.62 days**, capturing **93.23%** coverage.

### C. 07C Target-Bin Coverage (90% Nominal Level)

We examined empirical coverage across three training-safe ovulation timing bins:
* **Early Ovulation**: $EDO \le 14\text{ days}$ ($N = 539$, 39.7% of cohort)
* **Typical Ovulation**: $15 \le EDO \le 17\text{ days}$ ($N = 447$, 32.9% of cohort)
* **Later Ovulation**: $EDO \ge 18\text{ days}$ ($N = 372$, 27.4% of cohort)

| EDO Timing Bin | Cycle Count ($N$) | Mean 90% Width | Empirical Coverage (90%) | Lower Misses (Over-pred) | Upper Misses (Under-pred) | Total Misses |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Early ($\le 14$d)** | 539 | 8.34 d | **93.51%** | 35 | 0 | 35 |
| **Typical (15–17d)** | 447 | 8.32 d | **94.18%** | 13 | 13 | 26 |
| **Later ($\ge 18$d)** | 372 | 8.26 d | **80.38%** | 22 | 51 | 73 |

*Diagnostic Analysis*: In the "Later Ovulation" bin ($\ge 18$ days), empirical coverage falls to **80.38%**, with **51 upper-side misses** (where actual ovulation occurred later than the upper bound). Pre-cycle historical averaging naturally anchors near the participant's historical median, meaning delayed follicular cycles systematically push outside the upper bound.

### D. 07D Tail Asymmetry Analysis

We evaluated whether symmetric conformal bounds produce balanced lower vs. upper misses across nominal levels:

| Nominal Confidence | Total Observations | Total Misses | Lower Misses ($actual < lower$) | Upper Misses ($actual > upper$) | Upper Share of Misses (%) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **80%** | 1,358 | 253 | 136 (53.8%) | 117 (46.2%) | 46.2% |
| **90%** | 1,358 | 134 | 70 (52.2%) | 64 (47.8%) | 47.8% |
| **95%** | 1,358 | 67 | 32 (47.8%) | 35 (52.2%) | 52.2% |

*Synthesis*: In the aggregate cohort, total misses are roughly balanced (47.8% upper misses at 90%). However, 79.7% of all 90% upper misses (51 of 64) occur specifically on later-ovulating cycles ($EDO \ge 18\text{ days}$). This empirical finding documents that symmetric prediction intervals carry directional risk on delayed cycles, motivating **asymmetric conformal calibration as a future hypothesis**.

---

## 4. Visual Artifacts

The following figures were generated and saved to `experiments/figures/`:
1. **Coverage Calibration Curve**: [`experiments/figures/ovulation_conformal_07_coverage_calibration.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_conformal_07_coverage_calibration.png)  
   Nominal vs. empirical coverage for 07A Global and 07B Maturity-Conditional models.
2. **Interval Width by Maturity Tier**: [`experiments/figures/ovulation_conformal_07_width_by_maturity.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_conformal_07_width_by_maturity.png)  
   Bar chart illustrating interval sharpening for $t \ge 4$ (7.71d) vs. expansion at $t=1$ (11.62d).
3. **Target-Bin Coverage Breakdown**: [`experiments/figures/ovulation_conformal_07_target_bin_coverage.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_conformal_07_target_bin_coverage.png)  
   Bar chart demonstrating coverage across Early (93.5%), Typical (94.2%), and Later (80.4%) bins.
4. **Longitudinal Prediction Interval Sequence**: [`experiments/figures/ovulation_conformal_07_prediction_interval_sample.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_conformal_07_prediction_interval_sample.png)  
   Sequence of 60 consecutive outer validation cycles showing point predictions, conformal bands, and actual monitor LH peaks.

---

## 5. Model Selection & Architecture Decision

### Decisions by Sub-Experiment:
* **07A (Global Conformal)**: **PASS**. Delivers near-exact marginal calibration ($90.13\%$ coverage at 90% nominal) with tight fold consistency.
* **07B (Maturity-Conditional Conformal)**: **PASS (Selected as Candidate Architecture)**. Successfully sharpens prediction intervals on mature users ($t \ge 4$, saving 0.60 days) while appropriately widening uncertainty for new users ($t=1$), maintaining 90.28% aggregate coverage.
* **07C (Target-Bin Coverage)**: **PASS (Diagnostic Finding)**. Proves that typical and early ovulation are well-covered ($>93\%$), but delayed follicular cycles suffer under-coverage.
* **07D (Tail Asymmetry)**: **OBSERVATIONAL FINDING / FUTURE HYPOTHESIS**. Motivates investigating asymmetric conformal quantiles in subsequent research.

### Adopted Architecture:
```text
OVULATION TIMING ESTIMATION

Participant Historical Mean
            ↓
  Point Estimate (Day 16)
            ↓
Maturity-Conditional Conformal
            ↓
 Prediction Interval (Days 12–20)
```

---

## 6. Medical Safety & Communication Guardrails

> [!WARNING]
> **Safety Guardrails for Ovulation Uncertainty Communication**:
> 1. **No Individual Probability Guarantee**: Never communicate: *"There is a 90% chance you will ovulate inside this interval."*
> 2. **Approved Statistical Language**: *"This interval is calibrated to target approximately 90% marginal empirical coverage under the evaluation framework."*
> 3. **Product UI Representation**:
>    - **Estimated Ovulation Timing**: Day 16
>    - **Prediction Range**: Days 12–20
>    - **Mandatory Product Disclaimer**:
>      > *"Statistical estimate based on logged cycle history. This is not clinical ovulation detection, fertility guidance, contraceptive guidance, or a guarantee of pregnancy-related outcomes."*
> 4. **Strict Functional Boundaries**: The interval must NEVER be used to designate safe days, unsafe days, fertile windows, or natural family planning contraception.

---

## 7. What Experiment 07 Established & What It Did NOT Establish

### What Experiment 07 Established
1. **Calibrated Uncertainty is Achievable**: Nested group-aware split conformal calibration achieves near-exact marginal coverage ($90.13\%$ on 07A, $90.28\%$ on 07B) on unseen participants without parametric error distribution assumptions.
2. **Maturity Conditioning Redistributes Uncertainty**: Conditioning on tracking maturity sharpens intervals for mature users ($t \ge 4$) to **7.71 days** (achieving 90.16% coverage) while expanding cold-start ($t=1$) intervals to **11.62 days** (achieving 93.23% coverage).
3. **Robust Point Model Invariance**: Replicated Experiment 06 historical mean point metrics exactly ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
4. **Target-Bin Vulnerability Identified**: Later ovulation ($\ge 18$ days) experiences lower empirical coverage (80.38%), heavily driven by upper-side misses.

### What Experiment 07 Did NOT Establish
1. Did not establish direct biological ovulation detection (EDO is monitor-derived).
2. Did not establish an unconditional coverage guarantee for every individual cycle or participant (conformal guarantees are marginal under exchangeability).
3. Did not establish clinical fertile window prediction (deferred due to lack of serial ultrasound ground truth).
4. Did not establish contraceptive safety or pregnancy confirmation.

---

## 8. Next Experiment Recommendation

**Experiment 08 (Recommended): Asymmetric Conformal Calibration for Ovulation Timing & Joint Phase Calibration**
* Investigate **asymmetric conformal calibration** (separate lower quantile $q_{\text{low}}$ and upper quantile $q_{\text{high}}$) to resolve the observed under-coverage on later ovulation cycles ($EDO \ge 18\text{ days}$).
* Evaluate joint consistency between cycle-length intervals (Experiment 05B) and ovulation-timing intervals (Experiment 07B), verifying whether follicular and luteal interval bounds sum coherently.
