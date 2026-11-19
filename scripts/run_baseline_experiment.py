"""
LUNA Baseline Experiment — Leakage-Safe Implementation
======================================================

This script establishes non-ML baselines for predicting target_next_cycle_length
using GroupKFold(n_splits=5) on ClientID.

Baselines implemented:
  A. Population Mean      — mean(y_train) per fold (NEVER uses validation targets)
  B. Naive Persistence    — prev_cycle_length (LOC_t, already in the row)
  C. Participant Hist Mean — rolling_mean_cycle_length (expanding mean through cycle t)
  D. Participant Hist Median — rolling_median_cycle_length (expanding median through cycle t)

Leakage prevention:
  - Population mean is computed EXCLUSIVELY from each fold's training targets.
  - Participant historical features were verified during the methodology review
    to use only cycles 1..t and exclude cycle t+1. They are read directly from
    the preprocessed row and are NOT recomputed.
  - Naive persistence uses prev_cycle_length directly from the validation row.
  - No baseline uses validation targets, future cycles, or globally-computed statistics.

Output files:
  experiments/baseline_results.csv     — per-fold and aggregate metrics
  experiments/baseline_oof_predictions.csv — out-of-fold predictions for every row
"""

import os
import sys
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from pathlib import Path


# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"
RESULTS_FILE = OUTPUT_DIR / "baseline_results.csv"
OOF_FILE = OUTPUT_DIR / "baseline_oof_predictions.csv"

N_SPLITS = 5

# Columns required for this experiment
REQUIRED_COLUMNS = [
    "ClientID",
    "CycleNumber",
    "cycle_history_count",
    "prev_cycle_length",
    "rolling_mean_cycle_length",
    "rolling_median_cycle_length",
    "target_next_cycle_length",
]

BASELINES = [
    "population_mean",
    "naive_persistence",
    "participant_hist_mean",
    "participant_hist_median",
]

# Maturity bins (using cycle_history_count, which equals CycleNumber)
MATURITY_BINS = {
    "cold_start": lambda x: x == 1,
    "early_history": lambda x: x.isin([2, 3]),
    "mature_history": lambda x: x >= 4,
}


# ──────────────────────────────────────────────────────────────────────────────
# 1. DATA INTEGRITY CHECKS
# ──────────────────────────────────────────────────────────────────────────────

def validate_data(df: pd.DataFrame) -> None:
    """Assert all preconditions before running the experiment."""
    print("=" * 60)
    print("DATA INTEGRITY CHECKS")
    print("=" * 60)

    # Check required columns exist
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing required column: {col}"
        print(f"  [OK] Column '{col}' exists.")

    # Check target has no missing values
    target_nulls = df["target_next_cycle_length"].isnull().sum()
    assert target_nulls == 0, f"Target has {target_nulls} missing values!"
    print(f"  [OK] Target has 0 missing values.")

    # Check dataset dimensions
    print(f"  [OK] Dataset shape: {df.shape[0]} rows x {df.shape[1]} columns.")
    print(f"  [OK] Unique participants: {df['ClientID'].nunique()}")

    print()


# ──────────────────────────────────────────────────────────────────────────────
# 2. GROUP K-FOLD VALIDATION WITH OVERLAP CHECK
# ──────────────────────────────────────────────────────────────────────────────

def create_folds(df: pd.DataFrame):
    """
    Create GroupKFold splits and verify zero participant overlap.

    Returns:
        List of (train_idx, val_idx) tuples for each fold.
    """
    gkf = GroupKFold(n_splits=N_SPLITS)
    groups = df["ClientID"].values

    folds = list(gkf.split(df, groups=groups))

    print("=" * 60)
    print("GROUP K-FOLD VALIDATION")
    print("=" * 60)

    for fold_i, (train_idx, val_idx) in enumerate(folds):
        train_clients = set(df.iloc[train_idx]["ClientID"].unique())
        val_clients = set(df.iloc[val_idx]["ClientID"].unique())

        # ── LEAKAGE CHECK: Assert zero participant overlap ──
        overlap = train_clients & val_clients
        assert len(overlap) == 0, (
            f"Fold {fold_i + 1}: {len(overlap)} participants appear in "
            f"BOTH train and validation! IDs: {overlap}"
        )

        print(
            f"  Fold {fold_i + 1}: "
            f"train={len(train_idx):>5} rows / {len(train_clients):>3} participants  |  "
            f"val={len(val_idx):>5} rows / {len(val_clients):>3} participants  |  "
            f"overlap=0 [OK]"
        )

    print()
    return folds


# ──────────────────────────────────────────────────────────────────────────────
# 3. BASELINE PREDICTIONS
# ──────────────────────────────────────────────────────────────────────────────

