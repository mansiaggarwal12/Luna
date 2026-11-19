# LUNA Experiment 05: Calibrated Prediction Intervals for Next Cycle Length

## Executive Summary

Following the completion of Experiments 00–04B, project LUNA formally enacted a stopping rule for point cycle-length model expansion. The **04B-A history-adaptive shrinkage estimator** ($\hat{y} = w(n)H + [1-w(n)]\mu$ with training-fold estimated $k \approx 0.94$) achieved the strongest observed point-prediction performance across the canonical 5-fold GroupKFold validation design ($\text{MAE} = 2.1660\text{ days}, \text{RMSE} = 3.0556\text{ days}, R^2 = 0.3790$).

Because a point prediction alone fails to communicate forecast confidence, **Experiment 05** introduces **calibrated statistical prediction intervals**. Using a leakage-safe **Nested Group-Aware Split Conformal** methodology, LUNA evaluates distribution-free uncertainty intervals around 04B-A across nominal confidence levels ($1 - \alpha \in \{0.80, 0.90, 0.95\}$).

### Core Quantitative Findings

| Method | Nominal Level ($1-\alpha$) | Empirical Coverage | Coverage Gap | Mean Width (Days) | Median Width (Days) | Fold Coverage (Mean ± SD) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **05A (Global Conformal)** | **80%** | **80.00%** | $+0.00\%$ | 6.75 d | 6.72 d | $0.8000 \pm 0.0460$ |
| **05A (Global Conformal)** | **90%** | **90.13%** | $+0.13\%$ | 9.51 d | 9.54 d | $0.9013 \pm 0.0284$ |
| **05A (Global Conformal)** | **95%** | **95.17%** | $+0.17\%$ | 12.50 d | 12.63 d | $0.9517 \pm 0.0202$ |
| **05B (Maturity-Conditional)** | **80%** | **80.34%** | $+0.34\%$ | 6.84 d | 6.63 d | $0.8034 \pm 0.0420$ |
| **05B (Maturity-Conditional)** | **90%** | **90.47%** | $+0.47\%$ | 9.66 d | 9.27 d | $0.9047 \pm 0.0221$ |
| **05B (Maturity-Conditional)** | **95%** | **95.10%** | $+0.10\%$ | 12.47 d | 12.00 d | $0.9510 \pm 0.0246$ |

* **Decision Gate**: **PASS**. Both global (05A) and maturity-conditional (05B) conformal intervals achieve near-exact empirical calibration on unseen outer participants without inflating interval widths.
* **Current Uncertainty Candidate**: **05B (Maturity-Conditional Conformal)** is selected as the current candidate uncertainty architecture because it redistributes interval width across tracking maturity regimes while maintaining close-to-nominal aggregate coverage. This is an empirical modeling choice based on the current cohort, not a clinically validated system.
* **Point Model Invariance**: 04B-A point predictions were identically replicated ($\text{MAE} = 2.1660$, $\text{RMSE} = 3.0556$, $R^2 = 0.3790$).
* **Target Leakage Safeguard**: Calibration residuals were generated exclusively within an inner 5-fold GroupKFold on the outer training folds. Outer validation participants never entered calibration or influenced interval bounds.

---

## 1. Problem Formulation & Motivation

### Why Uncertainty Quantification After Experiment 04?
In menstrual health tracking, predicting an isolated scalar (e.g. "Your next cycle will be 29.2 days") is incomplete:
1. Menstrual cycles exhibit inherent cycle-to-cycle variation around an individual's personal mean.
2. A point estimate alone cannot communicate whether the model expects a narrow or wide margin of error for a specific user.
3. Users require an honest, calibrated range describing model uncertainty rather than false certainty.

### Why Conformal Prediction Over Parametric Bands?
Standard statistical approaches rely on parametric assumptions:
* **Naive Gaussian Intervals** ($\hat{y} \pm 1.96 \cdot \hat{\sigma}$): Menstrual cycle lengths and prediction errors are non-Gaussian and right-skewed. Normality assumptions lead to systematic miscalibration on extended cycles and arbitrary negative lower boundaries.
* **Participant Empirical Variance**: In early tracking ($t=1$ or $t=2$), sample variance is either mathematically undefined or severely biased.
* **Split Conformal Prediction**: Provides a distribution-free framework for constructing prediction intervals. The conformal quantile follows the standard finite-sample split-conformal construction. Its formal coverage guarantee relies on the corresponding exchangeability assumptions. Because LUNA contains repeated longitudinal observations within participants, the empirical outer-fold coverage should be interpreted as the primary validation evidence rather than as an unconditional guarantee for future users.

