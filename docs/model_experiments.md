# LUNA Model Experiments Master Log

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Task**: Predict next cycle length (`target_next_cycle_length`) at the completion of cycle $t$.  
**Validation Standard**: 5-Fold `GroupKFold` on `ClientID` (148 participants, 1,490 cycles).

---

## Experiment Leaderboard

| Exp ID | Model | Description | OOF MAE | OOF RMSE | OOF R² | Fold Mean MAE | Cold Start MAE ($t=1$) | Mature MAE ($t \ge 4$) | Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **00-A** | Baseline: Pop Mean | Training fold target mean | 2.924 | 3.910 | -0.066 | 2.924 ± 0.194 | 2.943 | 2.878 | Benchmark |
| **00-B** | Baseline: Persistence | Previous cycle length ($LOC_t$) | 2.794 | 3.979 | -0.111 | 2.794 ± 0.321 | 2.791 | 2.773 | Benchmark |
| **00-C** | **Baseline: Hist Mean** | **Expanding personal mean** | **2.212** | **3.164** | **0.334** | **2.212 ± 0.276** | **2.791** | **2.090** | **Primary Benchmark** |
| **00-D** | Baseline: Hist Median | Expanding personal median | 2.222 | 3.212 | 0.276 | 2.222 ± 0.271 | 2.791 | 2.081 | Benchmark |
| **01** | **Ridge ($\alpha = 1.0$)** | **Standardized linear + imputation** | **2.291** | **3.216** | **0.312** | **2.291 ± 0.240** | **2.609** | **2.204** | **Completed** |
| **02** | **LightGBM (Controlled)** | **Nonlinear gradient boosted trees (34 feats)** | **2.266** | **3.229** | **0.307** | **2.266 ± 0.191** | **2.697** | **2.173** | **Completed** |
| **03** | **Prospective Hybrid** | **Ridge ($t=1$) + HistMean ($t \ge 2$)** | **2.194** | **3.104** | **0.359** | **2.194 ± 0.231** | **2.609** | **2.090** | **Completed** |
| **04A-1** | Fixed Global Shrinkage | $w \approx 0.80$ across all cycles | 2.174 | 3.100 | 0.361 | 2.174 ± 0.223 | 2.620 | 2.072 | Completed |
| **04A-2** | Cold-Start Shrinkage | $w \approx 0.52$ ($t=1$), $w=1.0$ ($t \ge 2$) | 2.189 | 3.092 | 0.364 | 2.189 ± 0.231 | 2.561 | 2.090 | Completed |
| **04B-A** | **Adaptive Shrinkage** | **$w(n) = n / (n + 0.94)$ (Empirical-Bayes-motivated)** | **2.166** | **3.056** | **0.379** | **2.166 ± 0.223** | **2.541** | **2.071** | **Top Performing** |
| **04B-B** | Maturity Group Lookup | Separate weights by maturity group | 2.167 | 3.075 | 0.371 | 2.167 ± 0.210 | 2.561 | 2.069 | Completed |

---

## Key Observations & Insights

1. **New Project Benchmark (04B-A)**: Experiment 04B-A (Parametric Adaptive Shrinkage, $w(n) = n / (n + 0.94)$) achieves the **highest accuracy and explained variance in Project LUNA**:
   - **OOF MAE = 2.1660 days** ($\Delta = -0.0460$ days vs. Historical Mean, $-0.0280$ days vs. Hybrid).
   - **OOF RMSE = 3.0556 days** ($\Delta = -0.1081$ days vs. Historical Mean).
   - **OOF $R^2$ = 0.3790** (up from $0.3343$ baseline).
