# LUNA Dataset Analysis & Raw Data Inspection Report

**Project**: LUNA – Menstrual Cycle Prediction Application  
**Dataset**: Marquette Menstrual Cycle Data (`FedCycleData071012__2_.sav`)  
**Format**: SPSS (.sav) File  
**Author / Lead Investigator**: Dr. Richard Fehring et al., Institute for Natural Family Planning, Marquette University  
**Analysis Date**: September 2026  

---

## 1. Executive Summary

This report documents the rigorous inspection of the Marquette Menstrual Cycle dataset (`FedCycleData071012__2_.sav`), providing complete mathematical, statistical, and domain justifications for every preprocessing decision. The dataset was analyzed directly from its raw SPSS `.sav` format using `pyreadstat` without modifying the original source file.

The primary objective for Project **LUNA** is:
> **Longitudinal Next-Cycle Length Prediction**: Predict menstrual cycle length ($LOC_{t+1}$) strictly using historical information available before the target cycle begins.

### Key Dimensions
* **Raw Rows**: 1,665 cycle records
* **Raw Columns**: 80 variables (75 numeric `float64`, 5 text `object`)
* **Unique Participants (`ClientID`)**: 159 women/couples
* **Longitudinal Span**: 1 to 45 cycles per participant (Mean: 10.47, Median: 12.0)
* **Contiguity**: All 159 participants have consecutive cycle sequences ($1, 2, 3, \dots, N$) with zero missing cycle numbers.

---

## 2. Dataset Structure & Variable Taxonomy

The 80 variables present in the raw SPSS file are classified into functional categories:

| Category | Count | Key Variables | Description |
| :--- | :---: | :--- | :--- |
| **Identifiers** | 2 | `ClientID`, `CycleNumber` | Unique participant ID and longitudinal cycle order |
| **Study Protocol** | 1 | `Group` | Study arm: Monitor group (`0.0`) or Mucus group (`1.0`) |
| **Cycle Physiological Outcomes** | 11 | `LengthofCycle`, `CycleWithPeakorNot`, `ReproductiveCategory`, `EstimatedDayofOvulation`, `LengthofLutealPhase`, `FirstDayofHigh`, `TotalNumberofHighDays`, `TotalHighPostPeak`, `TotalNumberofPeakDays`, `TotalDaysofFertility`, `TotalFertilityFormula` | Cycle length and ClearBlue Fertility Monitor hormonal measurements |
| **Menses Bleeding Measures** | 18 | `LengthofMenses`, `TotalMensesScore`, `MensesScoreDayOne`–`MensesScoreDay15`, `UnusualBleeding`, `PhasesBleeding` | Bleeding duration, cumulative score, daily intensity array, and abnormal spotting |
| **Sexual Behavior** | 3 | `NumberofDaysofIntercourse`, `IntercourseInFertileWindow`, `IntercourseDuringUnusBleed` | Coital acts frequency and timing relative to fertile window |
| **Lifetime Aggregates (Target Leakage)** | 3 | `MeanCycleLength`, `MeanMensesLength`, `MeanBleedingIntensity` | Post-hoc client averages computed across all observed cycles |
| **Baseline Demographics & Obstetric History** | 24 | `Age`, `Height`, `Weight`, `BMI`, `Maristatus`, `Yearsmarried`, `Religion`, `Ethnicity`, `Schoolyears`, `Numberpreg`, `Livingkids`, `Miscarriages`, `Abortions`, `Medvits`, `Breastfeeding`, `Method`, etc. | Intake survey administered once to the female participant at Cycle 1 |
| **Male Partner Baseline Demographics** | 13 | `AgeM`, `MaristatusM`, `ReligionM`, `EthnicityM`, `SchoolyearsM`, `OccupationM`, `IncomeM`, `LivingkidsM`, `MedvitsM`, `NextpregM`, `SpousesameM`, etc. | Partner intake survey fields |
| **Free-Text Notes / Sparse Survey** | 5 | `Medvitexplain`, `Gynosurgeries`, `MedvitexplainM`, `Urosurgeries`, `Wedding`, `Prevmethod`, `Methoddate` | Free-form survey responses and encoded legacy dates |

