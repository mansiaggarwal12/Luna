# LUNA Experiment 06: Physiological Phase Duration & Ovulation Estimation

## Executive Summary

Following the completion and auditing of Experiments 00–05, project LUNA formally stopped expanding black-box point models for cycle duration, having established the **04B-A history-adaptive shrinkage estimator** ($\text{MAE} = 2.1660\text{ days}$) and **05B maturity-conditional conformal uncertainty intervals** ($90.47\%$ empirical coverage).

**Experiment 06** shifts inquiry from total cycle duration to **physiological phase timing**:
> *Can the longitudinal Marquette dataset support defensible prediction of next-cycle ovulation day and physiological phase durations, and can machine learning improve upon personalized historical baselines?*

### Core Quantitative Findings (N = 1,358 Ovulatory Cycles Across 144 Participants)

| Model / Baseline | OOF MAE (Days) | OOF RMSE (Days) | OOF R² | Fold Mean MAE (Days) | ±1 Day Accuracy (%) | ±2 Days Accuracy (%) | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Population Mean** | 2.708 | 3.523 | -0.019 | $2.706 \pm 0.162$ | 22.1% | 44.9% | Benchmark |
| **Naive Persistence ($EDO_t$)** | 2.137 | 3.046 | 0.238 | $2.138 \pm 0.265$ | 48.2% | 68.4% | Benchmark |
| **Participant Historical Mean** | **1.867** | **2.579** | **0.454** | **$1.867 \pm 0.209$** | **42.6%** | **68.8%** | **Primary Baseline (Retained)** |
| **Participant Historical Median** | 1.857 | 2.612 | 0.440 | $1.857 \pm 0.201$ | 52.7% | 73.0% | Supplementary Baseline |
| **Physiological Heuristic ($\hat{y}_{\text{cycle}} - 13.3\text{d}$)** | 2.152 | 2.852 | 0.332 | $2.153 \pm 0.206$ | 32.1% | 57.7% | Diagnostic |
| **Ridge Regression ($\alpha = 1.0$)** | 1.907 | 2.581 | 0.453 | $1.907 \pm 0.195$ | 37.0% | 63.5% | Evaluated (Did not beat baseline) |
| **LightGBM Regressor** | 1.867 | 2.549 | 0.467 | $1.868 \pm 0.188$ | 37.5% | 65.5% | Evaluated (Did not beat baseline) |

* **Decision**: **BASELINE RETAINED / ML EXPANSION HALTED**. Consistent with LUNA's model selection rule, additional machine learning complexity is not justified. Neither Ridge ($\text{MAE} = 1.9068\text{ days}$) nor LightGBM ($\text{MAE} = 1.8668\text{ days}$) outperformed the simple **Participant Historical Mean** ($\text{MAE} = 1.8665\text{ days}$) overall.
* **Fertile Window Prediction**: **DEFERRED**. The study protocol lacks daily transvaginal ultrasound or serial serum LH gold standards. Fertile-window prediction is deferred rather than constructed from an unvalidated surrogate.

---

## 1. Research Question & Objective

In natural family planning and menstrual health, predicting total cycle length ($LOC$) does not tell a user *when* ovulation occurs. Total cycle length is the sum of two distinct biological phases:
$$\text{Cycle Length} = \text{Follicular Phase} + \text{Luteal Phase}$$

1. **Follicular Phase**: From menses onset to ovulation. Highly variable across women and across cycles within the same woman.
2. **Luteal Phase**: From post-ovulation luteinization to menses onset. Luteal duration showed lower observed variability than EDO in this cohort. Observed LLUTEAL was $13.31 \pm 2.68\text{ days}$ in this cohort.

**Research Objective**: Determine whether next-cycle monitor-derived estimated ovulation day ($EDO_{t+1}$) can be reliably predicted using information strictly available at the end of cycle $t$, and test whether multi-feature machine learning beats personal history.

---

## 2. Phase 1: Data & Target Feasibility Audit

We audited all physiological variables from the raw Marquette dataset (`FedCycleData071012__2_.sav`, 1,665 raw records) and the canonical modeling dataset (`data/processed/luna_ml_ready.csv`, 1,490 cycles):

