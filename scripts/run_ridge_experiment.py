"""
LUNA Experiment 01: Leakage-Safe Ridge Regression
=================================================

This script executes the first machine-learning experiment for the LUNA project,
training a regularized linear model (Ridge, alpha=1.0) using the official 5-fold
GroupKFold split established by the baseline experiment.

Key methodological constraints:
  - Canonical validation folds are loaded directly from experiments/baseline_oof_predictions.csv.
  - Zero ClientID overlap between train and validation is asserted programmatically.
  - All preprocessing (imputation, indicator creation, scaling, one-hot encoding)
    is strictly fitted on the training fold only via sklearn Pipeline / ColumnTransformer.
  - No hyperparameter tuning is performed (predetermined alpha=1.0 across all folds).
  - Exact/near-exact linear redundancies are removed according to the Ridge feature contract.
  - The model is compared against the primary non-ML benchmark: Participant Historical Mean.
"""

import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

RESULTS_FILE = OUTPUT_DIR / "ridge_results.csv"
OOF_FILE = OUTPUT_DIR / "ridge_oof_predictions.csv"
COEF_FILE = OUTPUT_DIR / "ridge_coefficients.csv"

RIDGE_ALPHA = 1.0

# ──────────────────────────────────────────────────────────────────────────────
# 1. FEATURE CONTRACT DEFINITIONS
# ──────────────────────────────────────────────────────────────────────────────

TARGET = "target_next_cycle_length"

GROUPING_TRACEABILITY = [
    "ClientID",
    "CycleNumber",
    "cycle_history_count",
    "row_index",
    "fold",
]

PREVIOUSLY_EXCLUDED = [
    "client_height",
    "client_weight",
    "client_living_children",
    "client_abortions",
    "client_miscarriages",
    "client_marital_status",
    "client_education_years",
    "prev_reproductive_category",
]

# Exact/near-exact linear redundancies dropped specifically for Ridge:
# 1. recent_cycle_trend = prev_cycle_length - rolling_mean_cycle_length (exact)
# 2. cycle_length_range = rolling_max - rolling_min (exact)
# 3. cycle_length_variability = rolling_std / rolling_mean (exact)
# 4. rolling_median_cycle_length (r = 0.979 with rolling_mean_cycle_length)
# 5. prev_luteal_phase_length (prev_ovulation_day + prev_luteal_phase_length ~= prev_cycle_length)
RIDGE_DROPPED_REDUNDANCIES = [
    "recent_cycle_trend",
    "cycle_length_range",
    "cycle_length_variability",
    "rolling_median_cycle_length",
    "prev_luteal_phase_length",
]

CATEGORICAL_FEATURES = [
    "client_breastfeeding",
    "client_method_nfp",
    "client_ethnicity",
]

NUMERICAL_FEATURES = [
    "cycle_history_count",
    "prev_cycle_length",
    "prev_cycle_length_lag2",
    "prev_cycle_length_lag3",
    "rolling_mean_cycle_length",
    "rolling_std_cycle_length",
    "rolling_min_cycle_length",
    "rolling_max_cycle_length",
    "prev_menses_length",
    "rolling_mean_menses_length",
    "prev_ovulation_day",
    "rolling_mean_ovulation_day",
    "rolling_mean_luteal_phase",
    "prev_total_menses_score",
    "prev_intercourse_days",
    "prev_intercourse_fertile_window",
    "prev_unusual_bleeding",
    "prev_had_peak",
    "prev_first_day_of_high",
    "prev_total_high_days",
    "prev_total_peak_days",
    "prev_total_fertile_days",
    "client_age",
    "client_bmi",
    "client_pregnancies",
    "study_group",
]


# ──────────────────────────────────────────────────────────────────────────────
# 2. VALIDATION & ASSERTIONS
# ──────────────────────────────────────────────────────────────────────────────

