# LUNA Interview Notes

**Purpose**: Document key technical decisions and methodology in interview-ready language.  
**Project**: LUNA – Menstrual Cycle Prediction Application  

---

## Data Preprocessing

### Why was preprocessing done before any modeling?

Raw datasets contain noise, inconsistencies, and structures that don't map directly to ML-ready features. For LUNA, the raw Marquette dataset stores cycle observations per row but doesn't directly encode the prediction target ("what will the next cycle length be?"). Preprocessing was needed to:

1. **Create the prediction target** by aligning each row's features with the *next* cycle's length.
2. **Engineer historical features** (rolling means, lags) that capture individual cycle patterns.
3. **Handle missing demographics** by forward-filling baseline intake data.
4. **Remove duplicate and invalid entries** (e.g., duplicate cycle records, weight = 0).

Every decision was documented so we could trace exactly how the raw data became the training data.

---

## Feature Naming Convention

### Why are features named `prev_*` when they actually refer to the current cycle?

This is a naming convention issue, not a leakage issue. In our dataset, each row represents a prediction point at the end of cycle $t$. The feature `prev_cycle_length` contains $LOC_t$ (the cycle that just completed), and the target is $LOC_{t+1}$ (the next cycle). The "prev" prefix was chosen from the perspective of the *target* — it's the cycle previous to the one being predicted. This naming was verified during the methodology review to confirm that no feature contains information from the target cycle.

---

## Baseline Experiment

### Why was a baseline experiment necessary before training ML models?

A baseline establishes the minimum performance that a trivial, zero-complexity approach achieves. Without baselines, we have no way to judge whether an ML model is actually learning useful patterns or just overfitting noise. If a random forest achieves MAE = 2.5 days, we need to know whether a simple historical average already achieves 2.2 days — because then the ML model is barely better and may not justify its complexity.

In ML interviews, this is sometimes called the "naïve benchmark" or "sanity check." It prevents the common mistake of reporting ML accuracy without context.

### Why was the previous-cycle baseline (naive persistence) included?

Naive persistence ($\hat{y}_{t+1} = LOC_t$) is the standard baseline in time-series forecasting. It tests whether the most recent observation is a good predictor of the next one. For menstrual cycles, this baseline checks whether cycles are locally stable — whether "last month's cycle length" is a good prediction for "next month's."

Our results showed that naive persistence (MAE = 2.794) is actually **worse** than the participant's historical mean (MAE = 2.212). This tells us that cycles fluctuate around a personal average rather than staying close to the most recent value. This insight directly informs model design: the model should learn individual baselines, not just recent trends.

### Why was the participant historical mean included?

The participant historical mean represents the simplest possible personalized model: "this person's average cycle length so far." It's the strongest non-ML baseline (MAE = 2.212) because it captures the between-subject variance that dominates this dataset (ICC = 0.523). Any ML model that doesn't beat 2.2 days is not worth deploying.

### Why is the population mean calculated inside each fold?

If we calculate the population mean using the entire dataset (including the validation fold), the baseline unfairly uses information it shouldn't have — the average target value of the data it's being evaluated on. This is a form of data leakage. By computing the mean exclusively from each fold's training targets, we ensure the baseline is evaluated honestly, just like an ML model would be.

### Why does baseline performance matter before ML?

Baseline performance sets expectations and prevents overfitting to complexity. In our case:

- The historical mean achieves MAE ≈ 2.2 days.
- This means any ML model must demonstrably improve beyond 2.2 days to add value.
- A realistic improvement target might be 1.7–1.9 days MAE, not 0 days.

Without this benchmark, we might train a gradient boosted tree that achieves 2.15 days and mistakenly celebrate it as a success, when it's only 0.05 days better than a simple average.

### How would you explain MAE in an interview?

"MAE stands for Mean Absolute Error. For our problem, it tells us: on average, how many days off is our prediction from the actual next cycle length? An MAE of 2.2 days means that if a person's next cycle is 28 days, our prediction would typically be between 25.8 and 30.2 days. It's the most intuitive metric for this problem because it's directly interpretable in the same units as the prediction — days."

### Why is a complex ML model not automatically better?

Three reasons:

1. **Overfitting**: With only 148 independent participants, complex models (deep neural networks, large ensembles) can memorize training patterns that don't generalize to new users.
2. **Signal ceiling**: If the underlying process exhibits substantial cycle-to-cycle variation around a personal mean, complex point-prediction models can easily overfit to random fluctuations.
3. **Diminishing returns**: Without real-time biomarkers (e.g., continuous temperature or daily hormone tracking), point prediction from static cycle counts and demographics offers limited incremental signal.

