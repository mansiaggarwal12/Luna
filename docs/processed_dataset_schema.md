# LUNA Processed Dataset Schema (`luna_ml_ready.csv`)

**File Path**: `data/processed/luna_ml_ready.csv`  
**Total Observations**: 1,490 rows  
**Total Columns**: 45 columns (44 features + 1 target)  
**Prediction Objective**: Next-Cycle Length Prediction (`target_next_cycle_length`)  

---

## 1. Identifiers & Indexing

### Column: `ClientID`
* **Type**: `str` / `object`
* **Raw or engineered**: Raw
* **Meaning**: Unique alphanumeric participant/subject identifier (e.g. `nfp8122`).
* **Used as feature or target**: Identifier / Grouping variable (used for cross-validation grouping or fixed-effects; not a direct numerical feature).
* **How it was created**: Directly extracted from raw SPSS variable `SUBCODE`.
* **Possible missing values**: 0 (0.0%). Every cycle record is linked to a participant.

---

### Column: `CycleNumber`
* **Type**: `float64`
* **Raw or engineered**: Raw
* **Meaning**: The longitudinal cycle order index for the specific participant ($1, 2, \dots, 44$).
* **Used as feature or target**: Longitudinal sequence tracker / Feature.
* **How it was created**: Directly extracted from raw SPSS variable `CYCLENUMBER`.
* **Possible missing values**: 0 (0.0%).

---

