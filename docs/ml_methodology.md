# LUNA Machine Learning Methodology & Empirical Research Log

> **Non-Clinical Disclaimer**  
> LUNA is an empirical statistical tracking and estimation system for personal informational use only. **LUNA is not a medical device, diagnostic instrument, contraceptive method, or pregnancy prediction tool.** It does not provide fertility guarantees or clinical assessments. Cycle length and ovulation timing exhibit biological variability that cannot be perfectly anticipated by pre-cycle statistical algorithms.

---

## 1. Research Scope & Problem Formulation

Predicting the onset of menses and the day of ovulation is fundamentally a longitudinal time-series forecasting task with individual-level heterogeneity. 

For an individual participant with $t$ completed, observed cycles:
* $\mathcal{C}_{1 \dots t} = \{(LOC_1, EDO_1, \dots), \dots, (LOC_t, EDO_t, \dots)\}$
* **Primary Target 1**: Next cycle length ($LOC_{t+1}$, `target_next_cycle_length`).
* **Primary Target 2**: Next estimated day of ovulation ($EDO_{t+1}$, `target_next_ovulation_day`).
* **Prediction Time**: The moment cycle $t$ concludes and cycle $t+1$ begins. All data from cycle $t$ is fully observed, while zero information from cycle $t+1$ is available.

---

## 2. Dataset Source & Rigorous Validation Standard

### 2.1 Dataset Provenance
* **Cohort**: 148 healthy adult participants contributing 1,490 fully observed menstrual cycles with complete cycle-length observations.
* **Matched Ovulatory Cohort**: 1,358 cycles across 144 participants with validated Estimated Day of Ovulation ($EDO$) determined via prospective natural family planning observations (cervical mucus peak and temperature shift cross-verification).
* **Participant Anonymization**: Identified solely by pseudo-anonymous `ClientID` tokens.

### 2.2 Validation Standard: Participant-Grouped Cross-Validation
To prevent data leakage across longitudinal observations from the same participant:
* **Validation Strategy**: 5-Fold `GroupKFold` grouped strictly by `ClientID`.
* **Zero Cross-Contamination**: All historical cycles of any given participant reside either entirely in the training fold or entirely in the test fold.
* **Leakage Audit**: All rolling and expanding summary statistics ($\text{mean}$, $\text{std}$, $\text{min}$, $\text{max}$) are computed using strictly backward-looking expanding windows ($1 \dots t$), with zero forward leakage into cycle $t+1$.

---

## 3. Cycle-Length Prediction Experiments (00–04)

### 3.1 Benchmark & Model Comparison Leaderboard

| Experiment | Model Architecture | Formulation / Description | OOF MAE (Days) | OOF RMSE (Days) | OOF $R^2$ | Cold Start MAE ($t=1$) | Mature MAE ($t \ge 4$) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **00-A** | Population Mean | Training fold grand target mean | 2.924 | 3.910 | -0.066 | 2.943 | 2.878 |
| **00-B** | Persistence Baseline | Last observed cycle length ($LOC_t$) | 2.794 | 3.979 | -0.111 | 2.791 | 2.773 |
| **00-C** | **Historical Mean** | Expanding personal mean ($\bar{y}_{1\dots t}$) | **2.212** | **3.164** | **0.334** | **2.791** | **2.090** |
| **00-D** | Historical Median | Expanding personal median | 2.222 | 3.212 | 0.276 | 2.791 | 2.081 |
| **01** | Ridge Regression | Standardized linear regression ($\alpha=1.0$) | 2.291 | 3.216 | 0.312 | 2.609 | 2.204 |
| **02** | LightGBM | Gradient boosted trees (34 features) | 2.266 | 3.229 | 0.307 | 2.697 | 2.173 |
| **03** | Prospective Hybrid | Ridge ($t=1$) + Historical Mean ($t \ge 2$) | 2.194 | 3.104 | 0.359 | 2.609 | 2.090 |
| **04A** | Fixed Shrinkage | Global fixed weight $w \approx 0.80$ | 2.174 | 3.100 | 0.361 | 2.620 | 2.072 |
| **04B-A** | **Adaptive Shrinkage** | **$w(n) = \frac{n}{n + 0.94}$ (Empirical Bayes)** | **2.166** | **3.056** | **0.379** | **2.541** | **2.071** |

### 3.2 Modeling Insights & The Complexity Stopping Rule
1. **Personalization Dominates Tabular ML**:
   * Participant historical mean (00-C) reduces MAE from 2.794 to 2.212 days, explaining 33.4% of total variance.
   * Multi-feature tabular models (Ridge 01 and LightGBM 02) underperformed the simple personalized historical mean baseline. Additional tabular complexity did not improve predictive accuracy on established cycles.