### What would constitute a meaningful improvement over the baseline?

A defensible improvement over the baseline should be:
- **Consistent across cross-validation folds**: Observable across validation folds rather than driven by a single outlier partition.
- **Practically meaningful**: A reduction in prediction error that justifies added complexity and operational overhead.
- **Reliable across maturity groups**: Improvement should hold across cold-start ($t=1$), early history ($t=2\text{–}3$), and mature history ($t\ge 4$) cohorts rather than sacrificing one cohort to fit another.

An improvement of 0.05 days is modest and should be weighed carefully against model complexity.

---

## Validation Strategy

### Why GroupKFold instead of standard KFold?

In our dataset, each participant contributes multiple cycle observations. Standard KFold would randomly assign rows to folds, meaning the same participant's cycles could appear in both training and validation. The model could then memorize participant-specific patterns (e.g., "this person always has 28-day cycles") and appear to generalize, when in reality it's just recognizing participants it already saw. GroupKFold guarantees that all of a participant's data is in either training OR validation, never both. This tests true generalization to **unseen users**.

### Why 5 folds?

With 148 participants, 5 folds gives approximately 30 participants per validation fold. This provides a reasonable balance between:
- Having enough training data (~118 participants) for the model to learn.
- Having enough validation data (~30 participants) for stable metric estimates.

Fewer folds (e.g., 3) would leave only ~50 participants in training. More folds (e.g., 10) would leave only ~15 participants in validation, making metrics very noisy.

---

## Experiment 01: Ridge Regression

### Why Ridge as the first ML model?

Ridge regression was selected as the first ML model because it provides a simple, interpretable, regularized linear benchmark. It allows us to test whether combining the engineered historical autoregressive features, physiological markers, and demographic variables contains predictive signal beyond the personalized historical-mean baseline before introducing more complex nonlinear models. In applied machine learning, starting with a regularized linear model verifies that the problem cannot be solved simply and establishes a defensible lower bound on model complexity.

### Why is feature scaling (StandardScaler) essential for Ridge?

Ridge regression minimizes the sum of squared errors plus an $L_2$ regularization penalty:

$$\min_{\beta} \|y - X\beta\|_2^2 + \alpha \|\beta\|_2^2$$

Because the penalty term sums the squared coefficients $\sum \beta_j^2$ with a uniform weight $\alpha$, it penalizes all coefficients equally. If features are on different scales — for example, `prev_total_menses_score` ranging from 0 to 50 while `prev_unusual_bleeding` is binary 0 or 1 — the unscaled model penalizes large-scale features disproportionately less than small-scale features. `StandardScaler` centers each feature to zero mean and unit variance, ensuring that regularization treats all predictors equally regardless of their natural measurement units.

### Why is sklearn Pipeline mandatory to prevent leakage?

If feature scaling or missing-value imputation is performed globally on the entire dataset prior to cross-validation, information from the validation fold leaks into the training process. For example:
- Global `SimpleImputer` uses validation targets/features to calculate medians.
- Global `StandardScaler` calculates mean and standard deviation across all observations, allowing validation-fold distribution parameters to influence training-fold features.

By wrapping `SimpleImputer`, `StandardScaler`, `OneHotEncoder`, and `Ridge` inside an `sklearn.pipeline.Pipeline`, the preprocessing parameters are fitted **strictly on the training fold** during `pipeline.fit(X_train, y_train)` and merely applied via `pipeline.predict(X_val)` on validation data. This ensures 100% leakage-safe cross-validation.

### Why use the exact same folds across experiments?

To determine whether an ML model is genuinely better than a baseline, the evaluation must be an exact apples-to-apples comparison on identical test instances. If we regenerate cross-validation splits for each experiment:
- One model might get a slightly "easier" set of validation participants by chance.
- Metric differences might reflect split variance ($\text{std} \approx 0.24$ days) rather than true model superiority.

Reusing the canonical fold assignments from `experiments/baseline_oof_predictions.csv` guarantees that every single row receives predictions from models trained on the exact same subsets of participants.

### Why not tune hyperparameters (like alpha) yet?

The goal of Experiment 01 is not to maximize a score through hyperparameter search, but to establish a clean, default regularized linear baseline ($\alpha = 1.0$). Hyperparameter tuning on a small dataset (148 participants) adds degrees of freedom and risks tuning to cross-validation noise. By fixing $\alpha = 1.0$, we obtain an honest assessment of linear capability before spending complexity budgets on tuning.

