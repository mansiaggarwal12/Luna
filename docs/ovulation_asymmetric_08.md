# LUNA Experiment 08: Asymmetric Conformal Calibration & Phase-Coherence Analysis

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Primary Target**: `target_next_ovulation_day` ($EDO_{t+1}$, monitor-derived estimated ovulation day)  
**Point Baseline**: Participant Historical Mean (`rolling_mean_ovulation_day`)  
**Evaluation Standard**: Canonical 5-Fold `GroupKFold` on `ClientID` (1,358 ovulatory cycles, 144 participants)  
**Experiment Status**: IMPLEMENTED, VALIDATED, AUDITED, AND CLOSED  
**Decision Outcome**:
- **08A (Symmetric Baseline / 07B Control)**: **PASS: Benchmark Control**
- **08B (Global Asymmetric Conformal)**: **PARTIAL: Candidate for Right-Tail Mitigation**
- **08C (Maturity-Conditional Asymmetric)**: **REJECTED**
- **Objective B (Phase/Cycle-Length Coherence Diagnostic)**: **OBSERVATIONAL FINDING / MOTIVATION FOR JOINT CALIBRATION**

---

## 1. Executive Summary

Experiment 08 addresses two core methodological questions arising from Experiment 07:

1. **Objective A (Asymmetric Conformal Calibration)**:  
   Can separate directional calibration quantiles ($q_{\text{low}}, q_{\text{high}}$) derived from out-of-fold negative and positive residuals alleviate the substantial empirical under-coverage in the Later EDO subgroup ($\ge 18$ days) without sacrificing aggregate coverage or severely inflating interval width?
2. **Objective B (Phase/Cycle-Length Coherence Diagnostic)**:  
   When independently calibrated cycle-length prediction intervals (Experiment 05B) and ovulation prediction intervals (Experiment 07B/08B) are combined under the dataset's day-count phase identity ($\text{CycleLength} = \text{EDO} + \text{LutealDuration}$), do they produce mathematically coherent ranges, or do independent marginal calibrations produce incompatible phase combinations?

### Primary Findings

- **Point Model Verification**: Reconstructed Participant Historical Mean point predictions matched Experiment 06 baseline outputs exactly: $\text{MAE} = 1.8665\text{ days}$, $\text{RMSE} = 2.5791\text{ days}$, $R^2 = 0.4539$, max absolute deviation $< 10^{-10}$ days.
- **Control Replication (08A)**: Reproduced Experiment 07B symmetric maturity-conditional intervals within floating precision (90% coverage = 90.28%, mean width = 8.19 days, Later EDO coverage = 81.45%).
- **Global Asymmetric Calibration (08B)**:
  - The calibrated positive-residual scale was larger than the negative-residual scale under the Experiment 08 conformity construction ($q_{\text{low}} \approx 4.08\text{d}$, $q_{\text{high}} \approx 4.58\text{d}$ at 90% nominal).
  - Improves Later EDO ($\ge 18$d) coverage from **81.45% to 83.06%** (+1.61 percentage points vs. 08A; or +2.68 percentage points relative to global symmetric 07A).
  - 08B reduced the observed number of upper-side misses in the Later EDO bin from **58 to 50** (-13.8%).
  - Retains well-calibrated aggregate coverage at **90.65%** (nominal 90.00%) with a modest interval width expansion of **+0.46 days** (8.65 days vs. 8.19 days).
  - Out-of-fold coverage across folds remains stable ($0.9064 \pm 0.0147$).
  - **Decision: PARTIAL: Candidate for Right-Tail Mitigation**. While 08B partially reduces the observed Later EDO under-coverage and shifts width directionally, Later EDO coverage remains **83.06%** against a 90% nominal target. The method did not solve the conditional calibration problem.
- **Maturity-Conditional Asymmetric Calibration (08C)**:
  - Directional calibration sample sizes were below the project threshold in early maturity strata ($m_{\text{sub, dir}} \approx 40-45 < 100$), causing deterministic fallback to global asymmetric quantiles.
  - The maturity-conditioned directional calibration produced narrower intervals in the mature stratum ($t \ge 4$, mean width 8.13 days), but this reduction in width was accompanied by lower Later EDO coverage (**80.38%**, under-coverage gap of -9.62 percentage points).
  - The experiment did not provide sufficient subgroup data to reliably estimate maturity-specific directional calibration for early tracking tiers.
  - **Decision: REJECTED**.
