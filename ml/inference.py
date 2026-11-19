"""
LUNA Production ML Inference Layer
==================================
Central entry point for LUNA cycle length, ovulation timing, and joint phase prediction.
Consumes frozen research artifacts from Experiments 00–10 without retraining.

Public API:
    - predict_cycle(history, confidence_level=0.90) -> CyclePrediction
    - predict_ovulation(history, confidence_level=0.90) -> OvulationPrediction
    - predict_joint(history, confidence_level=0.90) -> JointPrediction
    - generate_prediction(history, confidence_level=0.90) -> PredictionResult
"""

import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from .schemas import (
    UserCycleHistory,
    IntervalBound,
    CyclePrediction,
    OvulationPrediction,
    JointPrediction,
    PredictionMetadata,
    PredictionResult,
)
from .feature_engineering import extract_features, ExtractedFeatures

# ──────────────────────────────────────────────────────────────────────────────
# 0. FROZEN ARTIFACT LOADER
# ──────────────────────────────────────────────────────────────────────────────

ARTIFACT_PATH = Path(__file__).resolve().parent / "artifacts" / "frozen_inference_parameters.json"


def load_frozen_parameters(path: Optional[Path] = None) -> Dict[str, Any]:
    """Load validated static model and calibration parameters from disk."""
    target_path = path or ARTIFACT_PATH
    if not target_path.exists():
        raise FileNotFoundError(f"Frozen inference artifact not found at: {target_path}")
    with open(target_path, "r", encoding="utf-8") as f:
        return json.load(f)


# Singleton in-memory parameters loaded once on import
_FROZEN_PARAMS = load_frozen_parameters()
_PROVENANCE = _FROZEN_PARAMS["_provenance"]
SUPPORTED_CONFIDENCE_LEVELS = [0.80, 0.90, 0.95]


def _format_confidence(level: float) -> str:
    """Validate and format nominal confidence level to matching JSON key."""
    # Handle floating point inaccuracies like 0.89999999
    rounded = round(level, 2)
    if rounded not in SUPPORTED_CONFIDENCE_LEVELS:
        raise ValueError(
            f"Unsupported confidence level {level:.2f}. "
            f"Supported levels are {SUPPORTED_CONFIDENCE_LEVELS}."
        )
    return f"{rounded:.2f}"


# ──────────────────────────────────────────────────────────────────────────────
# 1. CYCLE-LENGTH POINT & CONFORMAL PREDICTION (Exp 04B-A & 05B)
# ──────────────────────────────────────────────────────────────────────────────

def predict_cycle(history: UserCycleHistory, confidence_level: float = 0.90) -> CyclePrediction:
    """
    Predict next-cycle length using Experiment 04B-A parametric adaptive shrinkage
    and Experiment 05B maturity-conditional split conformal prediction interval.

    Args:
        history: Longitudinal UserCycleHistory containing completed cycles.
        confidence_level: Nominal coverage level (0.80, 0.90, 0.95).

    Returns:
        CyclePrediction with point estimate, prediction interval, and maturity tier.
    """
    conf_key = _format_confidence(confidence_level)
    features: ExtractedFeatures = extract_features(history)
    
    cfg_point = _FROZEN_PARAMS["cycle_point"]
    mu_c = float(cfg_point["population_mean"])
    k_shrinkage = float(cfg_point["k_shrinkage"])

    n = features.history_count
    if n == 0 or features.historical_mean_cycle_length is None:
        # Cold start (n=0): Full shrinkage to population mean
        point_estimate = mu_c
    else:
        # 04B-A parametric history-adaptive shrinkage: w(n) = n / (n + k)
        w_n = n / (n + k_shrinkage)
        h_c = features.historical_mean_cycle_length
        point_estimate = w_n * h_c + (1.0 - w_n) * mu_c

    # 05B Maturity-conditional conformal calibration
    tier = features.maturity_tier
    q_c = float(_FROZEN_PARAMS["cycle_conformal_05b"]["strata_quantiles_half_width"][conf_key][tier])

    interval = IntervalBound(
        lower=point_estimate - q_c,
        upper=point_estimate + q_c,
        width=2.0 * q_c,
        confidence_level=confidence_level,
    )

    return CyclePrediction(
        point=point_estimate,
        interval=interval,
        maturity_tier=tier,
        model_version=_PROVENANCE["cycle_point_model"],
        calibration_version=_PROVENANCE["cycle_conformal_calibration"],
    )


# ──────────────────────────────────────────────────────────────────────────────
# 2. ESTIMATED OVULATION DAY (EDO) PREDICTION (Exp 06 Baseline C & 07B)
# ──────────────────────────────────────────────────────────────────────────────