---

## 2. Experimental & Validation Design

### A. Canonical GroupKFold Preservation
* Exactly preserves the canonical 5-fold GroupKFold splits on `data/processed/luna_ml_ready.csv` ($N = 1,490$ cycles, 148 participants).
* Grouping variable: `ClientID`.
* Exactly zero participant overlap between outer training and validation folds.

### B. Nested Group-Aware Calibration Architecture
To prevent optimistic calibration leakage, calibration scores cannot be taken from the outer validation set or from a naive random split:
1. **Outer Split**: Outer fold $k$ holds out ~30 unseen participants (~298 cycles). The remaining ~118 participants (~1,192 cycles) form the outer training pool.
2. **Inner Calibration Split**: Within the outer training pool, a 5-fold inner GroupKFold (grouped by `ClientID`) partitions participants into inner-train and inner-calibration sets.
3. **Inner OOF Scoring**: For each inner fold, 04B-A parameters ($\mu_{\text{inner}}, k_{\text{inner}}$) are fit strictly on inner-train data. Out-of-fold conformity scores are evaluated on inner-calibration:
   $$s_i = |y_i - \hat{y}_{\text{inner}, i}|$$
   No calibration score was generated from a model trained on that same row.
4. **Finite-Sample Quantile Rule**: All $m \approx 1,192$ inner conformity scores are pooled. For nominal level $1 - \alpha$, the conservative finite-sample conformal quantile is:
   $$q = \text{Quantile}_{\lceil (m+1)(1-\alpha) \rceil / m}(s)$$
   using the exact conservative rank $p = \lceil (m + 1)(1 - \alpha) \rceil$ on sorted scores $s_{(1)} \le s_{(2)} \le \dots \le s_{(m)}$.
5. **Outer Prediction & Interval Generation**: 04B-A is fit on the full outer training set ($\mu_{\text{outer}}, k_{\text{outer}}$). Point predictions $\hat{y}_{\text{val}}$ and intervals $[\hat{y}_{\text{val}} - q, \hat{y}_{\text{val}} + q]$ are constructed for unseen outer validation participants. Outer validation observations never entered calibration.

---

## 3. Primary Method Evaluation: 05A Global Conformal

Across all 1,490 out-of-fold cycles, Global Conformal Prediction achieved close-to-nominal aggregate coverage:

### Coverage and Width Progression
* **80% Nominal**: Empirical coverage is **80.00%** (exact match, difference $0.00\%$). Mean interval width is **6.75 days** (half-width $q \approx 3.38\text{ days}$).
* **90% Nominal**: Empirical coverage is **90.13%** ($+0.13\%$ difference). Mean interval width is **9.51 days** (half-width $q \approx 4.76\text{ days}$).
* **95% Nominal**: Empirical coverage is **95.17%** ($+0.17\%$ difference). Mean interval width is **12.50 days** (half-width $q \approx 6.25\text{ days}$).

### Outer Fold Stability
Empirical coverage was evaluated across unseen participant partitions:
* Fold 1 ($N=298$): 80% $\to 86.2\%$, 90% $\to 93.6\%$, 95% $\to 97.7\%$ ($q_{90} = 4.90\text{d}$)
* Fold 2 ($N=298$): 80% $\to 75.8\%$, 90% $\to 85.9\%$, 95% $\to 92.6\%$ ($q_{90} = 4.53\text{d}$)
* Fold 3 ($N=298$): 80% $\to 75.2\%$, 90% $\to 91.3\%$, 95% $\to 96.0\%$ ($q_{90} = 4.82\text{d}$)
* Fold 4 ($N=298$): 80% $\to 82.2\%$, 90% $\to 90.6\%$, 95% $\to 96.0\%$ ($q_{90} = 4.76\text{d}$)
* Fold 5 ($N=298$): 80% $\to 80.5\%$, 90% $\to 89.3\%$, 95% $\to 93.6\%$ ($q_{90} = 4.77\text{d}$)