### Column: `cycle_history_count`
* **Type**: `int64`
* **Raw or engineered**: Engineered
* **Meaning**: The number of cycles observed for this participant up to and including the current cycle.
* **Used as feature or target**: Feature (informs the model of the maturity and sample size of the participant's historical data).
* **How it was created**: `df.groupby('ClientID').cumcount() + 1`
* **Possible missing values**: 0 (0.0%).

---

## 2. Historical Cycle Length Features (Backward-Looking)

### Column: `prev_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered (Lag 1)
* **Meaning**: The total duration in days of the most recently completed cycle (cycle $t$).
* **Used as feature or target**: Feature (primary autoregressive signal).
* **How it was created**: Shifted mapping of `LengthofCycle` at cycle $t$.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_cycle_length_lag2`
* **Type**: `float64`
* **Raw or engineered**: Engineered (Lag 2)
* **Meaning**: The total duration in days of cycle $t-1$.
* **Used as feature or target**: Feature (second-order autoregressive lag).
* **How it was created**: `df.groupby('ClientID')['LengthofCycle'].shift(1)`
* **Possible missing values**: 148 (9.9%). Legitimately missing only for the first observed cycle of each client where no $t-1$ cycle exists.

---

### Column: `prev_cycle_length_lag3`
* **Type**: `float64`
* **Raw or engineered**: Engineered (Lag 3)
* **Meaning**: The total duration in days of cycle $t-2$.
* **Used as feature or target**: Feature (third-order autoregressive lag).
* **How it was created**: `df.groupby('ClientID')['LengthofCycle'].shift(2)`
* **Possible missing values**: 282 (18.9%). Legitimately missing for cycles 1 and 2 of each client where no $t-2$ cycle exists.

---

### Column: `rolling_mean_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: The cumulative mean cycle length of all cycles observed for this participant up to cycle $t$.
* **Used as feature or target**: Feature (personalized biological setpoint / baseline).
* **How it was created**: Cumulative expanding mean: `df.groupby('ClientID')['LengthofCycle'].expanding().mean()`
* **Possible missing values**: 0 (0.0%).

---

### Column: `rolling_median_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: The cumulative median cycle length of all cycles observed for this participant up to cycle $t$.
* **Used as feature or target**: Feature (outlier-robust personalized baseline).
* **How it was created**: Cumulative expanding median: `df.groupby('ClientID')['LengthofCycle'].expanding().median()`
* **Possible missing values**: 0 (0.0%).

---

### Column: `rolling_std_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Standard deviation of cycle lengths observed for this participant up to cycle $t$.
* **Used as feature or target**: Feature (measure of individual cycle irregularity).
* **How it was created**: Cumulative expanding standard deviation: `df.groupby('ClientID')['LengthofCycle'].expanding().std()`
* **Possible missing values**: 148 (9.9%). Undefined ($N=1$) at cycle 1 because variance requires at least 2 observations.

---

### Column: `rolling_min_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Shortest cycle length observed for this participant up to cycle $t$.
* **Used as feature or target**: Feature (individual physiological floor).
* **How it was created**: Cumulative expanding minimum: `df.groupby('ClientID')['LengthofCycle'].expanding().min()`
* **Possible missing values**: 0 (0.0%).

---

### Column: `rolling_max_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Longest cycle length observed for this participant up to cycle $t$.
* **Used as feature or target**: Feature (individual physiological ceiling).
* **How it was created**: Cumulative expanding maximum: `df.groupby('ClientID')['LengthofCycle'].expanding().max()`
* **Possible missing values**: 0 (0.0%).

---

### Column: `cycle_length_range`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Difference in days between the participant's historical maximum and minimum cycle length.
* **Used as feature or target**: Feature (span of historical variability).
* **How it was created**: `rolling_max_cycle_length - rolling_min_cycle_length`
* **Possible missing values**: 0 (0.0%).

---

### Column: `cycle_length_variability`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Historical coefficient of variation (`std / mean`) of cycle length up to cycle $t$.
* **Used as feature or target**: Feature (normalized relative volatility metric).
* **How it was created**: `rolling_std_cycle_length / rolling_mean_cycle_length`
* **Possible missing values**: 148 (9.9%). Undefined on cycle 1 where standard deviation is undefined.

---

### Column: `recent_cycle_trend`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Deviation of the most recent cycle length from the participant's historical rolling mean.
* **Used as feature or target**: Feature (captures rebound/oscillation dynamics, e.g. whether the last cycle was unusually delayed).
* **How it was created**: `prev_cycle_length - rolling_mean_cycle_length`
* **Possible missing values**: 0 (0.0%).

---

## 3. Physiological Markers of Cycle $t$

### Column: `prev_menses_length`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Bleeding duration in days during cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `LengthofMenses` of cycle $t$.
* **Possible missing values**: 3 (0.2%).

---

### Column: `rolling_mean_menses_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Cumulative average menses duration for the participant up to cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Cumulative expanding mean of `LengthofMenses`.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_ovulation_day`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Day of the ClearBlue monitor LH peak / estimated ovulation in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `EstimatedDayofOvulation` of cycle $t$.
* **Possible missing values**: 125 (8.4%). Missing in anovulatory cycles or when no peak was detected by monitor.

---

### Column: `rolling_mean_ovulation_day`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Cumulative mean ovulation day for the participant up to cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Cumulative expanding mean of `EstimatedDayofOvulation`.
* **Possible missing values**: 15 (1.0%). Missing only when all previous cycles of that participant had no detected ovulation peak.

---

### Column: `prev_luteal_phase_length`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Luteal phase duration (days from ovulation to next menses) in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `LengthofLutealPhase` of cycle $t$.
* **Possible missing values**: 125 (8.4%). Missing when ovulation peak was not detected.

---

### Column: `rolling_mean_luteal_phase`
* **Type**: `float64`
* **Raw or engineered**: Engineered
* **Meaning**: Cumulative average luteal phase length up to cycle $t$.
* **Used as feature or target**: Feature (captures luteal stability).
* **How it was created**: Cumulative expanding mean of `LengthofLutealPhase`.
* **Possible missing values**: 15 (1.0%).

---

### Column: `prev_total_menses_score`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Total bleeding intensity score across cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `TotalMensesScore` of cycle $t$.
* **Possible missing values**: 3 (0.2%).

---

### Column: `prev_intercourse_days`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Number of days with sexual intercourse during cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `NumberofDaysofIntercourse` of cycle $t$.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_intercourse_fertile_window`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Binary flag indicating whether intercourse occurred in the fertile window during cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `IntercourseInFertileWindow` of cycle $t$.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_unusual_bleeding`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Binary indicator (`0.0`: No, `1.0`: Yes) of irregular mid-cycle spotting in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `UnusualBleeding` of cycle $t$.
* **Possible missing values**: 18 (1.2%).

---

### Column: `prev_had_peak`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Binary indicator (`0.0`: No Peak, `1.0`: Peak) whether monitor registered LH peak in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `CycleWithPeakorNot` of cycle $t$.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_reproductive_category`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Category classification of cycle $t$ (`0`: Regular, `1`: Long, `2`: Short, `3`: Post-hormonal, etc.).
* **Used as feature or target**: Feature.
* **How it was created**: Raw `ReproductiveCategory` of cycle $t$.
* **Possible missing values**: 0 (0.0%).

---

### Column: `prev_first_day_of_high`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: First day monitor detected elevated urinary estrone-3-glucuronide in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `FirstDayofHigh` of cycle $t$.
* **Possible missing values**: 224 (15.0%). Missing when monitor detected no high days or participant was in mucus-only arm.

---

### Column: `prev_total_high_days`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Total high-fertility estrogen days recorded by monitor pre-peak + 3 days in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `TotalNumberofHighDays` of cycle $t$.
* **Possible missing values**: 10 (0.7%).

---

### Column: `prev_total_peak_days`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Number of peak LH days detected by monitor in cycle $t$ (typically 2).
* **Used as feature or target**: Feature.
* **How it was created**: Raw `TotalNumberofPeakDays` of cycle $t$.
* **Possible missing values**: 12 (0.8%).

---

### Column: `prev_total_fertile_days`
* **Type**: `float64`
* **Raw or engineered**: Raw / Mapped from cycle $t$
* **Meaning**: Total fertile window duration determined in cycle $t$.
* **Used as feature or target**: Feature.
* **How it was created**: Raw `TotalDaysofFertility` of cycle $t$.
* **Possible missing values**: 27 (1.8%).

---

## 4. Participant Baseline Demographics & Clinical Attributes

### Column: `client_age`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Age of female participant in years at study enrollment.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Age` recorded at intake (Cycle 1).
* **Possible missing values**: 245 (16.4%). Missing for the 21 participants who did not complete intake survey.

---

### Column: `client_bmi`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Body Mass Index ($\text{kg/m}^2$) at study enrollment.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `BMI` recorded at intake.
* **Possible missing values**: 315 (21.1%).

---

### Column: `client_height`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Height in inches at enrollment.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Height` recorded at intake.
* **Possible missing values**: 301 (20.2%).

---

### Column: `client_weight`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Body weight in pounds at enrollment (with $0.0$ entry error converted to `NaN`).
* **Used as feature or target**: Feature.
* **How it was created**: `df.loc[df['Weight']==0, 'Weight'] = np.nan`, then forward-filled from intake.
* **Possible missing values**: 301 (20.2%).

---

### Column: `client_pregnancies`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Total number of prior pregnancies prior to study.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Numberpreg` recorded at intake.
* **Possible missing values**: 245 (16.4%).

---

### Column: `client_living_children`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Number of living biological children at intake.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Livingkids` recorded at intake.
* **Possible missing values**: 245 (16.4%).

---

### Column: `client_miscarriages`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Number of prior spontaneous miscarriages.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Miscarriages` recorded at intake.
* **Possible missing values**: 261 (17.5%).

---

### Column: `client_abortions`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Number of prior induced abortions.
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Abortions` recorded at intake.
* **Possible missing values**: 261 (17.5%).

---

### Column: `client_breastfeeding`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Breastfeeding status code at intake (`0`: No, `1`: Yes, `2`: Partial, `3`: Total, etc.).
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Breastfeeding` recorded at intake.
* **Possible missing values**: 245 (16.4%).

---

### Column: `client_method_nfp`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Prior family planning method code (`0`: None, `1`: Pill, `9`: NFP, etc.).
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Method` recorded at intake.
* **Possible missing values**: 245 (16.4%).

---

### Column: `client_marital_status`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Marital status code (`1`: Married, `2`: Single, `3`: Engaged, etc.).
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Maristatus` recorded at intake.
* **Possible missing values**: 245 (16.4%).

---

### Column: `client_ethnicity`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Ethnicity code (`1`: Euro-American, `2`: Asian-American, `4`: Hispanic, etc.).
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Ethnicity` recorded at intake.
* **Possible missing values**: 256 (17.2%).

---

### Column: `client_education_years`
* **Type**: `float64`
* **Raw or engineered**: Reconstructed from baseline survey
* **Meaning**: Educational attainment category code (`6`: 11-12 yrs, `8`: 15-16 yrs, `9`: 17+ yrs).
* **Used as feature or target**: Feature.
* **How it was created**: Forward-filled from raw `Schoolyears` recorded at intake.
* **Possible missing values**: 289 (19.4%).

---

### Column: `study_group`
* **Type**: `float64`
* **Raw or engineered**: Raw
* **Meaning**: Study protocol assignment (`0.0`: ClearBlue Monitor arm, `1.0`: Cervical Mucus arm).
* **Used as feature or target**: Feature.
* **How it was created**: Raw `Group`.
* **Possible missing values**: 0 (0.0%).

---

## 5. Prediction Target

### Column: `target_next_cycle_length`
* **Type**: `float64`
* **Raw or engineered**: Engineered Target
* **Meaning**: The actual, true duration in days of the subsequent menstrual cycle (cycle $t+1$).
* **Used as feature or target**: Target (Ground truth label for regression/prediction).
* **How it was created**: Lead operator within participant: `df.groupby('ClientID')['LengthofCycle'].shift(-1)`
* **Possible missing values**: Exactly 0 (0.0%) in this dataset. All rows where $t+1$ was unobserved (the final cycle for each woman) were isolated and excluded from training records.
* **Plausible Range**: Min = 18.0 days, Max = 54.0 days, Mean = 29.25 days, Median = 28.0 days.
