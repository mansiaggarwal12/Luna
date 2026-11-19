# LUNA Decisions and Tradeoffs

**Purpose**: Document engineering and methodology decisions with their rationale and tradeoffs.  
**Project**: LUNA – Menstrual Cycle Prediction Application  

---

## Preprocessing Before Modeling

**Decision**: Create a fully preprocessed, ML-ready CSV (`data/processed/luna_ml_ready.csv`) before any model training.

**Rationale**: Separating preprocessing from model training ensures reproducibility and auditability. Every feature engineering step (lags, rolling statistics, target alignment) is defined once in `ml/preprocess.py` and produces a deterministic output. This allows the preprocessing pipeline to be reviewed independently before committing to model training.

**Tradeoff**: A single preprocessed CSV cannot encode fold-specific preprocessing (e.g., fold-aware imputation). This means that any operation that must be computed only on training data (population means, imputation medians) must happen inside the training loop, not during preprocessing. We accepted this tradeoff to keep the dataset inspection and audit steps simple.

---

## Feature Naming Convention (`prev_*`)

**Decision**: Keep the `prev_*` prefix for features that actually contain current-cycle ($t$) data, rather than renaming to `current_*`.

**Rationale**: The preprocessing pipeline is already built, tested, and audited with these names. Renaming would require updating the pipeline, all audit documents, and the methodology review. The naming offset is documented prominently in the methodology review and baseline experiment report. The risk of confusion is mitigated by documentation rather than code changes.

**Tradeoff**: Anyone reading the code for the first time may assume `prev_cycle_length` is $LOC_{t-1}$ rather than $LOC_t$. This must be actively communicated in code reviews and interviews.

---

## GroupKFold as Primary Validation

**Decision**: Use `GroupKFold(n_splits=5)` on `ClientID` as the primary model selection benchmark, with temporal walk-forward as a secondary analysis.

**Rationale**: The ICC (Intraclass Correlation Coefficient) of the target is 0.523, meaning 52.3% of variance is between-subjects. Standard KFold would allow the model to implicitly memorize participant identities, inflating validation scores. GroupKFold forces the model to generalize to entirely unseen participants, which mirrors the dominant deployment scenario (new users).

**Tradeoff**: Each validation fold contains only ~30 participants, making per-fold metrics noisy. We accept this because the alternative (ungrouped splits) would produce misleadingly stable but scientifically invalid metrics.

---

## Baseline Before Machine Learning

**Decision**: Establish four non-ML baselines (population mean, naive persistence, participant historical mean, participant historical median) before training any ML model.

**Rationale**:

1. **Calibrates expectations**: The participant historical mean achieves MAE = 2.212 days. Without this benchmark, we might misinterpret an ML model's MAE of 2.15 as a success when it's only 0.06 days better than a simple average.

2. **Prevents complexity for complexity's sake**: If gradient boosted trees achieve MAE = 2.18 and the historical mean achieves 2.21, the additional engineering, maintenance, and explainability burden of the ML model is not justified.

3. **Reveals the signal structure**: The baseline results showed that personal history dominates (hist mean >> population mean), that cycles fluctuate around a stable personal average (hist mean >> naive persistence), and that prediction quality improves with history depth. These insights directly inform which features and model architectures to prioritize.

4. **Establishes the reusable validation framework**: The fold assignments are saved and will be reused by all future ML experiments, ensuring apples-to-apples comparison.

**Tradeoff**: Running baselines before ML adds a development step. However, skipping baselines risks wasting effort on models that don't add value, which is a far more expensive mistake.

### Why These Specific Baselines?

| Baseline | What It Tests | Why It Was Included |
| :--- | :--- | :--- |
| Population Mean | Can we predict without knowing the individual? | Lower bound — if ML can't beat this, the model is broken. |
| Naive Persistence | Are cycles locally stable? | Standard time-series baseline. Answers: "Is last cycle a good guess?" |
| Participant Hist Mean | Is the personal average a strong predictor? | Upper bound for simplicity. If ML can't beat this, complexity is not justified. |
| Participant Hist Median | Does the median outperform the mean? | Tests robustness to outlier cycles (e.g., unusually long anovulatory cycles). |

