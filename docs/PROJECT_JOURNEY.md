# Project LUNA: The Empirical Journey

**A Technical Chronicle of Scientific Machine Learning for Menstrual Cycle Prediction**

---

## 1. The Core Prediction Problem

Menstrual cycle duration is determined by complex neuroendocrine feedback loops (hypothalamic GnRH pulses, pituitary gonadotropins FSH/LH, ovarian follicle recruitment, and corpus luteum lifespan). In digital women's health, cycle forecasting is typically marketed as an AI problem.

In Project LUNA, we set out to answer a fundamental scientific question:
> **Can machine learning models genuinely forecast future menstrual cycle length better than simple, personalized biological baselines, while maintaining strict methodological validity?**

### Dataset Realities
* **Source**: Marquette University Menstrual Cycle Research Dataset.
* **Size**: 1,490 longitudinal cycle observations across 148 women.
* **Target**: `target_next_cycle_length` ($LOC_{t+1}$, duration of the next cycle in days).
* **Statistical Structure**: Intraclass Correlation Coefficient ($\text{ICC} = 0.523$). Over $52\%$ of total variance is between subjects.
* **Validation Standard**: Mandatory 5-fold `GroupKFold` grouped by `ClientID`. A model evaluated with ungrouped splits leaks participant identity, inflating test scores by memorizing personal set-points.

---

## 2. The Foundation: Leakage-Safe Preprocessing & Baselines

Before training a single model, we established strict pre-modeling gates:
1. **Deterministic Preprocessing**: Created `data/processed/luna_ml_ready.csv` without synthetic imputation or leakage.
2. **Dataset Audit & Contract**: Verified that every feature in the contract is available before cycle $t+1$ begins.
3. **Experiment 00 (Non-ML Baselines)**:
   * **Population Mean**: $2.9237 \pm 0.1942$ days ($R^2 = -0.0198$).
   * **Naive Persistence** ($LOC_t$): $2.7940 \pm 0.3208$ days ($R^2 = -0.1114$).
   * **Participant Historical Mean** (`rolling_mean_cycle_length`): **$2.2120 \pm 0.2760$ days ($R^2 = 0.3343$)**.

*The Insight*: The Participant Historical Mean achieved $\text{MAE} \approx 2.21$ days with zero machine learning. Any algorithm that fails to beat $2.21$ days is adding unjustified complexity.

---

## 3. Experiment 01: Leakage-Safe Ridge Regression

We introduced an $L_2$-regularized linear model ($\alpha = 1.0$) with 29 engineered predictors (lags, rolling stats, physiological markers, demographics), using fold-isolated `Pipeline` and `ColumnTransformer`.

* **Overall OOF MAE**: **2.2908 days** (Failed to beat baseline of 2.2120 days).
* **The Maturity Dichotomy**:
  * On mature cycles ($t \ge 4$): Baseline won decisively ($2.0904$ vs. $2.2041$ days). Ridge added noise to stable personal averages.
  * On cold-start cycles ($t=1$): Ridge substantially beat the baseline (**$2.6086$ vs. $2.7905$ days, a $+0.1819$ day improvement**).

---

## 4. Experiment 02: Controlled LightGBM Regression

To test whether nonlinear interactions could extract signal where linear models failed, we trained a conservative LightGBM ensemble (`max_depth=4`, `num_leaves=15`).

* **Overall OOF MAE**: **2.2660 days** (Still failed to beat baseline of 2.2120 days).
* **Feature Importance Diagnostic**: Split gain was heavily dominated by `rolling_mean_cycle_length` (>50% of total gain). The trees essentially acted as an imperfect lookup table for the personal average.

---

## 5. Experiment 03: The Prospective Hybrid Predictor

Rather than trying to force a single model across all cycle maturities, Experiment 03 introduced an architectural routing policy:
* $t = 1 \implies$ Ridge Regression.
* $t \ge 2 \implies$ Participant Historical Mean.