- **Phase/Cycle-Length Coherence Diagnostic (Objective B)**:
  - In **58 cycles (4.27%)** under symmetric 90% intervals (and 40 cycles [2.95%] under 08B), the cycle-length lower bound was less than or equal to the ovulation upper bound ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$), which is mathematically inconsistent with a positive luteal duration (implied minimum reaches **-6.63 days**).
  - In **90 cycles (6.63%)**, implied minimum luteal duration was $< 1$ day.
  - In **560 cycles (41.24%)**, implied minimum luteal duration fell below the observed cohort minimum (4.0 days).
  - Empirical simultaneous coverage of **87.04%** under the participant-grouped outer validation framework demonstrates that combining independently calibrated marginal intervals does not automatically guarantee joint phase coherence.

---

## 2. Scientific Motivation: Why Asymmetric Conformal?

In Experiment 07, symmetric split conformal prediction produced empirical coverage near nominal across the cohort:
- 90% nominal level achieved **90.13%** (07A) and **90.28%** (07B) empirical coverage.
- However, sub-grouping by monitor-derived ovulation timing revealed substantial empirical under-coverage in the Later EDO subgroup:
  - Early EDO ($\le 14$d, $N=539$): 92.95% coverage.
  - Typical EDO ($15–17$d, $N=447$): 94.41% coverage.
  - **Later EDO ($\ge 18$d, $N=372$)**: **81.45% coverage** (under-coverage gap of -8.55%).
- Directional tail analysis demonstrated that **84.1% of all upper-side prediction misses** (58 of 69) at 90% confidence occurred in the Later EDO bin.

### Statistical Context

Because pre-cycle point predictors (such as Participant Historical Mean) anchor on personal historical central tendency, later estimated ovulation timing produces positive residuals ($y - \hat{y} > 0$). Symmetric conformal prediction imposes identical margin on both sides:
$$\hat{y} \pm q_{\text{sym}}$$
This allocates identical width to the lower and upper bounds, leaving observed upper-tail under-coverage.

### The Falsifiable Hypothesis

> **Hypothesis**: By decoupling lower and upper conformal quantiles ($q_{\text{low}}$ and $q_{\text{high}}$) based on empirical directional residuals, an asymmetric prediction interval $[\hat{y} - q_{\text{low}}, \hat{y} + q_{\text{high}}]$ will improve empirical coverage on Later EDO cycles ($\ge 18$d) without compromising overall calibration or causing unacceptable interval dilation.

---

## 3. Mathematical Formulation

### Conformity Scores

For each inner out-of-fold validation observation $i$:
$$y_i = \text{actual next EDO}$$
$$\hat{y}_i = \text{historical-mean point prediction}$$
$$r_i = y_i - \hat{y}_i$$

We partition non-zero residuals into directional subsets:
- **Lower-side residual set**:
  $$\mathcal{S}_{\text{low}} = \{ |r_i| : r_i < 0 \}$$
- **Upper-side residual set**:
  $$\mathcal{S}_{\text{high}} = \{ r_i : r_i > 0 \}$$

### Finite-Sample Quantile Calculation

For nominal confidence level $(1 - \alpha)$, calibration quantiles are estimated using the conservative finite-sample rank rule:
$$k = \lceil (m + 1)(1 - \alpha) \rceil$$
$$\text{index} = \min(k - 1, m - 1) \quad (\text{0-indexed sorted array})$$

- $q_{\text{low}} = \text{Quantile}_{(1-\alpha)}(\mathcal{S}_{\text{low}})$
- $q_{\text{high}} = \text{Quantile}_{(1-\alpha)}(\mathcal{S}_{\text{high}})$

The resulting asymmetric prediction interval is:
$$\mathcal{C}_{1-\alpha}(x) = [\hat{y} - q_{\text{low}}, \hat{y} + q_{\text{high}}]$$

### Residual Scale Asymmetry

In the canonical training folds ($N_{\text{tr}} \approx 1,086$):
- $N_{\text{neg}} \approx 600–615$ observations
- $N_{\text{pos}} \approx 415–430$ observations
- At 90% confidence ($\alpha = 0.10$):
  - Symmetric quantile: $q_{\text{sym}} \approx 4.08–4.33\text{ days}$
  - Asymmetric lower quantile: $q_{\text{low}} \approx 4.00–4.14\text{ days}$
  - Asymmetric upper quantile: $q_{\text{high}} \approx 4.50–4.67\text{ days}$