2. **Empirical Bayes Adaptive Shrinkage (04B-A)**:
   * Formulates predictions as a weighted balance between the individual's sample mean ($\bar{y}_i$) and the global population mean ($\mu_{\text{pop}} = 29.25\text{ days}$):
     $$\hat{y}_{t+1} = w(n) \cdot \bar{y}_i + (1 - w(n)) \cdot \mu_{\text{pop}}, \quad \text{where } w(n) = \frac{n}{n + \lambda}, \quad \lambda = 0.94$$
   * For cold-start ($n=1$): $w(1) \approx 0.515$, shrinking cycle 1 length halfway toward the population prior ($2.541\text{d}$ MAE, improving by $0.25\text{d}$ over persistence).
   * For mature tracking ($n \ge 4$): $w(n) \ge 0.810$, transitioning toward personalized history.
3. **Formal Stopping Rule**: Point model complexity expansion was stopped at 04B-A. Further parameterization was unjustified given that adaptive shrinkage achieved the top accuracy with transparent, closed-form interpretability.

---

## 4. Ovulation Estimation Experiments (06)

Evaluated next-cycle ovulation timing ($EDO_{t+1}$) across 1,358 matched ovulatory cycles (144 participants).

| Exp ID | Estimator | Target | OOF MAE (Days) | OOF RMSE (Days) | OOF $R^2$ | Within $\pm 2$ Days | Decision |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **06-A** | Population Mean | $EDO_{t+1}$ | 2.708 | 3.523 | -0.019 | 49.3% | Benchmark |
| **06-B** | Persistence | $EDO_t$ | 2.137 | 3.046 | 0.238 | 62.4% | Benchmark |
| **06-C** | **Participant Historical Mean** | $\bar{EDO}_{1\dots t}$ | **1.867** | **2.579** | **0.454** | **68.8%** | **Selected Baseline** |
| **06-D** | Participant Historical Median | $\text{median}(EDO)$ | 1.857 | 2.612 | 0.440 | 69.1% | Supplementary |
| **06-F** | Ridge Regression | Tabular Features | 1.907 | 2.581 | 0.453 | 67.5% | Rejected |
| **06-G** | LightGBM Regressor | Tabular Features | 1.867 | 2.549 | 0.467 | 68.3% | Rejected |

### Findings:
* In this cohort, ovulation timing variability contributed substantially to total cycle length variation ($\text{Var}(EDO) = 12.19\text{ d}^2$ vs $\text{Var}(LLUTEAL) = 7.16\text{ d}^2$).
* Historical mean ovulation day (06-C) achieved 1.867 days MAE ($R^2 = 0.454$), with 68.8% of estimates within $\pm 2$ days.
* Tabular ML failed to beat the personalized historical mean. Historical mean was retained as the frozen ovulation point predictor.
* **Fertile Window Status**: Formally **deferred** because the dataset does not include clinical-grade LH biomarker tracking or serial ultrasound reference standards.

---

## 5. Calibrated Conformal Uncertainty Intervals (05, 07)

Rather than assuming Gaussian errors, LUNA applies **Split Conformal Prediction** to construct non-parametric prediction intervals guaranteed to achieve marginal coverage under exchangeability.

### 5.1 Maturity-Conditional Conformal Calibration (05B, 07B)
Absolute non-conformity scores $s_i = |y_i - \hat{y}_i|$ are partitioned into maturity strata:
* Tier 1: $t=1$ (Cold start)
* Tier 2: $t=2$
* Tier 3: $t=3$
* Tier 4: $t \ge 4$ (Mature tracking)

$$\hat{C}_{1-\alpha}(X) = [\hat{y} - \hat{q}_{1-\alpha, \text{tier}}, \; \hat{y} + \hat{q}_{1-\alpha, \text{tier}}]$$

| Target | Architecture | Nominal Level | Empirical Coverage | Mean Interval Width |
| :--- | :--- | :---: | :---: | :---: |
| **Cycle Length (05B)** | Maturity Conformal | 80% | 80.34% | 6.84 days |
| | Maturity Conformal | 90% | 90.47% | 9.66 days |
| | Maturity Conformal | 95% | 95.10% | 12.47 days |
| **Ovulation Timing (07B)** | Maturity Conformal | 80% | 80.56% | 6.17 days |
| | Maturity Conformal | 90% | 90.28% | 8.19 days |
| | Maturity Conformal | 95% | 94.92% | 10.37 days |