* **Result**: **MAE = 2.1940 days**, RMSE = 3.1040, $R^2 = 0.3592$.
* Hybrid was the **first model in Project LUNA to beat the Participant Historical Mean baseline**, winning in 4 out of 5 folds.
* *Uncertainty*: 95% bootstrap CI on paired difference was $[-0.0088, +0.0454]$ days. Because 90.1% of rows were identical ($t \ge 2$), the interval spanned zero.

---

## 6. Pre-Experiment 04A Diagnostic: The Myth of Demographics

We paused to investigate: *Why did Ridge beat the baseline at cold start ($t=1$) by 0.1819 days?* Was it using demographic intake variables (age, BMI, pregnancies)?

We performed an exact counterfactual prediction ablation on the fitted Ridge models at $t=1$:
* **96.7% of Ridge's cold-start gain (+0.1759 days)** came from **Cycle 1 autoregression and shrinkage toward the population mean** on biological outliers.
* **Intake features contributed only +0.0060 days (~8.6 minutes)**.
* An intake-only model (without Cycle 1) had $\text{MAE} = 2.9618$ days—worse than predicting the population mean ($2.9360$ days).

*Scientific Lesson*: The cold-start win had nothing to do with machine learning or demographics. It was pure regression to the mean.

---

## 7. Experiments 04A & 04B: Explicit Shrinkage Estimators

Armed with this diagnostic truth, we replaced the 29-feature ML pipeline with explicit mathematical shrinkage:

$$\hat{y}_i = w(n_i) H_i + [1 - w(n_i)] \mu_{\text{train}}$$

### Experiment 04A (Fixed Shrinkage):
* **04A-1 (Global, $w \approx 0.80$)**: $\text{MAE} = 2.1737$ days.
* **04A-2 (Cold-Start Only, $w \approx 0.52$)**: $\text{MAE} = 2.1893$ days (Cold start MAE = **2.5611 days**, outperforming Ridge by 0.048 days).

### Experiment 04B (Parametric Adaptive Shrinkage, $w(n) = \frac{n}{n + k}$):
* Training folds converged to $k \approx 0.94$.
* **Overall OOF MAE**: **2.1660 days** (Best in project history).
* **Overall OOF RMSE**: **3.0556 days**.
* **Overall OOF $R^2$**: **0.3790** (Explained variance increased from 0.334 to 0.379).
* **Exploratory 95% Bootstrap CI**: **$[+0.0089, +0.0838]$ days** (did not cross zero; interpreted as exploratory given longitudinal clustering within participants).
* **Fold Consistency**: Outperformed Participant Historical Mean in 4 of 5 folds.

---

## 8. Summary Leaderboard

| Experiment | Model Family | Formulation / Description | OOF MAE | OOF RMSE | OOF R² | 95% Exploratory Bootstrap CI vs Hist Mean | Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **00-A** | Population Baseline | Unconditioned training mean | 2.924 | 3.916 | -0.020 | N/A | Benchmark |
| **00-B** | Persistence Baseline | Previous cycle length ($LOC_t$) | 2.794 | 3.979 | -0.111 | N/A | Benchmark |
| **00-C** | **Hist Mean Baseline** | **Expanding personal mean** | **2.212** | **3.164** | **0.334** | **[0.0000, 0.0000]** | **Primary Benchmark** |
| **01** | Ridge Regression | Standardized linear model ($\alpha=1.0$) | 2.291 | 3.216 | 0.312 | [-0.1182, -0.0384] | Completed |
| **02** | LightGBM | Gradient boosted decision trees | 2.266 | 3.229 | 0.307 | [-0.0946, -0.0135] | Completed |
| **03** | Hybrid Architecture | Ridge ($t=1$) + Hist Mean ($t \ge 2$) | 2.194 | 3.104 | 0.359 | [-0.0088, +0.0454] | Completed |
| **04A-1** | Fixed Global Shrinkage | $w \approx 0.80$ across all cycles | 2.174 | 3.100 | 0.361 | [+0.0078, +0.0692] | Completed |
| **04A-2** | Cold-Start Shrinkage | $w \approx 0.52$ ($t=1$), $w=1.0$ ($t \ge 2$) | 2.189 | 3.092 | 0.364 | [-0.0074, +0.0529] | Completed |
| **04B-A** | **Adaptive Shrinkage** | **$w(n) = n / (n + 0.94)$ (Empirical-Bayes-motivated)** | **2.166** | **3.056** | **0.379** | **[+0.0089, +0.0838]** | **Top Performing** |