The calibrated positive-residual scale was larger than the negative-residual scale under the Experiment 08 conformity construction, shifting approximately $+0.40$ to $+0.55$ days of margin to the upper bound while trimming $\sim 0.15$ days from the lower bound.

---

## 4. Experimental Architectures

### 08A: Symmetric Baseline Control (Exp 07B Replication)
- Symmetric conformity score: $s_i = |y_i - \hat{y}_i|$.
- Maturity stratification: $t=1, 2, 3, \ge 4$ with deterministic fallback when $m_{\text{sub}} < 100$.
- Serves as the frozen control condition.

### 08B: Global Asymmetric Conformal
- Directional conformity scores $\mathcal{S}_{\text{low}}$ and $\mathcal{S}_{\text{high}}$ pooled across all training participants.
- Single global pair $(q_{\text{low}}, q_{\text{high}})$ applied across outer validation cycles.

### 08C: Maturity-Conditional Asymmetric Conformal
- Evaluates separate directional quantiles within maturity strata: $t=1, 2, 3, \ge 4$.
- **Deterministic Fallback Rule**: If directional sample size $m_{\text{sub, dir}} < 100$ or conservative rank $k > m_{\text{sub, dir}}$, fall back to the global asymmetric quantile for that direction.

---

## 5. Empirical Results

### 5.1 Overall Performance Across Confidence Levels

| Exp ID | Method | Nominal Level | Empirical Coverage | Coverage Gap | Mean Width (Days) | Median Width (Days) | Fold Coverage (Mean ± SD) | Lower Misses | Upper Misses | Total Misses | Upper Miss Share (%) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **08A** | Symmetric Control (07B) | 80% | 80.56% | +0.56% | 6.17 d | 5.71 d | $0.8054 \pm 0.0465$ | 145 | 119 | 264 | 45.1% |
| **08A** | **Symmetric Control (07B)** | **90%** | **90.28%** | **+0.28%** | **8.19 d** | **7.80 d** | **$0.9027 \pm 0.0288$** | **73** | **59** | **132** | **44.7%** |
| **08A** | Symmetric Control (07B) | 95% | 94.92% | -0.08% | 10.37 d | 9.78 d | $0.9494 \pm 0.0177$ | 35 | 34 | 69 | 49.3% |
| **08B** | Global Asymmetric | 80% | 81.30% | +1.30% | 6.33 d | 6.36 d | $0.8131 \pm 0.0403$ | 149 | 105 | 254 | 41.3% |
| **08B** | **Global Asymmetric** | **90%** | **90.65%** | **+0.65%** | **8.65 d** | **8.62 d** | **$0.9064 \pm 0.0147$** | **74** | **53** | **127** | **41.7%** |
| **08B** | Global Asymmetric | 95% | 95.51% | +0.51% | 11.01 d | 11.01 d | $0.9553 \pm 0.0182$ | 35 | 26 | 61 | 42.6% |
| **08C** | Maturity Asymmetric | 80% | 79.60% | -0.40% | 5.99 d | 5.86 d | $0.7961 \pm 0.0461$ | 162 | 115 | 277 | 41.5% |
| **08C** | **Maturity Asymmetric** | **90%** | **89.47%** | **-0.53%** | **8.13 d** | **8.09 d** | **$0.8946 \pm 0.0242$** | **82** | **61** | **143** | **42.7%** |
| **08C** | Maturity Asymmetric | 95% | 94.62% | -0.38% | 10.37 d | 10.17 d | $0.9464 \pm 0.0165$ | 43 | 30 | 73 | 41.1% |

### 5.2 Performance by Ovulation Timing Bin (90% Nominal)

