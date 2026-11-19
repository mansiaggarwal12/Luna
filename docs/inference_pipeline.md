# LUNA Production ML Inference Layer Documentation

## 1. Overview & Purpose

The LUNA Production ML Inference Layer (`ml/inference.py`) serves as the central runtime prediction interface for the LUNA menstrual cycle prediction engine. It operationalizes the frozen research models and calibration artifacts from Experiments 00–10 into a clean, deterministic, dependency-light, and strictly backward-looking production pipeline.

In accordance with the **non-negotiable research freeze**, the inference layer does not fit, train, or recalibrate any parameters at runtime. All parameters and conformal quantiles are loaded from a static, version-controlled JSON artifact ([`ml/artifacts/frozen_inference_parameters.json`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/artifacts/frozen_inference_parameters.json)).

---

## 2. Evidence & Status Summary

* **IMPLEMENTED**:
  - Central inference module: [`ml/inference.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/inference.py).
  - Strongly typed data contracts: [`ml/schemas.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/schemas.py).
  - Defensive data-quality & integrity validation: [`ml/validation.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/validation.py).
  - Temporal backward-looking feature extraction: [`ml/feature_engineering.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/feature_engineering.py).
  - Static frozen parameter artifact: [`ml/artifacts/frozen_inference_parameters.json`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/artifacts/frozen_inference_parameters.json).