The strongest baseline (participant historical mean, MAE = 2.212 ± 0.276 days) now defines the bar that ML models must clear. The maturity-stratified analysis revealed that the cold-start regime (cycle 1) is the hardest prediction problem and the most promising area for ML improvement — because at cold start, the historical mean degrades to naive persistence, but an ML model could leverage demographics and study-group features to do better.

---

## Experiment 01: Ridge Regression Decisions

### Decision
Ridge regression is the first machine-learning model implemented.

### Reason
It establishes a simple, transparent, regularized linear benchmark before testing nonlinear or tree-based models. This follows sound empirical methodology: verify whether a regularized linear combination of features can beat the personalized historical average before adding algorithmic complexity.

### Tradeoff
Ridge cannot model threshold effects or complex feature interactions (e.g. anovulation interactions), which limits its performance on irregular cycles.

---

### Decision
Official baseline folds are reused directly from `experiments/baseline_oof_predictions.csv`.

### Reason
Ensures 100% consistent and fair validation across experiments. Regenerating folds with `GroupKFold` introduces fold assignment drift, meaning differences in MAE between experiments could be artifacts of fold variation rather than true model performance changes.

### Tradeoff
Fold boundaries are frozen, meaning all models are committed to evaluating on the same 5 participant clusters (~30 participants per fold).

---

### Decision
All preprocessing (imputation, missing indicator generation, standard scaling, and one-hot encoding) occurs strictly inside each cross-validation fold via an `sklearn.compose.ColumnTransformer` inside an `sklearn.pipeline.Pipeline`.

### Reason
Prevents data leakage. Calculating scaling parameters ($\mu, \sigma$) or imputation statistics (median, mode) across the full dataset contaminates training models with information from the validation fold.

### Tradeoff
Slightly increases per-fold training time and code complexity, but guarantees scientifically valid out-of-fold generalization metrics.

---

### Decision
Deterministically redundant and collinear features (`recent_cycle_trend`, `cycle_length_range`, `cycle_length_variability`, `rolling_median_cycle_length`, and `prev_luteal_phase_length`) are excluded specifically for the Ridge experiment.

### Reason
Linear models are sensitive to multicollinearity and exact linear dependencies. Features like `recent_cycle_trend` ($\equiv \texttt{prev\_cycle\_length} - \texttt{rolling\_mean}$) and `cycle_length_range` ($\equiv \texttt{rolling\_max} - \texttt{rolling\_min}$) produce a near-singular feature covariance matrix, destabilizing matrix inversion and distorting weight attribution.

### Tradeoff
These features may be reintroduced in tree-based experiments (such as LightGBM or Random Forest), which handle redundant splits gracefully. They are not permanently deleted from the raw dataset, but omitted specifically from the linear model contract.

---

## Experiment 02: Controlled LightGBM Decisions

### Decision
LightGBM is introduced as the first nonlinear machine-learning model.

### Reason
Ridge regression did not outperform the Participant Historical Mean baseline, demonstrating that linear additive feature combinations are insufficient to improve upon personal average tracking. LightGBM was introduced to test whether decision tree splits and feature interactions can extract predictive signal where linear models failed.

### Tradeoff
Tree ensembles have higher structural complexity, require careful overfitting control on small panel cohorts ($N=148$), and lose the closed-form global interpretability of linear regression.

---

### Decision
Use a fixed, conservative hyperparameter configuration (`n_estimators=200`, `learning_rate=0.05`, `num_leaves=15`, `max_depth=4`, `min_child_samples=20`) without tuning or early stopping.

### Reason
Separates model-family evaluation from hyperparameter optimization. Tuning multiple hyperparameters on a 148-participant dataset introduces multiple degrees of freedom and risks tuning to cross-validation noise. Establishing a fixed benchmark first ensures that any observed differences reflect algorithm capabilities rather than search artifacts.

### Tradeoff
A default configuration may be slightly sub-optimal compared to a finely tuned model, but it provides an honest, uncontaminated baseline for nonlinear methods.

---

### Decision
Reuse the canonical 5-fold `GroupKFold` partitions from `experiments/baseline_oof_predictions.csv`.

### Reason
Maintains rigorous, identical experimental comparison. Cross-fold standard deviation is large ($\pm 0.19$ to $\pm 0.28$ days); regenerating folds would introduce random partition shifts that make comparison across model families invalid.

### Tradeoff
Freezes the participant distribution across folds, ensuring every model is judged on the exact same held-out test users.

---