2. **Exploratory Uncertainty Interval**: The exploratory row-level paired bootstrap produced a 95% confidence interval of **$[+0.0089, +0.0838]$ days** (10,000 resamples, seed=42) for 04B-A over the historical-mean baseline, which did not cross zero. Because observations are longitudinally clustered within participants, this interval should be interpreted as exploratory rather than as definitive inferential evidence.
3. **Cold-Start Improvement Without ML**:
   - In 04A-2, shrinking Cycle 1 length toward the population mean ($w \approx 0.52$) yields $t=1$ MAE of **2.5611 days**, outperforming Ridge ($2.6086$ days) by $0.0475$ days without requiring feature engineering or machine learning.
   - In 04B-A, parametric adaptive shrinkage yields $t=1$ MAE of **2.5406 days**, an improvement of **0.2499 days** over the Cycle-1 persistence baseline (2.7905 days).
4. **Strong Stopping Rule Enacted**:
   - Point cycle-length model expansion is stopped under the current project methodology because the tested black-box models did not provide sufficient improvement over the personalized baseline, while explicit adaptive shrinkage provided a simpler and better-performing formulation.
   - Under the current dataset, feature set, and validation design, additional black-box model complexity was not justified by the observed predictive improvement. This is a project-level modeling decision, not a claim that further predictive improvement is biologically impossible.
   - Subsequent modeling effort shifts toward **uncertainty quantification (calibrated prediction intervals)** and **physiological phase estimation**.

---

## Experiment 05: Calibrated Prediction Intervals (Uncertainty Quantification)

Evaluated distribution-free prediction intervals around the fixed 04B-A point model using **Nested Group-Aware Split Conformal Prediction** across canonical 5-fold GroupKFold.

| Exp ID | Uncertainty Architecture | Confidence Level ($1-\alpha$) | Empirical Coverage | Mean Width (Days) | Fold Coverage (Mean ± SD) | Decision Gate |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **05A** | **Global Conformal** | 80% | 80.00% | 6.75 d | $0.8000 \pm 0.0460$ | **PASS** |
| **05A** | **Global Conformal** | 90% | 90.13% | 9.51 d | $0.9013 \pm 0.0284$ | **PASS** |
| **05A** | **Global Conformal** | 95% | 95.17% | 12.50 d | $0.9517 \pm 0.0202$ | **PASS** |
| **05B** | **Maturity-Conditional Conformal** | 80% | 80.34% | 6.84 d | $0.8034 \pm 0.0420$ | **PASS (Current Candidate)** |
| **05B** | **Maturity-Conditional Conformal** | 90% | 90.47% | 9.66 d | $0.9047 \pm 0.0221$ | **PASS (Current Candidate)** |
| **05B** | **Maturity-Conditional Conformal** | 95% | 95.10% | 12.47 d | $0.9510 \pm 0.0246$ | **PASS (Current Candidate)** |

### Key Findings from Experiment 05
1. **Empirical Calibration**: Both global (05A) and maturity-conditional (05B) calibration achieve close-to-nominal aggregate coverage on unseen outer participants (05A 90% achieves 90.13%; 05B 90% achieves 90.47%).
2. **Width Redistribution (05B)**:
   - Cold-start ($t=1$) intervals expand to **11.73 days** (achieving 91.2% empirical coverage).
   - Mature-cycle observations ($t \ge 4$, representing 1,082 of 1,490 cycles across 118 participants) sharpen to **9.01 days** (achieving 90.3% empirical coverage).