---

## 3. Comprehensive Column-by-Column Inventory

Below is the complete audit of all 80 raw columns extracted from the SPSS dictionary:

| Index | Column Name | Raw Dtype | SPSS Label | Missing Count | Missing Pct (%) | Unique Count | Value Labels Available |
| :---: | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| 0 | `ClientID` | `str` | SUBCODE | 0 | 0.00% | 159 | No |
| 1 | `CycleNumber` | `float64` | CYCLENUMBER | 0 | 0.00% | 45 | No |
| 2 | `Group` | `float64` | STDYGROUP | 0 | 0.00% | 2 | Yes (`0`: Monitor, `1`: Mucus) |
| 3 | `CycleWithPeakorNot` | `float64` | PEAKYES | 0 | 0.00% | 2 | Yes (`0`: No Peak, `1`: Peak) |
| 4 | `ReproductiveCategory` | `float64` | REPROCATE | 0 | 0.00% | 4 | Yes (`0`: Regular, `1`: Long, `2`: Short, etc.) |
| 5 | `LengthofCycle` | `float64` | LOC | 0 | 0.00% | 32 | No |
| 6 | `MeanCycleLength` | `float64` | MEANCYCLE | 1524 | 91.53% | 104 | No |
| 7 | `EstimatedDayofOvulation` | `float64` | EDO | 150 | 9.01% | 23 | No |
| 8 | `LengthofLutealPhase` | `float64` | LLUTEAL | 151 | 9.07% | 29 | No |
| 9 | `FirstDayofHigh` | `float64` | FSTHIGH | 258 | 15.50% | 22 | No |
| 10 | `TotalNumberofHighDays` | `float64` | TOTHIGHprepeak+3 | 12 | 0.72% | 23 | No |
| 11 | `TotalHighPostPeak` | `float64` | TOTHIGHpostpeak | 3 | 0.18% | 8 | No |
| 12 | `TotalNumberofPeakDays` | `float64` | TOTPEAK | 16 | 0.96% | 14 | No |
| 13 | `TotalDaysofFertility` | `float64` | TOTFERTILE | 31 | 1.86% | 25 | No |
| 14 | `TotalFertilityFormula` | `float64` | TOTFERTILEFORM | 2 | 0.12% | 29 | No |
| 15 | `LengthofMenses` | `float64` | LMEN | 4 | 0.24% | 11 | No |
| 16 | `MeanMensesLength` | `float64` | MEANLMEN | 1524 | 91.53% | 76 | No |
| 17 | `MensesScoreDayOne` | `float64` | M1 | 4 | 0.24% | 3 | Yes (`1`: Light, `2`: Moderate, `3`: Heavy) |
| 18 | `MensesScoreDayTwo` | `float64` | M2 | 4 | 0.24% | 3 | Yes |
| 19 | `MensesScoreDayThree` | `float64` | M3 | 25 | 1.50% | 3 | Yes |
| 20 | `MensesScoreDayFour` | `float64` | M4 | 87 | 5.23% | 3 | Yes |
| 21 | `MensesScoreDayFive` | `float64` | M5 | 434 | 26.07% | 3 | Yes |
| 22 | `MensesScoreDaySix` | `float64` | M6 | 1062 | 63.78% | 3 | Yes |
| 23 | `MensesScoreDaySeven` | `float64` | M7 | 1441 | 86.55% | 3 | Yes |
| 24 | `MensesScoreDayEight` | `float64` | M8 | 1597 | 95.92% | 2 | Yes |
| 25 | `MensesScoreDayNine` | `float64` | M9 | 1639 | 98.44% | 2 | Yes |
| 26 | `MensesScoreDayTen` | `float64` | M10 | 1659 | 99.64% | 1 | Yes |
| 27 | `MensesScoreDay11` | `float64` | M11 | 1663 | 99.88% | 2 | Yes |
| 28 | `MensesScoreDay12` | `float64` | M12 | 1664 | 99.94% | 1 | Yes |
| 29 | `MensesScoreDay13` | `float64` | M13 | 1664 | 99.94% | 1 | Yes |
| 30 | `MensesScoreDay14` | `float64` | M14 | 1664 | 99.94% | 1 | Yes |
| 31 | `MensesScoreDay15` | `float64` | M15 | 1664 | 99.94% | 1 | Yes |
| 32 | `TotalMensesScore` | `float64` | TOTMEN | 4 | 0.24% | 22 | No |
| 33 | `MeanBleedingIntensity` | `float64` | MEANINTESITY | 1555 | 93.39% | 81 | No |
| 34 | `NumberofDaysofIntercourse` | `float64` | COITALTOT | 1 | 0.06% | 20 | No |
| 35 | `IntercourseInFertileWindow` | `float64` | COITFERTILE | 1 | 0.06% | 2 | Yes (`0`: No, `1`: Yes) |
| 36 | `UnusualBleeding` | `float64` | UNBLED | 20 | 1.20% | 2 | Yes (`0`: No, `1`: Yes) |
| 37 | `PhasesBleeding` | `float64` | UNUSBLED | 1559 | 93.63% | 4 | Yes |
| 38 | `IntercourseDuringUnusBleed` | `float64` | UNUSBLEDINT | 1583 | 95.08% | 3 | Yes |
| 39 | `Age` | `float64` | Age | 1523 | 91.47% | 23 | No |
| 40 | `AgeM` | `float64` | Age Male | 1523 | 91.47% | 27 | No |
| 41 | `Maristatus` | `float64` | Marital Status | 1523 | 91.47% | 3 | Yes (`1`: Married, `2`: Single, etc.) |
| 42 | `MaristatusM` | `float64` | Male's Marital Status | 1523 | 91.47% | 4 | Yes |
| 43 | `Yearsmarried` | `float64` | Number of years married | 1534 | 92.13% | 20 | No |
| 44 | `Wedding` | `float64` | If engaged when planning to wed | 1655 | 99.40% | 6 | No |
| 45 | `Religion` | `float64` | Religion | 1523 | 91.47% | 3 | Yes |
| 46 | `ReligionM` | `float64` | Religion Male | 1523 | 91.47% | 3 | Yes |
| 47 | `Ethnicity` | `float64` | Ethnicity | 1524 | 91.53% | 5 | Yes (`1`: Euro-American, etc.) |
| 48 | `EthnicityM` | `float64` | Ethnicity Male | 1523 | 91.47% | 5 | Yes |
| 49 | `Schoolyears` | `float64` | Ethnicity (Education years) | 1530 | 91.89% | 5 | Yes |
| 50 | `SchoolyearsM` | `float64` | Number of years gone to school male | 1531 | 91.95% | 6 | Yes |
| 51 | `OccupationM` | `float64` | Male's career | 1524 | 91.53% | 7 | Yes |
| 52 | `IncomeM` | `float64` | Male's Income | 1526 | 91.65% | 6 | Yes |
| 53 | `Height` | `float64` | Height in inches | 1532 | 92.01% | 14 | No |
| 54 | `Weight` | `float64` | Weight | 1531 | 91.95% | 56 | No |
| 55 | `Reprocate` | `float64` | Reporductive Categogory (Intake) | 1523 | 91.47% | 7 | Yes |
| 56 | `Numberpreg` | `float64` | Number of pregnancies | 1523 | 91.47% | 11 | No |
| 57 | `Livingkids` | `float64` | Number of living children | 1523 | 91.47% | 9 | No |
| 58 | `Miscarriages` | `float64` | Number of miscarriages | 1526 | 91.65% | 5 | No |
| 59 | `Abortions` | `float64` | Number of abortions | 1526 | 91.65% | 3 | No |
| 60 | `Medvits` | `float64` | Taking any medication or vitamins? | 1523 | 91.47% | 2 | Yes (`0`: No, `1`: Yes) |
| 61 | `Medvitexplain` | `str` | Explain any medication or vitamins | 0 (1559 blank) | 93.63% | 79 | No |
| 62 | `Gynosurgeries` | `str` | Gynocological surgeries and dates | 0 (1639 blank) | 98.44% | 27 | No |
| 63 | `LivingkidsM` | `float64` | Male's Number of living kids | 1585 | 95.20% | 8 | No |
| 64 | `Boys` | `float64` | Number of living boys | 1618 | 97.18% | 5 | No |
| 65 | `Girls` | `float64` | Number of living girls | 1622 | 97.42% | 4 | No |
| 66 | `MedvitsM` | `float64` | Male taking medication or vitamins | 1526 | 91.65% | 2 | Yes |
| 67 | `MedvitexplainM` | `str` | Male explain medication or vitamins | 0 (1605 blank) | 96.40% | 43 | No |
| 68 | `Urosurgeries` | `str` | Urological surgeries and the date | 0 (1662 blank) | 99.82% | 4 | No |
| 69 | `Breastfeeding` | `float64` | Are you breastfeeding? | 1523 | 91.47% | 5 | Yes |
| 70 | `Method` | `float64` | Current method of family planning | 1523 | 91.47% | 7 | Yes |
| 71 | `Prevmethod` | `float64` | Most recent method used | 1635 | 98.20% | 8 | Yes |
| 72 | `Methoddate` | `float64` | When stopped most recent method | 1633 | 98.08% | 15 | No |
| 73 | `Whychart` | `float64` | Why chart fertility? | 1523 | 91.47% | 5 | Yes |
| 74 | `Nextpreg` | `float64` | When want next pregnancy | 1523 | 91.47% | 7 | Yes |
| 75 | `NextpregM` | `float64` | Male when want next pregnancy | 1524 | 91.53% | 7 | Yes |
| 76 | `Spousesame` | `float64` | Does spouse share intention? | 1523 | 91.47% | 3 | Yes |
| 77 | `SpousesameM` | `float64` | Male does spouse share | 1523 | 91.47% | 2 | Yes |
| 78 | `Timeattemptpreg` | `float64` | Attempting to become pregnant (months) | 1523 | 91.47% | 1 | No |
| 79 | `BMI` | `float64` | Body Mass Index | 1534 | 92.13% | 111 | No |

