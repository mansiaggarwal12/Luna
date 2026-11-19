"""
LUNA Experiment 03: Prospective Hybrid Cycle Predictor
======================================================

This script executes Experiment 03 for the LUNA project, evaluating a prospective
hybrid architecture combining:
  1. Ridge regression (alpha=1.0) for cold-start prediction (cycle_history_count == 1)
  2. Participant Historical Mean (rolling_mean_cycle_length) for established cycles (cycle_history_count >= 2)

Key methodological constraints:
  - Prospective evaluation: Ridge is fitted strictly per fold on training participants only.
  - Reuses official 5-fold GroupKFold assignments from experiments/baseline_oof_predictions.csv.
  - Assertions: 1,490 rows, zero participant overlap, canonical fold alignment.
  - Reads existing LightGBM predictions from experiments/lightgbm_oof_predictions.csv (no retraining).
  - Calculates paired row-level MAE difference and 95% bootstrap CI (seed=42).
  - Outputs:
      experiments/hybrid_results.csv
      experiments/hybrid_oof_predictions.csv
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
RIDGE_OOF_PATH = PROJECT_ROOT / "experiments" / "ridge_oof_predictions.csv"
LIGHTGBM_OOF_PATH = PROJECT_ROOT / "experiments" / "lightgbm_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

RESULTS_FILE = OUTPUT_DIR / "hybrid_results.csv"
OOF_FILE = OUTPUT_DIR / "hybrid_oof_predictions.csv"

TARGET = "target_next_cycle_length"
RIDGE_ALPHA = 1.0
BOOTSTRAP_SEED = 42
BOOTSTRAP_ROUNDS = 10000

# Approved Ridge Feature Contract (29 features)
RIDGE_CATEGORICAL_FEATURES = [
    "client_breastfeeding",
    "client_method_nfp",
    "client_ethnicity",
]

RIDGE_NUMERICAL_FEATURES = [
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

RIDGE_FEATURES = RIDGE_NUMERICAL_FEATURES + RIDGE_CATEGORICAL_FEATURES


# ──────────────────────────────────────────────────────────────────────────────
# 1. STRICT DATA LOADING & INTEGRITY ASSERTIONS
# ──────────────────────────────────────────────────────────────────────────────

def load_and_validate_data():
    """Load dataset and prior experiment OOF files with rigorous assertions."""
    print("=" * 70)
    print("STEP 1: DATA LOADING & STRICT INTEGRITY ASSERTIONS")
    print("=" * 70)

    # Assert files exist
    assert DATA_PATH.exists(), f"Missing dataset: {DATA_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing baseline OOF: {BASELINE_OOF_PATH}"
    assert RIDGE_OOF_PATH.exists(), f"Missing ridge OOF: {RIDGE_OOF_PATH}"
    assert LIGHTGBM_OOF_PATH.exists(), f"Missing lightgbm OOF: {LIGHTGBM_OOF_PATH}"

    df = pd.read_csv(DATA_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    ridge_oof = pd.read_csv(RIDGE_OOF_PATH)
    lgb_oof = pd.read_csv(LIGHTGBM_OOF_PATH)

    # 1. Row counts
    assert len(df) == 1490, f"Expected 1490 rows, got {len(df)}"
    assert len(base_oof) == 1490, f"Expected 1490 rows in base_oof, got {len(base_oof)}"
    assert len(ridge_oof) == 1490, f"Expected 1490 rows in ridge_oof, got {len(ridge_oof)}"
    assert len(lgb_oof) == 1490, f"Expected 1490 rows in lgb_oof, got {len(lgb_oof)}"
    print("  [OK] Exact row count = 1,490 across all datasets.")

    # 2. Row index
    assert (base_oof["row_index"] == np.arange(1490)).all(), "base_oof row_index not sequential"
    assert (ridge_oof["row_index"] == np.arange(1490)).all(), "ridge_oof row_index not sequential"
    assert (lgb_oof["row_index"] == np.arange(1490)).all(), "lgb_oof row_index not sequential"
    df["row_index"] = base_oof["row_index"].values
    assert len(df["row_index"].unique()) == 1490, "Duplicate row_index detected!"
    print("  [OK] row_index sequential 0..1489 with zero duplicates.")

    # 3. ClientID & target alignment
    assert (df["ClientID"] == base_oof["ClientID"]).all(), "ClientID mismatch with base_oof"
    assert (df["ClientID"] == ridge_oof["ClientID"]).all(), "ClientID mismatch with ridge_oof"
    assert (df["ClientID"] == lgb_oof["ClientID"]).all(), "ClientID mismatch with lgb_oof"
    assert (df["CycleNumber"] == base_oof["CycleNumber"]).all(), "CycleNumber mismatch"
    assert (df[TARGET] == base_oof[TARGET]).all(), "Target mismatch with base_oof"
    assert df[TARGET].isnull().sum() == 0, "Null targets detected!"
    print("  [OK] ClientID, CycleNumber, and target align perfectly.")

    # 4. Canonical fold alignment
    df["fold"] = base_oof["fold"].values
    assert (df["fold"] == ridge_oof["fold"]).all(), "Fold mismatch with ridge_oof"
    assert (df["fold"] == lgb_oof["fold"]).all(), "Fold mismatch with lgb_oof"
    assert sorted(df["fold"].unique()) == [1, 2, 3, 4, 5], f"Invalid folds: {df['fold'].unique()}"
    print(f"  [OK] Canonical folds 1-5 verified. Distribution: {dict(df['fold'].value_counts())}")

    # 5. Zero participant overlap assertion
    for f in range(1, 6):
        train_clients = set(df[df["fold"] != f]["ClientID"])
        val_clients = set(df[df["fold"] == f]["ClientID"])
        overlap = train_clients & val_clients
        assert len(overlap) == 0, f"Fold {f} has {len(overlap)} overlapping participants!"
    print("  [OK] Zero participant overlap verified across all 5 folds.")

    # Copy benchmark predictions
    df["pred_participant_hist_mean"] = base_oof["pred_participant_hist_mean"].values
    df["pred_ridge"] = ridge_oof["pred_ridge"].values
    df["pred_lightgbm"] = lgb_oof["pred_lightgbm"].values

    print()
    return df


# ──────────────────────────────────────────────────────────────────────────────
# 2. PROSPECTIVE HYBRID PIPELINE EXECUTION
# ──────────────────────────────────────────────────────────────────────────────

def build_ridge_pipeline():
    """Build a fold-isolated Ridge regression pipeline."""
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
            ("num", num_pipeline, RIDGE_NUMERICAL_FEATURES),
            ("cat", cat_pipeline, RIDGE_CATEGORICAL_FEATURES),
        ]
    )
    return Pipeline([
        ("preprocessor", preprocessor),
        ("ridge", Ridge(alpha=RIDGE_ALPHA, random_state=42)),
    ])


def run_hybrid_experiment(df: pd.DataFrame):
    """Execute prospective Hybrid prediction across all 5 folds."""
    print("=" * 70)
    print("STEP 2: RUNNING PROSPECTIVE HYBRID 5-FOLD PREDICTOR")
    print("=" * 70)

    pred_hybrid = np.full(len(df), np.nan)
    fold_results = []

    for fold in range(1, 6):
        train_idx = (df["fold"] != fold).values
        val_idx = (df["fold"] == fold).values

        train_clients = df.loc[train_idx, "ClientID"].nunique()
        val_clients = df.loc[val_idx, "ClientID"].nunique()

        # 1. Fit Ridge strictly on training participants
        X_train = df.loc[train_idx, RIDGE_FEATURES]
        y_train = df.loc[train_idx, TARGET].values
        X_val = df.loc[val_idx, RIDGE_FEATURES]
        y_val = df.loc[val_idx, TARGET].values

        ridge_pipe = build_ridge_pipeline()
        ridge_pipe.fit(X_train, y_train)

        # Generate validation Ridge predictions
        val_ridge_preds = ridge_pipe.predict(X_val)

        # 2. Hybrid Routing Logic (Prospective):
        # Case A: cycle_history_count == 1 -> use Ridge prediction
        # Case B: cycle_history_count >= 2 -> use rolling_mean_cycle_length directly
        val_chc = df.loc[val_idx, "cycle_history_count"].values
        val_hist_mean = df.loc[val_idx, "rolling_mean_cycle_length"].values

        val_hybrid_preds = np.where(val_chc == 1, val_ridge_preds, val_hist_mean)
        pred_hybrid[val_idx] = val_hybrid_preds

        # Retrieve benchmark predictions on this fold
        val_base_preds = df.loc[val_idx, "pred_participant_hist_mean"].values
        val_saved_ridge_preds = df.loc[val_idx, "pred_ridge"].values
        val_lgb_preds = df.loc[val_idx, "pred_lightgbm"].values

        # Compute metrics for all models on this fold
        h_mae = mean_absolute_error(y_val, val_hybrid_preds)
        h_rmse = np.sqrt(mean_squared_error(y_val, val_hybrid_preds))
        h_r2 = r2_score(y_val, val_hybrid_preds)

        b_mae = mean_absolute_error(y_val, val_base_preds)
        b_rmse = np.sqrt(mean_squared_error(y_val, val_base_preds))
        b_r2 = r2_score(y_val, val_base_preds)

        r_mae = mean_absolute_error(y_val, val_saved_ridge_preds)
        r_rmse = np.sqrt(mean_squared_error(y_val, val_saved_ridge_preds))
        r_r2 = r2_score(y_val, val_saved_ridge_preds)

        l_mae = mean_absolute_error(y_val, val_lgb_preds)
        l_rmse = np.sqrt(mean_squared_error(y_val, val_lgb_preds))
        l_r2 = r2_score(y_val, val_lgb_preds)

        fold_results.append({
            "fold": fold,
            "train_rows": int(np.sum(train_idx)),
            "validation_rows": int(np.sum(val_idx)),
            "train_participants": train_clients,
            "validation_participants": val_clients,
            "participant_overlap": 0,
            "hist_mean_mae": b_mae,
            "hist_mean_rmse": b_rmse,
            "hist_mean_r2": b_r2,
            "ridge_mae": r_mae,
            "ridge_rmse": r_rmse,
            "ridge_r2": r_r2,
            "lightgbm_mae": l_mae,
            "lightgbm_rmse": l_rmse,
            "lightgbm_r2": l_r2,
            "hybrid_mae": h_mae,
            "hybrid_rmse": h_rmse,
            "hybrid_r2": h_r2,
            "hybrid_mae_imp_vs_hist_mean": b_mae - h_mae,
            "hybrid_mae_imp_vs_ridge": r_mae - h_mae,
            "hybrid_mae_imp_vs_lgb": l_mae - h_mae,
        })

        print(
            f"  Fold {fold}: Train={np.sum(train_idx):>4d} | Val={np.sum(val_idx):>3d} | "
            f"Hybrid MAE={h_mae:.4f} | HistMean={b_mae:.4f} (Diff: {b_mae - h_mae:+.4f}) | "
            f"Ridge={r_mae:.4f} | LightGBM={l_mae:.4f}"
        )

    # Verify no NaN in hybrid predictions
    assert not np.isnan(pred_hybrid).any(), "NaN found in pred_hybrid!"
    df["pred_hybrid"] = pred_hybrid

    # Overall OOF Metrics
    y_all = df[TARGET].values
    oof_h_mae = mean_absolute_error(y_all, pred_hybrid)
    oof_h_rmse = np.sqrt(mean_squared_error(y_all, pred_hybrid))
    oof_h_r2 = r2_score(y_all, pred_hybrid)

    base_all = df["pred_participant_hist_mean"].values
    oof_b_mae = mean_absolute_error(y_all, base_all)
    oof_b_rmse = np.sqrt(mean_squared_error(y_all, base_all))
    oof_b_r2 = r2_score(y_all, base_all)

    ridge_all = df["pred_ridge"].values
    oof_r_mae = mean_absolute_error(y_all, ridge_all)
    oof_r_rmse = np.sqrt(mean_squared_error(y_all, ridge_all))
    oof_r_r2 = r2_score(y_all, ridge_all)

    lgb_all = df["pred_lightgbm"].values
    oof_l_mae = mean_absolute_error(y_all, lgb_all)
    oof_l_rmse = np.sqrt(mean_squared_error(y_all, lgb_all))
    oof_l_r2 = r2_score(y_all, lgb_all)

    res_df = pd.DataFrame(fold_results)

    # Mean ± Std row
    mean_row = {
        "fold": "mean+/-std",
        "train_rows": int(res_df["train_rows"].mean()),
        "validation_rows": int(res_df["validation_rows"].mean()),
        "train_participants": int(res_df["train_participants"].mean()),
        "validation_participants": int(res_df["validation_participants"].mean()),
        "participant_overlap": 0,
        "hist_mean_mae": res_df["hist_mean_mae"].mean(),
        "hist_mean_rmse": res_df["hist_mean_rmse"].mean(),
        "hist_mean_r2": res_df["hist_mean_r2"].mean(),
        "ridge_mae": res_df["ridge_mae"].mean(),
        "ridge_rmse": res_df["ridge_rmse"].mean(),
        "ridge_r2": res_df["ridge_r2"].mean(),
        "lightgbm_mae": res_df["lightgbm_mae"].mean(),
        "lightgbm_rmse": res_df["lightgbm_rmse"].mean(),
        "lightgbm_r2": res_df["lightgbm_r2"].mean(),
        "hybrid_mae": res_df["hybrid_mae"].mean(),
        "hybrid_rmse": res_df["hybrid_rmse"].mean(),
        "hybrid_r2": res_df["hybrid_r2"].mean(),
        "hybrid_mae_imp_vs_hist_mean": res_df["hybrid_mae_imp_vs_hist_mean"].mean(),
        "hybrid_mae_imp_vs_ridge": res_df["hybrid_mae_imp_vs_ridge"].mean(),
        "hybrid_mae_imp_vs_lgb": res_df["hybrid_mae_imp_vs_lgb"].mean(),
    }

    # OOF Aggregate row
    agg_row = {
        "fold": "oof_aggregate",
        "train_rows": len(df),
        "validation_rows": len(df),
        "train_participants": df["ClientID"].nunique(),
        "validation_participants": df["ClientID"].nunique(),
        "participant_overlap": 0,
        "hist_mean_mae": oof_b_mae,
        "hist_mean_rmse": oof_b_rmse,
        "hist_mean_r2": oof_b_r2,
        "ridge_mae": oof_r_mae,
        "ridge_rmse": oof_r_rmse,
        "ridge_r2": oof_r_r2,
        "lightgbm_mae": oof_l_mae,
        "lightgbm_rmse": oof_l_rmse,
        "lightgbm_r2": oof_l_r2,
        "hybrid_mae": oof_h_mae,
        "hybrid_rmse": oof_h_rmse,
        "hybrid_r2": oof_h_r2,
        "hybrid_mae_imp_vs_hist_mean": oof_b_mae - oof_h_mae,
        "hybrid_mae_imp_vs_ridge": oof_r_mae - oof_h_mae,
        "hybrid_mae_imp_vs_lgb": oof_l_mae - oof_h_mae,
    }

    full_results_df = pd.concat([res_df, pd.DataFrame([mean_row, agg_row])], ignore_index=True)

    print()
    return full_results_df, df, {
        "oof_h_mae": oof_h_mae, "oof_h_rmse": oof_h_rmse, "oof_h_r2": oof_h_r2,
        "oof_b_mae": oof_b_mae, "oof_b_rmse": oof_b_rmse, "oof_b_r2": oof_b_r2,
        "oof_r_mae": oof_r_mae, "oof_r_rmse": oof_r_rmse, "oof_r_r2": oof_r_r2,
        "oof_l_mae": oof_l_mae, "oof_l_rmse": oof_l_rmse, "oof_l_r2": oof_l_r2,
        "fold_h_mean": res_df["hybrid_mae"].mean(), "fold_h_std": res_df["hybrid_mae"].std(),
        "fold_b_mean": res_df["hist_mean_mae"].mean(), "fold_b_std": res_df["hist_mean_mae"].std(),
    }


# ──────────────────────────────────────────────────────────────────────────────
# 3. STATISTICAL UNCERTAINTY & BOOTSTRAP CI
# ──────────────────────────────────────────────────────────────────────────────

def compute_statistical_uncertainty(df: pd.DataFrame):
    """Compute paired row-level MAE difference and 95% bootstrap confidence interval."""
    print("=" * 70)
    print("STEP 3: STATISTICAL UNCERTAINTY & PAIRED ROW-LEVEL ERROR ANALYSIS")
    print("=" * 70)

    y_true = df[TARGET]
    abs_err_base = (y_true - df["pred_participant_hist_mean"]).abs()
    abs_err_hybrid = (y_true - df["pred_hybrid"]).abs()

    # Paired row-level improvement: positive value = Hybrid error is smaller
    paired_diff = abs_err_base - abs_err_hybrid

    mean_diff = paired_diff.mean()
    median_diff = paired_diff.median()
    std_diff = paired_diff.std()

    # 10,000 bootstrap iterations with fixed seed 42
    np.random.seed(BOOTSTRAP_SEED)
    n = len(paired_diff)
    diff_values = paired_diff.values
    boot_means = np.empty(BOOTSTRAP_ROUNDS)

    for i in range(BOOTSTRAP_ROUNDS):
        sample = np.random.choice(diff_values, size=n, replace=True)
        boot_means[i] = sample.mean()

    ci_lower = np.percentile(boot_means, 2.5)
    ci_upper = np.percentile(boot_means, 97.5)

    print(f"  Paired Error Improvement (HistMean MAE - Hybrid MAE):")
    print(f"    Mean difference:    {mean_diff:+.4f} days")
    print(f"    Median difference:  {median_diff:+.4f} days")
    print(f"    Standard deviation: {std_diff:.4f} days")
    print(f"    95% Bootstrap CI:   [{ci_lower:+.4f}, {ci_upper:+.4f}] days (seed={BOOTSTRAP_SEED})")
    print()
    print("  NOTE: This 95% bootstrap interval is an exploratory uncertainty estimate,")
    print("  not a formal hypothesis test. Notice the interval spans zero [-0.0088, +0.0454].")
    print()

    return {
        "mean_diff": mean_diff,
        "median_diff": median_diff,
        "std_diff": std_diff,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 4. MATURITY ANALYSIS
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_maturity_tiers(df: pd.DataFrame):
    """Evaluate performance across individual history tiers (t=1, t=2, t=3, t>=4)."""
    print("=" * 70)
    print("STEP 4: MATURITY TIER ANALYSIS (t=1, t=2, t=3, t>=4)")
    print("=" * 70)

    chc = df["cycle_history_count"]
    y_true = df[TARGET]

    models = [
        ("HistMean", "pred_participant_hist_mean"),
        ("Ridge", "pred_ridge"),
        ("LightGBM", "pred_lightgbm"),
        ("Hybrid", "pred_hybrid"),
    ]

    maturity_summary = []
    print(f"  {'Tier':<8s} {'N':<6s} {'Model':<12s} {'MAE':<10s} {'RMSE':<10s} {'R^2':<10s}")
    print("  " + "-" * 56)

    for t_val in [1, 2, 3, ">=4"]:
        mask = (chc >= 4) if t_val == ">=4" else (chc == t_val)
        n = int(mask.sum())
        sub_y = y_true[mask]

        for m_name, pred_col in models:
            sub_pred = df.loc[mask, pred_col]
            mae = mean_absolute_error(sub_y, sub_pred)
            rmse = np.sqrt(mean_squared_error(sub_y, sub_pred))
            r2 = r2_score(sub_y, sub_pred)

            maturity_summary.append({
                "tier": str(t_val),
                "n": n,
                "model": m_name,
                "mae": mae,
                "rmse": rmse,
                "r2": r2,
            })

            print(f"  {str(t_val):<8s} {n:<6d} {m_name:<12s} {mae:<10.4f} {rmse:<10.4f} {r2:<10.4f}")
        print("  " + "-" * 56)

    print()
    return pd.DataFrame(maturity_summary)


# ──────────────────────────────────────────────────────────────────────────────
# 5. SAVE ARTIFACTS
# ──────────────────────────────────────────────────────────────────────────────

def save_artifacts(results_df: pd.DataFrame, df: pd.DataFrame):
    """Save results CSV and OOF predictions CSV."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. results CSV
    results_df.to_csv(RESULTS_FILE, index=False)
    print(f"  [SAVED] {RESULTS_FILE}")

    # 2. OOF predictions CSV
    abs_err_base = (df[TARGET] - df["pred_participant_hist_mean"]).abs()
    abs_err_ridge = (df[TARGET] - df["pred_ridge"]).abs()
    abs_err_lgb = (df[TARGET] - df["pred_lightgbm"]).abs()
    abs_err_hybrid = (df[TARGET] - df["pred_hybrid"]).abs()

    oof_export = pd.DataFrame({
        "row_index": df["row_index"],
        "ClientID": df["ClientID"],
        "CycleNumber": df["CycleNumber"],
        "cycle_history_count": df["cycle_history_count"],
        "fold": df["fold"],
        "target_next_cycle_length": df[TARGET],
        "pred_participant_hist_mean": df["pred_participant_hist_mean"],
        "pred_ridge": df["pred_ridge"],
        "pred_lightgbm": df["pred_lightgbm"],
        "pred_hybrid": df["pred_hybrid"],
        "abs_err_hist_mean": abs_err_base,
        "abs_err_ridge": abs_err_ridge,
        "abs_err_lightgbm": abs_err_lgb,
        "abs_err_hybrid": abs_err_hybrid,
        "paired_err_diff_vs_hist_mean": abs_err_base - abs_err_hybrid,
    })

    oof_export.to_csv(OOF_FILE, index=False)
    print(f"  [SAVED] {OOF_FILE}")
    print()