3. **Diagnostic Tail Asymmetry**: 52 of 72 misses (72.2%) at the 95% level occurred on the upper side (longer-than-usual cycles $>37$ days), highlighting biological cycle-length skewness against symmetric interval bounds.
4. **Candidate Status**: 05B is the current candidate uncertainty architecture for LUNA, not a clinically validated system. Conformal prediction provides marginal coverage under its assumptions, not an unconditional individual guarantee.
5. **Candidate 05C (Quantile Regression)**: **DEFERRED**. 05C is deferred because the current conformal approach already provides a simple, model-agnostic uncertainty layer around the selected 04B-A point predictor, and the project currently lacks evidence that an additional quantile-regression model would provide sufficient practical benefit to justify the added complexity.
6. See full documentation in [`docs/conformal_05.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/conformal_05.md).

---

## Experiment 06: Physiological Phase Duration & Ovulation Estimation

Evaluated next-cycle ovulation timing ($EDO_{t+1}$) prediction on 1,358 valid ovulatory cycles across 144 participants using canonical 5-fold GroupKFold by `ClientID`.

| Exp ID | Model / Estimator | Target | OOF MAE (Days) | OOF RMSE (Days) | OOF R² | Fold Mean MAE (Days) | ±1 Day Accuracy | Decision / Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **06-A** | Baseline: Pop Mean | $EDO_{t+1}$ | 2.708 | 3.523 | -0.019 | $2.706 \pm 0.162$ | 22.1% | Benchmark |
| **06-B** | Baseline: Persistence | $EDO_t$ | 2.137 | 3.046 | 0.238 | $2.138 \pm 0.265$ | 48.2% | Benchmark |
| **06-C** | **Participant Historical Mean** | $\bar{EDO}_{1\dots t}$ | **1.867** | **2.579** | **0.454** | **$1.867 \pm 0.209$** | **42.6%** | **Primary Baseline (Retained)** |
| **06-D** | Participant Historical Median | $\text{median}(EDO_{1\dots t})$ | 1.857 | 2.612 | 0.440 | $1.857 \pm 0.201$ | 52.7% | Supplementary Baseline |
| **06-E** | Physiological Heuristic | $\hat{y}_{\text{cycle}} - 13.3\text{d}$ | 2.152 | 2.852 | 0.332 | $2.153 \pm 0.206$ | 32.1% | Diagnostic |
| **06-F** | Ridge Regression ($\alpha = 1.0$) | Tabular Features | 1.907 | 2.581 | 0.453 | $1.907 \pm 0.195$ | 37.0% | Evaluated (Did not beat baseline) |
| **06-G** | LightGBM Regressor | Tabular Features | 1.867 | 2.549 | 0.467 | $1.868 \pm 0.188$ | 37.5% | Evaluated (Did not beat baseline) |

### Key Findings from Experiment 06
1. **Observed Variance Differences**: In this cohort, EDO showed substantially greater observed variance ($12.19\text{ days}^2$) than LLUTEAL ($7.16\text{ days}^2$). Because cycle length is the sum of these components, ovulation timing variability appears to contribute substantially to observed variation in total cycle length. The 87.3% figure ($12.19 / 13.96$) is a descriptive variance ratio, not a causal decomposition.
2. **Luteal Distribution**: Luteal duration showed lower observed variability than EDO in this cohort (observed LLUTEAL was $13.31 \pm 2.68\text{ days}$).
3. **Strong Personalized Baseline**: Participant historical averages provide a strong personalized baseline. Participant Historical Mean achieves OOF MAE = **1.8665 days** ($R^2 = 0.4539$), with 68.8% of predictions within $\pm 2$ days.
4. **ML Did Not Beat Baseline**: Neither Ridge (1.9068 days) nor LightGBM (1.8668 days) outperformed the personalized historical mean baseline overall. Once participants accumulated at least two ovulatory cycles, the historical mean had lower MAE than LightGBM in each reported maturity group.
5. **Model Selection Decision**: Consistent with LUNA's established stopping philosophy, additional tabular ML complexity is not justified. Historical mean tracking is retained as the baseline architecture.
6. **Fertile Window Status**: Formally **DEFERRED** because the available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target.
7. See full documentation in [`docs/phase_06.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/phase_06.md).

### Methodology Correction Audit
* Numerical outputs unchanged; no models retrained; no experiments rerun.
* Interpretation wording corrected to remove causal claims, universal biological constraints, and biological setpoint terminology.
* Experiment 06 decision unchanged: Participant Historical Mean retained as primary baseline; ML complexity rejected; fertile window deferred.

---

## Experiment 07: Conformal Uncertainty for Ovulation Timing

Evaluated distribution-free prediction intervals around the selected Participant Historical Mean baseline (`rolling_mean_ovulation_day`) on 1,358 ovulatory cycles across 144 participants using canonical 5-fold GroupKFold by `ClientID`.