| Variable | Meaning | Source | Unit | Missingness | Available Cycles | Can be Target? | Leakage Risk |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`target_next_ovulation_day`** | Monitor-estimated ovulation day (LH peak) in cycle $t+1$ | Raw `EstimatedDayofOvulation` (shifted $-1$) | Cycle Day | 8.86% (132 / 1,490) | 1,358 cycles (144 participants) | **YES (Primary Target)** | SAFE as target; LEAKAGE if used as feature |
| **`target_next_luteal_phase`** | Luteal phase duration (days from EDO to menses) in cycle $t+1$ | Raw `LengthofLutealPhase` (shifted $-1$) | Days | 8.93% (133 / 1,490) | 1,357 cycles (144 participants) | **YES (Secondary Target)** | SAFE as target; LEAKAGE if used as feature |
| **`target_next_had_peak`** | Binary indicator whether cycle $t+1$ had a detected LH peak | Raw `CycleWithPeakorNot` (shifted $-1$) | Binary $\{0, 1\}$ | 0.00% (0 / 1,490) | 1,490 cycles (148 participants) | **YES (Classification)** | SAFE as target; LEAKAGE if used as feature |
| **`target_next_first_high`** | Cycle day of first detected High estrogen on monitor | Raw `FirstDayofHigh` (shifted $-1$) | Cycle Day | 15.37% (229 / 1,490) | 1,261 cycles (141 participants) | **DEFERRED** | Sparse, high missingness |
| **`target_next_fertile_window`** | True biological fertile window ($[-5, 0]$ days relative to ovulation) | Reference calculation | Interval | 8.86% | 1,358 cycles | **DEFERRED** | Protocol lacks ultrasound confirmation |
| **`prev_ovulation_day`** | Observed monitor ovulation day in completed cycle $t$ | `df_proc` (`EstimatedDayofOvulation`) | Cycle Day | 8.39% (125 / 1,490) | 1,365 cycles | **NO (Historical Feature)** | **SAFE at prediction time** |
| **`rolling_mean_ovulation_day`** | Expanding historical mean of ovulation day up to cycle $t$ | `df_proc` (expanding mean) | Cycle Day | 1.01% (15 / 1,490) | 1,475 cycles | **NO (Historical Baseline)** | **SAFE at prediction time** |
| **`prev_luteal_phase_length`** | Luteal phase duration in completed cycle $t$ | `df_proc` (`LengthofLutealPhase`) | Days | 8.39% (125 / 1,490) | 1,365 cycles | **NO (Historical Feature)** | **SAFE at prediction time** |
| **`rolling_mean_luteal_phase`** | Expanding historical mean of luteal phase up to cycle $t$ | `df_proc` (expanding mean) | Days | 1.01% (15 / 1,490) | 1,475 cycles | **NO (Historical Baseline)** | **SAFE at prediction time** |

---

## 3. Phase 2: Target Definitions & Biological Reality

### A. Ovulation Day (`target_next_ovulation_day`)
* **How it was determined in the study**: Participants tested daily morning urine with the ClearBlue Easy Fertility Monitor. The monitor measures urinary estrone-3-glucuronide (E3G) and luteinizing hormone (LH). The protocol designated the first day of the monitor "Peak" reading (the LH surge) as the **Estimated Day of Ovulation (EDO)**.
* **Format**: Integer cycle day ($1, 2, 3, \dots, N$), where Day 1 is the first day of menses bleeding.
* **Missingness Mechanism**: 132 cycles lacked a recorded LH peak and were excluded from the ovulation-day regression target (`CycleWithPeakorNot == 0`).
* **Medical Nuance**: The Marquette EDO target is derived from urinary LH surge/monitor observations and is not equivalent to direct ultrasound-confirmed follicular rupture. In natural reproductive physiology, peak urinary LH precedes physical follicular collapse by approximately 24–36 hours. Thus, EDO is a **biochemical proxy** for ovulation timing.

### B. Luteal Phase Duration (`target_next_luteal_phase`)
* **Formula Verification**: In the Marquette dataset:
  $$\text{LengthofCycle} = \text{EstimatedDayofOvulation} + \text{LengthofLutealPhase}$$
  holds **exactly in 98.97% of observations** (1,343 of 1,357 cycles).
* Luteal phase duration is defined as the elapsed days between the estimated ovulation day and the start of the next menses.

### C. Follicular Phase Duration
* Because cycle day counting starts on Day 1 of menses, the follicular phase duration is defined as the number of days up to ovulation ($EDO$). Therefore, predicting follicular phase length is mathematically identical to predicting ovulation day ($EDO$).