---

## 4. In-Depth Analysis of Missingness & Structural Mechanics

### 4.1 The Intake vs. Longitudinal Disparity
A superficial scan of missing values would suggest that columns 39–79 have over 91.5% missingness and should be discarded. However, this missingness is not random:
* The Marquette study administered an intake questionnaire upon enrollment.
* The researchers recorded these survey responses **only in the row corresponding to `CycleNumber == 1`**.
* In subsequent cycle tracking sheets (cycles 2–45), these static fields were left unpopulated.
* **138 of the 159 participants (86.8%)** have complete intake data for age, obstetric history, and marital status recorded at Cycle 1.
* **128 of the 159 participants (80.5%)** have height, weight, and BMI recorded at Cycle 1.

**Justified Handling**:
Because these represent static baseline characteristics established *prior to the observation of any cycle*, forward-filling these values within each `ClientID` reconstructs the true participant profile without fabricating values or creating data leakage. For participants who never completed intake questions (21 participants), the values remain legitimately missing (`NaN`), avoiding artificial imputation.

### 4.2 Biological Scaling of Menstrual Bleeding Arrays
Variables `MensesScoreDayOne` through `MensesScoreDay15` record bleeding intensity on sequential days of menses:
* Day 1: 0.24% missing
* Day 2: 0.24% missing
* Day 3: 1.50% missing
* Day 4: 5.23% missing
* Day 5: 26.07% missing
* Day 6: 63.78% missing
* Day 7: 86.55% missing
* Days 8–15: >95.9% missing