| Exp ID | Uncertainty Architecture | Confidence Level ($1-\alpha$) | Empirical Coverage | Mean Width (Days) | Fold Coverage (Mean ± SD) | Decision Gate |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **07A** | **Global Conformal** | 80% | 81.37% | 6.00 d | $0.8137 \pm 0.0382$ | **PASS** |
| **07A** | **Global Conformal** | 90% | 90.13% | 8.31 d | $0.9010 \pm 0.0223$ | **PASS** |
| **07A** | **Global Conformal** | 95% | 95.07% | 10.73 d | $0.9507 \pm 0.0165$ | **PASS** |
| **07B** | **Maturity-Conditional Conformal** | 80% | 80.56% | 6.17 d | $0.8056 \pm 0.0395$ | **PASS (Candidate)** |
| **07B** | **Maturity-Conditional Conformal** | 90% | 90.28% | 8.19 d | $0.9028 \pm 0.0205$ | **PASS (Candidate)** |
| **07B** | **Maturity-Conditional Conformal** | 95% | 94.92% | 10.37 d | $0.9492 \pm 0.0178$ | **PASS (Candidate)** |

### Key Findings from Experiment 07
1. **Empirical Calibration**: Conformal prediction achieves close-to-nominal empirical coverage on held-out participants (07A 90% achieves 90.13%; 07B 90% achieves 90.28%).
2. **Width Redistribution (07B)**:
   - For mature tracking ($t \ge 4$, 986 of 1,358 cycles, or 72.6% of cohort), 07B sharpens the 90% interval to **7.71 days** (achieving 90.16% coverage).
   - For cold-start cycles ($t=1$), the interval widens to **11.62 days** (achieving 93.23% coverage).