### Decision
Use native numerical missing-value handling in LightGBM rather than static median or mean imputation.

### Reason
In panel cycle data, missingness in historical lag features is structurally informative (it directly indicates early-history or cold-start cycles). LightGBM learns the optimal branch direction for `NaN` entries natively, avoiding the distortion of empirical distributions that occurs when replacing missing values with synthetic central tendencies.

### Tradeoff
Requires ensuring that categorical variables are encoded consistently and that downstream evaluation pipelines support native `NaN` inputs.

---

## Experiment 03: Prospective Hybrid Predictor Decisions

### Decision
Implement a maturity-gated hybrid architecture routing cold-start observations ($t=1$, `cycle_history_count == 1`) to Ridge regression and mature observations ($t \ge 2$) to the Participant Historical Mean, instead of training another monolithic ML model family or tuning hyperparameters.

### Reason
Experiments 01 and 02 systematically demonstrated that cross-sectional ML models (Ridge, LightGBM) fail to outperform personal historical tracking on mature cycles ($t \ge 4$), but substantially outperform naive baselines when history is absent ($t=1$, cold start: Ridge MAE = 2.609 vs baseline 2.791). Introducing another model family (e.g., CatBoost, XGBoost, Neural Networks) or hyperparameter tuning would attempt to force a single model to solve two fundamentally divergent learning regimes. A maturity-aware architecture explicitly targets the regime where ML adds genuine value while preserving the noise-free stability of empirical personal means when history exists.

### Tradeoff
The hybrid predictor introduces branching logic in the inference pipeline based on `cycle_history_count`. However, this is computationally trivial to maintain and completely avoids the risk of ML predictions degrading mature cycle tracking.

---

### Decision
Keep Participant Historical Mean predictions for $t \ge 2$ unperturbed—do not blend, shrink, or fit an ML correction layer to mature cycles.

### Reason
Error analysis of Experiment 02 proved that once a user has accumulated even two cycles of personal history, the arithmetic rolling mean is already competitive with or superior to complex gradient-boosted trees. Attempting to blend ML predictions with the historical mean for $t \ge 2$ risks injecting cross-sectional noise and overfitting to small fold samples ($N=148$ users).

### Tradeoff
For cycles $t=2$ and $t=3$, where history depth is shallow, the model relies purely on 1 or 2 past cycle observations. While empirical error at $t=2$ and $t=3$ is already lower or on par with Ridge, there may be subtle physiological signals (e.g., follicular/luteal ratios) left unexploited.

---

### Decision
Evaluate paired error differences using exploratory 95% bootstrap confidence intervals (10,000 iterations, seed=42) rather than formal null-hypothesis significance testing (p-values).

### Reason
Cycle observations within the same participant violate the independent and identically distributed (i.i.d.) assumption of standard parametric hypothesis tests (e.g., paired t-test). Nonparametric bootstrap resampling provides an honest, distribution-free estimate of the sampling uncertainty of the mean paired difference ($\text{MAE}_{\text{baseline}} - \text{MAE}_{\text{hybrid}}$). Reporting the empirical interval ($[-0.0088, +0.0454]$ days) explicitly demonstrates scientific integrity: acknowledging that the overall gain (+0.018 days), while positive in 4 of 5 folds, carries sampling uncertainty that spans zero because 90% of rows are identical.

### Tradeoff
It prevents making headline claims of "statistically significant victory," but accurately communicates realistic engineering trade-offs in production.

---

## Pre-Experiment 04A Diagnostic Decisions

### Decision
Perform an empirical counterfactual ablation and coefficient stability diagnostic on cold-start ($t=1$) observations before implementing Experiment 04A (intake optimization).

### Reason
Before spending engineering and validation budgets on optimizing an intake-only model (e.g. feature selection, prior tuning), we must test the underlying assumption: that Ridge's 0.1819-day cold-start improvement is actually driven by onboarding demographic variables. Counterfactual prediction decomposition proved this assumption false: 96.7% of Ridge's gain (+0.1759 days) was driven by shrinking completed Cycle 1 outlier observations toward the population mean, while demographic variables contributed an insignificant +0.0060 days (~8.6 minutes). An intake-only model without Cycle 1 performed worse than the training population mean (MAE = 2.9618 vs. 2.9360 days).