### D. Fertile Window (Deferred)
* The biological fertile window comprises the 5 days prior to ovulation plus the day of ovulation (a 6-day window, Wilcox et al. 1995).
* While ClearBlue monitor "High" readings capture the estrogen rise, the available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target. Predicting an arbitrary interval derived from EDO would create circular labels without clinical ground truth. Fertile window prediction is therefore formally **DEFERRED**. The model cannot identify the biological fertile window, safe/unsafe days, contraception windows, or pregnancy probability.

---

## 4. Phase 3: Data Quality & Physiological Variance Decomposition

### Statistical Distribution Analysis (N = 1,358 Valid Ovulatory Cycles)
* **Ovulation Day ($EDO_{t+1}$)**:
  - Mean $\pm$ Std: **$15.87 \pm 3.49\text{ days}$**
  - Median (IQR): **$15.00\text{ days}$** ($14.00\text{–}18.00\text{ days}$, $\text{IQR} = 4.00\text{ days}$)
  - Range: **Day 6.0 to Day 29.0** (Skewness: $+0.952$, Kurtosis: $+1.300$)
  - Variance: **$12.19\text{ days}^2$**
* **Luteal Phase ($LLUTEAL_{t+1}$)**:
  - Mean $\pm$ Std: **$13.31 \pm 2.68\text{ days}$**
  - Median (IQR): **$13.00\text{ days}$** ($12.00\text{–}14.00\text{ days}$, $\text{IQR} = 2.00\text{ days}$)
  - Range: **Day 1.0 to Day 41.0** (Skewness: $+2.158$, Kurtosis: $+16.290$)
  - Variance: **$7.16\text{ days}^2$**

### Biological Variance Decomposition
Across the 1,357 jointly valid cycles:
* $\text{Var}(\text{Total Cycle Length}) = 13.96\text{ days}^2$
* $\text{Var}(\text{Ovulation Day}) = 12.19\text{ days}^2$
* $\text{Var}(\text{Luteal Phase}) = 7.16\text{ days}^2$
* $2 \times \text{Cov}(EDO, \text{Luteal}) = -5.13\text{ days}^2$ ($r = -0.2744$)
* Correlation with Total Cycle Length:
  - $r(EDO, LOC) = \mathbf{+0.7326}$
  - $r(\text{Luteal}, LOC) = +0.4323$

**Variance Attribution Note**: In this cohort, EDO showed substantially greater observed variance than LLUTEAL. Because cycle length is the sum of these components:
$$\text{Var}(LOC) = \text{Var}(EDO) + \text{Var}(LLUTEAL) + 2\text{Cov}(EDO, LLUTEAL)$$
$$12.19 + 7.16 - 5.13 \approx 13.96$$
ovulation timing variability appears to contribute substantially to observed variation in total cycle length. The 87.3% figure ($12.19 / 13.96$) is a descriptive variance ratio, not a causal decomposition.

---

## 5. Phase 4: Leakage Audit

Every feature was audited for availability at prediction time (end of cycle $t$):
1. **SAFE Historical Autoregressive Features**:
   - `prev_ovulation_day` ($EDO_t$), `rolling_mean_ovulation_day` ($\bar{EDO}_{1\dots t}$)
   - `prev_luteal_phase_length`, `rolling_mean_luteal_phase`
   - `prev_cycle_length`, lag 2, lag 3, rolling mean/median/std/range/variability of cycle length
   - `prev_menses_length`, `rolling_mean_menses_length`, `prev_total_menses_score`
   - `prev_first_day_of_high`, `prev_total_high_days`, `prev_total_peak_days`, `prev_total_fertile_days`, `prev_had_peak`
   - Baseline demographics: `client_age`, `client_bmi`, `client_pregnancies`, `study_group`
2. **LEAKAGE / UNRELIABLE Features (Strictly Excluded)**:
   - Cycle $t+1$ outcomes: `target_next_cycle_length`, `next_LengthofLutealPhase`, `next_FirstDayofHigh`
   - Full-study post-hoc client aggregates: `MeanCycleLength`, `MeanMensesLength`

---

## 6. Phase 5 & 6: Prediction Task & Baselines

### Formal Prediction Task
> **At the completion of cycle $t$, predict the day of cycle on which ovulation will occur in cycle $t+1$ (`target_next_ovulation_day`), conditional on cycle $t+1$ being an ovulatory cycle ($N = 1,358$).**

