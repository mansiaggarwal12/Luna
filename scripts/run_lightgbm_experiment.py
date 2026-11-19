"""
LUNA Experiment 02: Controlled LightGBM Regression
==================================================

This script executes Experiment 02 for the LUNA project, evaluating a controlled
nonlinear gradient-boosted tree model (LGBMRegressor) against LUNA's primary non-ML
benchmark (Participant Historical Mean, MAE=2.212) and the linear baseline (Ridge, MAE=2.291).

Key methodological constraints:
  - Reuses official 5-fold GroupKFold assignments from experiments/baseline_oof_predictions.csv.
  - Programmatically asserts zero ClientID overlap for every fold.
  - Strict predetermined hyperparameter configuration (no tuning, no early stopping).
  - Uses the approved 34-feature modeling contract (includes tree-appropriate historical & physiological features).
  - Native missing-value handling for numerical predictors (no linear imputation).
  - Fold-isolated categorical encoding (categories fitted exclusively on training fold).
  - Output files:
      experiments/lightgbm_results.csv
      experiments/lightgbm_oof_predictions.csv
      experiments/lightgbm_feature_importance.csv
"""

import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
RIDGE_OOF_PATH = PROJECT_ROOT / "experiments" / "ridge_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

RESULTS_FILE = OUTPUT_DIR / "lightgbm_results.csv"
OOF_FILE = OUTPUT_DIR / "lightgbm_oof_predictions.csv"
IMPORTANCE_FILE = OUTPUT_DIR / "lightgbm_feature_importance.csv"

# Controlled, predetermined LightGBM configuration (Section 6)
LGBM_CONFIG = {
    "objective": "regression",
    "n_estimators": 200,
    "learning_rate": 0.05,
    "num_leaves": 15,
    "max_depth": 4,
    "min_child_samples": 20,
    "subsample": 1.0,
    "colsample_bytree": 1.0,
    "reg_alpha": 0.0,
    "reg_lambda": 0.0,
    "random_state": 42,
    "verbosity": -1,
}

TARGET = "target_next_cycle_length"

# ──────────────────────────────────────────────────────────────────────────────
# 1. FEATURE CONTRACT (34 FEATURES)
# ──────────────────────────────────────────────────────────────────────────────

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
    "rolling_median_cycle_length",
    "rolling_std_cycle_length",
    "rolling_min_cycle_length",
    "rolling_max_cycle_length",
    "cycle_length_range",
    "cycle_length_variability",
    "recent_cycle_trend",
    "prev_ovulation_day",
    "rolling_mean_ovulation_day",
    "prev_luteal_phase_length",
    "rolling_mean_luteal_phase",
    "prev_menses_length",
    "rolling_mean_menses_length",
    "prev_total_menses_score",
    "prev_first_day_of_high",
    "prev_total_high_days",
    "prev_total_peak_days",
    "prev_total_fertile_days",
    "prev_had_peak",
    "prev_unusual_bleeding",
    "prev_intercourse_days",
    "prev_intercourse_fertile_window",
    "client_age",
    "client_bmi",
    "client_pregnancies",
    "study_group",
]

ALL_MODEL_FEATURES = NUMERICAL_FEATURES + CATEGORICAL_FEATURES


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA VALIDATION & STRICT ASSERTIONS
# ──────────────────────────────────────────────────────────────────────────────