### Tradeoff
This diagnostic halted the immediate implementation of an intake-focused Experiment 04A, preventing the team from building a model optimized around noise. It reframed the future direction toward Bayesian / Empirical Bayes autoregressive shrinkage on early completed cycles.

---

### Decision
Reject standalone demographic intake feature selection at cold start in favor of autoregressive shrinkage modeling.

### Reason
Univariate and cross-validation diagnostics showed that continuous demographics (`age`, `bmi`, `pregnancies`) have near-zero Ridge coefficients that flip signs across folds, and 14–20% missingness. Sparse categorical levels with $n \in \{1, 2\}$ received large, unstable coefficients. Attempting to tune features on 148 cold-start observations would lead to severe overfitting.

### Tradeoff
LUNA cannot offer highly differentiated, demographically tailored cycle predictions prior to observing the user's first completed cycle, but avoids outputting false precision based on noisy demographic priors.

---

## Experiments 04A & 04B: Shrinkage Predictor Decisions

### Decision
Replace multi-feature machine learning regression with an explicit, single-parameter mathematical shrinkage estimator ($\hat{y} = w(n) H + [1-w(n)] \mu$) as LUNA's core cycle predictor.

### Reason
Experiments 01–03 proved that multi-feature models (Ridge, LightGBM) fail to beat personal tracking on mature cycles and that their cold-start advantage was purely driven by shrinking outlier Cycle 1 observations toward the population mean. Experiment 04B demonstrated that a parametric adaptive shrinkage function ($w(n) = \frac{n}{n + 0.94}$) outperforms every ML architecture tested in Project LUNA (OOF MAE = 2.1660 days, $R^2 = 0.3790$, exploratory 95% bootstrap CI $[+0.0089, +0.0838]$ days). It is closed-form, deterministic, requires no imputation or feature scaling, and eliminates all inference latency.

### Tradeoff
A shrinkage estimator does not condition on within-cycle physiological markers (e.g., intercourse days, monitor peak flags). However, Experiments 01 and 02 proved that these features added no generalizable signal to point cycle duration forecasts.

---

### Decision
Reject unpooled individual variance-aware shrinkage (Candidate C) in favor of pooled parametric adaptive shrinkage (Candidate A).

### Reason
Individual variance $\sigma_i^2$ is mathematically undefined at cold start ($n_i = 1$) for 100% of participants, and equals zero for participants with consecutive identical cycle lengths ($n_i = 2$), causing infinite weights. Under a pooled within-subject variance assumption ($\sigma^2$), an empirical-Bayes-style weighting structure simplifies algebraically to Candidate A ($w(n) = \frac{n}{n + k}$, where $k = \sigma^2 / \tau^2$).

### Tradeoff
Individual irregularity differences are not reflected in the shrinkage rate $w(n)$ during early cycles; all users accumulate trust at the rate $n / (n + 0.94)$.

---

### Decision
Stop point cycle-length model expansion under the current project methodology: halt adding black-box model complexity (XGBoost, CatBoost, Neural Networks).

### Reason
The project has systematically evaluated non-ML baselines, regularized linear regression, gradient-boosted decision trees, hybrid routing, and adaptive shrinkage on identical 5-fold GroupKFold splits. Under the current dataset, feature set, and validation design, additional black-box model complexity was not justified by the observed predictive improvement. This is a project-level modeling decision, not a claim that further predictive improvement is biologically impossible. We therefore stop expanding point cycle-length models and shift subsequent modeling effort toward uncertainty quantification and physiological phase estimation.

### Tradeoff
Development shifts from point forecasting to uncertainty estimation (calibrated prediction intervals) and fertile phase / ovulation prediction.

---

## Experiment 05: Uncertainty Quantification & Calibrated Prediction Intervals

### Decision
Adopt **Nested Group-Aware Split Conformal Prediction** around the 04B-A point prediction model instead of parametric standard-deviation bands.

### Reason
Menstrual cycle distributions and prediction errors exhibit significant non-Gaussianity and right-skewness. Parametric intervals ($\hat{y} \pm 1.96 \cdot \hat{\sigma}$) assume symmetry and Gaussian tails, leading to invalid coverage and arbitrary negative boundaries. Conformal prediction provides a distribution-free framework with finite-sample marginal coverage guarantees under its exchangeability assumptions. By nesting calibration inside an inner 5-fold GroupKFold on each outer training partition, calibration quantiles are obtained without leaking information from unseen outer validation participants.