---

## 9. Project Synthesis & The Strong Stopping Rule

Across the tested LUNA experiments, participant historical mean provided a strong personalized baseline that was not surpassed by Ridge or LightGBM. Diagnostic analysis of cold-start Ridge predictions indicated that its useful behavior primarily came from shrinking extreme first-cycle observations toward the training population mean rather than from incremental demographic information. This motivated explicit shrinkage estimators. 

The resulting history-adaptive shrinkage model, 04B-A, achieved the best observed point-prediction performance in the current experiment set, with OOF MAE of 2.1660 days, RMSE of 3.0556 days, and R² of 0.3790. An exploratory row-level paired bootstrap produced a 95% CI of [+0.0089, +0.0838] days for the MAE improvement over the historical-mean baseline; because observations are longitudinally clustered within participants, this should be interpreted as exploratory evidence rather than definitive inferential evidence. 

Under the current dataset, feature set, and validation design, further black-box point-prediction complexity is not justified, so subsequent development will focus on uncertainty quantification and physiological phase estimation.

### Stopping Rule Formalization
* Point cycle-length model expansion is stopped under the current project methodology because the tested black-box models did not provide sufficient improvement over the personalized baseline, while explicit adaptive shrinkage provided a simpler and better-performing formulation.
* This is a project-level modeling decision, not a claim that further predictive improvement is biologically impossible.
* We will not train XGBoost, CatBoost, neural networks, or stacking ensembles for point cycle prediction. Subsequent modeling shifts toward **calibrated prediction intervals (uncertainty quantification)** and **physiological phase estimation**.

---

## 6. Milestone 6: Experiment 05 — Calibrated Prediction Intervals (Uncertainty Quantification)

* **Objective**: Shift focus from single-scalar point forecasting to honest, calibrated uncertainty intervals around the 04B-A estimator.
* **Architecture Evaluated**:
  - **05A (Nested Group-Aware Split Conformal Prediction)**: Inner 5-fold GroupKFold on outer training sets to prevent leakage, applying finite-sample conservative conformal quantiles $q = \text{Quantile}_{\lceil (m+1)(1-\alpha) \rceil / m}(s)$.
  - **05B (Maturity-Conditional Conformal)**: Separate calibration partitions for $t=1, t=2, t=3, t\ge 4$ with conservative fallback ($m_t < 100$).
* **Results**:
  - Global 80% nominal achieved **80.00%** empirical coverage (mean width 6.75 days).
  - Global 90% nominal achieved **90.13%** empirical coverage (mean width 9.51 days).
  - Global 95% nominal achieved **95.17%** empirical coverage (mean width 12.50 days).
  - Maturity-conditional calibration (05B) redistributed width: widening cold-start ($t=1$) intervals to 11.73 days (91.2% empirical coverage) and sharpening mature-cycle observations ($t \ge 4$, 1,082 of 1,490 cycles) to 9.01 days (90.3% empirical coverage).
* **Diagnostic Finding**: 52 of 72 misses (72.2%) at the 95% level occurred on the upper side (longer-than-usual cycles $>37$ days), demonstrating right-tail skewness against symmetric prediction bounds.
* **Synthesis**: Experiment 05 established that LUNA can attach empirically calibrated prediction intervals to the 04B-A point prediction using leakage-controlled conformal calibration. The global approach achieved close-to-nominal aggregate coverage at 80%, 90%, and 95%. Maturity-conditional calibration redistributed interval width across cold-start, early-history, and mature observations while maintaining close-to-nominal aggregate coverage. The experiment also identified a right-tail limitation: a substantial fraction of 95% interval misses occurred above the predicted interval. These results support using conformal prediction as the current uncertainty candidate, but do not constitute clinical validation or guarantee exact conditional coverage for every user or subgroup.
* **Decision Gate**: **PASS**. 05B adopted as the current candidate uncertainty architecture (not clinically validated). Candidate 05C (quantile regression) deferred due to lack of evidence that added complexity yields practical benefits.
* **Safety Guardrail**: Prediction intervals represent statistical model uncertainty for the next logged cycle, not clinical confidence, pregnancy prediction, or contraceptive guidance. Future work moves toward physiological phase and ovulation day estimation.