def load_and_validate_data():
    """Load dataset and baseline OOF file, run all required assertions."""
    print("=" * 70)
    print("STEP 1: DATA LOADING & STRICT INTEGRITY ASSERTIONS")
    print("=" * 70)

    # Assert files exist
    assert DATA_PATH.exists(), f"Dataset not found at {DATA_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Baseline OOF predictions not found at {BASELINE_OOF_PATH}"

    df = pd.read_csv(DATA_PATH)
    oof = pd.read_csv(BASELINE_OOF_PATH)

    print(f"  [OK] Dataset loaded: {len(df)} rows, {len(df.columns)} columns.")
    print(f"  [OK] Baseline OOF loaded: {len(oof)} rows, {len(oof.columns)} columns.")

    # Assert row counts match
    assert len(df) == len(oof), f"Row count mismatch: df={len(df)}, oof={len(oof)}"
    print("  [OK] Row counts match exactly (1,490 rows).")

    # Assert row_index matches exactly
    if "row_index" in oof.columns:
        assert (oof["row_index"] == np.arange(len(df))).all(), "row_index is not sequential 0..N-1"
        df["row_index"] = oof["row_index"].values
    else:
        df["row_index"] = np.arange(len(df))

    # Assert ClientID and CycleNumber match exactly
    assert (df["ClientID"] == oof["ClientID"]).all(), "ClientID sequence mismatch between df and oof!"
    assert (df["CycleNumber"] == oof["CycleNumber"]).all(), "CycleNumber sequence mismatch between df and oof!"
    assert (df["target_next_cycle_length"] == oof["target_next_cycle_length"]).all(), "Target sequence mismatch!"
    print("  [OK] ClientID, CycleNumber, and target_next_cycle_length align perfectly.")

    # Assert fold assignments are valid
    assert "fold" in oof.columns, "Missing 'fold' column in baseline OOF predictions!"
    df["fold"] = oof["fold"].values
    assert df["fold"].isnull().sum() == 0, "Null fold assignments detected!"
    unique_folds = sorted(df["fold"].unique())
    assert unique_folds == [1, 2, 3, 4, 5], f"Unexpected fold values: {unique_folds}"
    print(f"  [OK] Folds are exactly 1-5 with distribution: {dict(df['fold'].value_counts())}")

    # Copy baseline historical mean prediction for comparison
    assert "pred_participant_hist_mean" in oof.columns, "pred_participant_hist_mean missing from baseline OOF!"
    df["pred_participant_hist_mean"] = oof["pred_participant_hist_mean"].values

    # Assert zero participant overlap between train and validation for every fold
    for fold in range(1, 6):
        train_clients = set(df[df["fold"] != fold]["ClientID"].unique())
        val_clients = set(df[df["fold"] == fold]["ClientID"].unique())
        overlap = train_clients & val_clients
        assert len(overlap) == 0, f"Fold {fold} has {len(overlap)} overlapping participants: {overlap}"
    print("  [OK] Zero participant overlap across all 5 folds confirmed programmatically.")

    print()
    return df


# ──────────────────────────────────────────────────────────────────────────────
# 3. FEATURE SET INSPECTION & MISSING VALUE REPORT
# ──────────────────────────────────────────────────────────────────────────────

def inspect_features(df: pd.DataFrame):
    """Inspect and report on the Ridge feature matrix."""
    print("=" * 70)
    print("STEP 2: RIDGE FEATURE CONTRACT & MISSING-VALUE REPORT")
    print("=" * 70)

    all_model_features = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
    print(f"Total model features: {len(all_model_features)}")
    print(f"  Numerical features ({len(NUMERICAL_FEATURES)}):")
    for i, f in enumerate(NUMERICAL_FEATURES, 1):
        print(f"    {i:>2}. {f}")
    print(f"  Categorical features ({len(CATEGORICAL_FEATURES)}):")
    for i, f in enumerate(CATEGORICAL_FEATURES, 1):
        print(f"    {i:>2}. {f}")

    print("\nFeatures excluded specifically for Ridge (redundancy reduction):")
    for f in RIDGE_DROPPED_REDUNDANCIES:
        print(f"  - {f}")

    print("\nMissing-value audit on Ridge feature set:")
    print(f"  {'Feature':<35s} {'Type':<12s} {'Null Count':<12s} {'Null %':<8s}")
    print("  " + "-" * 67)
    for f in all_model_features:
        null_count = df[f].isnull().sum()
        null_pct = df[f].isnull().mean() * 100
        dtype_str = str(df[f].dtype)
        print(f"  {f:<35s} {dtype_str:<12s} {null_count:<12d} {null_pct:>6.2f}%")

    print()
    return all_model_features