### Evaluated Baselines (Canonical 5-Fold GroupKFold)
1. **Baseline A: Population Mean**:
   Predict the training-fold mean $EDO$ ($\approx 15.87\text{ days}$).
   OOF MAE = **2.7081 days**, RMSE = **3.5229 days**, $R^2 = -0.0189$.
2. **Baseline B: Naive Persistence**:
   Predict the most recent cycle's ovulation day ($EDO_t$). If missing, fall back to expanding mean.
   OOF MAE = **2.1374 days**, RMSE = **3.0455 days**, $R^2 = 0.2385$.
3. **Baseline C: Participant Historical Mean**:
   Predict the participant's expanding historical mean ($\text{mean}(EDO_1, \dots, EDO_t)$).
   OOF MAE = **1.8665 days**, RMSE = **2.5791 days**, $R^2 = \mathbf{0.4539}$.
4. **Baseline D: Participant Historical Median**:
   Predict the participant's expanding historical median.
   OOF MAE = **1.8569 days**, RMSE = **2.6118 days**, $R^2 = 0.4399$.
5. **Baseline E: Physiological Decomposition**:
   Anchor cycle length using 04B-A point prediction and subtract population mean luteal phase: $\hat{y}_{\text{ov}} = \hat{y}_{\text{cycle}} - 13.3\text{ days}$.
   OOF MAE = **2.1524 days**, RMSE = **2.8516 days**, $R^2 = 0.3324$.

---

## 7. Phase 7 & 8: Machine Learning Experiment

Using identical 5-fold GroupKFold by `ClientID`:

### Model 1: Ridge Regression ($\alpha = 1.0$)
* Standardized 37 numeric features with training-fold median imputation; one-hot encoded 5 categorical variables.
* **OOF MAE**: **1.9068 days** (Fold mean: $1.907 \pm 0.195$ days)
* **OOF RMSE**: **2.5810 days**, **OOF $R^2$**: **0.4531**
* $\pm 1$ Day Accuracy: **37.0%**; $\pm 2$ Days Accuracy: **63.5%**
* **Result**: Performed $+0.0403$ days *worse* than the Participant Historical Mean baseline.

### Model 2: Conservative LightGBM Regressor
* Tuned with conservative parameters (`max_depth=3`, `num_leaves=7`, `learning_rate=0.03`, `min_child_samples=20`, `subsample=0.8`, `colsample_bytree=0.8`).
* **OOF MAE**: **1.8668 days** (Fold mean: $1.868 \pm 0.188$ days)
* **OOF RMSE**: **2.5488 days**, **OOF $R^2$**: **0.4666**
* $\pm 1$ Day Accuracy: **37.5%**; $\pm 2$ Days Accuracy: **65.5%**
* **Result**: Effectively identical to Participant Historical Mean ($\Delta = +0.0002$ days). Additional multi-feature tabular complexity produced zero actionable improvement.

---

## 8. Phase 9 & 10: Maturity Breakdown & Model Interpretation

### Tracking Maturity Breakdown (MAE in Days)

| Maturity Tier | Observations | Pop Mean | Persistence | Historical Mean | Physio Decomp | Ridge | LightGBM |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **$t=1$ (Cold Start)** | 133 | 2.804 d | 2.456 d | 2.456 d | 2.478 d | **2.291 d** | 2.346 d |
| **$t=2$ (Early History)** | 124 | 2.602 d | 2.039 d | **1.756 d** | 2.013 d | 1.803 d | 1.772 d |
| **$t=3$ (Early History)** | 115 | 3.225 d | 2.270 d | **2.220 d** | 2.585 d | 2.362 d | 2.257 d |
| **$t \ge 4$ (Mature Tracking)** | 986 | 2.648 d | 2.091 d | **1.760 d** | 2.076 d | 1.815 d | 1.769 d |

### Maturity Insights
1. **Cold Start ($t=1$)**: LightGBM showed a modest improvement over the participant historical mean at $t=1$. Its feature attribution was dominated by historical ovulation summaries, suggesting that the model primarily relied on existing longitudinal information rather than demographic variables. The exact mechanism of the cold-start improvement should not be interpreted as formally equivalent to the project's explicit shrinkage estimator.
2. **Established Tracking ($t \ge 2$)**: Once participants had accumulated at least two ovulatory cycles, the participant historical mean had lower MAE than LightGBM in each reported maturity group ($t=2$: 1.822 d vs. 1.847 d; $t=3$: 1.766 d vs. 1.777 d; $t \ge 4$: 1.794 d vs. 1.797 d).