---

## 7. Milestone 7: Experiment 06 — Physiological Phase Duration & Ovulation Estimation

* **Objective**: Determine whether the Marquette longitudinal cycle dataset supports scientifically defensible prediction of monitor-derived ovulation timing ($EDO_{t+1}$), luteal phase duration ($LLUTEAL_{t+1}$), follicular phase duration, and fertile window timing, without violating leakage boundaries or making unverified clinical assumptions.
* **Target Feasibility & Physiological Variance**:
  - `target_next_ovulation_day` ($EDO_{t+1}$): Evaluated on 1,358 ovulatory cycles across 144 women ($15.87 \pm 3.49$ days; range 6–29 days; 132 cycles lacked a recorded LH peak and were excluded from the ovulation target). Selected as **primary prediction candidate**. The Marquette EDO target is derived from urinary LH surge/monitor observations and is not equivalent to direct ultrasound-confirmed follicular rupture.
  - Variance decomposition: $\text{Var}(LOC) = 13.96\text{ days}^2$, $\text{Var}(EDO) = 12.19\text{ days}^2$, $\text{Var}(LLUTEAL) = 7.16\text{ days}^2$, and $2\text{Cov}(EDO, LLUTEAL) = -5.13\text{ days}^2$. In this cohort, EDO showed substantially greater observed variance than LLUTEAL. Because cycle length is the sum of these components, ovulation timing variability appears to contribute substantially to observed variation in total cycle length. The 87.3% figure ($12.19 / 13.96$) is a descriptive variance ratio, not a causal decomposition.
  - Luteal distribution: Luteal duration showed lower observed variability than EDO in this cohort (observed LLUTEAL was $13.31 \pm 2.68\text{ days}$). Formula validation ($EDO + LLUTEAL = LOC$) holds exactly for 98.97% (1,343 of 1,357) of cycles in the dataset.
  - Biological Fertile Window: Formally **DEFERRED**. The available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target. The model cannot identify the biological fertile window, safe/unsafe days, or contraception windows.
* **Validation Standard**: Evaluated via canonical 5-fold `GroupKFold` grouped strictly by `ClientID` on the 1,358 ovulatory cycles.
* **Empirical Benchmarks & Results**:
  - Population Mean ($\mu \approx 15.87$ days): OOF MAE = 2.7081 days, RMSE = 3.5229 days, $R^2 = -0.0189$.
  - Naive Persistence ($EDO_t$): OOF MAE = 2.1374 days, RMSE = 3.0455 days, $R^2 = 0.2385$.
  - **Participant Historical Mean** (`rolling_mean_ovulation_day`): **OOF MAE = 1.8665 days**, RMSE = 2.5791 days, **$R^2 = 0.4539$** ($\pm 1$d accuracy: 42.6%, $\pm 2$d accuracy: 68.8%).
  - Participant Historical Median: OOF MAE = 1.8569 days, RMSE = 2.6118 days, $R^2 = 0.4399$ ($\pm 1$d accuracy: 52.7%, $\pm 2$d accuracy: 73.0%).
  - Physiological Heuristic ($\hat{y}_{04B-A} - 13.3$ days): OOF MAE = 2.1524 days, RMSE = 2.8516 days, $R^2 = 0.3324$.
  - Ridge Regression ($\alpha = 1.0$): OOF MAE = 1.9068 days, RMSE = 2.5810 days, $R^2 = 0.4531$.
  - LightGBM Regressor: OOF MAE = 1.8668 days, RMSE = 2.5488 days, $R^2 = 0.4666$.