| Method | EDO Timing Bin | N | Empirical Coverage | Coverage Gap | Mean Width (Days) | Lower Misses | Upper Misses | Total Misses | Upper Miss Share (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **08A Symmetric** | Early ($\le 14$d) | 539 | 92.95% | +2.95% | 8.12 d | 38 | 0 | 38 | 0.0% |
| | Typical ($15–17$d) | 447 | 94.41% | +4.41% | 8.19 d | 24 | 1 | 25 | 4.0% |
| | **Later ($\ge 18$d)** | **372** | **81.45%** | **-8.55%** | **8.29 d** | **11** | **58** | **69** | **84.1%** |
| **08B Global Asym** | Early ($\le 14$d) | 539 | 93.14% | +3.14% | 8.66 d | 37 | 0 | 37 | 0.0% |
| | Typical ($15–17$d) | 447 | 93.96% | +3.96% | 8.66 d | 24 | 3 | 27 | 11.1% |
| | **Later ($\ge 18$d)** | **372** | **83.06%** | **-6.94%** | **8.63 d** | **13** | **50** | **63** | **79.4%** |
| **08C Maturity Asym**| Early ($\le 14$d) | 539 | 92.58% | +2.58% | 8.13 d | 40 | 0 | 40 | 0.0% |
| | Typical ($15–17$d) | 447 | 93.29% | +3.29% | 8.15 d | 27 | 3 | 30 | 10.0% |
| | **Later ($\ge 18$d)** | **372** | **80.38%** | **-9.62%** | **8.11 d** | **15** | **58** | **73** | **79.5%** |

### 5.3 Performance by Tracking Maturity (90% Nominal)

| Method | Maturity Tier | N | Empirical Coverage | Coverage Gap | Mean Width (Days) | Lower Misses | Upper Misses | Total Misses |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **08A Symmetric** | $t=1$ | 133 | 93.23% | +3.23% | 11.62 d | 5 | 4 | 9 |
| | $t=2$ | 123 | 91.06% | +1.06% | 8.16 d | 6 | 5 | 11 |
| | $t=3$ | 116 | 87.07% | -2.93% | 8.17 d | 5 | 10 | 15 |
| | $t \ge 4$ | 986 | 90.16% | +0.16% | 7.71 d | 57 | 40 | 97 |
| **08B Global Asym** | $t=1$ | 133 | 78.20% | -11.80% | 8.65 d | 16 | 13 | 29 |
| | $t=2$ | 123 | 93.50% | +3.50% | 8.66 d | 6 | 2 | 8 |
| | $t=3$ | 116 | 87.93% | -2.07% | 8.66 d | 5 | 9 | 14 |
| | $t \ge 4$ | 986 | 92.29% | +2.29% | 8.65 d | 47 | 29 | 76 |
| **08C Maturity Asym**| $t=1$ (fallback) | 133 | 78.20% | -11.80% | 8.65 d | 16 | 13 | 29 |
| | $t=2$ (fallback) | 123 | 93.50% | +3.50% | 8.66 d | 6 | 2 | 8 |
| | $t=3$ (fallback) | 116 | 87.93% | -2.07% | 8.66 d | 5 | 9 | 14 |
| | $t \ge 4$ (stratified) | 986 | 90.67% | +0.67% | 8.01 d | 55 | 37 | 92 |

---

## 6. Detailed Comparison & Tradeoff Analysis

### 1. Global Asymmetric (08B) vs. Symmetric Baseline (08A)

- **Later EDO Under-Coverage**:
  - In 08A, Later EDO coverage is 81.45% (with 58 upper misses).
  - In 08B, Later EDO coverage improves to **83.06%** (with 50 upper misses).
  - 08B reduced the observed number of upper-side misses in the Later EDO bin from **58 to 50**.
- **Cost in Interval Width**:
  - Global asymmetric calibration expands average interval width by **+0.46 days** (from 8.19d to 8.65d at 90%).
  - Width is redistributed to the upper bound ($q_{\text{high}} \approx 4.58\text{d}$ vs $q_{\text{low}} \approx 4.08\text{d}$).
- **Aggregate Stability**:
  - Aggregate coverage remains near nominal: **90.65%** (gap +0.65%).
  - Across the 5 outer folds, coverage variation was $0.9064 \pm 0.0147$.
- **Tradeoff Identified**:
  - While 08B improves Later EDO coverage, **it does not reach nominal 90%** (gap remains -6.94%).
  - In cold-start ($t=1$), global asymmetric width (8.65d) is narrower than 07B's maturity-expanded interval (11.62d), causing $t=1$ coverage to drop from 93.2% to 78.2%.

### 2. Explanation of Maturity Asymmetric (08C) Behavior

- **Data-Limited Early Strata**:
  - Partitioning inner training sets ($N_{\text{tr}} \approx 1,086$) by both maturity and error sign reduced sample sizes in $t=1, 2, 3$ to only $40–45$ observations per directional subset.
  - The deterministic threshold ($m_{\text{sub}} \ge 100$) correctly triggered fallback to global asymmetric quantiles for all three early tiers. The experiment did not provide sufficient subgroup data to reliably estimate maturity-specific directional calibration for early tracking tiers.
- **Mature Tier Interval Contraction**:
  - For $t \ge 4$ ($N \approx 780$), sample sizes were sufficient ($N_{\text{neg}} \approx 470, N_{\text{pos}} \approx 310$), producing non-fallback quantiles ($q_{\text{low}} = 4.00\text{d}, q_{\text{high}} = 4.40\text{d}$).
  - The maturity-conditioned directional calibration produced narrower intervals in the mature stratum (mean width 8.01 days), but this reduction in width was accompanied by lower Later EDO coverage (**80.38%** with 58 upper misses).

---

## 7. Objective B: Phase/Cycle-Length Coherence Analysis

### 7.1 The Modeling Identity

Under the Marquette dataset measurement convention:
$$\text{Cycle Length (LOC)} = \text{Estimated Day of Ovulation (EDO)} + \text{Luteal Duration (LLUTEAL)}$$
This is an empirical day-count identity (holding exactly on 98.97% of observations). Under this day-count definition:
$$\text{LLUTEAL} \ge 1 \text{ day}$$

In Project LUNA:
- Experiment 05B provides calibrated 90% prediction intervals for next cycle length: $[\hat{y}_{\text{cycle}} - q_{\text{cycle}}, \hat{y}_{\text{cycle}} + q_{\text{cycle}}]$.
- Experiment 07B / 08 provides calibrated 90% prediction intervals for next ovulation day: $[\hat{y}_{\text{edo}} - q_{\text{edo, low}}, \hat{y}_{\text{edo}} + q_{\text{edo, high}}]$.

Because these models were trained and calibrated independently, their combined interval endpoints can produce implied luteal durations:
$$\text{Luteal}_{\min} = \text{CycleLength}_{\text{lower}} - \text{EDO}_{\text{upper}}$$
$$\text{Luteal}_{\max} = \text{CycleLength}_{\text{upper}} - \text{EDO}_{\text{lower}}$$

### 7.2 Empirical Inconsistency Diagnostics

We evaluated the 1,358 ovulatory cycles where both models generated out-of-fold intervals:

1. **Observed Cohort Luteal Distribution**:
   - Actual observed luteal duration in this cohort: mean = $13.33 \pm 2.68\text{ days}$
   - Observed range: $[4.0, 41.0]\text{ days}$; 1st percentile = 8.0 days, 99th percentile = 22.0 days.
2. **Point Prediction Coherence**:
   - Point difference $\hat{y}_{\text{cycle}} - \hat{y}_{\text{edo}}$: mean = $13.18\text{ days}$, range $[5.35, 22.27]\text{ days}$.
   - The implied point luteal-duration values remained positive across the evaluated cycles and fell within the reported observed cohort range.
3. **Interval Incompatibilities at 90% Confidence**:
   - **Symmetric Intervals (05B + 07B/08A)**:
     - Implied $\text{Luteal}_{\min}$ range: $[-6.63\text{ days}, 14.00\text{ days}]$, mean = $4.26\text{ days}$.
     - **Incompatibilities with positive luteal duration ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$)**: **58 cycles (4.27%)**.
     - **Incompatibilities under day-count identity ($\text{Luteal}_{\min} < 1\text{ day}$)**: **90 cycles (6.63%)**.
     - **Implied Below Observed Cohort Minimum ($< 4.0\text{ days}$)**: **560 cycles (41.24%)**.
   - **Asymmetric Intervals (05B + 08B Global)**:
     - Implied $\text{Luteal}_{\min}$ range: $[-5.23\text{ days}, 13.30\text{ days}]$, mean = $3.77\text{ days}$.
     - Incompatibilities with positive luteal duration: **40 cycles (2.95%)**.
     - Incompatibilities under day-count identity ($\text{Luteal}_{\min} < 1\text{ day}$): **103 cycles (7.58%)**.
     - Implied Below Observed Cohort Minimum ($< 4.0\text{ days}$)**: **740 cycles (54.49%)**.