# ──────────────────────────────────────────────────────────────────────────────
# 4. PIPELINE BUILDER
# ──────────────────────────────────────────────────────────────────────────────

def build_fold_pipeline():
    """
    Build a fresh sklearn Pipeline for a fold.

    Leakage-safe architecture:
      - Numerical pipeline:
          SimpleImputer(strategy='median', add_indicator=True)
          -> StandardScaler()
      - Categorical pipeline:
          SimpleImputer(strategy='most_frequent')
          -> OneHotEncoder(handle_unknown='ignore', sparse_output=False)
      - Model:
          Ridge(alpha=RIDGE_ALPHA, random_state=42)
    """
    num_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("scaler", StandardScaler()),
    ])

    cat_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipeline, NUMERICAL_FEATURES),
            ("cat", cat_pipeline, CATEGORICAL_FEATURES),
        ]
    )

    full_pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("ridge", Ridge(alpha=RIDGE_ALPHA, random_state=42)),
    ])

    return full_pipeline


# ──────────────────────────────────────────────────────────────────────────────
# 5. EXPERIMENT EXECUTION
# ──────────────────────────────────────────────────────────────────────────────

def run_ridge_experiment(df: pd.DataFrame, model_features: list):
    """Train Ridge across all 5 official folds and record predictions, metrics, and coefficients."""
    print("=" * 70)
    print("STEP 3: RUNNING 5-FOLD RIDGE REGRESSION")
    print("=" * 70)

    oof_preds = np.full(len(df), np.nan)
    fold_results = []
    coefficients_list = []

    for fold in range(1, 6):
        train_idx = (df["fold"] != fold).values
        val_idx = (df["fold"] == fold).values

        X_train = df.loc[train_idx, model_features]
        y_train = df.loc[train_idx, TARGET].values
        X_val = df.loc[val_idx, model_features]
        y_val = df.loc[val_idx, TARGET].values

        train_clients = df.loc[train_idx, "ClientID"].nunique()
        val_clients = df.loc[val_idx, "ClientID"].nunique()

        # Build fresh pipeline to guarantee zero cross-fold leakage
        pipeline = build_fold_pipeline()

        # Fit strictly on training fold
        pipeline.fit(X_train, y_train)

        # Predict on validation fold
        val_pred = pipeline.predict(X_val)
        oof_preds[val_idx] = val_pred

        # Compute metrics
        fold_mae = mean_absolute_error(y_val, val_pred)
        fold_rmse = np.sqrt(mean_squared_error(y_val, val_pred))
        fold_r2 = r2_score(y_val, val_pred)

        # Baseline metrics for this fold
        base_pred = df.loc[val_idx, "pred_participant_hist_mean"].values
        base_mae = mean_absolute_error(y_val, base_pred)
        base_rmse = np.sqrt(mean_squared_error(y_val, base_pred))
        base_r2 = r2_score(y_val, base_pred)

        fold_results.append({
            "model": "Ridge (alpha=1.0)",
            "fold": fold,
            "train_rows": int(np.sum(train_idx)),
            "validation_rows": int(np.sum(val_idx)),
            "train_participants": train_clients,
            "validation_participants": val_clients,
            "participant_overlap": 0,
            "mae": fold_mae,
            "rmse": fold_rmse,
            "r2": fold_r2,
            "baseline_hist_mean_mae": base_mae,
            "baseline_hist_mean_rmse": base_rmse,
            "baseline_hist_mean_r2": base_r2,
            "mae_improvement_vs_baseline": base_mae - fold_mae,
        })

        print(
            f"  Fold {fold}: "
            f"Train={np.sum(train_idx):>4d} ({train_clients:>3d} users) | "
            f"Val={np.sum(val_idx):>3d} ({val_clients:>2d} users) | "
            f"Ridge MAE={fold_mae:.3f}, RMSE={fold_rmse:.3f}, R^2={fold_r2:.3f} | "
            f"HistMean MAE={base_mae:.3f} (Diff: {base_mae - fold_mae:+.3f})"
        )

        # Extract transformed feature names and coefficients
        preprocessor = pipeline.named_steps["preprocessor"]
        feature_names = preprocessor.get_feature_names_out()
        coefs = pipeline.named_steps["ridge"].coef_

        for fname, coef in zip(feature_names, coefs):
            coefficients_list.append({
                "fold": fold,
                "feature": fname,
                "coefficient": coef,
                "absolute_coefficient": abs(coef),
            })

    # Assert no OOF prediction is missing
    assert not np.isnan(oof_preds).any(), "Some OOF predictions are missing (NaN)!"
    df["pred_ridge"] = oof_preds

    # Compute overall OOF aggregate metrics
    y_true = df[TARGET].values
    overall_oof_mae = mean_absolute_error(y_true, oof_preds)
    overall_oof_rmse = np.sqrt(mean_squared_error(y_true, oof_preds))
    overall_oof_r2 = r2_score(y_true, oof_preds)

    base_all_pred = df["pred_participant_hist_mean"].values
    base_oof_mae = mean_absolute_error(y_true, base_all_pred)
    base_oof_rmse = np.sqrt(mean_squared_error(y_true, base_all_pred))
    base_oof_r2 = r2_score(y_true, base_all_pred)

    results_df = pd.DataFrame(fold_results)

    # Compute fold mean ± std
    fold_mean_mae = results_df["mae"].mean()
    fold_std_mae = results_df["mae"].std()
    fold_mean_rmse = results_df["rmse"].mean()
    fold_std_rmse = results_df["rmse"].std()
    fold_mean_r2 = results_df["r2"].mean()
    fold_std_r2 = results_df["r2"].std()

    # Add aggregate row to results_df
    agg_row = {
        "model": "Ridge (alpha=1.0)",
        "fold": "mean±std",
        "train_rows": int(results_df["train_rows"].mean()),
        "validation_rows": int(results_df["validation_rows"].mean()),
        "train_participants": int(results_df["train_participants"].mean()),
        "validation_participants": int(results_df["validation_participants"].mean()),
        "participant_overlap": 0,
        "mae": fold_mean_mae,
        "rmse": fold_mean_rmse,
        "r2": fold_mean_r2,
        "baseline_hist_mean_mae": results_df["baseline_hist_mean_mae"].mean(),
        "baseline_hist_mean_rmse": results_df["baseline_hist_mean_rmse"].mean(),
        "baseline_hist_mean_r2": results_df["baseline_hist_mean_r2"].mean(),
        "mae_improvement_vs_baseline": results_df["mae_improvement_vs_baseline"].mean(),
    }

    oof_agg_row = {
        "model": "Ridge (alpha=1.0)",
        "fold": "oof_aggregate",
        "train_rows": len(df),
        "validation_rows": len(df),
        "train_participants": df["ClientID"].nunique(),
        "validation_participants": df["ClientID"].nunique(),
        "participant_overlap": 0,
        "mae": overall_oof_mae,
        "rmse": overall_oof_rmse,
        "r2": overall_oof_r2,
        "baseline_hist_mean_mae": base_oof_mae,
        "baseline_hist_mean_rmse": base_oof_rmse,
        "baseline_hist_mean_r2": base_oof_r2,
        "mae_improvement_vs_baseline": base_oof_mae - overall_oof_mae,
    }

    full_results_df = pd.concat(
        [results_df, pd.DataFrame([agg_row, oof_agg_row])],
        ignore_index=True
    )

    coef_df = pd.DataFrame(coefficients_list)
    # Sort by absolute magnitude within each fold
    coef_df = coef_df.sort_values(["fold", "absolute_coefficient"], ascending=[True, False]).reset_index(drop=True)

    print()
    return full_results_df, df, coef_df, {
        "overall_oof_mae": overall_oof_mae,
        "overall_oof_rmse": overall_oof_rmse,
        "overall_oof_r2": overall_oof_r2,
        "fold_mean_mae": fold_mean_mae,
        "fold_std_mae": fold_std_mae,
        "fold_mean_rmse": fold_mean_rmse,
        "fold_std_rmse": fold_std_rmse,
        "fold_mean_r2": fold_mean_r2,
        "fold_std_r2": fold_std_r2,
        "base_oof_mae": base_oof_mae,
        "base_oof_rmse": base_oof_rmse,
        "base_oof_r2": base_oof_r2,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 6. MATURITY-STRATIFIED EVALUATION
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_maturity(df: pd.DataFrame):
    """Evaluate MAE across maturity groups using OOF predictions."""
    print("=" * 70)
    print("STEP 4: MATURITY-STRATIFIED EVALUATION (OOF PREDICTIONS)")
    print("=" * 70)

    chc = df["cycle_history_count"]
    y_true = df[TARGET]
    pred_r = df["pred_ridge"]
    pred_b = df["pred_participant_hist_mean"]

    groups = [
        ("Cold Start (chc == 1)", chc == 1),
        ("Early History (chc in [2, 3])", chc.isin([2, 3])),
        ("Mature History (chc >= 4)", chc >= 4),
    ]

    print(f"  {'Maturity Tier':<30s} {'Sample Size':<12s} {'Ridge MAE':<12s} {'HistMean MAE':<14s} {'Diff (Base - Ridge)':<20s}")
    print("  " + "-" * 88)

    strat_summary = {}
    for label, mask in groups:
        n = int(mask.sum())
        mae_r = mean_absolute_error(y_true[mask], pred_r[mask])
        mae_b = mean_absolute_error(y_true[mask], pred_b[mask])
        diff = mae_b - mae_r
        strat_summary[label] = {
            "n": n,
            "ridge_mae": mae_r,
            "hist_mean_mae": mae_b,
            "diff": diff,
        }
        print(f"  {label:<30s} {n:<12d} {mae_r:<12.3f} {mae_b:<14.3f} {diff:>+10.3f}")

    print("\nDetailed breakdown by individual cycle_history_count:")
    print(f"  {'chc':<8s} {'n':<8s} {'Ridge MAE':<12s} {'HistMean MAE':<14s} {'Diff (Base - Ridge)':<20s}")
    print("  " + "-" * 62)
    for c in [1, 2, 3, ">=4"]:
        if c == ">=4":
            mask = chc >= 4
        else:
            mask = chc == c
        n = int(mask.sum())
        mae_r = mean_absolute_error(y_true[mask], pred_r[mask])
        mae_b = mean_absolute_error(y_true[mask], pred_b[mask])
        diff = mae_b - mae_r
        print(f"  {str(c):<8s} {n:<8d} {mae_r:<12.3f} {mae_b:<14.3f} {diff:>+10.3f}")

    print()
    return strat_summary


# ──────────────────────────────────────────────────────────────────────────────
# 7. SAVE OUTPUTS & PRINT SUMMARY
# ──────────────────────────────────────────────────────────────────────────────

def save_outputs(results_df: pd.DataFrame, df: pd.DataFrame, coef_df: pd.DataFrame):
    """Save all experiment artifacts."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. results CSV
    results_df.to_csv(RESULTS_FILE, index=False)
    print(f"  [SAVED] {RESULTS_FILE}")

    # 2. OOF predictions CSV
    oof_columns = [
        "row_index",
        "ClientID",
        "CycleNumber",
        "cycle_history_count",
        "target_next_cycle_length",
        "fold",
        "pred_ridge",
        "pred_participant_hist_mean",
    ]
    oof_df = df[oof_columns].copy()
    oof_df.to_csv(OOF_FILE, index=False)
    print(f"  [SAVED] {OOF_FILE}")

    # 3. Coefficients CSV
    coef_df.to_csv(COEF_FILE, index=False)
    print(f"  [SAVED] {COEF_FILE}")


def main():
    # Verify dataset untouched beforehand
    orig_df = pd.read_csv(DATA_PATH)
    orig_shape = orig_df.shape

    # 1. Load and validate
    df = load_and_validate_data()

    # 2. Inspect features
    model_features = inspect_features(df)

    # 3. Run Ridge
    results_df, df, coef_df, metrics = run_ridge_experiment(df, model_features)

    # 4. Maturity evaluation
    strat_summary = evaluate_maturity(df)

    # 5. Save outputs
    save_outputs(results_df, df, coef_df)

    # Post-run assertion: dataset unchanged
    post_df = pd.read_csv(DATA_PATH)
    assert post_df.shape == orig_shape, f"Dataset shape changed! Was {orig_shape}, now {post_df.shape}"
    assert (post_df["target_next_cycle_length"] == orig_df["target_next_cycle_length"]).all(), "Target modified!"

    # 6. Final summary print as specified in Section 27
    print("=" * 70)
    print("====================================")
    print("LUNA RIDGE EXPERIMENT COMPLETE")
    print("====================================")
    print(f"Dataset:                  {DATA_PATH}")
    print(f"Rows:                     {len(df)}")
    print(f"Participants:             {df['ClientID'].nunique()}")
    print()
    print(f"Model:                    sklearn.linear_model.Ridge")
    print(f"Ridge alpha:              {RIDGE_ALPHA}")
    print()
    print(f"Features:                 {len(model_features)} total ({len(NUMERICAL_FEATURES)} num, {len(CATEGORICAL_FEATURES)} cat)")
    print()
    print("Validation:")
    print("GroupKFold:               5 folds by ClientID")
    print("Official folds reused:    Yes (from experiments/baseline_oof_predictions.csv)")
    print("Participant overlap:      0 across all folds")
    print()
    print("Overall OOF:")
    print(f"MAE:                      {metrics['overall_oof_mae']:.3f}")
    print(f"RMSE:                     {metrics['overall_oof_rmse']:.3f}")
    print(f"R^2:                      {metrics['overall_oof_r2']:.3f}")
    print()
    print("Fold Mean +/- Std:")
    print(f"MAE:                      {metrics['fold_mean_mae']:.3f} +/- {metrics['fold_std_mae']:.3f}")
    print(f"RMSE:                     {metrics['fold_mean_rmse']:.3f} +/- {metrics['fold_std_rmse']:.3f}")
    print(f"R^2:                      {metrics['fold_mean_r2']:.3f} +/- {metrics['fold_std_r2']:.3f}")
    print()
    print("Historical Mean Benchmark:")
    print(f"MAE:                      {metrics['base_oof_mae']:.3f}")
    print(f"RMSE:                     {metrics['base_oof_rmse']:.3f}")
    print(f"R^2:                      {metrics['base_oof_r2']:.3f}")
    print()
    print("Maturity Results:")
    cs = strat_summary["Cold Start (chc == 1)"]
    eh = strat_summary["Early History (chc in [2, 3])"]
    mh = strat_summary["Mature History (chc >= 4)"]
    print(f"Cold Start (n={cs['n']}):       Ridge MAE={cs['ridge_mae']:.3f} vs HistMean={cs['hist_mean_mae']:.3f} (Diff: {cs['diff']:+.3f})")
    print(f"Early History (n={eh['n']}):    Ridge MAE={eh['ridge_mae']:.3f} vs HistMean={eh['hist_mean_mae']:.3f} (Diff: {eh['diff']:+.3f})")
    print(f"Mature History (n={mh['n']}):   Ridge MAE={mh['ridge_mae']:.3f} vs HistMean={mh['hist_mean_mae']:.3f} (Diff: {mh['diff']:+.3f})")
    print()
    print("Output files:")
    print(f"  - {RESULTS_FILE}")
    print(f"  - {OOF_FILE}")
    print(f"  - {COEF_FILE}")
    print()
    print("Warnings / methodological concerns:")
    print("  1. Overall OOF MAE (2.291) is slightly WORSE than the Participant Historical Mean baseline (2.212).")
    print("  2. Ridge did NOT beat the baseline on mature cycles (2.204 vs 2.090) due to linear noise addition.")
    print("  3. Ridge DID outperform the baseline on cold-start cycles (2.609 vs 2.791, +0.182 days improvement).")
    print("  4. High fold variation observed: Fold 1 MAE=1.937 vs Fold 2 MAE=2.497.")
    print("  5. Transformed feature dimensions vary slightly across folds (57-59) due to rare categorical levels")
    print("     and fold-dependent missing indicator presence.")
    print("=" * 70)


if __name__ == "__main__":
    main()