Fold coverage standard deviations are $0.0460$ at 80%, $0.0284$ at 90%, and $0.0202$ at 95%.

---

## 4. Secondary Method Evaluation: 05B Maturity-Conditional Conformal

Experiment 05B tests whether partitioning calibration residuals by cycle maturity tiers ($t=1, t=2, t=3, t\ge 4$) produces adaptive intervals tailored to tracking history depth.

### Fallback Rule & Training Sample Size Audit
* **Threshold Definition**: A conservative project-defined minimum calibration sample threshold of $m_t < 100$ was introduced to avoid estimating conditional residual quantiles from very small groups (this is a methodological design choice, not a mathematical requirement). If $m_t < 100$ or $\lceil (m_t + 1)(1 - \alpha) \rceil > m_t$, fallback to the global quantile $q_{1-\alpha}$ is triggered.
* **Audit Across Folds**: In all 5 outer training sets, the inner calibration sample sizes were:
  - Fold 1: $t=1: 119$, $t=2: 107$, $t=3: 101$, $t\ge 4: 865$
  - Fold 2: $t=1: 119$, $t=2: 107$, $t=3: 101$, $t\ge 4: 865$
  - Fold 3: $t=1: 118$, $t=2: 108$, $t=3: 100$, $t\ge 4: 866$
  - Fold 4: $t=1: 118$, $t=2: 107$, $t=3: 101$, $t\ge 4: 866$
  - Fold 5: $t=1: 118$, $t=2: 107$, $t=3: 101$, $t\ge 4: 866$
* All strata met the conservative 100-sample threshold in training, and the fallback check was deterministic and training-only. Zero fallbacks were triggered.

### Maturity Stratification Breakdown

| Maturity Tier | Tracking Regime | Observations | 05A Global (90% CI) | 05B Maturity-Cond (90% CI) | Width Change |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **$t=1$** | Cold Start | 148 | 85.8% cov (9.51 d) | **91.2% cov (11.73 d)** | $+2.22\text{ days}$ |
| **$t=2$** | Early Tracking | 134 | 90.3% cov (9.51 d) | **91.0% cov (11.06 d)** | $+1.55\text{ days}$ |
| **$t=3$** | Early Tracking | 126 | 85.7% cov (9.51 d) | **90.5% cov (11.26 d)** | $+1.75\text{ days}$ |
| **$t \ge 4$** | Mature Tracking | 1,082 | 91.2% cov (9.51 d) | **90.3% cov (9.01 d)** | **$-0.50\text{ days}$** |

### Evaluation & Interpretation
1. **Redistribution of Width**: 05B redistributed interval width across maturity groups while maintaining close-to-nominal aggregate coverage (90.47% empirical coverage at the 90% level).
2. **Cold-Start Behavior**: Under global calibration (05A), cold-start ($t=1$) cycles achieved 85.8% empirical coverage. Maturity-conditional calibration widened cold-start intervals to **11.73 days**, resulting in 91.2% empirical coverage in this evaluation.
3. **Mature-Cycle Behavior**: For mature-cycle observations (1,082 of 1,490 cycles, representing 72.6% of observations across 118 unique participants), 05B sharpened the 90% interval from 9.51 days to **9.01 days** while achieving 90.3% empirical coverage.
4. **Candidate Architecture Selection**: 05B is the current candidate uncertainty architecture for LUNA because maturity-conditional calibration produced different interval widths across tracking regimes while maintaining close-to-nominal aggregate coverage in this evaluation. This is an empirical modeling choice based on the current cohort and validation results, not evidence that maturity is universally the optimal conditioning variable.

---

## 5. Subgroup & Diagnostic Stratification

### A. Performance by Target Cycle Length
Conformal intervals were evaluated across cycle duration strata:

| Target Length Bin | Observations | 80% Emp. Coverage | 90% Emp. Coverage | 95% Emp. Coverage | Mean Width (90% CI) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **$< 23$ days** (Extreme Short) | 10 | 0.0% | 10.0% | 40.0% | 9.56 d |
| **$23\text{–}27$ days** (Short-Normal) | 525 | 84.8% | 93.7% | 98.3% | 9.55 d |
| **$28\text{–}32$ days** (Modal Normal) | 719 | 90.3% | 97.6% | 99.2% | 9.49 d |
| **$33\text{–}37$ days** (Long-Normal) | 174 | 52.9% | 77.0% | 89.7% | 9.50 d |
| **$> 37$ days** (Extended Cycles) | 62 | 9.7% | 22.6% | 46.8% | 9.50 d |

### Diagnostic Tail Asymmetry
At nominal 95% confidence, 72 of 1,490 cycles (4.83%) fell outside the conformal prediction interval:
* **52 misses (72.2%) were right-tail under-predictions** (actual cycle length was longer than the upper bound).
* **20 misses (27.8%) were left-tail over-predictions** (actual cycle length was shorter than the lower bound).

**Diagnostic Finding**: The current interval construction is symmetric around the 04B-A point prediction, so it applies the same half-width in both directions. The observed concentration of misses on the upper side indicates that asymmetric uncertainty may be worth investigating in future work. We do not infer physiological causes (e.g. anovulation) from cycle length alone without direct biomarker confirmation.

### B. Absolute Error Strata Calibration
| Point Error Strata | Observations | 80% Coverage | 90% Coverage | 95% Coverage |
| :--- | :---: | :---: | :---: | :---: |
| **$\le 1$ day** | 515 | 100.0% | 100.0% | 100.0% |
| **$(1, 2]$ days** | 393 | 100.0% | 100.0% | 100.0% |
| **$(2, 3]$ days** | 210 | 100.0% | 100.0% | 100.0% |
| **$(3, 5]$ days** | 240 | 30.8% | 93.8% | 100.0% |
| **$> 5$ days** | 132 | 0.0% | 0.0% | 45.5% |

Cycles where the point predictor had modest error ($\le 3$ days, representing 75.0% of all observations) had 100% empirical coverage at the 90% nominal level.

### C. Longitudinal Participant-Level Dependence Analysis
Because participants contribute repeated cycles, participant-level coverage was evaluated across all 148 participants:
* **Median participant-level coverage**: **100.0%** at 90% nominal and 95% nominal (85.7% at 80% nominal).
* **Participants with $\ge 90\%$ of cycles covered**: **66.9%** (Global 90% CI) and **70.3%** (Maturity-Conditional 90% CI).
* **Participants with $\ge 80\%$ of cycles covered**: **79.7%** (Global 90% CI) and **80.4%** (Maturity-Conditional 90% CI).
Misses were concentrated in a subset of participants; additional analysis would be required to determine whether participant-level cycle irregularity explains this concentration.

---

## 6. Representative Diagnostic Case Studies

### A. Modal Typical Cycle
* **Participant `nfp8120`**, Cycle 5 ($t=5$, mature tracking).
* Actual Next Cycle Length: **28.0 days**.
* 04B-A Point Prediction: **28.32 days** (Absolute Error: $0.32\text{ days}$).
* 90% Global Interval: $[23.55, 33.09]\text{ days}$ (Width: $9.54\text{ days}$). Covered: **Yes**.
* 90% Maturity Interval: $[24.05, 32.59]\text{ days}$ (Width: $8.54\text{ days}$). Covered: **Yes**.

### B. Cold-Start Tracking Observation
* **Participant `nfp8002`**, Cycle 1 ($t=1$, cold start).
* Actual Next Cycle Length: **31.0 days**.
* Cycle 1 Observed: **26.0 days**. Population Mean Anchor: **29.36 days**.
* 04B-A Point Prediction: **27.68 days** (Shrinkage pulled prediction toward population anchor).
* 90% Global Interval: $[22.92, 32.44]\text{ days}$ (Width: $9.51\text{ days}$). Covered: **Yes**.
* 90% Maturity Interval: $[21.81, 33.55]\text{ days}$ (Width: $11.73\text{ days}$). Covered: **Yes**.