3. **Point Predictor Integrity**: Replicated Experiment 06 baseline metrics exactly ($\text{MAE} = 1.8665$, $\text{RMSE} = 2.5791$, $R^2 = 0.4539$).
4. **Target-Bin Diagnostic (07C)**: Coverage is high on Early ($93.51\%$) and Typical ($94.18\%$) ovulation, but drops to **80.38%** on Later ovulation ($\ge 18$ days).
5. **Tail Asymmetry (07D)**: 79.7% of all 90% upper misses occur on later-ovulating cycles, motivating asymmetric conformal calibration as a future research hypothesis.
6. See full documentation in [`docs/ovulation_conformal_07.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/ovulation_conformal_07.md).

---

## Experiment 08: Asymmetric Conformal Calibration & Phase-Coherence Analysis

Evaluated asymmetric conformal prediction intervals and mathematical phase coherence under the dataset's day-count identity using the frozen canonical dataset (1,358 ovulatory cycles, 144 participants) across canonical 5-fold GroupKFold by `ClientID`.

| Exp ID | Uncertainty Architecture | Confidence Level ($1-\alpha$) | Empirical Coverage | Mean Width (Days) | Fold Coverage (Mean ± SD) | Later EDO ($\ge 18$d) Coverage | Later Upper Misses | Decision Gate |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **08A** | **Symmetric Control (07B)** | 80% | 80.56% | 6.17 d | $0.8054 \pm 0.0465$ | 69.89% | 100 | **PASS: Benchmark Control** |
| **08A** | **Symmetric Control (07B)** | **90%** | **90.28%** | **8.19 d** | **$0.9027 \pm 0.0288$** | **81.45%** | **58** | **PASS: Benchmark Control** |
| **08A** | **Symmetric Control (07B)** | 95% | 94.92% | 10.37 d | $0.9494 \pm 0.0177$ | 88.71% | 34 | **PASS: Benchmark Control** |
| **08B** | **Global Asymmetric** | 80% | 81.30% | 6.33 d | $0.8131 \pm 0.0403$ | 72.85% | 89 | **PARTIAL** |
| **08B** | **Global Asymmetric** | **90%** | **90.65%** | **8.65 d** | **$0.9064 \pm 0.0147$** | **83.06%** | **50** | **PARTIAL: Candidate for Right-Tail Mitigation** |
| **08B** | **Global Asymmetric** | 95% | 95.51% | 11.01 d | $0.9553 \pm 0.0182$ | 89.78% | 25 | **PARTIAL** |
| **08C** | **Maturity-Conditional Asymmetric** | 80% | 79.60% | 5.99 d | $0.7961 \pm 0.0461$ | 69.09% | 97 | **REJECTED** |
| **08C** | **Maturity-Conditional Asymmetric** | 90% | 89.47% | 8.13 d | $0.8946 \pm 0.0242$ | 80.38% | 58 | **REJECTED** |
| **08C** | **Maturity-Conditional Asymmetric** | 95% | 94.62% | 10.37 d | $0.9464 \pm 0.0165$ | 87.90% | 30 | **REJECTED** |

### Key Findings from Experiment 08
1. **Directional Residual Scale (08B)**: The calibrated positive-residual scale was larger than the negative-residual scale ($q_{\text{low}} \approx 4.08\text{d}, q_{\text{high}} \approx 4.58\text{d}$ at 90%). 08B reduced the observed number of upper-side misses in the Later EDO bin from 58 to 50, partially reducing Later EDO under-coverage (81.45% to 83.06%) with modest width expansion (+0.46d).
2. **Partial Solution Status**: While 08B is directionally sound, Later EDO coverage remains at 83.06% (below 90.00% nominal). It is designated **PARTIAL: Candidate for Right-Tail Mitigation**.
3. **Maturity Asymmetric Failure (08C)**: Early tiers ($t=1, 2, 3$) trigger fallback due to sample-size constraints ($m_{\text{sub, dir}} < 100$). The maturity-conditioned directional calibration produced narrower intervals in the mature stratum, but this reduction in width was accompanied by lower Later EDO coverage (80.38%). Designated **REJECTED**.
4. **Phase Coherence Diagnostic (Objective B)**: Combining independent 90% prediction intervals for cycle length (05B) and ovulation (07B/08A) produces mathematical inconsistencies ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$) in **4.27% of cycles** (58 cycles). Empirical simultaneous coverage under the participant-grouped outer validation framework was **87.04%** (below 90% nominal).
5. **Methodological Recommendation**: The finding motivates evaluation of a dedicated joint calibration procedure rather than ad-hoc marginal interval combination.
6. See full documentation in [`docs/ovulation_asymmetric_08.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/ovulation_asymmetric_08.md).

---

## Experiment 09: Joint Conformal Phase Calibration

Investigated whether a genuinely joint prediction region for next-cycle length ($y_c$) and next-cycle estimated ovulation day ($y_e$, EDO) can achieve near-nominal simultaneous coverage while improving mathematical phase coherence without excessive efficiency loss, compared with independently calibrated marginal intervals.
Evaluated on the exact frozen canonical dataset (1,358 ovulatory cycles, 144 participants) across canonical 5-fold GroupKFold by `ClientID`.