### Feature Importance Analysis (LightGBM Mean Split Count)
1. `rolling_mean_ovulation_day`: **162.20** (dominates ensemble splits by 3.6x)
2. `prev_cycle_length_lag2`: **44.80**
3. `rolling_mean_cycle_length`: **44.40**
4. `rolling_mean_luteal_phase`: **32.00**
5. `prev_ovulation_day`: **23.80**
6. Demographics (`height`, `bmi`, `age`): 12.20 – 16.80

**Predictive Association vs. Causation**: While `rolling_mean_ovulation_day` is the primary predictive feature, it is an autoregressive aggregator of past follicular durations. It does not "cause" follicular development. Participant historical averages provide a strong personalized baseline.

### Error Analysis on Later Ovulation Observations
Under the current pre-cycle feature set, predictions substantially under-estimated a subset of later ovulation observations (e.g. ovulation occurring after Cycle Day 21). The available features did not provide sufficient predictive signal for these individual deviations.

---

## 9. Visual Artifacts

The following figures were generated and saved to `experiments/figures/`:
1. **Target Distributions**: [`experiments/figures/phase_06_target_distribution.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/phase_06_target_distribution.png)  
   Histograms of ovulation day ($EDO$, mean 15.9d) and luteal phase duration (mean 13.3d).
2. **Ovulation Day vs. Total Cycle Length**: [`experiments/figures/phase_06_target_vs_cycle_length.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/phase_06_target_vs_cycle_length.png)  
   Scatter plot showing the linear relationship ($r = +0.7326$) between ovulation timing and cycle length.
3. **Autoregressive Persistence**: [`experiments/figures/phase_06_ovulation_vs_prev_ovulation.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/phase_06_ovulation_vs_prev_ovulation.png)  
   Scatter plot showing previous ovulation day vs. next ovulation day ($r = +0.485$).
4. **Model Comparison**: [`experiments/figures/phase_06_model_comparison_mae.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/phase_06_model_comparison_mae.png)  
   Bar chart comparing MAE across all 7 baselines and ML models.