This pattern reflects human biology: normal menses lasts 3 to 7 days (mean: 5.24 days). When bleeding ceases, participants stop logging daily scores. Consequently, the individual day scores past day 5 are redundant with the summary features `LengthofMenses` and `TotalMensesScore`.

---

## 5. Data Quality, Duplicates, and Anomalies

### 5.1 Duplicate Records
* **Exact Duplicate Rows**: 24 rows are bitwise identical duplicates across all 80 columns.
* **Key-Level Duplicates on `(ClientID, CycleNumber)`**: 16 duplicate key instances affecting four clients: `nfp8106`, `nfp8107`, `nfp8109`, and `nfp8114`.
  * **Cause**: In the raw file, data for these four clients was inserted twice: once in rows 45–60 (in reverse client order) and once in rows 497–528 (in correct chronological order).
  * **Resolution**: Deduplication by `(ClientID, CycleNumber)` keeping the first valid record resolves all key conflicts, leaving exactly 1,649 unique cycle observations.

### 5.2 Data-Entry Anomalies
* **Weight = 0.0**: Row 700 (Client `nfp8155`, Cycle 1) has `Weight = 0.0` with `Height = NaN` and `BMI = NaN`. A body weight of zero is physiologically impossible and represents an intake entry error.
  * **Resolution**: Replaced with `NaN` (no synthetic interpolation).