* **Maturity Stratification**:
  - Cold Start ($t=1$, N=136): Baseline MAE = 2.5186 days, LightGBM MAE = 2.3735 days, Ridge MAE = 2.4507 days. LightGBM showed a modest improvement over the participant historical mean at $t=1$, relying primarily on existing longitudinal summaries rather than demographic variables.
  - Established Tracking ($t \ge 2$): Once participants had accumulated at least two ovulatory cycles, the participant historical mean had lower MAE than LightGBM in each reported maturity group ($t=2$: 1.8217 vs. 1.8465 d; $t=3$: 1.7661 vs. 1.7770 d; $t \ge 4$: 1.7941 vs. 1.7972 d).
* **Interpretability**: LightGBM split gain was overwhelmingly dominated by `rolling_mean_ovulation_day` (162.2 gain vs. 44.8 for second place `rolling_mean_cycle_length`). Multi-feature ML acts essentially as an approximation of the participant's historical tracking average.
* **Model Selection Decision**: Consistent with the LUNA stopping rule established in Experiments 01–04B, **the hypothesis that additional ML complexity improves physiological ovulation timing prediction is REJECTED**. The simple, interpretable **Participant Historical Mean** is retained as the primary benchmark architecture.
* **Safety & Regulatory Mandate**: Predictions represent statistical model tracking based on home fertility monitor records; they do NOT confirm biological ovulation, do not delineate a definitive fertile window, and MUST NEVER be used for contraception, natural family planning without a certified instructor, or diagnosis of anovulation.
* **Methodology Correction Audit**: Numerical outputs unchanged; no models retrained; causal variance language replaced with descriptive variance ratios; luteal phase framed as cohort distribution; biological setpoint claims removed.

---

## 8. Milestone 8: Experiment 07 — Conformal Uncertainty for Ovulation Timing

* **Objective**: Establish whether nested, participant-grouped conformal prediction can attach calibrated prediction intervals to the Participant Historical Mean ovulation timing baseline ($EDO_{t+1}$), while maintaining strict validation isolation across 1,358 ovulatory cycles.
* **Architectures Evaluated**:
  - **07A (Nested Group-Aware Split Conformal)**: Inner 5-fold GroupKFold by ClientID generating leakage-safe out-of-fold conformity scores $s_i = |y_i - \hat{y}_i|$, applying conservative finite-sample quantiles $q = \text{Quantile}_{\lceil (m+1)(1-\alpha) \rceil / m}(s)$.
  - **07B (Maturity-Conditional Conformal)**: Strata for $t=1, t=2, t=3, t \ge 4$ with deterministic fallback rule ($m_t < 100$).
* **Empirical Coverage Verification**:
  - 07A Global 80% nominal achieved **81.37%** coverage (width 6.00 days).
  - 07A Global 90% nominal achieved **90.13%** coverage (width 8.31 days, fold consistency $0.9010 \pm 0.0223$).
  - 07A Global 95% nominal achieved **95.07%** coverage (width 10.73 days).
  - 07B Maturity-Conditional 90% achieved **90.28%** aggregate coverage:
    - Mature tracking ($t \ge 4$, 986 cycles, 72.6% of cohort): sharpens interval width from 8.31 to **7.71 days** while preserving exact nominal coverage (**90.16%**).
    - Cold start ($t=1$, 133 cycles): widens interval width to **11.62 days** (achieving 93.23% empirical coverage).
* **Diagnostic Tail & Bin Insights**:
  - Target-bin analysis (07C) revealed that Early ($\le 14$d) and Typical ($15–17$d) ovulation are well covered ($>93\%$), but Later ovulation ($\ge 18$d) experiences lower coverage (**80.38%**).
  - Tail analysis (07D) proved that 79.7% of all 90% upper misses (51 of 64) occur on these delayed cycles, motivating **asymmetric conformal calibration as a future hypothesis**.
* **Decision Gate**: **PASS**. 07B adopted as the **Candidate Uncertainty Architecture for Ovulation Timing**.
* **Safety Mandate**: Conformal intervals communicate empirical model uncertainty under the evaluation framework, not clinical certainty or contraceptive guarantees.

---

## 9. Milestone 9: Experiment 08 — Asymmetric Conformal Calibration & Phase-Coherence Analysis