4. **Simultaneous Empirical Coverage**:
   - Evaluating whether *both* actual cycle length and actual ovulation timing fall within their respective 90% prediction intervals simultaneously:
   - **Empirical simultaneous coverage of 87.04% under the participant-grouped outer validation framework**.
   - Note: The independent product ($0.9028 \times 0.9047 \approx 81.68\%$) is included solely as a mathematical independence reference, not an empirical joint-coverage estimate.
   - Empirical simultaneous coverage remains below the 90.00% nominal level.

### 7.3 Methodological Implication

This analysis demonstrates that:
1. Independently calibrated marginal intervals do not automatically guarantee joint phase coherence.
2. Independent endpoint combinations produce mathematical inconsistencies ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$) in a subset of cycles under the dataset's phase-duration identity.
3. The finding motivates evaluation of a dedicated joint calibration procedure that models the bivariate residual distribution $[r_{\text{cycle}}, r_{\text{edo}}]$ or calibrates luteal duration directly.

---

## 8. Model Selection & Decision Framework

Applying the project-level decision framework:

### 1. 08A (Symmetric Baseline / Exp 07B Control)
- **Status**: **PASS: Benchmark Control**.
- Replicated 07B metrics within floating precision; remains the primary baseline.

### 2. 08B (Global Asymmetric Conformal)
- **Status**: **PARTIAL: Candidate for Right-Tail Mitigation**.
- **Criterion Evaluation**:
  - *Materially improves Later EDO coverage?* Yes (+1.61% vs 08A, +2.68% vs 07A; upper misses drop from 58 to 50).
  - *Moves meaningfully closer to nominal?* Modestly (83.06% vs 90.00%; gap remains -6.94%).
  - *Preserves reasonable aggregate coverage?* Yes (90.65% vs 90.00%).
  - *Does not damage Early/Typical coverage?* Yes (Early = 93.14%, Typical = 93.96%).
  - *Does not substantially inflate interval width?* Yes (+0.46 days, +5.6%).
  - *Produces reproducible fold behavior?* Yes (fold SD = 0.0147).