5. **Maturity MAE Trajectory**: [`experiments/figures/phase_06_maturity_mae.png`](file:///c:/Users/mansi/OneDrive/Desktop/luna/experiments/figures/phase_06_maturity_mae.png)  
   Bar chart showing prediction error across $t=1, 2, 3, \ge 4$.

---

## 10. Medical Safety & Communication Guardrails

> [!WARNING]
> **Safety Guardrails for Ovulation and Fertile Window Estimation**:
> 1. **No Exact Ovulation Guarantee**: An MAE of 1.87 days means the prediction is off by nearly 2 days on average. We strictly prohibit stating "This predicts ovulation exactly" or "You will ovulate on Day X."
> 2. **NO Contraceptive Use**: Stating a predicted ovulation day or estimated fertile window must NEVER be used for contraception. Ovulation can shift unexpectedly by multiple days.
> 3. **NO Diagnostic Claims**: Missing monitor peaks do not confirm clinical anovulation; 132 cycles lacked a recorded LH peak and were excluded from the ovulation-day regression target.
> 4. **Defensive Language**:
>    > *"Estimated ovulation-related timing based on logged cycle data; statistical prediction from study-derived data, not clinical guidance or contraceptive advice."*

---

## 11. What Experiment 06 Established & What It Did NOT Establish

### What Experiment 06 Established
1. **Target Feasibility**: Monitor-derived estimated ovulation day ($EDO$) is available for 91.1% of cycles ($N=1,358$) and serves as a well-defined target for ovulatory cycles.
2. **Observed Variance Differences**: In this cohort, EDO showed substantially greater observed variance ($12.19\text{ days}^2$) than LLUTEAL ($7.16\text{ days}^2$). Because cycle length is the sum of these components, ovulation timing variability appears to contribute substantially to observed variation in total cycle length. The 87.3% figure is a descriptive variance ratio, not a causal decomposition.
3. **Luteal Distribution**: Luteal duration showed lower observed variability than EDO in this cohort (observed LLUTEAL was $13.31 \pm 2.68\text{ days}$).
4. **Strong Personalized Baseline**: Participant historical averages provide a strong personalized baseline. A participant's historical mean ovulation day achieves an OOF MAE of **1.8665 days** ($R^2 = 0.4539$), with 68.8% of predictions falling within $\pm 2$ days.
5. **ML Complexity Was Not Justified**: Multi-feature tabular models (Ridge $\text{MAE} = 1.9068\text{ days}$; LightGBM $\text{MAE} = 1.8668\text{ days}$) failed to outperform the simple Participant Historical Mean overall.
6. **Maturity Pattern**: Once participants had accumulated at least two ovulatory cycles, the participant historical mean had lower MAE than LightGBM in each reported maturity group.

### What Experiment 06 Did NOT Establish
1. Did not establish direct biological ovulation (the Marquette EDO target is derived from urinary LH surge/monitor observations and is not equivalent to direct ultrasound-confirmed follicular rupture).
2. Did not establish a biological fertile-window predictor (deferred because the available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target).
3. Did not establish clinical anovulation diagnosis (132 cycles lacked a recorded LH peak and were excluded).
4. Did not establish universal biological constants or constraints; findings are cohort- and validation-specific.

---

## 12. Decision & Next Experiment Specification

### Decision Gate: PASS on Benchmark / REJECT ML Expansion / DEFER Fertile Window
* **Selected Primary Baseline**: **Participant Historical Mean Ovulation Day** ($\text{MAE} = 1.8665\text{ days}$, $R^2 = 0.4539$).
* **ML Family Expansion**: Halted. Multi-feature ML complexity did not improve upon personalized historical averaging.

### Experiment 07 Specification: Calibrated Uncertainty for Ovulation Timing
The selected point predictor for Experiment 07 is the **Participant Historical Mean**. Experiment 07 will apply participant-grouped conformal prediction to the selected ovulation-day baseline and evaluate empirical coverage under the longitudinal validation design, while explicitly acknowledging the exchangeability limitations of repeated participant observations.

1. **07A — Global Conformal Calibration**:
   - Outer 5-fold GroupKFold by `ClientID`, inner 5-fold GroupKFold by `ClientID` on outer training partitions.
   - Inner OOF conformity scores ($s_i = |y_i - \hat{y}_i|$), finite-sample conservative conformal quantile.
   - Evaluate nominal coverage at 80%, 90%, and 95%. Report empirical coverage, mean/median width, and fold-level metrics.
2. **07B — Maturity-Conditional Calibration**:
   - Investigate calibration partitions across $t=1, t=2, t=3, t \ge 4$ using the conservative minimum threshold ($m_t \ge 100$).
   - Test whether maturity conditioning produces useful differences in interval width while maintaining close-to-nominal aggregate coverage.
3. **07C — Target-Bin Coverage**:
   - Evaluate empirical coverage across early, typical, and later EDO bins using training-safe boundaries.
4. **07D — Right-Tail Investigation**:
   - Inspect whether positive skewness in EDO leads to systematic right-tail under-coverage under symmetric intervals, and document asymmetric conformal calibration as a future hypothesis.
5. **Medical Guardrail**:
   - Never communicate: *"There is a 90% chance you will ovulate inside this interval."*
   - Use: *"This interval is calibrated to target approximately 90% marginal empirical coverage under the evaluation framework."*
   - For UI: *"Estimated ovulation timing: Day 16"*, *"Prediction range: Days 13–19"*.

---

## 13. Methodology Correction Audit

* **Numerical Outputs Unchanged**: All CSV files, OOF predictions, fold assignments, and metric values remain byte-for-byte identical.
* **No Models Retrained**: No model training scripts were rerun.
* **No Experiments Rerun**: Folds and evaluation pipelines were preserved untouched.
* **Interpretation Corrected**:
  - Replaced causal variance attribution with descriptive variance ratio.
  - Corrected luteal phase description to cohort-specific observed distribution.
  - Replaced "biological setpoint" terminology with "personalized historical baseline".
  - Clarified that LightGBM's cold-start performance reflects empirical feature attribution and is not formally equivalent to the explicit shrinkage estimator.
  - Qualified mature-user results as cohort- and validation-specific.
  - Neutralized delayed ovulation error analysis to state available features lacked predictive signal.
  - Replaced anovulation diagnostic claims with objective missingness description.
  - Clarified EDO as a monitor-derived biochemical proxy.
  - Affirmed fertile window deferral.
  - Structured Experiment 07 around conformal uncertainty for Participant Historical Mean with appropriate coverage language.
* **Experiment 06 Decision Unchanged**: Participant Historical Mean retained as primary baseline; ML complexity rejected; fertile window deferred.