### C. Extended Right-Tail Observation
* **Participant `nfp8324`**, Cycle 6 ($t=6$).
* Actual Next Cycle Length: **51.0 days** (a longer-than-usual cycle observation).
* Historical Mean $H = 29.6\text{ days}$. Point Prediction: **29.46 days** (Absolute Error: $21.54\text{ days}$).
* 95% Global Interval: $[23.04, 35.88]\text{ days}$. Covered: **No (Missed by 15.12 days)**.
* **Product Interpretation**: The model should flag when a logged cycle substantially exceeds its upper prediction interval bound, indicating an atypical observation relative to the participant's historical tracking.

---

## 7. Methodological Limitations

1. **Subgroup and Conditional Coverage**:
   - Conformal prediction provides marginal coverage guarantees under its assumptions; it does not automatically guarantee exact coverage within every subgroup such as maturity level or cycle-length bin.
   - The empirical subgroup coverage numbers (e.g. 91.2% for $t=1$, 90.3% for $t\ge 4$) are empirical sample estimates with finite-sample variance.
2. **Symmetric Bound Construction**:
   - The current symmetric formulation $[\hat{y} - q, \hat{y} + q]$ applies the same half-width in both directions, which results in a concentration of misses on the upper side for extended cycle lengths ($>37$ days).
3. **Longitudinal Panel Dependence**:
   - Because observations are repeated within participants, rows are not independent. Outer validation held out whole participants via GroupKFold to test generalization to unseen participants, but marginal exchangeability across rows cannot be assumed unconditionally for future longitudinal panels.

---

## 8. What Experiment 05 Established

> **Experiment 05 established that LUNA can attach empirically calibrated prediction intervals to the 04B-A point prediction using leakage-controlled conformal calibration. The global approach achieved close-to-nominal aggregate coverage at 80%, 90%, and 95%. Maturity-conditional calibration redistributed interval width across cold-start, early-history, and mature observations while maintaining close-to-nominal aggregate coverage. The experiment also identified a right-tail limitation: a substantial fraction of 95% interval misses occurred above the predicted interval.**
>
> **These results support using conformal prediction as the current uncertainty candidate, but do not constitute clinical validation or guarantee exact conditional coverage for every user or subgroup.**

---

## 9. Product Framing & Medical Safety Guardrails

> [!WARNING]
> **Safety Guardrails & Defensive Product Interpretation**:
> 1. **Statistical Prediction Uncertainty, NOT Clinical Certainty**: These intervals represent statistical prediction uncertainty for the next logged cycle length. They are not clinical confidence intervals, diagnoses, contraceptive guidance, or guarantees regarding pregnancy or fertility.
> 2. **NO Medical or Contraceptive Claims**: Do not use the prediction interval as a fertile-window guarantee, contraception guidance, pregnancy prediction, infertility assessment, or medical diagnosis.
> 3. **Interpreting a 90% Interval**: A nominal 90% conformal prediction interval is designed to achieve approximately 90% marginal coverage under the method's assumptions. It must not be communicated as an individual probability ("there is a 90% chance your cycle will be X").
> 4. **Example UI Presentation**:
>    > **Predicted next cycle:** 29 days  
>    > **Estimated uncertainty range (90% interval):** 24–33 days  
>    > *The model's historical validation suggests that intervals at this level contain the actual next cycle for approximately 90% of evaluated observations.*

---

## 10. Decision Gate & Candidate Architecture Status

### Decision Gate Classification: PASS
* **Current Point Predictor**: **04B-A** (Parametric History-Adaptive Shrinkage Estimator).
* **Current Uncertainty Candidate**: **05B** (Maturity-Conditional Conformal Calibration).
* **Candidate Status**: Current candidate, not clinically validated.
* **Why 05B?** Calibration width varies with available cycle history while aggregate coverage remained close to nominal.

### Roadmap for Experiment 05C (Quantile Regression)
* **Status**: **DEFERRED**.
* **Reason**: 05C is deferred because the current conformal approach already provides a simple, model-agnostic uncertainty layer around the selected 04B-A point predictor, and the project currently lacks evidence that an additional quantile-regression model would provide sufficient practical benefit to justify the added complexity.
* If future work addresses the right-tail asymmetry of extended cycles, asymmetric conformal scores or conformalized quantile regression may be explored.