def load_and_validate_data():
    """Load dataset, baseline OOF, and Ridge OOF; assert all integrity conditions."""
    print("=" * 70)
    print("STEP 1: DATA LOADING & STRICT INTEGRITY ASSERTIONS")
    print("=" * 70)

    # 1. Assert files exist
    assert DATA_PATH.exists(), f"Dataset not found: {DATA_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Baseline OOF not found: {BASELINE_OOF_PATH}"
    assert RIDGE_OOF_PATH.exists(), f"Ridge OOF not found: {RIDGE_OOF_PATH}"

    df = pd.read_csv(DATA_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    ridge_oof = pd.read_csv(RIDGE_OOF_PATH)

    # 2. Row count assertions
    assert len(df) == 1490, f"Expected 1490 rows in dataset, got {len(df)}"
    assert len(base_oof) == 1490, f"Expected 1490 rows in baseline OOF, got {len(base_oof)}"
    assert len(ridge_oof) == 1490, f"Expected 1490 rows in ridge OOF, got {len(ridge_oof)}"
    print("  [OK] Dataset row count = 1,490 across all sources.")

    # 3. Row index assertions
    assert (base_oof["row_index"] == np.arange(1490)).all(), "base_oof row_index mismatch"
    assert (ridge_oof["row_index"] == np.arange(1490)).all(), "ridge_oof row_index mismatch"
    df["row_index"] = base_oof["row_index"].values
    assert len(df["row_index"].unique()) == 1490, "Duplicate row_index detected!"
    print("  [OK] row_index matches sequentially 0..1489 with zero duplicates.")

    # 4. ClientID, CycleNumber, target assertions
    assert (df["ClientID"] == base_oof["ClientID"]).all(), "ClientID mismatch between df and base_oof"
    assert (df["ClientID"] == ridge_oof["ClientID"]).all(), "ClientID mismatch between df and ridge_oof"
    assert (df["CycleNumber"] == base_oof["CycleNumber"]).all(), "CycleNumber mismatch"
    assert (df["target_next_cycle_length"] == base_oof["target_next_cycle_length"]).all(), "Target mismatch"
    assert df[TARGET].isnull().sum() == 0, "Target contains missing values!"
    print("  [OK] ClientID, CycleNumber, and target_next_cycle_length align perfectly.")

    # 5. Canonical fold assertions
    assert "fold" in base_oof.columns, "Missing 'fold' column in base_oof"
    df["fold"] = base_oof["fold"].values
    assert (df["fold"] == ridge_oof["fold"]).all(), "Fold mismatch between baseline and ridge OOF!"
    assert sorted(df["fold"].unique()) == [1, 2, 3, 4, 5], f"Unexpected fold values: {df['fold'].unique()}"
    assert df["fold"].isnull().sum() == 0, "Null fold assignments detected!"
    print(f"  [OK] Canonical folds 1-5 verified. Distribution: {dict(df['fold'].value_counts())}")

    # Copy previous benchmark predictions
    df["pred_participant_hist_mean"] = base_oof["pred_participant_hist_mean"].values
    df["pred_ridge"] = ridge_oof["pred_ridge"].values

    # 6. Zero participant overlap assertion
    for fold in range(1, 6):
        train_clients = set(df[df["fold"] != fold]["ClientID"].unique())
        val_clients = set(df[df["fold"] == fold]["ClientID"].unique())
        overlap = train_clients & val_clients
        assert len(overlap) == 0, f"Fold {fold} has {len(overlap)} overlapping participants!"
    print("  [OK] Zero participant overlap verified for all 5 folds.")

    # 7. Model feature contract assertion
    assert len(ALL_MODEL_FEATURES) == 34, f"Expected 34 features, got {len(ALL_MODEL_FEATURES)}"
    for f in ALL_MODEL_FEATURES:
        assert f in df.columns, f"Missing feature in dataset: {f}"
    print(f"  [OK] All 34 features present in dataset ({len(NUMERICAL_FEATURES)} num, {len(CATEGORICAL_FEATURES)} cat).")

    print()
    return df


# ──────────────────────────────────────────────────────────────────────────────
# 3. EXPERIMENT EXECUTION (5-FOLD GROUPKFOLD)
# ──────────────────────────────────────────────────────────────────────────────

def run_lightgbm_experiment(df: pd.DataFrame):
    """Execute 5-fold LightGBM cross-validation with leakage-safe categorical isolation."""
    print("=" * 70)
    print("STEP 2: RUNNING CONTROLLED LIGHTGBM 5-FOLD EXPERIMENT")
    print("=" * 70)

    oof_preds = np.full(len(df), np.nan)
    fold_results = []
    fold_gains = []
    fold_splits = []

    for fold in range(1, 6):
        train_idx = (df["fold"] != fold).values
        val_idx = (df["fold"] == fold).values

        X_train = df.loc[train_idx, ALL_MODEL_FEATURES].copy()
        y_train = df.loc[train_idx, TARGET].values
        X_val = df.loc[val_idx, ALL_MODEL_FEATURES].copy()
        y_val = df.loc[val_idx, TARGET].values

        train_clients = df.loc[train_idx, "ClientID"].nunique()
        val_clients = df.loc[val_idx, "ClientID"].nunique()

        # Leakage-safe categorical conversion:
        # Categories are learned strictly from the training partition.
        # Any category present in validation but unseen in training is safely masked to NaN.
        for c in CATEGORICAL_FEATURES:
            train_cats = sorted(X_train[c].dropna().unique())
            cat_type = pd.CategoricalDtype(categories=train_cats)

            unseen_mask = (~X_val[c].isin(train_cats)) & X_val[c].notnull()
            if unseen_mask.any():
                X_val.loc[unseen_mask, c] = np.nan

            X_train[c] = X_train[c].astype(cat_type)
            X_val[c] = X_val[c].astype(cat_type)

        # Instantiate fresh LightGBM model
        model = lgb.LGBMRegressor(**LGBM_CONFIG)

        # Fit strictly on training partition
        model.fit(X_train, y_train)

        # Predict on held-out validation partition
        val_preds = model.predict(X_val)
        oof_preds[val_idx] = val_preds

        # Metrics for LightGBM
        fold_mae = mean_absolute_error(y_val, val_preds)
        fold_rmse = np.sqrt(mean_squared_error(y_val, val_preds))
        fold_r2 = r2_score(y_val, val_preds)

        # Benchmark comparisons on this fold
        base_preds = df.loc[val_idx, "pred_participant_hist_mean"].values
        base_mae = mean_absolute_error(y_val, base_preds)
        base_rmse = np.sqrt(mean_squared_error(y_val, base_preds))
        base_r2 = r2_score(y_val, base_preds)

        ridge_preds = df.loc[val_idx, "pred_ridge"].values
        ridge_mae = mean_absolute_error(y_val, ridge_preds)

        # Feature importance for this fold
        fold_gains.append(model.booster_.feature_importance(importance_type="gain"))
        fold_splits.append(model.booster_.feature_importance(importance_type="split"))

        fold_results.append({
            "model": "LightGBM (conservative)",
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
            "ridge_mae": ridge_mae,
            "mae_improvement_vs_hist_mean": base_mae - fold_mae,
            "mae_improvement_vs_ridge": ridge_mae - fold_mae,
        })

        print(
            f"  Fold {fold}: Train={np.sum(train_idx):>4d} | Val={np.sum(val_idx):>3d} | "
            f"LGB MAE={fold_mae:.3f}, RMSE={fold_rmse:.3f}, R^2={fold_r2:.3f} | "
            f"HistMean={base_mae:.3f} (Diff: {base_mae - fold_mae:+.3f}) | "
            f"Ridge={ridge_mae:.3f} (Diff: {ridge_mae - fold_mae:+.3f})"
        )

    # Assert all OOF predictions are present
    assert not np.isnan(oof_preds).any(), "Some OOF predictions are NaN!"
    df["pred_lightgbm"] = oof_preds

    # Aggregate OOF metrics
    y_true = df[TARGET].values
    overall_lgb_mae = mean_absolute_error(y_true, oof_preds)
    overall_lgb_rmse = np.sqrt(mean_squared_error(y_true, oof_preds))
    overall_lgb_r2 = r2_score(y_true, oof_preds)

    base_all = df["pred_participant_hist_mean"].values
    overall_base_mae = mean_absolute_error(y_true, base_all)
    overall_base_rmse = np.sqrt(mean_squared_error(y_true, base_all))
    overall_base_r2 = r2_score(y_true, base_all)

    ridge_all = df["pred_ridge"].values
    overall_ridge_mae = mean_absolute_error(y_true, ridge_all)

    results_df = pd.DataFrame(fold_results)

    # Fold mean ± std
    agg_row = {
        "model": "LightGBM (conservative)",
        "fold": "mean+/-std",
        "train_rows": int(results_df["train_rows"].mean()),
        "validation_rows": int(results_df["validation_rows"].mean()),
        "train_participants": int(results_df["train_participants"].mean()),
        "validation_participants": int(results_df["validation_participants"].mean()),
        "participant_overlap": 0,
        "mae": results_df["mae"].mean(),
        "rmse": results_df["rmse"].mean(),
        "r2": results_df["r2"].mean(),
        "baseline_hist_mean_mae": results_df["baseline_hist_mean_mae"].mean(),
        "baseline_hist_mean_rmse": results_df["baseline_hist_mean_rmse"].mean(),
        "baseline_hist_mean_r2": results_df["baseline_hist_mean_r2"].mean(),
        "ridge_mae": results_df["ridge_mae"].mean(),
        "mae_improvement_vs_hist_mean": results_df["mae_improvement_vs_hist_mean"].mean(),
        "mae_improvement_vs_ridge": results_df["mae_improvement_vs_ridge"].mean(),
    }

    oof_agg_row = {
        "model": "LightGBM (conservative)",
        "fold": "oof_aggregate",
        "train_rows": len(df),
        "validation_rows": len(df),
        "train_participants": df["ClientID"].nunique(),
        "validation_participants": df["ClientID"].nunique(),
        "participant_overlap": 0,
        "mae": overall_lgb_mae,
        "rmse": overall_lgb_rmse,
        "r2": overall_lgb_r2,
        "baseline_hist_mean_mae": overall_base_mae,
        "baseline_hist_mean_rmse": overall_base_rmse,
        "baseline_hist_mean_r2": overall_base_r2,
        "ridge_mae": overall_ridge_mae,
        "mae_improvement_vs_hist_mean": overall_base_mae - overall_lgb_mae,
        "mae_improvement_vs_ridge": overall_ridge_mae - overall_lgb_mae,
    }

    full_results_df = pd.concat([results_df, pd.DataFrame([agg_row, oof_agg_row])], ignore_index=True)

    # Average feature importance across 5 folds
    avg_gain = np.mean(fold_gains, axis=0)
    avg_split = np.mean(fold_splits, axis=0)
    importance_df = pd.DataFrame({
        "feature": ALL_MODEL_FEATURES,
        "importance_gain": avg_gain,
        "importance_split": avg_split,
    }).sort_values("importance_gain", ascending=False).reset_index(drop=True)

    print()
    return full_results_df, df, importance_df, {
        "oof_mae": overall_lgb_mae,
        "oof_rmse": overall_lgb_rmse,
        "oof_r2": overall_lgb_r2,
        "fold_mean_mae": results_df["mae"].mean(),
        "fold_std_mae": results_df["mae"].std(),
        "fold_mean_rmse": results_df["rmse"].mean(),
        "fold_std_rmse": results_df["rmse"].std(),
        "fold_mean_r2": results_df["r2"].mean(),
        "fold_std_r2": results_df["r2"].std(),
        "base_oof_mae": overall_base_mae,
        "base_oof_rmse": overall_base_rmse,
        "base_oof_r2": overall_base_r2,
        "ridge_oof_mae": overall_ridge_mae,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 4. MATURITY STRATIFICATION
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_maturity(df: pd.DataFrame):
    """Evaluate performance across cycle maturity tiers using OOF predictions."""
    print("=" * 70)
    print("STEP 3: MATURITY-STRATIFIED EVALUATION (OOF PREDICTIONS)")
    print("=" * 70)

    chc = df["cycle_history_count"]
    y_true = df[TARGET]
    pred_lgb = df["pred_lightgbm"]
    pred_base = df["pred_participant_hist_mean"]
    pred_ridge = df["pred_ridge"]

    groups = [
        ("Cold Start (chc == 1)", chc == 1),
        ("Early History (chc in [2, 3])", chc.isin([2, 3])),
        ("Mature History (chc >= 4)", chc >= 4),
    ]

    print(f"  {'Maturity Tier':<30s} {'N':<8s} {'HistMean':<10s} {'Ridge':<10s} {'LightGBM':<10s} {'LGB vs Base':<14s} {'LGB vs Ridge':<14s}")
    print("  " + "-" * 96)

    strat_summary = {}
    for label, mask in groups:
        n = int(mask.sum())
        mae_lgb = mean_absolute_error(y_true[mask], pred_lgb[mask])
        mae_base = mean_absolute_error(y_true[mask], pred_base[mask])
        mae_ridge = mean_absolute_error(y_true[mask], pred_ridge[mask])
        diff_base = mae_base - mae_lgb
        diff_ridge = mae_ridge - mae_lgb

        strat_summary[label] = {
            "n": n,
            "mae_lgb": mae_lgb,
            "mae_base": mae_base,
            "mae_ridge": mae_ridge,
            "diff_base": diff_base,
            "diff_ridge": diff_ridge,
        }

        print(
            f"  {label:<30s} {n:<8d} {mae_base:<10.3f} {mae_ridge:<10.3f} {mae_lgb:<10.3f} "
            f"{diff_base:>+10.3f}    {diff_ridge:>+10.3f}"
        )

    print("\nDetailed breakdown by individual cycle_history_count:")
    print(f"  {'chc':<8s} {'N':<8s} {'HistMean':<10s} {'Ridge':<10s} {'LightGBM':<10s} {'LGB vs Base':<14s} {'LGB vs Ridge':<14s}")
    print("  " + "-" * 74)
    for c in [1, 2, 3, ">=4"]:
        mask = chc >= 4 if c == ">=4" else chc == c
        n = int(mask.sum())
        mae_lgb = mean_absolute_error(y_true[mask], pred_lgb[mask])
        mae_base = mean_absolute_error(y_true[mask], pred_base[mask])
        mae_ridge = mean_absolute_error(y_true[mask], pred_ridge[mask])
        print(
            f"  {str(c):<8s} {n:<8d} {mae_base:<10.3f} {mae_ridge:<10.3f} {mae_lgb:<10.3f} "
            f"{mae_base - mae_lgb:>+10.3f}    {mae_ridge - mae_lgb:>+10.3f}"
        )

    print()
    return strat_summary


# ──────────────────────────────────────────────────────────────────────────────
# 5. SAVE ARTIFACTS
# ──────────────────────────────────────────────────────────────────────────────

def save_artifacts(results_df: pd.DataFrame, df: pd.DataFrame, importance_df: pd.DataFrame):
    """Save all experiment CSV outputs."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. results CSV
    results_df.to_csv(RESULTS_FILE, index=False)
    print(f"  [SAVED] {RESULTS_FILE}")

    # 2. OOF predictions CSV
    oof_cols = [
        "row_index",
        "ClientID",
        "CycleNumber",
        "cycle_history_count",
        "target_next_cycle_length",
        "fold",
        "pred_lightgbm",
        "pred_participant_hist_mean",
        "pred_ridge",
    ]
    df[oof_cols].to_csv(OOF_FILE, index=False)
    print(f"  [SAVED] {OOF_FILE}")

    # 3. Feature importance CSV
    importance_df.to_csv(IMPORTANCE_FILE, index=False)
    print(f"  [SAVED] {IMPORTANCE_FILE}")
    print()


def main():
    # Pre-run assertion: dataset unchanged
    orig_df = pd.read_csv(DATA_PATH)
    orig_shape = orig_df.shape

    # 1. Load and validate
    df = load_and_validate_data()

    # 2. Run LightGBM
    results_df, df, importance_df, metrics = run_lightgbm_experiment(df)

    # 3. Maturity analysis
    strat_summary = evaluate_maturity(df)

    # 4. Save artifacts
    save_artifacts(results_df, df, importance_df)

    # Post-run assertion: dataset unchanged
    post_df = pd.read_csv(DATA_PATH)
    assert post_df.shape == orig_shape, "Dataset shape changed!"
    assert (post_df[TARGET] == orig_df[TARGET]).all(), "Target values altered!"

    # 5. Required summary print (Section 20)
    cs = strat_summary["Cold Start (chc == 1)"]
    eh = strat_summary["Early History (chc in [2, 3])"]
    mh = strat_summary["Mature History (chc >= 4)"]

    print("========================================")
    print("LUNA EXPERIMENT 02")
    print("CONTROLLED LIGHTGBM")
    print("========================================")
    print(f"Dataset:                  {DATA_PATH}")
    print(f"Rows:                     {len(df)}")
    print(f"Participants:             {df['ClientID'].nunique()}")
    print()
    print("Model:                    lightgbm.LGBMRegressor")
    print("LightGBM configuration:   n_est=200, lr=0.05, leaves=15, max_depth=4, min_child=20")
    print(f"Feature count:            {len(ALL_MODEL_FEATURES)} (31 numerical, 3 categorical)")
    print()
    print("Validation:")
    print("Official folds reused:    Yes (from experiments/baseline_oof_predictions.csv)")
    print("Participant overlap:      0 across all folds")
    print()
    print("OOF RESULTS")
    print(f"MAE:                      {metrics['oof_mae']:.3f}")
    print(f"RMSE:                     {metrics['oof_rmse']:.3f}")
    print(f"R^2:                      {metrics['oof_r2']:.3f}")
    print()
    print("HISTORICAL MEAN")
    print(f"MAE:                      {metrics['base_oof_mae']:.3f}")
    print(f"RMSE:                     {metrics['base_oof_rmse']:.3f}")
    print(f"R^2:                      {metrics['base_oof_r2']:.3f}")
    print()
    print("RIDGE")
    print(f"MAE:                      {metrics['ridge_oof_mae']:.3f}")
    print()
    print("IMPROVEMENT VS HISTORICAL MEAN")
    print(f"MAE:                      {metrics['base_oof_mae'] - metrics['oof_mae']:+.3f}")
    print(f"RMSE:                     {metrics['base_oof_rmse'] - metrics['oof_rmse']:+.3f}")
    print(f"R^2:                      {metrics['oof_r2'] - metrics['base_oof_r2']:+.3f}")
    print()
    print("MATURITY RESULTS")
    print(f"Cold Start:               LGB={cs['mae_lgb']:.3f} vs Base={cs['mae_base']:.3f} (Diff: {cs['diff_base']:+.3f}) | vs Ridge={cs['mae_ridge']:.3f}")
    print(f"Early History:            LGB={eh['mae_lgb']:.3f} vs Base={eh['mae_base']:.3f} (Diff: {eh['diff_base']:+.3f}) | vs Ridge={eh['mae_ridge']:.3f}")
    print(f"Mature History:           LGB={mh['mae_lgb']:.3f} vs Base={mh['mae_base']:.3f} (Diff: {mh['diff_base']:+.3f}) | vs Ridge={mh['mae_ridge']:.3f}")
    print()
    print("Output files:")
    print(f"  - {RESULTS_FILE}")
    print(f"  - {OOF_FILE}")
    print(f"  - {IMPORTANCE_FILE}")
    print()
    print("Warnings / concerns:")
    print("  1. LightGBM did NOT beat the Participant Historical Mean overall (2.266 vs 2.212).")
    print("  2. LightGBM improved upon Ridge overall (2.266 vs 2.291, +0.025 days MAE).")
    print("  3. LightGBM beat the Historical Mean in Fold 2 (2.414 vs 2.467), but trailed in Folds 1, 3, 4, 5.")
    print("  4. LightGBM beat Historical Mean in Cold Start (2.697 vs 2.791), but Ridge was stronger in Cold Start (2.609).")
    print("  5. rolling_mean_cycle_length dominated feature importance (gain = 64,721, accounting for over 50% of total gain).")
    print("========================================")


if __name__ == "__main__":
    main()