* **Objective**: Evaluate whether asymmetric split conformal calibration can partially reduce the empirical under-coverage observed for later estimated ovulation timing ($\ge 18$d) without damaging aggregate calibration or over-inflating interval widths, and conduct a diagnostic phase-coherence analysis under the $\text{CycleLength} = \text{EDO} + \text{LutealDuration}$ identity.
* **Architectures Evaluated**:
  - **08A (Symmetric Control / 07B Replication)**: Maturity-conditional symmetric conformal intervals around Participant Historical Mean.
  - **08B (Global Asymmetric Conformal)**: Decoupled directional quantiles $q_{\text{low}}$ and $q_{\text{high}}$ estimated globally.
  - **08C (Maturity-Conditional Asymmetric Conformal)**: Directional calibration by maturity tier ($t=1, 2, 3, \ge 4$) with $m_{\text{sub, dir}} \ge 100$ fallback.
* **Key Findings**:
  - **Replication of Baseline**: Reconstructed Participant Historical Mean metrics matched Experiment 06 exactly ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
  - **Global Asymmetry (08B)**: The calibrated positive-residual scale was larger than the negative-residual scale ($q_{\text{low}} \approx 4.08\text{d}, q_{\text{high}} \approx 4.58\text{d}$ at 90%), increasing Later EDO coverage from 81.45% to **83.06%** and reducing Later upper misses from 58 to 50 with modest width expansion (+0.46d to 8.65d) and stable fold coverage ($0.9064 \pm 0.0147$).
  - **Decision Gate for 08B**: **PARTIAL: Candidate for Right-Tail Mitigation**. 08B helps hedge the right tail, but leaves an unresolved 6.94% under-coverage gap on delayed cycles and narrows cold-start intervals relative to 07B.
  - **Rejection of 08C**: Sample-size limitations in early tiers ($m_{\text{sub, dir}} < 100$) trigger fallback. The maturity-conditioned directional calibration produced narrower intervals in the mature stratum (8.01d), which was accompanied by lower Later EDO coverage (80.38%). Designated **REJECTED**.
  - **Phase Coherence Diagnostic (Objective B)**: Combining independent 90% intervals from 05B and 07B produces mathematical inconsistencies ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$) under the dataset's day-count identity in 4.27% of cycles (worst-case reaches -6.63 days). Empirical simultaneous coverage under participant-grouped outer validation was 87.04% (below 90% nominal).
* **Synthesis & Future Direction**: Experiment 09 should evaluate whether a joint conformal calibration procedure can achieve near-nominal simultaneous coverage while improving mathematical phase coherence, and should quantify the efficiency tradeoff.

---

## 10. Milestone 10: Experiment 09 — Joint Conformal Phase Calibration

* **Objective**: Evaluate whether a genuinely joint conformal prediction region for next-cycle length and next-cycle estimated ovulation day (EDO) can achieve near-nominal simultaneous coverage while improving mathematical phase coherence without excessive loss of efficiency, compared with independently calibrated marginal intervals.
* **Architectures Evaluated**:
  - **09A (Independent Marginal Control)**: Frozen 05B cycle-length and 07B EDO maturity-conditional prediction intervals on the matched 1,358 ovulatory cycles across 144 participants.
  - **09B (Joint Conformal Region)**: Max-normalized joint conformity score $S = \max(r_c/s_c, r_e/s_e)$, where $s_c = \text{MAD}(r_c)$ and $s_e = \text{MAD}(r_e)$ derived strictly from inner out-of-fold calibration data, inducing an axis-aligned rectangular region $[\hat{y}_c \pm q s_c] \times [\hat{y}_e \pm q s_e]$.
  - **09C (Coherence-Constrained Joint Region)**: 09B rectangular region intersected with the dataset's day-count phase identity $c - e \ge 1.0$.