def compute_baseline_predictions(
    df: pd.DataFrame, train_idx: np.ndarray, val_idx: np.ndarray
) -> dict:
    """
    Compute predictions for all four baselines on a single fold.

    LEAKAGE-SENSITIVE OPERATIONS are marked with ── LEAKAGE ── comments.

    Returns:
        dict mapping baseline name -> array of predictions for val_idx rows.
    """
    y_train = df.iloc[train_idx]["target_next_cycle_length"].values
    val_df = df.iloc[val_idx]

    predictions = {}

    # ── BASELINE A: Population Mean ──
    # ── LEAKAGE: Mean computed ONLY from training fold targets. ──
    # ── NEVER uses validation targets. ──
    pop_mean = y_train.mean()
    predictions["population_mean"] = np.full(len(val_idx), pop_mean)

    # ── BASELINE B: Naive Persistence ──
    # Uses prev_cycle_length directly from the validation row.
    # prev_cycle_length = LOC_t (the current completed cycle), verified in
    # the methodology review (Section 1.2). No leakage because LOC_t is
    # fully observed before the target cycle t+1 begins.
    predictions["naive_persistence"] = val_df["prev_cycle_length"].values.copy()

    # ── BASELINE C: Participant Historical Mean ──
    # Uses rolling_mean_cycle_length directly from the validation row.
    # Verified in methodology review (Section 1.3) to be the expanding mean
    # of LOC_1 ... LOC_t. Does NOT include LOC_{t+1} (the target).
    # This feature was computed during preprocessing and is NOT recalculated here.
    predictions["participant_hist_mean"] = val_df[
        "rolling_mean_cycle_length"
    ].values.copy()

    # ── BASELINE D: Participant Historical Median ──
    # Uses rolling_median_cycle_length directly from the validation row.
    # Same temporal safety as Baseline C.
    predictions["participant_hist_median"] = val_df[
        "rolling_median_cycle_length"
    ].values.copy()

    return predictions


# ──────────────────────────────────────────────────────────────────────────────
# 4. METRICS COMPUTATION
# ──────────────────────────────────────────────────────────────────────────────