| Exp ID | Uncertainty Architecture | Confidence Level ($1-\alpha$) | Simultaneous Coverage | Cycle Marginal | EDO Marginal | Mean Region Area ($d^2$) | Incoherent Bounds ($L_{\min} \le 0$) | Fold Sim Cov (Mean ± SD) | Decision Gate |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **09A** | **Independent Marginal Control** | 80% | 73.05% | 81.15% | 80.56% | 42.84 | 0.74% (10) | 73.02% ± 5.63% | **PASS: Independent Marginal Control** |
| **09A** | **Independent Marginal Control** | **90%** | **87.04%** | **91.38%** | **90.28%** | **80.10** | **4.27% (58)** | **87.01% ± 3.23%** | **PASS: Independent Marginal Control** |
| **09A** | **Independent Marginal Control** | 95% | 93.30% | 95.95% | 94.92% | 130.45 | 18.41% (250) | 93.29% ± 2.55% | **PASS: Independent Marginal Control** |
| **09B** | **Joint Conformal Region** | 80% | 79.82% | 87.33% | 84.61% | 55.62 | 0.37% (5) | 79.83% ± 3.67% | **PARTIAL: Joint Conformal Candidate** |
| **09B** | **Joint Conformal Region** | **90%** | **89.91%** | **93.52%** | **92.64%** | **103.80** | **4.57% (62)** | **89.87% ± 3.46%** | **PARTIAL: Joint Conformal Candidate** |
| **09B** | **Joint Conformal Region** | 95% | 95.51% | 97.35% | 97.20% | 170.26 | 50.88% (691) | 95.50% ± 2.03% | **PARTIAL: Joint Conformal Candidate** |
| **09C** | **Coherence-Constrained Region** | 80% | 79.82% | 87.33% | 84.61% | 55.61 | 0.00% (0) | 79.83% ± 3.67% | **PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant** |
| **09C** | **Coherence-Constrained Region** | **90%** | **89.91%** | **93.52%** | **92.64%** | **103.68** | **0.00% (0)** | **89.87% ± 3.46%** | **PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant** |
| **09C** | **Coherence-Constrained Region** | 95% | 95.51% | 97.35% | 97.20% | 168.59 | 0.00% (0) | 95.50% ± 2.03% | **PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant** |