**Adaptive Width Redistribution**:
* For cycle length at 90%: Cold start ($t=1$) expands to **11.73 days** (91.2% coverage), while mature cycles ($t \ge 4$) sharpen to **9.01 days** (90.3% coverage).
* For ovulation timing at 90%: Cold start expands to **11.62 days** (93.2% coverage), while mature cycles sharpen to **7.71 days** (90.2% coverage).

---

## 6. Joint Phase Calibration & Coherence Constraints (08, 09)

### 6.1 The Incoherence Problem (Experiment 08)
Combining independently calibrated intervals produces mathematical contradictions where the lower cycle-length bound precedes the upper ovulation bound ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$), implying a zero or negative luteal phase duration in **4.27% of cycles** at the 90% level.

### 6.2 Max-Normalized Joint Conformal Region (Experiment 09B)
Constructs a bivariate joint non-conformity metric:
$$S_i = \max\left( \frac{|y_{c,i} - \hat{y}_{c,i}|}{\hat{q}_{c, \text{tier}}}, \; \frac{|y_{e,i} - \hat{y}_{e,i}|}{\hat{q}_{e, \text{tier}}} \right)$$
Calibrating against the $(1-\alpha)$ quantile of $S$ achieved **89.91% simultaneous coverage** at the 90% nominal level (+2.87 pp over independent combination).

### 6.3 Physiological Day-Count Constraint (Experiment 09C)
To guarantee biological and mathematical coherence, the joint prediction region $\mathcal{R}_{\text{joint}}$ is intersected with the physiological half-space:
$$\mathcal{H}_{\text{coherence}} = \{(c, e) \in \mathbb{R}^2 : c - e \ge 1.0\text{ days}\}$$
* **Result**: Zero regions exhibit negative implied luteal duration ($L_{\min} \le 0$).
* **Simultaneous Coverage**: Preserved exactly at **89.91%** on the evaluated cohort, as all observed ovulatory cycles satisfied $y_c - y_e \ge 4.0\text{ days}$.

---

## 7. Calibration Stress Testing & Subgroup Stratification (10)

Experiment 10 evaluated conditional coverage across clinical and behavioral subgroups.

### 7.1 Subgroup Empirical Coverage Analysis (90% Nominal Level)

| Dimension | Stratum | N | MAE (Days) | Mean Signed Error | 90% Coverage | Coverage Gap |
| :--- | :--- | -: | :---: | :---: | :---: | :---: |
| **Cycle Length** | **Overall** | 1,358 | 2.08 | +0.10 d | **91.38%** | +1.38% |
| | Short (<26d) | 154 | 2.90 | +2.90 d | 89.61% | -0.39% |
| | Typical (26–32d) | 994 | 1.51 | +0.54 d | 96.58% | +6.58% |
| | **Long ($\ge 33$d)** | 210 | **4.19** | **-4.05 d** | **68.10%** | **-21.90%** |
| **Ovulation Timing** | **Overall** | 1,358 | 1.87 | +0.25 d | **90.28%** | +0.28% |
| | Early ($\le 14$d) | 539 | 1.58 | +1.23 d | 92.95% | +2.95% |
| | Typical (15–17d) | 447 | 1.66 | +0.45 d | 94.41% | +4.41% |
| | **Later ($\ge 18$d)** | 372 | **2.53** | **-1.41 d** | **81.45%** | **-8.55%** |

### 7.2 Critical Statistical Limitations
1. **Uncoupling of Interval Width from Instance Error**:
   * Linear correlation between interval width and absolute error is near zero ($r = 0.0127$ for Cycle Length, $r = 0.0866$ for EDO).
   * Static pre-cycle conformal intervals do not widen dynamically when an atypical or delayed cycle occurs.
2. **Severe Tail Conditional Undercoverage**:
   * Long cycles ($\ge 33$d) experience a **21.9 percentage point undercoverage gap** (68.10% empirical coverage vs 90% nominal).
   * Delayed ovulation ($\ge 18$d) experiences an **8.55 percentage point undercoverage gap** (81.45% empirical coverage vs 90% nominal).
3. **Directional Inversion**:
   * Short cycles are over-predicted by +2.90 days on average.
   * Long cycles are under-predicted by -4.05 days on average, reflecting mean reversion toward population and participant historical centers.

---

## 8. Frozen State Guarantee

The inference parameters derived from Experiments 00–10 are permanently frozen in [`ml/artifacts/frozen_inference_parameters.json`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/artifacts/frozen_inference_parameters.json):
* $\mu_{\text{pop}} = 29.25\text{ days}$
* $\lambda_{\text{shrinkage}} = 0.94$
* Conformal Quantiles: Tier-specific values for 80%, 90%, 95%.
* **Experiment 11 remains NOT STARTED.**
* Zero dynamic retraining, online learning, or automatic model re-calibration is executed in production.