* **Key Findings**:
  - **Simultaneous Coverage**: The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort, improving by **+2.87 percentage points** over independent marginal control (87.04%). Outer 5-fold cross-validation showed high stability ($89.87\% \pm 3.46\%$).
  - **Efficiency Cost**: Achieving joint calibration increased mean rectangular prediction-region area by approximately 29.6% from 80.10 $d^2$ to 103.80 $d^2$, widening cycle intervals by +1.25d and EDO intervals by +1.33d.
  - **Rectangular Region and Phase-Coherence Tradeoff**: Because the 09B region is axis-aligned, its lower-cycle/upper-EDO corner produced non-positive minimum implied luteal durations ($L_{\min} \le 0$) in 4.57% of evaluated cycles at 90% nominal and 50.88% at 95% nominal.
  - **Coherence Post-Processing (09C)**: Truncating the non-coherent triangular corner ($c - e < 1$) removes the non-coherent portion of the prediction region, resulting in zero evaluated prediction regions with $L_{\min} \le 0$, while preserving empirical simultaneous coverage at **89.91%** on this cohort (since all observed ovulatory cycles satisfy $y_c - y_e \ge 4.0$ days).
  - **Subgroup Limitations**: Near-nominal aggregate simultaneous coverage does not imply near-nominal subgroup conditional coverage: substantial empirical under-coverage remained in cold-start cycles ($t=1$: 77.44%), Later EDO ($\ge 18$d: 80.65%), and long cycles ($\ge 33$d: 64.76%), while achieving robust calibration on established cycles ($t \ge 4$: 91.68%).
* **Decision Gate**: **09A = PASS: Independent Marginal Control**; **09B = PARTIAL: Joint Conformal Candidate**; **09C = PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant**.
* **Clinical Guardrail**: Predicted intervals represent statistical uncertainty under participant-grouped cross-validation, not direct biological ovulation, clinical fertility predictions, or contraceptive guarantees.

---

## 11. Milestone 11: Experiment 10 — Calibration Stress Testing & Error Stratification

* **Objective**: Experiment 10 characterized where the frozen LUNA prediction and uncertainty systems perform well and where they exhibit systematic degradation across tracking maturity, cycle duration, and ovulation timing strata.
* **Cohort Distinction Note**: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics.
* **Architectures Evaluated**: Frozen 04B-A cycle point predictor, Experiment 06 EDO baseline, 05B cycle conformal intervals, 07B EDO conformal intervals, 09B joint conformal regions, and 09C coherence-constrained regions.
* **Key Findings**:
  - **Mature & Typical Strata (PASS)**: For established users ($t \ge 4$, 72.6% of cohort), point errors are minimal (Cycle MAE = 2.00d, EDO MAE = 1.76d) and empirical coverage is well-calibrated (Cycle: 91.08%, EDO: 90.16%, Joint: 91.68%). Typical cycles ($26-32$d) achieve 1.51d MAE and 94.77% joint coverage.
  - **Severe Tail Conditional Miscoverage (LIMITATION)**: Aggregate 90% calibration conceals tail degradation:
    - Long cycles ($\ge 33$d, N=210): Joint coverage drops to **64.76%** (-25.24% gap), with 92.86% under-prediction bias (-4.05d signed error) and 4.19d MAE.
    - Delayed ovulation ($\ge 18$d, N=372): Joint coverage drops to **80.65%** (-9.35% gap), with 65.32% under-prediction bias (-1.41d signed error) and 2.53d MAE.
    - Cold-start joint calibration ($t=1$, N=133): Covers at **77.44%** (-12.56% gap) under global joint calibration (09B/09C), with Cycle MAE = 2.53d and EDO MAE = 2.46d.
  - **Uncoupling of Uncertainty from Difficulty (LIMITATION)**: Conformal prediction interval widths exhibit virtually zero linear correlation with absolute error ($r = 0.0127$ for Cycle Length, $r = 0.0866$ for EDO, and $r = -0.0635$ for joint region area vs combined error).
  - **Directional Bias (DESCRIPTIVE)**: The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers: short cycles are 100% over-predicted (+2.90d shift), while long cycles are 92.86% under-predicted (-4.05d shift).
* **Strategic Implication & Limitations**:
  - The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles.
  - Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO.
  - The reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees.

> **Experiment 11 has NOT been started.**