* **Encoded Dates**: `Wedding` (e.g. `52009`) and `Methoddate` (e.g. `122008`) are integer encodings of Month-Year (MMYYYY). Given their extreme missingness (>98%), these columns are dropped.

### 5.3 Physiological Consistency Verification
We verified the biological bounds of core cycle metrics across all 1,665 rows:
* **Cycle Length (`LengthofCycle`)**: Min = 18 days, Max = 54 days (Mean = 29.30, Median = 29.0). All cycles fall within plausible clinical boundaries for menstruating adult women (no negative values, no zeros).
* **Ovulation Day (`EstimatedDayofOvulation`)**: Min = Day 8, Max = Day 29 (Mean = 15.96, Median = 15.0).
* **Luteal Phase (`LengthofLutealPhase`)**: Min = 1 day, Max = 41 days (Mean = 13.27, Median = 13.0).
* **Physiological Identity**: In 1,498 cycles (99.0% of cases with both markers present), the biological identity holds exactly:
  $$\text{LengthofCycle} = \text{EstimatedDayofOvulation} + \text{LengthofLutealPhase}$$
  In only 16 cycles did minor measurement noise (+/- 1 day or monitor recording delay) occur.

---

## 6. Target Definition and Prevention of Data Leakage

### 6.1 The Prediction Target
The ML objective is predicting the **next cycle length**:
$$\text{target\_next\_cycle\_length} = LOC_{t+1}$$
For an observation at cycle $t$, the target is computed by shifting the participant's `LengthofCycle` by $-1$ within `ClientID`.
* **Available Training Examples**: Of the 1,649 unique cycles, exactly 1,490 cycles are followed by a subsequent recorded cycle ($t+1$).
* **Terminal Cycles**: For each of the 159 participants, their final recorded cycle has no future cycle ($t+1$), yielding `NaN` for the target. These terminal cycles cannot be used for training, but can serve as active inference points.

### 6.2 Strict Leakage Prevention
To prevent severe data leakage:
1. **Drop Raw Aggregate Columns**:
   * `MeanCycleLength`, `MeanMensesLength`, and `MeanBleedingIntensity` were calculated post-study across the client's entire tracking history. Using them to predict earlier cycles directly leaks future outcomes.
2. **Temporal Quarantine of Cycle $t+1$**:
   * Features in example $t$ must only contain information observed *up to and including cycle $t$*.
   * Under no circumstances may ovulation day, luteal phase length, or bleeding metrics of cycle $t+1$ be included in example $t$.
3. **Strictly Backward-Looking Historical Features**:
   * All rolling metrics (mean, median, std, min, max, range, trend) are constructed using cumulative expanding windows on cycles $1 \dots t$.

---

## 7. Dropped Columns Log & Detailed Rationale

Every dropped column is accounted for below with an interview-ready rationale:

| Column Name | Category | Reason for Dropping |
| :--- | :--- | :--- |
| `MeanCycleLength` | Target Leakage | Full-study post-hoc mean across all cycles of the client; leaks future cycle lengths. |
| `MeanMensesLength` | Target Leakage | Full-study post-hoc mean of menses length; leaks future cycle bleeding data. |
| `MeanBleedingIntensity` | Target Leakage | Full-study post-hoc mean of bleeding intensity; leaks future observations. |
| `MensesScoreDaySix`–`MensesScoreDay15` | Redundant / High Missingness | Missing in 63.8% to 99.9% of cycles because bleeding terminates; captured by `LengthofMenses`. |
| `PhasesBleeding` | High Missingness | Missing in 93.63% of cycles; secondary classification of spotting. |
| `IntercourseDuringUnusBleed` | High Missingness | Missing in 95.08% of cycles. |
| `Wedding` | High Missingness / Legacy Format | Missing in 99.40% of cycles (only applicable to engaged couples); encoded as integer date. |
| `Prevmethod` | High Missingness | Missing in 98.20% of cycles. |
| `Methoddate` | High Missingness | Missing in 98.08% of cycles; encoded integer date. |
| `Boys`, `Girls` | Redundant / Sparse | Missing in >97% of cycles; breakdown already captured by `Livingkids`. |
| `LivingkidsM` | Partner / Redundant | Missing in 95.20% of cycles; partner report of living children. |
| `Timeattemptpreg` | Degenerate / High Missingness | Missing in 91.47% of cycles; contains only 1 unique non-null value (0 variance). |
| `Medvitexplain` | Free-Text / Sparse | Free-text string notes, 93.6% unpopulated; unstandardized text unsuitable for tabular ML. |
| `Gynosurgeries` | Free-Text / Sparse | Free-text surgical history, 98.4% blank. |
| `MedvitexplainM` | Free-Text / Sparse | Partner free-text medication notes, 96.4% blank. |
| `Urosurgeries` | Free-Text / Sparse | Partner surgical notes, 99.8% blank (only 3 entries). |
| `AgeM`, `MaristatusM`, `ReligionM`, `EthnicityM`, `SchoolyearsM`, `OccupationM`, `IncomeM`, `MedvitsM`, `NextpregM`, `SpousesameM` | Partner Demographics / Sparse | Male partner survey fields with high baseline missingness and indirect predictive value for female cycle physiology. |
| `Whychart`, `Nextpreg`, `Spousesame` | Subjective Survey | Subjective family planning intentions rather than physiological determinants; high baseline missingness. |

---

## 8. Summary of Preprocessing Decisions

1. **Deduplication**: Remove duplicate key entries on `(ClientID, CycleNumber)` keeping first valid entry (reduces 1,665 rows to 1,649 unique cycles).
2. **Longitudinal Preservation**: Sort by `ClientID` and `CycleNumber` in strictly ascending order before computing any lag or rolling features.
3. **Data Quality Fixes**: Replace `Weight == 0` with `NaN`.
4. **Baseline Demographic Reconstruction**: Forward-fill static intake fields (`Age`, `BMI`, `Height`, `Weight`, `Numberpreg`, `Livingkids`, `Miscarriages`, `Abortions`, `Breastfeeding`, `Method`, `Maristatus`, `Ethnicity`, `Schoolyears`) within each `ClientID`.
5. **Historical Feature Engineering**:
   * Lag 1, 2, 3 cycle lengths
   * Expanding rolling mean, median, std, min, max, range, and relative variability of cycle length
   * Cycle count index ($1 \dots t$) and recent cycle trend ($LOC_t - \text{rolling\_mean}$)
   * Previous cycle menses length, ovulation day, luteal phase length, and intercourse frequency
6. **Target Construction**: Compute `target_next_cycle_length` via 1-step lead shift within `ClientID`.
7. **ML Dataset Export**: Export the 1,490 examples with complete historical features and valid target to `data/processed/luna_ml_ready.csv`.