### What did the Ridge experiment teach us about menstrual cycle prediction?

The results delivered a profound, counter-intuitive insight:
1. **On mature cycles ($t \ge 4$)**: The simple personal average ($\text{MAE} = 2.090$) beats Ridge ($\text{MAE} = 2.204$). Adding linear combinations of 29 features to a mature history merely adds regularized noise.
2. **On cold-start cycles ($t = 1$)**: When the user has no history, Ridge substantially beats the baseline ($\text{MAE} = 2.609$ vs $2.791$, an improvement of **+0.182 days**).

In an interview, this demonstrates maturity: rather than blindly claiming "ML is better," we show that ML solves the cold-start problem, whereas simple personal tracking suffices for mature users.

---

## Experiment 02: Controlled LightGBM Regression

### Why LightGBM after Ridge?

Ridge regression assumes a linear, additive relationship between predictors and the target ($\hat{y} = \beta_0 + \sum \beta_j X_j$). LightGBM was introduced to test whether nonlinear relationships and feature interactions provide additional predictive signal beyond what a linear model can extract. In particular, menstrual cycle physiology exhibits strong non-linearities:
- Anovulatory cycles cause abrupt cycle prolongation rather than continuous linear shifts.
- The predictive utility of baseline demographics is high at cold start ($t=1$) but drops toward zero as personal history accumulates ($t \ge 4$). Decision trees can naturally partition on `cycle_history_count` to change decision rules depending on data maturity.

### Why no hyperparameter tuning yet?

The first LightGBM experiment was intentionally controlled with conservative, fixed hyperparameters (`n_estimators=200`, `learning_rate=0.05`, `num_leaves=15`, `max_depth=4`, `min_child_samples=20`) to separate **model-family evaluation** from **hyperparameter optimization**. If we tune hyperparameters simultaneously, we cannot tell whether an improvement stems from the gradient boosting algorithm or from fitting to validation noise. Establishing a fixed benchmark first ensures rigorous scientific comparison.

### Why reuse the exact same folds?

Reusing the official 5-fold `GroupKFold` assignments from `experiments/baseline_oof_predictions.csv` ensures that LightGBM is evaluated on the exact same participant splits as the baselines and Ridge. Because fold-to-fold MAE variance in this dataset is substantial ($\pm 0.19$ to $\pm 0.28$ days), regenerating random splits would introduce split variance that could easily mask or mimic genuine model improvements.

### Why no imputation for numerical NaNs in LightGBM?

LightGBM natively handles missing values in numerical features. During split finding, it evaluates the loss of placing all missing values into the left child vs. the right child, choosing whichever direction minimizes training objective loss. This is superior to static mean or median imputation because:
1. It avoids distorting empirical feature distributions.
2. It treats structural missingness (e.g., lag features being `NaN` because a user is in cycle 1) as an informative signal rather than artificially assigning the median cycle length of mature users.

### Why is feature importance NOT biological causality?