def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Compute MAE, RMSE, and R² for a single fold/baseline."""
    return {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": np.sqrt(mean_squared_error(y_true, y_pred)),
        "R2": r2_score(y_true, y_pred),
    }


# ──────────────────────────────────────────────────────────────────────────────
# 5. MAIN EXPERIMENT LOOP
# ──────────────────────────────────────────────────────────────────────────────

def run_experiment():
    """Execute the full baseline experiment."""

    # ── Load data ──
    print("=" * 60)
    print("LUNA BASELINE EXPERIMENT")
    print("=" * 60)
    print(f"Dataset: {DATA_PATH}")
    print()

    assert DATA_PATH.exists(), f"Dataset not found at {DATA_PATH}"
    df = pd.read_csv(DATA_PATH)

    # ── Validate ──
    validate_data(df)

    # ── Create folds ──
    folds = create_folds(df)

    # ── Prepare OOF prediction storage ──
    # One column per baseline, initialized to NaN
    oof_preds = pd.DataFrame(
        {
            "row_index": range(len(df)),
            "ClientID": df["ClientID"].values,
            "CycleNumber": df["CycleNumber"].values,
            "cycle_history_count": df["cycle_history_count"].values,
            "target_next_cycle_length": df["target_next_cycle_length"].values,
            "fold": -1,  # will be filled per fold
        }
    )
    for bl in BASELINES:
        oof_preds[f"pred_{bl}"] = np.nan

    # ── Per-fold metrics storage ──
    results_rows = []

    print("=" * 60)
    print("RUNNING BASELINES")
    print("=" * 60)

    for fold_i, (train_idx, val_idx) in enumerate(folds):
        fold_num = fold_i + 1
        y_val = df.iloc[val_idx]["target_next_cycle_length"].values

        # ── Store fold assignment ──
        oof_preds.loc[val_idx, "fold"] = fold_num

        # ── Compute predictions for all baselines ──
        preds = compute_baseline_predictions(df, train_idx, val_idx)

        print(f"\n  Fold {fold_num}:")

        for bl_name in BASELINES:
            y_pred = preds[bl_name]

            # ── Store OOF predictions ──
            oof_preds.loc[val_idx, f"pred_{bl_name}"] = y_pred

            # ── Compute metrics ──
            metrics = compute_metrics(y_val, y_pred)

            results_rows.append(
                {
                    "baseline": bl_name,
                    "fold": fold_num,
                    "MAE": metrics["MAE"],
                    "RMSE": metrics["RMSE"],
                    "R2": metrics["R2"],
                    "n_val": len(val_idx),
                }
            )

            print(
                f"    {bl_name:<28s}  "
                f"MAE={metrics['MAE']:.3f}  "
                f"RMSE={metrics['RMSE']:.3f}  "
                f"R²={metrics['R2']:.3f}"
            )

    # ── Aggregate metrics ──
    results_df = pd.DataFrame(results_rows)

    print("\n")
    print("=" * 60)
    print("AGGREGATE RESULTS (mean ± std across 5 folds)")
    print("=" * 60)

    agg_rows = []
    for bl_name in BASELINES:
        bl_df = results_df[results_df["baseline"] == bl_name]
        agg = {
            "baseline": bl_name,
            "fold": "mean±std",
            "MAE": bl_df["MAE"].mean(),
            "MAE_std": bl_df["MAE"].std(),
            "RMSE": bl_df["RMSE"].mean(),
            "RMSE_std": bl_df["RMSE"].std(),
            "R2": bl_df["R2"].mean(),
            "R2_std": bl_df["R2"].std(),
            "n_val": bl_df["n_val"].sum(),
        }
        agg_rows.append(agg)

        print(
            f"  {bl_name:<28s}  "
            f"MAE={agg['MAE']:.3f} ± {agg['MAE_std']:.3f}  "
            f"RMSE={agg['RMSE']:.3f} ± {agg['RMSE_std']:.3f}  "
            f"R²={agg['R2']:.3f} ± {agg['R2_std']:.3f}"
        )

    # ── Maturity stratification ──
    print("\n")
    print("=" * 60)
    print("MATURITY-STRATIFIED MAE (using OOF predictions)")
    print("=" * 60)

    chc = oof_preds["cycle_history_count"]
    y_true = oof_preds["target_next_cycle_length"]

    strat_rows = []
    header = f"  {'baseline':<28s}  {'cold_start':>12s}  {'early_history':>14s}  {'mature_history':>15s}"
    print(header)
    print("  " + "-" * (len(header) - 2))

    for bl_name in BASELINES:
        pred_col = f"pred_{bl_name}"
        row = {"baseline": bl_name}

        parts = []
        for bin_name, bin_filter in MATURITY_BINS.items():
            mask = bin_filter(chc)
            n = mask.sum()
            if n > 0:
                mae = mean_absolute_error(y_true[mask], oof_preds.loc[mask, pred_col])
            else:
                mae = np.nan
            row[f"{bin_name}_MAE"] = mae
            row[f"{bin_name}_n"] = int(n)
            parts.append(f"{mae:>8.3f} (n={n:>4d})")

        strat_rows.append(row)
        print(f"  {bl_name:<28s}  {'  '.join(parts)}")

    # ── Temporal / personalization analysis ──
    print("\n")
    print("=" * 60)
    print("TEMPORAL ANALYSIS: MAE by cycle_history_count")
    print("=" * 60)

    temporal_rows = []
    for chc_val in [1, 2, 3]:
        mask = chc == chc_val
        n = mask.sum()
        row_data = {"cycle_history_count": str(chc_val), "n": int(n)}
        for bl_name in BASELINES:
            pred_col = f"pred_{bl_name}"
            if n > 0:
                mae = mean_absolute_error(y_true[mask], oof_preds.loc[mask, pred_col])
            else:
                mae = np.nan
            row_data[f"{bl_name}_MAE"] = mae
        temporal_rows.append(row_data)

    # cycle_history_count >= 4
    mask = chc >= 4
    n = mask.sum()
    row_data = {"cycle_history_count": ">=4", "n": int(n)}
    for bl_name in BASELINES:
        pred_col = f"pred_{bl_name}"
        if n > 0:
            mae = mean_absolute_error(y_true[mask], oof_preds.loc[mask, pred_col])
        else:
            mae = np.nan
        row_data[f"{bl_name}_MAE"] = mae
    temporal_rows.append(row_data)

    temporal_df = pd.DataFrame(temporal_rows)
    print(temporal_df.to_string(index=False))

    # ──────────────────────────────────────────────────────────────────────
    # 6. SAVE OUTPUTS
    # ──────────────────────────────────────────────────────────────────────

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save per-fold + aggregate results
    agg_df = pd.DataFrame(agg_rows)
    full_results = pd.concat([results_df, agg_df], ignore_index=True)
    full_results.to_csv(RESULTS_FILE, index=False)
    print(f"\n  [SAVED] {RESULTS_FILE}")

    # Save OOF predictions (includes fold assignments for reuse)
    oof_preds.to_csv(OOF_FILE, index=False)
    print(f"  [SAVED] {OOF_FILE}")

    # ──────────────────────────────────────────────────────────────────────
    # 7. FINAL SUMMARY
    # ──────────────────────────────────────────────────────────────────────

    print("\n")
    print("=" * 60)
    print("EXPERIMENT COMPLETE")
    print("=" * 60)
    print(f"  Dataset:          {DATA_PATH}")
    print(f"  Rows:             {len(df)}")
    print(f"  Participants:     {df['ClientID'].nunique()}")
    print(f"  Folds:            {N_SPLITS}")
    print(f"  Baselines:        {len(BASELINES)}")
    print(f"  Results:          {RESULTS_FILE}")
    print(f"  OOF Predictions:  {OOF_FILE}")
    print()

    return full_results, oof_preds, temporal_df, strat_rows


if __name__ == "__main__":
    run_experiment()