- **Reason for PARTIAL**: While 08B is directionally sound and reduces upper misses in the Later EDO bin, it does not achieve nominal 90% conditional coverage for Later EDO cycles. It also narrows cold-start ($t=1$) intervals relative to 07B, reducing $t=1$ coverage. It is retained as a candidate for right-tail mitigation, but cannot be claimed as a complete solution.

### 3. 08C (Maturity-Conditional Asymmetric Conformal)
- **Status**: **REJECTED**.
- **Reason**: Directional subgroup sample sizes are insufficient for early maturity strata, fallback occurs, and mature-stratum narrowing does not improve Later EDO calibration (Later EDO coverage falls to 80.38%), making overall performance worse than 08B.

---

## 9. What Experiment 08 Established vs. What It Did NOT Establish

### What Experiment 08 Established
1. Directional residual calibration produced different lower and upper calibration scales ($q_{\text{low}} \approx 4.08\text{d}, q_{\text{high}} \approx 4.58\text{d}$ at 90%).
2. 08B increased Later EDO empirical coverage from 81.45% to 83.06% relative to 08A.
3. 08B reduced Later EDO upper misses from 58 to 50.
4. 08B increased mean interval width by 0.46 days relative to 08A.
5. Independent marginal intervals produced mathematically incompatible phase combinations in a subset of evaluated cycles.
6. These findings motivate evaluation of joint calibration.

### What Experiment 08 Did NOT Establish
1. It did not establish biological mechanisms or causes of ovulation timing variation.
2. It did not establish exact biological ovulation confirmation (target is monitor-derived EDO).
3. It did not establish conditional 90% coverage for Later EDO (coverage was 83.06%).
4. It did not establish a valid joint prediction region from marginal intervals.
5. It did not establish fertile-window prediction or fertile days.
6. It did not establish contraceptive effectiveness or safe/unsafe days.
7. It did not establish clinical utility or diagnostic accuracy.
8. It did not establish individual-cycle probability guarantees.

---

## 10. Methodological Limitations