Tree feature importance (such as LightGBM's split gain) measures how much a feature contributed to reducing the squared error objective across the specific splits in the fitted ensemble. In our experiment, `rolling_mean_cycle_length` accounted for over 50% of the total gain (64,721 vs. 4,409 for second place). While this reflects strong **predictive utility**, it does not imply biological causation:
1. Menstrual cycle length is caused by ovarian follicle maturation, pituitary gonadotropin pulses (FSH/LH), and corpus luteum lifespan — not by an arithmetic rolling average.
2. The rolling mean is an autoregressive aggregator of past cycle durations that serves as an effective statistical proxy for a participant's personal mean cycle length.
3. Correlated physiological markers (such as ovulation day) may receive lower gain simply because the tree already split on the rolling mean higher in the branch. In an interview, confusing feature importance with physiological causation is an immediate red flag.

---

## Experiment 03: Prospective Hybrid Cycle Predictor

### Why build a hybrid architecture instead of tuning LightGBM or adding another model family?

In applied machine learning, junior engineers often assume that when a model fails to beat a baseline, the solution is hyperparameter optimization, neural networks, or stacking ensembles. 

Our error analysis revealed a structural domain phenomenon rather than a model capacity issue:
1. **At cold start ($t=1$, no personal history)**: Population models (Ridge, LightGBM) easily beat the naive baseline ($\text{MAE} = 2.609$ vs. $2.791$, saving $\sim 0.18$ days) because demographic priors and study features contain useful cross-sectional signal.
2. **At mature stages ($t \ge 4$)**: The user's personal historical mean ($\text{MAE} = 2.090$) beats every complex model (Ridge $\text{MAE} = 2.204$, LightGBM $\text{MAE} = 2.173$). Fitting complex algorithms on mature cycles actually hurts performance by fitting to cycle-to-cycle biological noise.

Instead of trying to force a single monolithic model to straddle both regimes, a maturity-gated hybrid architecture routes each prediction to the optimal paradigm: Ridge for cold start, and the empirical personal average once history is established. This is a pragmatic, production-grade architectural decision.

### How does the hybrid architecture work in production?

The inference routing is simple, deterministic, and interpretable:
- When a user logs their first completed cycle ($t=1$, `cycle_history_count == 1`), LUNA triggers the **Ridge regression pipeline** using user demographics, reproductive history, and initial cycle features.
- When a user logs subsequent cycles ($t \ge 2$, `cycle_history_count >= 2`), LUNA routes predictions to the **Participant Historical Mean** (`rolling_mean_cycle_length`).

There is no ensemble overhead, no latency penalty, and zero risk of cross-sectional ML drift corrupting long-term user forecasts.

### Why did the 95% bootstrap confidence interval span zero, and why is reporting that an asset?

The mean paired MAE improvement across all 1,490 cycles is $+0.0181$ days ($\sim 26$ minutes). Our 95% bootstrap confidence interval (10,000 resamples, fixed seed 42) yielded:

$$[-0.0088, +0.0454] \text{ days}$$

Because the interval spans zero, we cannot claim a statistically significant improvement across the entire population. In an interview, communicating this demonstrates exceptional technical integrity:
1. **Honesty over hype**: We don't artificially claim victory by cherry-picking a metric or running uncorrected p-tests on non-i.i.d. panel data.
2. **Structural transparency**: The interval spans zero because for 90.1% of the observations ($t \ge 2$), the paired error difference is identically 0.000. All $+0.182$ days of improvement are concentrated in the 148 cold-start cycles.
3. **Engineering reality**: The hybrid model is strictly better or equal to the baseline on an individual-cycle basis. There is zero degradation for mature users, and a noticeable $\sim 4.4$-hour improvement for first-time users.

### Why didn't we route $t=2$ or $t=3$ to Ridge or blend them?

Empirical data: At $t=2$, Participant Historical Mean achieves an MAE of 2.258 days, whereas Ridge achieves 2.282 days and LightGBM achieves 2.341 days. Even a single prior cycle's observed duration anchors the personal baseline more reliably than 29 cross-sectional features. Blending Ridge with the historical mean at $t=2$ or $t=3$ would dilute this individualized signal with population-level regression noise.

---

## Pre-Experiment 04A Diagnostic: Cold-Start Improvement Deconstruction

### What is the difference between an observational artifact and true predictive signal?

In early experiments, Ridge appeared to beat the baseline at cold start ($t=1$) by **0.1819 days**, leading to a natural hypothesis: "Demographic and intake variables (age, BMI, pregnancies) help predict cycle length when the user has no history."

Before committing to build a demographic-optimized model (Experiment 04A), we ran a counterfactual prediction ablation. We broke Ridge's prediction at $t=1$ into components:
1. **Shrinkage on Cycle 1 + Intercept**: +0.1759 days (**96.7%** of the improvement in MAE).
2. **Demographics / Intake Features**: +0.0060 days (**3.3%** of the improvement in MAE).

The improvement had almost nothing to do with demographics! At $t=1$, the baseline model uses "Cycle-1 persistence" ($\hat{y}_2 = y_1$). When a user has an unusually long or short first cycle (e.g. 48 days), persistence makes a massive error. Ridge won simply because $L_2$ regularization shrinks the prediction toward the population mean (~29 days), smoothing out biological outliers.

In an interview, this demonstrates deep diagnostic maturity: instead of blindly building complex models on an erroneous assumption, we performed an ablation that prevented a costly engineering mistake.

### Why does an intake-only model perform worse than the population mean?

When we tested a counterfactual model using *only* intake features (removing Cycle 1 features), its MAE was **2.9618 days**—which is worse than simply predicting the training population mean (**2.9360 days**). 

Why? Because with only 148 participants and ~15% missingness:
- Continuous demographic correlations with cycle length are weak ($|r| \le 0.20$).
- One-hot encoding creates sparse categorical levels ($n=1$ or $n=2$).
- Ridge coefficients for sparse levels overfit to validation folds, adding variance to the prediction that exceeds any subtle demographic set-point signal.

---

## Experiments 04A & 04B: Adaptive Shrinkage Predictor

### Why did LUNA move from Ridge / LightGBM to mathematical shrinkage?

"We initially tested Ridge and LightGBM against a participant historical-mean baseline. Neither improved the overall MAE. A cold-start diagnostic showed that Ridge's useful behavior mainly came from shrinking extreme first-cycle values toward the population mean, not from demographic variables. So instead of adding more complex models, we explicitly modeled that shrinkage. The history-adaptive estimator uses more personal history as it becomes available and gradually reduces the population anchor. It currently gives our best observed OOF performance (MAE = 2.1660 days, $R^2 = 0.3790$)."

### How do you explain the parameter $k = 0.94$ in an interview?

"The weighting formula $w(n) = \frac{n}{n + k}$ is motivated by an empirical-Bayes-style structure for a Gaussian random-effects model where trust scales with sample size relative to variance ratios ($k \sim \sigma^2 / \tau^2$).

When estimated on each training fold, $k$ stably converged to $\approx 0.94$:
- At **Cycle 1 ($n=1$)**, $w = 1 / (1 + 0.94) \approx 0.52$. We trust the observed first cycle by ~52% and pull it ~48% toward the training population mean. This dampens large prediction errors when Cycle 1 happens to be an extreme outlier.
- At **Cycle 2 ($n=2$)**, $w = 2 / 2.94 \approx 0.68$.
- At **Cycle 10 ($n=10$)**, $w = 10 / 10.94 \approx 0.91$. We place 91% weight on the participant's expanding historical mean.

This provides an interpretable, continuous transition from population prior to personalized individual tracking."

### Why didn't you use XGBoost or neural networks?

"They were considered, but under the current dataset and validation design, LightGBM already failed to improve upon the strong personalized historical-mean baseline. We therefore chose not to add model complexity without evidence of additional value. Point cycle-length model expansion is stopped under the current project methodology because the tested black-box models did not provide sufficient improvement over the personalized baseline, while explicit adaptive shrinkage provided a simpler and better-performing formulation. The next modeling priority is uncertainty estimation (calibrated prediction intervals) rather than collecting more point-prediction algorithms."

---

## Experiment 05: Calibrated Prediction Intervals (Conformal Uncertainty)

### Why conformal prediction?

"The point estimate alone doesn't tell us how uncertain the prediction is. Conformal prediction lets us build prediction intervals from out-of-fold prediction errors without requiring us to assume a particular residual distribution."

### Does conformal guarantee 90% for every user?

"No. The standard guarantee concerns marginal coverage under the relevant exchangeability assumptions. Our dataset is longitudinal, so we evaluated participant-held-out folds and treat the observed coverage as empirical validation rather than an unconditional guarantee for every individual."

### Why maturity-conditional calibration?

"We observed that prediction uncertainty differs depending on how much cycle history is available. Conditioning calibration on maturity lets the interval width respond to that difference. We still evaluate the conditional approach empirically rather than assuming that it must be better."

### Why not just use ± standard deviation?

"A standard-deviation band relies more heavily on assumptions about the error distribution and doesn't directly target predictive coverage. Conformal calibration instead uses observed out-of-fold prediction errors to construct the interval."

### How did you prevent target leakage during conformal calibration?

"If you calculate conformity scores on the entire dataset or on the outer validation fold, your intervals are overly optimistic and leak validation information. Instead, we used a **Nested Group-Aware Split Conformal** design. Within each outer training split (~118 participants), we ran an inner 5-fold GroupKFold by `ClientID` to generate genuine out-of-fold conformity scores ($s_i = |y_i - \hat{y}_i|$). The finite-sample conformal quantile was derived strictly from these inner scores. The held-out outer validation participants were evaluated exclusively on intervals constructed with this pre-computed quantile."

### How do you communicate this prediction interval to a product user?

"We frame it strictly as a statistical uncertainty range, never as a clinical diagnosis, fertile-window guarantee, or contraceptive window:
> *'Estimated next cycle: 29 days. Model uncertainty range (90% interval): 24–33 days.'*
> *'The model's historical validation suggests that intervals at this level contain the actual next cycle for approximately 90% of evaluated observations.'*
We explicitly clarify that this reflects model predictive variability and must not be used as natural contraception, pregnancy prediction, or diagnostic confirmation."

---

## Experiment 06: Physiological Phase Duration & Ovulation Estimation

### How does ovulation timing prediction differ from total cycle length prediction?

"Total cycle length is the sum of the follicular phase and the luteal phase. In this cohort, EDO showed substantially greater observed variance ($12.19\text{ days}^2$) than LLUTEAL ($7.16\text{ days}^2$). Because cycle length is the sum of these components, ovulation timing variability appears to contribute substantially to observed variation in total cycle length. The 87.3% figure ($12.19 / 13.96$) is a descriptive variance ratio, not a causal decomposition. Luteal duration showed lower observed variability than EDO in this cohort ($13.31 \pm 2.68\text{ days}$)."

### Why didn't LightGBM or Ridge beat the Participant Historical Mean for ovulation day?

"Just like in cycle duration prediction, menstrual observations exhibit strong participant-level clustering. Participant historical averages provide a strong personalized baseline. Once participants had accumulated at least two ovulatory cycles, the participant historical mean had lower MAE than LightGBM in each reported maturity group. LightGBM's feature attribution was heavily dominated by `rolling_mean_ovulation_day`, showing that tabular ML essentially relied on existing longitudinal information rather than extracting new predictive signal from demographics."

### Why did you formally defer fertile window prediction?

"The available dataset does not provide an appropriate reference standard for constructing and validating a biological fertile-window target. The Marquette dataset records ClearBlue monitor readings (High and Peak days), but lacks daily serial transvaginal ultrasound to visually confirm follicular collapse. Deriving a synthetic fertile window from estimated ovulation would create circular labels without clinical ground truth. We chose scientific integrity over marketing an unverified feature."

### What safety guardrails apply to ovulation prediction in production?

"An MAE of 1.87 days means predictions are off by nearly 2 days on average. We strictly prohibit claiming 'This predicts ovulation exactly', identifying safe/unsafe days, or offering contraceptive advice. Ovulation timing can shift unexpectedly. The output must be framed strictly as an educational statistical estimate based on logged cycle data, not clinical guidance or natural family planning contraception."

### Methodology Correction Audit
* Numerical outputs unchanged; no models retrained; no experiments rerun.
* Corrected explanations on variance decomposition, luteal phase variation, and model feature attribution.
* Experiment 06 decisions reaffirmed: Participant Historical Mean retained; ML complexity rejected; fertile window deferred.

---

## Experiment 07: Conformal Uncertainty for Ovulation Timing

### Why did you add conformal prediction around the ovulation baseline instead of training more complex ML models?

"Experiment 06 showed that multi-feature gradient boosting and linear regression did not beat the participant's historical mean ovulation day. In menstrual health, giving users a single predicted integer day (e.g. 'You will ovulate on Day 16') creates dangerous false precision. Follicular timing varies naturally from cycle to cycle. Instead of chasing marginal point gains, the true engineering need was uncertainty quantification: providing an honest, calibrated prediction interval without assuming Gaussian error distributions."

### How did you prevent data leakage during conformal calibration for ovulation timing?

"We used the Nested Group-Aware Split Conformal methodology established in Experiment 05. The dataset has longitudinal observations grouped by participant. For each outer fold of our 5-fold GroupKFold, the outer validation participants were completely quarantined. Inside the outer training set, we ran an inner 5-fold GroupKFold by ClientID. Conformity scores ($s_i = |y_i - \hat{y}_i|$) were computed strictly out-of-fold from inner validation splits. The finite-sample conservative conformal quantile was calculated solely from these inner scores and applied to the outer validation fold."

### Does maturity conditioning help ovulation timing prediction intervals?

"Yes. In mature tracking ($t \ge 4$, which represents 72.6% of the ovulatory dataset), maturity conditioning sharpens the 90% prediction interval by 0.60 days (from 8.31 days down to 7.71 days) while achieving exactly 90.16% empirical coverage. For new users with only one completed cycle ($t=1$), the interval widens to 11.62 days, reflecting high initial uncertainty and achieving 93.23% coverage. Overall aggregate coverage remains calibrated at 90.28%."

### What did your tail and target-bin analysis reveal?

"Our target-bin evaluation showed that while early and typical ovulation timing achieve >93% coverage at the 90% level, later ovulation ($\ge 18$ days) drops to 80.38% coverage. Nearly 80% of all upper-side interval misses occur on these delayed cycles. Because pre-cycle models anchor on historical averages, unexpected follicular delays push actual ovulation past the upper bound. This diagnostic finding explicitly motivates asymmetric conformal calibration as a future research hypothesis."

### How do you communicate this prediction interval in a patient-facing or consumer app?

"We strictly avoid saying 'There is a 90% chance you will ovulate in this window.' Instead, we present it as an educational range based on historical model calibration:
> *Estimated ovulation timing: Day 16*  
> *Prediction range: Days 12–20*  
> *Disclaimer: Statistical estimate based on logged cycle history. This is not clinical ovulation detection, fertility guidance, contraceptive guidance, or a guarantee of pregnancy-related outcomes.*  
We explicitly prohibit using this range as natural family planning contraception or safe days."

---

## Experiment 08: Asymmetric Conformal Calibration & Phase-Coherence Analysis

### Why did you try asymmetric conformal prediction?

"In Experiment 07, our symmetric conformal intervals achieved nominal 90% coverage overall, but auditing conditional subgroups revealed substantial empirical under-coverage in the Later EDO subgroup ($\ge 18$ days, 80.4% coverage), with 79.7% of all upper-side prediction misses concentrated in those cycles. Because pre-cycle point predictors anchor on personal historical averages, later-occurring cycles generate positive residuals. Symmetric intervals impose identical margins on both sides ($\hat{y} \pm q$), leaving observed upper-tail under-coverage. We tested asymmetric conformal prediction to evaluate whether decoupling lower and upper conformity scores based on empirical directional residuals could alleviate this right-side under-coverage without inflating overall interval width."

### Why didn't you simply choose the method with the highest Later-EDO coverage?

"Selecting a model solely because it inflates coverage on a single difficult subgroup creates tradeoffs. An unconstrained upper bound can increase Later-EDO coverage simply by becoming excessively wide, which degrades interval precision for typical cycles and alters aggregate calibration. In our evaluation, Global Asymmetric (08B) moved Later EDO coverage from 81.5% to 83.1% and reduced Later upper misses from 58 to 50 with a 0.46-day width increase, but it still left a 6.9-percentage-point under-coverage gap. Furthermore, maturity-conditional asymmetry (08C) produced mature-stratum narrowing that lowered Later EDO coverage back to 80.4%. We classified 08B as PARTIAL: Candidate for Right-Tail Mitigation because engineering integrity requires acknowledging when an approach only partially resolves an empirical limitation."

### What did your phase-coherence diagnostic reveal when combining cycle-length and ovulation intervals?

"We evaluated the mathematical relationship $\text{Cycle Length} = \text{Estimated Ovulation Day} + \text{Luteal Duration}$ across our independently calibrated 90% prediction intervals. Because the models were trained and calibrated separately, the combined interval endpoints produced implied worst-case luteal durations $\text{Luteal}_{\min} = \text{CycleLength}_{\text{lower}} - \text{EDO}_{\text{upper}}$. In 4.27% of cycles, this lower bound was $\le 0$ days—reaching down to -6.63 days—which is mathematically inconsistent with a positive luteal duration under the dataset's day-count identity. Furthermore, empirical simultaneous coverage under the participant-grouped outer validation framework was 87.04%, demonstrating that independently calibrated marginal conformal intervals do not automatically guarantee joint phase coherence. This diagnostic motivates evaluating a dedicated joint calibration procedure in future work."

---

## Experiment 09: Joint Conformal Phase Calibration

### Why was Experiment 09 needed, and how does joint conformal prediction differ from marginal intervals?

"In Experiment 08, diagnostic evaluation showed that evaluating independent marginal 90% intervals simultaneously produced only 87.04% empirical simultaneous coverage on this cohort—an undercoverage gap of nearly 3 percentage points—and allowed negative implied luteal durations in 4.27% of cycles. In Experiment 09, rather than computing marginal quantiles independently or using naive probability products ($0.90 \times 0.90 = 0.81$), we constructed a genuinely joint conformity score $S = \max(r_c/s_c, r_e/s_e)$, where $r_c$ and $r_e$ are target residuals normalized by training-fold robust scales $s_c = \text{MAD}(r_c)$ and $s_e = \text{MAD}(r_e)$. A cycle is considered unusual if *either* target has a large standardized error. This induces an axis-aligned rectangular region $[\hat{y}_c \pm q s_c] \times [\hat{y}_e \pm q s_e]$ that achieved **89.91%** empirical simultaneous coverage at the 90% nominal level on the evaluated cohort."

### What was the efficiency cost of achieving joint simultaneous coverage?

"There is an efficiency trade-off: to cover both targets simultaneously at near-nominal rates, the marginal margins expand. Mean cycle width increased from 9.66 days to 10.91 days (+1.25 days), and mean EDO width increased from 8.19 days to 9.52 days (+1.33 days). Consequently, the mean rectangular prediction region area dilated from 80.10 $d^2$ to 103.80 $d^2$—an efficiency cost of approximately +29.6%."

### Did joint conformal prediction eliminate negative luteal bounds, and how did you resolve the rectangular geometry limitation?

"Because the 09B region is an axis-aligned rectangle, its lower-cycle/upper-EDO corner can imply a smaller luteal duration than the point predictions. In fact, $L_{\min} \le 0$ violations rose slightly from 4.27% to 4.57% at the 90% level, and reached 50.88% at the 95% level.  
To address this, we evaluated 09C: an empirical geometric modification intersecting the rectangular region with the dataset's day-count constraint $c - e \ge 1.0$. Because the actual observed luteal duration in our cohort is at least 4.0 days, removing the non-coherent triangular corner excluded zero true cycle outcomes. Empirical simultaneous coverage remained unchanged at **89.91%**, while evaluated prediction regions with $L_{\min} \le 0$ dropped to **0.00%** on this cohort."

### What are the remaining limitations of this joint approach?

"First, the joint region is conditioned globally across the cohort, leading to conditional undercoverage on difficult subgroups: cold-start cycles ($t=1$: 77.44%), long cycles ($\ge 33$d: 64.76%), and delayed ovulation ($\ge 18$d: 80.65%). Second, an axis-aligned rectangle is induced by max-normalization and is not an optimal minimum-volume confidence set; elliptical or directional formulations might offer tighter area bounds. Third, and most importantly, these statistical intervals must never be presented as clinical fertile windows or contraceptive guarantees."

---

## Experiment 10: Calibration Stress Testing and Error Stratification

### What did Experiment 10 reveal about the relationship between aggregate calibration and subgroup calibration?

"Experiment 10 characterized where the frozen LUNA prediction and uncertainty systems perform well and where they exhibit systematic degradation. It demonstrated that near-nominal aggregate calibration (90% marginal and simultaneous coverage) can conceal acute conditional miscoverage in tail subgroups. When stratified by cycle duration, long cycles ($\ge 33$ days, N=210) experienced a coverage drop to **64.76%** under joint prediction (-25.24 percentage points below nominal). When stratified by ovulation timing, delayed ovulation ($\ge 18$ days, N=372) covered at **80.65%** (-9.35 percentage points below nominal). An aggregate 90% metric reflects strong performance on typical cycles (94.77% joint coverage), which offsets the lower conditional coverage observed on tail cycles.

*Methodological Note*: The Experiment 10 cycle-length metrics are computed on the 1,358-cycle matched ovulatory cohort and therefore are not directly comparable to the canonical 1,490-observation Experiment 04B-A aggregate metrics."

### Why do point predictors exhibit systematic directional error on short vs. long cycles?

"The observed under-prediction of extended cycles and delayed ovulation is consistent with the mean-based predictors shrinking estimates toward historical or training-population centers:
- For short cycles (<26 days, N=154), **100.00% of predictions are over-predicted** with a mean signed error of +2.897 days.
- For long cycles ($\ge 33$ days, N=210), **92.86% of predictions are under-predicted** with a mean signed error of -4.051 days.
- For early ovulation ($\le 14$ days, N=539), **76.25% are over-predicted** (+1.232 days).
- For delayed ovulation ($\ge 18$ days, N=372), **65.32% are under-predicted** (-1.406 days).

This directional bias is an expected property of shrinkage and mean-based point estimators when predicting cycles that deviate from historical centers; it does not demonstrate a specific biological or pathological mechanism."

### Does conformal interval width expand when a cycle is more difficult or atypical?

"No. We conducted an explicit width-versus-error correlation analysis and found virtually zero linear correlation between interval width and absolute prediction error ($r = 0.0127$ for Cycle Length, $r = 0.0866$ for EDO, and $r = -0.0635$ for joint region area vs combined error). In the evaluated conformal calibration setup, interval widths are conditioned on participant tracking maturity tiers and training-partition residual quantiles, not on cycle-specific covariates. Within any maturity tier, the prediction interval is essentially static. It does not know in advance when an upcoming cycle will be unusually long, so it does not expand conditionally to absorb the larger error."

### What does this mean for real-world deployment in a cycle tracking app?

"The current static pre-cycle prediction architecture shows substantial conditional under-coverage for tail cycles.

Consequently:
1. **Consumer-Facing Uncertainty Communication**: Consumer-facing interfaces should avoid implying that the current uncertainty intervals provide reliable conditional coverage for atypical cycles, particularly long cycles and delayed EDO.
2. **Conformal Guarantee Boundary**: The reported conformal intervals were evaluated empirically for marginal coverage under the participant-grouped validation framework; these results do not establish individual or unconditional future-cycle coverage guarantees."

> **Experiment 11 has NOT been started.**