def predict_ovulation(history: UserCycleHistory, confidence_level: float = 0.90) -> OvulationPrediction:
    """
    Predict next-cycle estimated ovulation day (EDO) using Experiment 06 participant
    historical mean and Experiment 07B maturity-conditional conformal prediction interval.

    Args:
        history: Longitudinal UserCycleHistory containing completed cycles.
        confidence_level: Nominal coverage level (0.80, 0.90, 0.95).

    Returns:
        OvulationPrediction with point estimate, prediction interval, and fallback flag.
    """
    conf_key = _format_confidence(confidence_level)
    features: ExtractedFeatures = extract_features(history)

    cfg_point = _FROZEN_PARAMS["edo_point"]
    mu_e = float(cfg_point["population_mean"])

    if features.edo_history_count == 0 or features.historical_mean_ovulation_day is None:
        # Validated Experiment 06 fallback: Population mean
        point_estimate = mu_e
        is_fallback = True
    else:
        # Validated Experiment 06 Baseline C: Participant Historical Mean
        point_estimate = features.historical_mean_ovulation_day
        is_fallback = False

    # 07B Maturity-conditional conformal calibration
    tier = features.maturity_tier
    q_e = float(_FROZEN_PARAMS["edo_conformal_07b"]["strata_quantiles_half_width"][conf_key][tier])

    interval = IntervalBound(
        lower=point_estimate - q_e,
        upper=point_estimate + q_e,
        width=2.0 * q_e,
        confidence_level=confidence_level,
    )

    return OvulationPrediction(
        point=point_estimate,
        interval=interval,
        is_fallback=is_fallback,
        maturity_tier=tier,
        model_version=_PROVENANCE["edo_point_model"],
        calibration_version=_PROVENANCE["edo_conformal_calibration"],
    )


# ──────────────────────────────────────────────────────────────────────────────
# 3. JOINT PHASE PREDICTION REGION (Exp 09B & 09C)
# ──────────────────────────────────────────────────────────────────────────────

def predict_joint(history: UserCycleHistory, confidence_level: float = 0.90) -> JointPrediction:
    """
    Generate joint prediction region for (Cycle Length, EDO) using Experiment 09B
    max-normalized joint conformal bounds, with Experiment 09C physiological
    coherence constraint (c - e >= 1.0 day).

    Args:
        history: Longitudinal UserCycleHistory containing completed cycles.
        confidence_level: Nominal coverage level (0.80, 0.90, 0.95).

    Returns:
        JointPrediction with 2D bounds, enclosed area, and coherence constraint status.
    """
    conf_key = _format_confidence(confidence_level)
    cycle_pred = predict_cycle(history, confidence_level)
    edo_pred = predict_ovulation(history, confidence_level)

    p_c = cycle_pred.point
    p_e = edo_pred.point

    cfg_joint = _FROZEN_PARAMS["joint_conformal_09b"]["half_widths"][conf_key]
    half_w_c = float(cfg_joint["cycle_half_width"])
    half_w_e = float(cfg_joint["edo_half_width"])

    # 09B Rectangular Region: [p_c +- half_w_c] x [p_e +- half_w_e]
    c_lower = p_c - half_w_c
    c_upper = p_c + half_w_c
    e_lower = p_e - half_w_e
    e_upper = p_e + half_w_e

    rect_width_c = 2.0 * half_w_c
    rect_width_e = 2.0 * half_w_e
    rect_area = rect_width_c * rect_width_e

    # Implied minimum luteal duration at bottom-right corner (lowest cycle, latest EDO)
    l_min_09b = c_lower - e_upper

    # 09C Coherence constraint: enforce physiological identity c - e >= 1.0 day
    threshold_days = float(_FROZEN_PARAMS["coherence_constraint_09c"]["min_luteal_duration_days"])
    if l_min_09b < threshold_days:
        coherence_constraint_applied = True
        delta = threshold_days - l_min_09b
        delta_c = min(delta, rect_width_c)
        delta_e = min(delta, rect_width_e)
        cut_area = 0.5 * delta_c * delta_e
        area = rect_area - cut_area
        min_implied_luteal = threshold_days
    else:
        coherence_constraint_applied = False
        area = rect_area
        min_implied_luteal = l_min_09b

    return JointPrediction(
        cycle_lower=c_lower,
        cycle_upper=c_upper,
        ovulation_lower=e_lower,
        ovulation_upper=e_upper,
        area=area,
        min_implied_luteal=min_implied_luteal,
        coherence_constraint_applied=coherence_constraint_applied,
        confidence_level=confidence_level,
        model_version=_PROVENANCE["joint_conformal_calibration"],
        calibration_version=_PROVENANCE["coherence_constraint"],
    )


# ──────────────────────────────────────────────────────────────────────────────
# 4. UNIFIED PREDICTION GENERATOR
# ──────────────────────────────────────────────────────────────────────────────

def generate_prediction(history: UserCycleHistory, confidence_level: float = 0.90) -> PredictionResult:
    """
    Generate unified prediction result containing cycle length, ovulation day,
    joint region, and full audit provenance metadata.

    Args:
        history: Longitudinal UserCycleHistory containing completed cycles.
        confidence_level: Nominal coverage level (0.80, 0.90, 0.95).

    Returns:
        PredictionResult matching the production output contract.
    """
    cycle_pred = predict_cycle(history, confidence_level)
    edo_pred = predict_ovulation(history, confidence_level)
    joint_pred = predict_joint(history, confidence_level)

    features = extract_features(history)
    timestamp = datetime.now(timezone.utc).isoformat()

    metadata = PredictionMetadata(
        model_version=f"{cycle_pred.model_version}+{edo_pred.model_version}",
        calibration_version=f"{cycle_pred.calibration_version}+{edo_pred.calibration_version}+{joint_pred.calibration_version}",
        prediction_timestamp=timestamp,
        maturity_level=cycle_pred.maturity_tier,
        history_count=features.history_count,
        edo_history_count=features.edo_history_count,
        is_cold_start=features.is_cold_start,
    )

    return PredictionResult(
        cycle_length=cycle_pred,
        ovulation_day=edo_pred,
        joint_prediction=joint_pred,
        metadata=metadata,
    )