### Key Findings from Experiment 09
1. **Simultaneous Coverage**: The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort, improving empirical simultaneous coverage from 87.04% under the independent marginal control by **+2.87 percentage points**.
2. **Efficiency Cost of Joint Construction**: The joint construction increased mean rectangular prediction-region area by approximately 29.6% relative to the independent marginal control (from 80.10 $d^2$ to 103.80 $d^2$), expanding cycle interval width by +1.25d and EDO width by +1.33d.
3. **Rectangular Region and Phase-Coherence Tradeoff**: Because the 09B region is axis-aligned, its lower-cycle/upper-EDO corner can imply a smaller luteal duration than the point predictions, resulting in non-positive minimum implied luteal durations ($L_{\min} \le 0$) in 4.57% of evaluated cycles at 90% nominal and 50.88% at 95% nominal.
4. **Coherence-Constrained Geometric Modification (09C)**: Imposing the day-count constraint $c - e \ge 1.0$ removes the non-coherent portion of the prediction region satisfying $c - e < 1$, resulting in zero evaluated prediction regions with $L_{\min} \le 0$. In this evaluated cohort, empirical simultaneous coverage remained unchanged at 89.91% because all evaluated ovulatory cycles satisfied $y_c - y_e \ge 4.0$ days.
6. See full documentation in [`docs/joint_conformal_phase_09.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/joint_conformal_phase_09.md).

---

## Experiment 10: Calibration Stress Testing and Error Stratification

*Methodological Note: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics.*

| Target / Subgroup Dimension | Stratum | N | MAE (Days) [95% CI] | RMSE (Days) | Mean Signed Error ($\hat{y}-y$) | 90% Empirical Coverage | Coverage Gap | Mean Width / Area | Decision Classification |
| :--- | :--- | -: | :---: | -: | -: | -: | -: | -: | :---: |
| **Cycle Length (04B-A / 05B)** | **Overall** | 1,358 | 2.08 [1.88, 2.30] | 2.92 | +0.10 d | 91.38% | +1.38% | 9.66 d | **PASS** |
| | Maturity: $t=1$ | 133 | 2.53 [2.16, 2.89] | 3.33 | -0.07 d | 90.98% | +0.98% | 11.71 d | **PASS** |
| | Maturity: $t \ge 4$ | 986 | 2.00 [1.79, 2.25] | 2.84 | +0.14 d | 91.08% | +1.08% | 9.02 d | **PASS** |
| | Short (<26d) | 154 | 2.90 [2.49, 3.41] | 3.52 | +2.90 d | 89.61% | -0.39% | 9.76 d | **WATCH** |
| | Typical (26-32d) | 994 | 1.51 [1.38, 1.67] | 2.01 | +0.54 d | 96.58% | +6.58% | 9.63 d | **PASS** |
| | **Long ($\ge 33$d)** | 210 | **4.19 [3.77, 4.76]** | **5.18** | **-4.05 d** | **68.10%** | **-21.90%** | 9.71 d | **LIMITATION** |
| **EDO (Exp 06 / 07B)** | **Overall** | 1,358 | 1.87 [1.69, 2.07] | 2.58 | +0.25 d | 90.28% | +0.28% | 8.19 d | **PASS** |
| | Maturity: $t=1$ | 133 | 2.46 [2.07, 2.87] | 3.39 | -0.00 d | 93.23% | +3.23% | 11.62 d | **PASS** |
| | Maturity: $t \ge 4$ | 986 | 1.76 [1.58, 1.97] | 2.37 | +0.32 d | 90.16% | +0.16% | 7.71 d | **PASS** |
| | Early ($\le 14$d) | 539 | 1.58 [1.35, 1.86] | 2.29 | +1.23 d | 92.95% | +2.95% | 8.12 d | **PASS** |
| | Typical (15-17d) | 447 | 1.66 [1.45, 1.93] | 2.19 | +0.45 d | 94.41% | +4.41% | 8.19 d | **PASS** |
| | **Later ($\ge 18$d)** | 372 | **2.53 [2.25, 2.82]** | **3.30** | **-1.41 d** | **81.45%** | **-8.55%** | 8.29 d | **LIMITATION** |
| **Joint 09B Region** | **Overall** | 1,358 | — | — | — | **89.91%** | **-0.09%** | 103.80 $d^2$ | **PARTIAL** |
| | **Cold-Start ($t=1$)** | 133 | — | — | — | **77.44%** | **-12.56%** | 103.83 $d^2$ | **LIMITATION** |
| | Established ($t \ge 4$) | 986 | — | — | — | 91.68% | +1.68% | 103.78 $d^2$ | **PASS** |
| | **Long Cycles ($\ge 33$d)** | 210 | — | — | — | **64.76%** | **-25.24%** | 103.00 $d^2$ | **LIMITATION** |
| | **Later EDO ($\ge 18$d)** | 372 | — | — | — | **80.65%** | **-9.35%** | 103.08 $d^2$ | **LIMITATION** |

### Key Findings from Experiment 10
1. **Uncoupling of Uncertainty Width from Predictive Error**: Conformal prediction interval widths exhibit virtually zero linear correlation with absolute errors ($r = 0.0127$ for Cycle Length, $r = 0.0866$ for EDO; joint area vs combined error $r = -0.0635$). Because conformal bounds are conditioned on maturity tiers and not instance-level features, intervals are static and fail to expand dynamically during atypical cycles.
2. **Severe Tail Conditional Miscoverage**: The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles: long cycles ($\ge 33$d, N=210) undercover by 25.24 percentage points (64.76% joint coverage, MAE = 4.19d), and delayed ovulation ($\ge 18$d, N=372) undercovers by 9.35 percentage points (80.65% joint coverage, MAE = 2.53d).
3. **Directional Inversion**: The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers: short cycles are 100% over-predicted (+2.90d mean signed error), while long cycles are 92.86% under-predicted (-4.05d mean signed error). Similarly, early ovulation is 76.25% over-predicted (+1.23d), while delayed ovulation is 65.32% under-predicted (-1.41d).
4. **Cold-Start Undercoverage under Global Joint Calibration**: Global joint calibration (09B) causes undercoverage in cold-start cycles ($t=1$, N=133: 77.44% joint coverage, gap = -12.56 pp) due to lack of maturity-stratified calibration.
5. **Consumer-Facing Uncertainty Communication**: Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO.
6. **Conformal Guarantee Boundary**: The reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees.
7. See full documentation in [`docs/calibration_stress_10.md`](file:///c:/Users/mansi/OneDrive/Desktop/luna/docs/calibration_stress_10.md).

> **Experiment 11 has NOT been started.**