### Tradeoff
The current interval construction is symmetric around the 04B-A point prediction, so it applies the same half-width in both directions. The observed concentration of misses on the upper side (52 of 72 misses at 95%, or 72.2%) indicates that asymmetric uncertainty may be worth investigating in future work.

---

### Decision
Select **Maturity-Conditional Conformal Calibration (05B)** as the current candidate uncertainty architecture for LUNA, with a conservative project-defined minimum calibration sample threshold ($m_t < 100$).

### Reason
05B is the current candidate uncertainty architecture for LUNA because maturity-conditional calibration produced different interval widths across tracking regimes while maintaining close-to-nominal aggregate coverage in this evaluation. This is an empirical modeling choice based on the current cohort and validation results, not evidence that maturity is universally the optimal conditioning variable. Because all outer training partitions contained $>100$ observations per maturity tier, calibration was statistically stable and triggered zero fallbacks.

### Tradeoff
Cold-start observations receive a wider prediction interval ($\sim 11.7\text{ days}$), reflecting limited individual tracking history, while mature-cycle observations (1,082 of 1,490 cycles across 118 participants) receive a sharper interval ($\sim 9.0\text{ days}$).

---

### Reason
05C is deferred because the current conformal approach already provides a simple, model-agnostic uncertainty layer around the selected 04B-A point predictor, and the project currently lacks evidence that an additional quantile-regression model would provide sufficient practical benefit to justify the added complexity.

---

## Experiment 06: Physiological Phase Duration & Ovulation Estimation

### Decision
Select **Estimated Day of Ovulation (`target_next_ovulation_day`)** as the primary physiological modeling target, and formally **defer fertile-window prediction**.

### Reason
Audit of the Marquette dataset showed that monitor-derived estimated ovulation day ($EDO$) is documented for 91.1% of cycles ($N=1,358$), with 132 cycles lacking a recorded LH peak and excluded from the ovulation target. In contrast, the available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target. Creating synthetic fertile-window labels from estimated ovulation would introduce circular evaluation without clinical ground truth.

### Tradeoff
LUNA directly models the day of estimated ovulation, but does not claim to deliver a certified contraceptive fertile window, identify safe/unsafe days, or predict pregnancy probability.

---

### Decision
Retain **Participant Historical Mean Ovulation Day** as the primary ovulation estimator; do not adopt Ridge or LightGBM for production ovulation forecasting.

### Reason
On canonical 5-fold GroupKFold validation ($N=1,358$ ovulatory cycles across 144 participants), Participant Historical Mean achieved an OOF MAE of **1.8665 days** ($R^2 = 0.4539$). Neither Ridge Regression ($\text{MAE} = 1.9068\text{ days}$) nor LightGBM ($\text{MAE} = 1.8668\text{ days}$) outperformed this personalized baseline. Once participants had accumulated at least two ovulatory cycles, the participant historical mean had lower MAE than LightGBM in each reported maturity group. Multi-feature tabular complexity adds latency and operational risk without improving forecast precision on mature cycles.

### Tradeoff
The system relies on personal tracking history rather than demographic or cross-sectional covariates. In cold-start ($t=1$), LightGBM showed a modest improvement over the participant historical mean, primarily relying on existing longitudinal summaries rather than demographic variables.

---

### Methodology Correction Audit
* Numerical outputs unchanged; no models retrained; no experiments rerun.
* Corrected wording on missing LH peaks, fertile window deferral reason, and mature tracking performance.
* Reaffirmed Experiment 06 decisions: Participant Historical Mean retained as primary baseline; ML models rejected; fertile window deferred.

---

## Experiment 07: Conformal Uncertainty for Ovulation Timing

### Decision
Adopt **Nested Group-Aware Split Conformal Prediction** around the Participant Historical Mean ovulation-day baseline rather than parametric standard deviation bands.

### Reason
Ovulation day prediction errors exhibit positive skewness and non-Gaussian tails. Conformal calibration provides distribution-free, finite-sample marginal coverage guarantees under its exchangeability assumptions, completely isolating outer validation participants via inner 5-fold GroupKFold. Both Global (07A) and Maturity-Conditional (07B) conformal calibration achieve near-exact empirical coverage on held-out participants ($90.13\%$ and $90.28\%$ respectively).