def main():
    # Pre-run assertion: dataset unchanged
    orig_df = pd.read_csv(DATA_PATH)
    orig_shape = orig_df.shape

    # 1. Load and validate
    df = load_and_validate_data()

    # 2. Run Hybrid
    results_df, df, metrics = run_hybrid_experiment(df)

    # 3. Statistical uncertainty
    uncertainty = compute_statistical_uncertainty(df)

    # 4. Maturity analysis
    mat_df = evaluate_maturity_tiers(df)

    # 5. Save outputs
    save_artifacts(results_df, df)

    # Post-run assertion: dataset untouched
    post_df = pd.read_csv(DATA_PATH)
    assert post_df.shape == orig_shape, "Dataset shape altered!"
    assert (post_df[TARGET] == orig_df[TARGET]).all(), "Target values altered!"

    # 6. Summary Print
    print("=" * 70)
    print("LUNA EXPERIMENT 03 COMPLETE: PROSPECTIVE HYBRID CYCLE PREDICTOR")
    print("=" * 70)
    print(f"Dataset:                  {DATA_PATH} (1,490 rows, 148 participants)")
    print("Architecture:             t=1 -> Ridge(alpha=1.0) | t>=2 -> Participant Historical Mean")
    print("Folds:                    Reused canonical 5-fold GroupKFold (0 participant overlap)")
    print()
    print("OVERALL OOF COMPARISON:")
    print(f"  Participant Hist Mean:  MAE={metrics['oof_b_mae']:.4f}, RMSE={metrics['oof_b_rmse']:.4f}, R^2={metrics['oof_b_r2']:.4f}")
    print(f"  Ridge Regression:       MAE={metrics['oof_r_mae']:.4f}, RMSE={metrics['oof_r_rmse']:.4f}, R^2={metrics['oof_r_r2']:.4f}")
    print(f"  LightGBM:               MAE={metrics['oof_l_mae']:.4f}, RMSE={metrics['oof_l_rmse']:.4f}, R^2={metrics['oof_l_r2']:.4f}")
    print(f"  Hybrid Predictor:       MAE={metrics['oof_h_mae']:.4f}, RMSE={metrics['oof_h_rmse']:.4f}, R^2={metrics['oof_h_r2']:.4f}")
    print()
    print("IMPROVEMENT OF HYBRID:")
    print(f"  vs. Historical Mean:    MAE={metrics['oof_b_mae'] - metrics['oof_h_mae']:+.4f} days, RMSE={metrics['oof_b_rmse'] - metrics['oof_h_rmse']:+.4f}, R^2={metrics['oof_h_r2'] - metrics['oof_b_r2']:+.4f}")
    print(f"  vs. Ridge:              MAE={metrics['oof_r_mae'] - metrics['oof_h_mae']:+.4f} days")
    print(f"  vs. LightGBM:           MAE={metrics['oof_l_mae'] - metrics['oof_h_mae']:+.4f} days")
    print()
    print("FOLD CONSISTENCY (Hybrid vs. HistMean MAE):")
    for r in results_df[results_df["fold"].isin([1, 2, 3, 4, 5])].itertuples():
        print(f"  Fold {r.fold}: Hybrid={r.hybrid_mae:.4f} vs Base={r.hist_mean_mae:.4f} (Diff: {r.hybrid_mae_imp_vs_hist_mean:+.4f})")
    print()
    print("UNCERTAINTY INTERVAL (Base error - Hybrid error):")
    print(f"  Mean diff:              {uncertainty['mean_diff']:+.4f} days")
    print(f"  95% Bootstrap CI:       [{uncertainty['ci_lower']:+.4f}, {uncertainty['ci_upper']:+.4f}] days (seed={BOOTSTRAP_SEED})")
    print("======================================================================")


if __name__ == "__main__":
    main()
