"""
LUNA Temporal Feature Engineering
=================================
Extracts backward-looking historical features strictly from completed past cycles.
Guarantees temporal safety by design: only information available prior to the target
cycle is accessed and used.
"""

from typing import Optional, NamedTuple
from .schemas import UserCycleHistory
from .validation import validate_user_history


class ExtractedFeatures(NamedTuple):
    """Features extracted strictly from completed historical cycle data."""
    history_count: int
    edo_history_count: int
    historical_mean_cycle_length: Optional[float]
    historical_mean_ovulation_day: Optional[float]
    maturity_tier: str
    is_cold_start: bool


def determine_maturity_tier(history_count: int) -> str:
    """
    Maps historical cycle count to validated research maturity tier:
        n = 0, 1 -> 't=1' (Cold-start regime)
        n = 2    -> 't=2' (Early tracking)
        n = 3    -> 't=3' (Early tracking)
        n >= 4   -> 't>=4' (Established tracking)
    """
    if history_count <= 1:
        return "t=1"
    elif history_count == 2:
        return "t=2"
    elif history_count == 3:
        return "t=3"
    else:
        return "t>=4"


def extract_features(history: UserCycleHistory) -> ExtractedFeatures:
    """
    Extract strictly backward-looking features from user cycle history.
    
    Args:
        history: Validated UserCycleHistory object.
        
    Returns:
        ExtractedFeatures containing historical means, history counts, and maturity tier.
    """
    validate_user_history(history)
    
    n = history.history_count
    is_cold_start = (n == 0)
    maturity_tier = determine_maturity_tier(n)
    
    if is_cold_start:
        return ExtractedFeatures(
            history_count=0,
            edo_history_count=0,
            historical_mean_cycle_length=None,
            historical_mean_ovulation_day=None,
            maturity_tier=maturity_tier,
            is_cold_start=True
        )

    # Historical mean cycle length strictly from past completed cycles
    cycle_lengths = [c.cycle_length for c in history.cycles]
    h_c = float(sum(cycle_lengths) / len(cycle_lengths))

    # Historical mean ovulation day from completed cycles where EDO was detected
    edo_values = [c.ovulation_day for c in history.cycles if c.ovulation_day is not None]
    h_e = float(sum(edo_values) / len(edo_values)) if len(edo_values) > 0 else None

    return ExtractedFeatures(
        history_count=n,
        edo_history_count=len(edo_values),
        historical_mean_cycle_length=h_c,
        historical_mean_ovulation_day=h_e,
        maturity_tier=maturity_tier,
        is_cold_start=False
    )