1. **Marginal vs. Conditional Coverage**: The conformal construction has formal coverage properties under the relevant exchangeability assumptions; this project evaluates empirical coverage using participant-grouped outer validation. Conformal prediction does not provide universal conditional guarantees for post-hoc target subgroups such as Later EDO.
2. **Longitudinal Clustering**: Observations are repeated cycles from 144 women. While outer GroupKFold prevents client overlap across splits, within-stratum exchangeability is approximate due to longitudinal clustering within participants.
3. **Directional Sample Splitting**: Partitioning residuals into negative and positive subsets reduces effective calibration sample size, causing sample-size limitations in granular strata ($t=1, 2, 3$).
4. **Proxy Target Nature**: The Marquette target is derived from the ClearBlue home monitor (first day of peak fertility, corresponding to the urinary LH surge). It reflects urinary hormone thresholds, not ultrasound-confirmed follicular collapse.
5. **Cohort Composition**: The Marquette cohort consists of women tracking their cycles using natural family planning protocols, which may exhibit different characteristics than general or clinical populations.

---

## 11. Interview & External Review Talking Points

### "Why did you try asymmetric conformal prediction?"
> "In Experiment 07, our symmetric conformal intervals achieved nominal 90% coverage overall, but auditing conditional subgroups revealed substantial empirical under-coverage in the Later EDO subgroup ($\ge 18$ days, 80.4% coverage), with 79.7% of all upper-side prediction misses concentrated in those cycles. Because pre-cycle point predictors anchor on personal historical averages, later-occurring cycles generate positive residuals. Symmetric intervals impose identical margins on both sides ($\hat{y} \pm q$), leaving observed upper-tail under-coverage. We tested asymmetric conformal prediction to evaluate whether decoupling lower and upper conformity scores based on empirical directional residuals could alleviate this right-side under-coverage without inflating overall interval width."

### "Why didn't you simply choose the method with the highest Later-EDO coverage?"
> "Selecting a model solely because it inflates coverage on a single difficult subgroup creates tradeoffs. An unconstrained upper bound can increase Later-EDO coverage simply by becoming excessively wide, which degrades interval precision for typical cycles and alters aggregate calibration. In our evaluation, Global Asymmetric (08B) moved Later EDO coverage from 81.5% to 83.1% and reduced Later upper misses from 58 to 50 with a 0.46-day width increase, but it still left a 6.9-percentage-point under-coverage gap. Furthermore, maturity-conditional asymmetry (08C) produced mature-stratum narrowing that lowered Later EDO coverage back to 80.4%. We classified 08B as PARTIAL because engineering integrity requires acknowledging when an approach only partially resolves an empirical limitation."

---

## 12. Next Experiment Recommendation

**Experiment 09 should evaluate whether a joint conformal calibration procedure can achieve near-nominal simultaneous coverage while improving mathematical phase coherence, and should quantify the efficiency tradeoff.**

The outcome must remain open (PASS / PARTIAL / REJECTED) and be evaluated empirically.

> **Experiment 09 has NOT been started.**

---

## 13. Artifacts Generated

- **Script**: [`scripts/run_ovulation_asymmetric_08.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/scripts/run_ovulation_asymmetric_08.py)
- **Predictions**: [`experiments/ovulation_asymmetric_08_oof_predictions.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/ovulation_asymmetric_08_oof_predictions.csv) (12,222 rows)
- **Results**: [`experiments/ovulation_asymmetric_08_results.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/ovulation_asymmetric_08_results.csv) (9 rows)
- **Diagnostics**: [`experiments/ovulation_asymmetric_08_diagnostics.csv`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/ovulation_asymmetric_08_diagnostics.csv) (63 rows)
- **Figures**:
  - [`experiments/figures/ovulation_asymmetric_08_coverage_calibration.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_asymmetric_08_coverage_calibration.png)
  - [`experiments/figures/ovulation_asymmetric_08_width_comparison.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_asymmetric_08_width_comparison.png)
  - [`experiments/figures/ovulation_asymmetric_08_target_bin_coverage.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_asymmetric_08_target_bin_coverage.png)
  - [`experiments/figures/ovulation_asymmetric_08_tail_misses.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_asymmetric_08_tail_misses.png)
  - [`experiments/figures/ovulation_phase_coherence_08.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/ovulation_phase_coherence_08.png)