### Tradeoff
Conformal calibration guarantees marginal coverage over the evaluation framework, not conditional coverage for every individual cycle or subgroup. Later ovulation timing ($\ge 18$ days) experiences lower empirical coverage ($80.38\%$), which motivates future asymmetric calibration.

---

### Decision
Select **Maturity-Conditional Conformal Calibration (07B)** as the candidate uncertainty architecture for ovulation timing, with deterministic global fallback for strata with $m < 100$.

### Reason
Maturity conditioning sharpens the 90% prediction interval on mature users ($t \ge 4$, representing 72.6% of the cohort) by 0.60 days (from 8.31 days to 7.71 days) while preserving exact nominal empirical coverage (90.16%). For cold-start users ($t=1$), it appropriately expands interval width to 11.62 days, capturing 93.23% coverage.

### Tradeoff
Interval widths differ by tracking tier, requiring users with minimal history to accept wider uncertainty bounds until personal cycles are logged.

---

## Experiment 08: Asymmetric Conformal Calibration & Phase-Coherence Analysis

### Decision
Classify **Global Asymmetric Conformal Calibration (08B)** as **PARTIAL: Candidate for Right-Tail Mitigation**, rather than an unconditional replacement for 07B.

### Reason
Decoupling lower and upper calibration quantiles ($q_{\text{low}} \approx 4.08\text{d}, q_{\text{high}} \approx 4.58\text{d}$ at 90%) reduced the observed number of upper-side misses in the Later EDO bin from 58 to 50, partially reducing Later EDO under-coverage (81.45% to 83.06%) with only +0.46 days of width expansion (8.65d vs. 8.19d). However, Later EDO coverage remains below nominal 90% (under-coverage gap of -6.94%). Furthermore, global asymmetry narrows cold-start ($t=1$) intervals relative to 07B, reducing $t=1$ coverage. It is retained as a specialized candidate for right-tail mitigation, not an unconditional upgrade.

### Tradeoff
Users receive slightly wider intervals (+0.46 days on average) to accommodate later estimated ovulation timing, but right-tail under-coverage is partially reduced rather than eliminated.

---

### Decision
**REJECT Maturity-Conditional Asymmetric Conformal (08C)**.

### Reason
Directional subgroup sample sizes were insufficient for early maturity strata ($m_{\text{sub, dir}} < 100$), triggering deterministic fallback to global quantiles. The experiment did not provide sufficient subgroup data to reliably estimate maturity-specific directional calibration for early tracking tiers. In the mature stratum ($t \ge 4$), the calibration produced narrower intervals (8.01 days), but this reduction in width was accompanied by lower Later EDO coverage (80.38% with 58 upper misses). Overall performance is worse than 08B.

### Tradeoff
None; 08C is strictly dominated by 08B and 07B.

---

### Decision
Prohibit treating independently calibrated cycle-length (05B) and ovulation (07B/08) intervals as a valid joint prediction interval; recommend evaluating **Joint Conformal Calibration** in future work.

### Reason
Diagnostic evaluation showed that 4.27% of cycles under symmetric intervals and 2.95% under asymmetric intervals produce mathematical inconsistencies ($\text{CycleLength}_{\text{lower}} \le \text{EDO}_{\text{upper}}$) under the dataset's day-count identity, implying negative luteal duration (reaching -6.63 days). Furthermore, empirical simultaneous coverage under the participant-grouped outer validation framework was 87.04%. Independently calibrated marginal intervals do not automatically guarantee joint phase coherence.

### Tradeoff
Phase predictions must be communicated as separate marginal estimates with clear disclaimers, rather than presented as a coherent multi-phase timeline, until a joint calibration model is evaluated.

---

## Experiment 09: Joint Conformal Phase Calibration

### Decision
Classify **Max-Normalized Joint Conformal Prediction Region (09B)** as **PARTIAL: Joint Conformal Candidate**.

### Reason
The max-normalized joint conformity construction achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort, improving empirical simultaneous coverage from 87.04% under the independent marginal control by **+2.87 percentage points**. Outer fold stability is strong ($89.87\% \pm 3.46\%$).
However, because the 09B region is an axis-aligned rectangle, its lower-cycle/upper-EDO corner can imply a smaller luteal duration than the point predictions, resulting in non-positive minimum implied luteal durations ($L_{\min} \le 0$) in 4.57% of evaluated cycles at 90% nominal and 50.88% at 95% nominal.