* **TESTED**:
  - 11 unit tests in [`ml/tests/test_inference.py`](file:///c:/Users/mansi/OneDrive/Desktop/luna/ml/tests/test_inference.py), covering cold start ($n=0$), single observation ($n=1$), mature tracking ($n\ge 4$), missing EDO fallback, duplicate detection, range enforcement, temporal leakage prevention, determinism (repeated calls with identical inputs produce identical prediction values and metadata), interval ordering, joint coherence constraint clipping, and provenance metadata tracking.
* **PLANNED**:
  - FastAPI service wrapping `ml.inference` endpoints.
  - Integration with PostgreSQL/SQLite user tracking store.

---

## 3. Frozen Research Foundation

The inference pipeline directly consumes the frozen validated research models:

| Prediction Dimension | Research Experiment | Validated Model Architecture | Parameters / Fallbacks |
| :--- | :--- | :--- | :--- |
| **Cycle Length Point** | **Experiment 04B-A** | Parametric History-Adaptive Shrinkage | $w(n) = \frac{n}{n + 0.94}$, $\mu_c = 29.2456\text{d}$. $n=0 \implies \hat{y}_c = \mu_c$. |
| **Cycle Length Interval** | **Experiment 05B** | Maturity-Conditional Split Conformal | Strata: $t=1, t=2, t=3, t\ge 4$ (90% half-widths: $5.86\text{d}, 5.53\text{d}, 5.63\text{d}, 4.51\text{d}$). |
| **EDO Point** | **Experiment 06** | Participant Historical Mean Baseline | $\hat{y}_e = H_e$; Fallback if $n_{edo}=0 \implies \mu_e = 15.8711\text{d}$. |
| **EDO Interval** | **Experiment 07B** | Maturity-Conditional Split Conformal | Strata: $t=1, t=2, t=3, t\ge 4$ (90% half-widths: $5.81\text{d}, 4.12\text{d}, 4.15\text{d}, 3.85\text{d}$). |
| **Joint Prediction Region** | **Experiment 09B** | Max-Normalized Joint Conformal Region | $[\hat{y}_c \pm 5.45\text{d}] \times [\hat{y}_e \pm 4.76\text{d}]$ at 90% nominal level. |
| **Phase Coherence** | **Experiment 09C** | Coherence-Constrained Post-Processing | Enforces $c - e \ge 1.0\text{d}$; trims incoherent corner if $L_{\min} < 1.0\text{d}$. |

---

## 4. Architecture & Data Flow

```
User Cycle History (List[CycleRecord])
               │
               ▼
   ml.validation.validate_user_history
   (Monotonic ordering, duplicate rejection, input validation bounds [14d, 70d])
               │
               ▼
   ml.feature_engineering.extract_features
   (Temporal safety: computes H_c, H_e, n, maturity tier strictly from past cycles)
               │
               ▼
   ml.inference (Pure, Stateless, Zero-Training)
   ├── predict_cycle (04B-A Shrinkage + 05B Conformal Interval)
   ├── predict_ovulation (Exp 06 Mean / Fallback + 07B Conformal Interval)
   └── predict_joint (09B Joint Region + 09C Coherence Constraint)
               │
               ▼
   ml.schemas.PredictionResult
   (CyclePrediction, OvulationPrediction, JointPrediction, PredictionMetadata)
```

---

## 5. Input Contract

The inference engine accepts `UserCycleHistory` containing only past completed cycles:

```python
from ml import UserCycleHistory, CycleRecord

history = UserCycleHistory(
    client_id="user_123",
    cycles=[
        CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=14.0, menses_length=5.0),
        CycleRecord(cycle_number=2, cycle_length=29.0, ovulation_day=15.0, menses_length=5.0),
        CycleRecord(cycle_number=3, cycle_length=30.0, ovulation_day=16.0, menses_length=5.0),
        CycleRecord(cycle_number=4, cycle_length=28.0, ovulation_day=14.0, menses_length=5.0),
    ]
)
```

### Input Validation & Consistency Constraints

The inference layer applies application-level input validation constraints to reject malformed or unsupported observations. These bounds are engineering/data-quality rules and are not clinical diagnostic thresholds or claims about biological normality:

* **Cycle Length ($14.0\text{d} \le \text{cycle\_length} \le 70.0\text{d}$)**: Application-level data-quality bounds to filter unrecorded, non-menstrual, or fragmented tracking entries.
* **Ovulation Precedence ($\text{ovulation\_day} < \text{cycle\_length}$)**: Ovulation observation must strictly precede cycle completion.
* **Cycle-to-Ovulation Separation ($\text{cycle\_length} - \text{ovulation\_day} \ge 1.0\text{d}$)**: The $\ge 1.0$-day cycle-to-ovulation separation is an application-level consistency constraint aligned with the frozen 09C prediction-region post-processing rule. It is not presented as a clinically validated biological threshold.
* **Menses Duration ($1.0\text{d} \le \text{menses\_length} \le 15.0\text{d}$)**: Supported tracking bounds.
* **Sequence Integrity**: Monotonically increasing cycle numbers; duplicate cycle numbers rejected.

### Prohibited Inputs (Enforced via Validation & Typing)
* Target next-cycle lengths ($t+1$).
* Future estimated ovulation days.
* Future luteal durations.
* Future symptoms or daily monitor readings.
* Non-monotonic or duplicate cycle numbers.

---

## 6. Output Contract

Calling `generate_prediction(history, confidence_level=0.90)` returns a `PredictionResult` with the following structure:

```python
PredictionResult(
    cycle_length=CyclePrediction(
        point=28.7849,
        interval=IntervalBound(lower=24.2790, upper=33.2908, width=9.0118, confidence_level=0.90),
        maturity_tier="t>=4",
        model_version="luna-cycle-04BA",
        calibration_version="luna-cycle-conformal-05B"
    ),
    ovulation_day=OvulationPrediction(
        point=14.7500,
        interval=IntervalBound(lower=10.8973, upper=18.6027, width=7.7054, confidence_level=0.90),
        is_fallback=False,
        maturity_tier="t>=4",
        model_version="luna-edo-histmean-06",
        calibration_version="luna-edo-conformal-07B"
    ),
    joint_prediction=JointPrediction(
        cycle_lower=23.3319,
        cycle_upper=34.2379,
        ovulation_lower=9.9890,
        ovulation_upper=19.5110,
        area=103.8447,
        min_implied_luteal=3.8209,
        coherence_constraint_applied=False,
        confidence_level=0.90,
        model_version="luna-joint-conformal-09B",
        calibration_version="luna-coherence-constrained-09C"
    ),
    metadata=PredictionMetadata(
        model_version="luna-cycle-04BA+luna-edo-histmean-06",
        calibration_version="luna-cycle-conformal-05B+luna-edo-conformal-07B+luna-coherence-constrained-09C",
        prediction_timestamp="2026-09-20T01:30:00.000000+00:00",
        maturity_level="t>=4",
        history_count=4,
        edo_history_count=4,
        is_cold_start=False,
        disclaimer="Statistical prediction interval for personal tracking information only. Not intended for diagnostic use, pregnancy prediction, or contraception."
    )
)
```

---

## 7. Cold-Start Handling Strategy

The system explicitly supports and distinguishes all tracking depths:

| History Depth | Point Behavior (Cycle) | Point Behavior (EDO) | Uncertainty Stratum | Is Cold Start |
| :--- | :--- | :--- | :---: | :---: |
| **$n = 0$ (No History)** | Full shrinkage to $\mu_c = 29.2456\text{d}$ | Fallback to $\mu_e = 15.8711\text{d}$ | `t=1` (Wide bounds: 11.73d / 11.62d) | **True** |
| **$n = 1$ (Single Observation)** | Blended: $51.5\%$ history $+ 48.5\%$ prior | Single personal EDO observation | `t=1` (Wide bounds) | **False** |
| **$n = 2$ (Early Tracking)** | Blended: $68.0\%$ history $+ 32.0\%$ prior | Personal 2-cycle mean | `t=2` | **False** |
| **$n = 3$ (Early Tracking)** | Blended: $76.1\%$ history $+ 23.9\%$ prior | Personal 3-cycle mean | `t=3` | **False** |
| **$n \ge 4$ (Established Tracking)** | High trust: $\ge 81.0\%$ personal history | Personal expanding mean | `t>=4` (Sharpest bounds: 9.01d / 7.71d) | **False** |

---

## 8. Health-Safety & Explicit Non-Claims

The LUNA prediction engine is designed exclusively as an analytical estimation system:
1. **No Diagnostic Claims**: The system does not diagnose oligomenorrhea, luteal phase defect, polycystic ovary syndrome, or any medical condition.
2. **No Contraception Guidance**: Predictions and uncertainty intervals must never be used for natural family planning, barrier contraception timing, or pregnancy prevention.
3. **No Fertile Window Guarantee**: Estimated ovulation day represents statistical uncertainty under the Marquette urinary monitor dataset convention, not direct ultrasound-confirmed biological ovulation or guaranteed fertile windows.
4. **No Individual Guarantee**: Calibrated prediction intervals represent empirical marginal coverage under participant-grouped cross-validation; they do not constitute individual or unconditional future-cycle coverage guarantees.