### Tradeoff
The joint construction increased mean rectangular prediction-region area by approximately 29.6% relative to the independent marginal control (from 80.10 $d^2$ to 103.80 $d^2$), and the rectangular geometry leaves corner phase incoherence unresolved.

---

### Decision
Classify **Coherence-Constrained Joint Region (09C)** as a **PARTIAL / DIAGNOSTIC: Coherence-Constrained Variant**.

### Reason
09C is an empirically evaluated geometric modification of 09B that intersects the rectangular region with the dataset's day-count phase constraint $c - e \ge 1.0$. It removes the non-coherent portion of the prediction region satisfying $c - e < 1$, resulting in zero evaluated prediction regions with $L_{\min} \le 0$. Crucially, in this evaluated cohort, empirical simultaneous coverage remained unchanged at 89.91% because all evaluated ovulatory cycles satisfied $y_c - y_e \ge 4.0$ days $\ge 1.0$.

### Tradeoff
09C is an empirical geometric post-processing modification, not an independently established formal conformal method. The region is no longer a simple axis-aligned rectangle (it becomes a truncated polygon). Furthermore, near-nominal aggregate simultaneous coverage does not imply near-nominal subgroup conditional coverage: substantial empirical under-coverage remained in cold-start cycles ($t=1$: 77.44%), Later EDO ($\ge 18$d: 80.65%), and long cycles ($\ge 33$d: 64.76%).

---

## Experiment 10: Calibration Stress Testing and Error Stratification

*Methodological Note: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics.*

### Decision
Classify **Mature Tracking ($t \ge 4$) and Typical Strata (Cycles $26-32$d, EDO $15-17$d)** as **PASS**.

### Reason
For users with established histories ($t \ge 4$, representing 72.6% of the cohort), point errors are minimal (Cycle MAE = 2.00d, EDO MAE = 1.76d) and empirical coverage is robustly calibrated (Cycle marginal = 91.08%, EDO marginal = 90.16%, Joint simultaneous = 91.68%). For typical cycle lengths ($26-32$d, 73.2% of cohort), point MAE drops to 1.51d and joint simultaneous coverage reaches 94.77%.

### Tradeoff
The observed high performance on typical cycles is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers, while atypical cycles deviate from these centers.

---

### Decision
Classify **Short Cycles (<26d)** as **WATCH**.

### Reason
Short cycles exhibit elevated error (MAE = 2.90d) and 100.00% directional over-prediction bias (mean signed error = +2.90d). However, empirical coverage remains near-nominal (Cycle marginal = 89.61%, Joint simultaneous = 92.86%) because conformal interval widths (9.76d) are wide enough to absorb the directional shift.

### Tradeoff
Users with short cycles receive predictions that systematically lag actual cycle completions, though interval coverage remains nominally adequate.

---

### Decision
Classify **Long Cycles ($\ge 33$d), Delayed Ovulation ($\ge 18$d), and Cold-Start Joint Calibration ($t=1$)** as **LIMITATION**.

### Reason
Severe conditional undercoverage is empirically demonstrated:
1. Long cycles ($\ge 33$d, N=210): Cycle marginal coverage drops to 68.10% (-21.90% gap), joint simultaneous coverage drops to 64.76% (-25.24% gap), with 92.86% under-prediction bias (-4.05d mean signed error) and elevated MAE (4.19d).
2. Later EDO ($\ge 18$d, N=372): EDO marginal coverage drops to 81.45% (-8.55% gap), joint simultaneous coverage drops to 80.65% (-9.35% gap), with 65.32% under-prediction bias (-1.41d mean signed error) and elevated MAE (2.53d).
3. Cold-Start Joint ($t=1$, N=133): Global joint 09B/09C coverage drops to 77.44% (-12.56% gap), with Cycle MAE = 2.53d and EDO MAE = 2.46d.
4. Width-Error Uncoupling: Conformal intervals have virtually zero correlation with absolute error (Cycle $r = 0.0127$, EDO $r = 0.0866$, Joint area $r = -0.0635$), meaning static intervals cannot adjust dynamically for difficult cycles.

### Tradeoff
The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles. Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO. Furthermore, the reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees.

> **Experiment 11 has NOT been started.**






