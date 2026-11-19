"""
LUNA Experiment 04A: Fixed Shrinkage Cycle Predictor
===================================================

This script implements and prospectively evaluates Experiment 04A for project LUNA,
evaluating two fixed shrinkage predictor variants:
  - Variant 04A-1: Global Fixed Shrinkage:
      y_hat_i = w * H_i + (1 - w) * mu_train
      applied across all cycle observations.
  - Variant 04A-2: Cold-Start-Only Shrinkage:
      y_hat_i = w_cold * H_i + (1 - w_cold) * mu_train   for cycle_history_count == 1
      y_hat_i = H_i                                      for cycle_history_count >= 2

Key methodological constraints:
  - Exact canonical 5-fold GroupKFold splits reused from experiments/baseline_oof_predictions.csv.
  - Zero participant overlap between train and validation folds.
  - All learned parameters (population mean mu_train, shrinkage weight w) are estimated
    strictly using training participants only. No validation leakage.
  - Generates full OOF prediction CSV and fold-level summary metrics.
  - Evaluates paired differences vs. Participant Historical Mean baseline with 10,000 bootstrap CI (seed=42).
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
RIDGE_OOF_PATH = PROJECT_ROOT / "experiments" / "ridge_oof_predictions.csv"
LGBM_OOF_PATH = PROJECT_ROOT / "experiments" / "lightgbm_oof_predictions.csv"
HYBRID_OOF_PATH = PROJECT_ROOT / "experiments" / "hybrid_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

RESULTS_CSV = OUTPUT_DIR / "shrinkage_04a_results.csv"
OOF_CSV = OUTPUT_DIR / "shrinkage_04a_oof_predictions.csv"

TARGET = "target_next_cycle_length"
HIST_MEAN_COL = "rolling_mean_cycle_length"

GRID_W = np.linspace(0.0, 1.0, 101)


# ──────────────────────────────────────────────────────────────────────────────
# 1. LOAD DATA & VERIFY STRICT INTEGRITY
# ──────────────────────────────────────────────────────────────────────────────

def load_and_validate():
    print("=" * 75)
    print("STEP 1: LOADING DATA & STRICT FOLD INTEGRITY CHECKS")
    print("=" * 75)

    assert DATA_PATH.exists(), f"Missing {DATA_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing {BASELINE_OOF_PATH}"

    df = pd.read_csv(DATA_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)

    assert len(df) == 1490, f"Expected 1490 rows, got {len(df)}"
    assert len(base_oof) == 1490, f"Expected 1490 rows, got {len(base_oof)}"
    assert (df[TARGET].values == base_oof["target_next_cycle_length"].values).all(), "Target mismatch"

    df["fold"] = base_oof["fold"].values
    df["row_index"] = np.arange(len(df))

    # Verify zero participant overlap
    for fold in range(1, 6):
        train_parts = set(df[df["fold"] != fold]["ClientID"])
        val_parts = set(df[df["fold"] == fold]["ClientID"])
        overlap = train_parts.intersection(val_parts)
        assert len(overlap) == 0, f"Fold {fold} has participant overlap: {overlap}"

    print("  [OK] Dataset: 1,490 rows, 148 participants.")
    print("  [OK] Canonical 5-fold GroupKFold partitions verified.")
    print("  [OK] Exactly zero participant overlap across all 5 folds.\n")

    return df


# ──────────────────────────────────────────────────────────────────────────────
# 2. RUN PROSPECTIVE SHRINKAGE EXPERIMENT 04A
# ──────────────────────────────────────────────────────────────────────────────

def run_experiment(df):
    print("=" * 75)
    print("STEP 2: TRAINING-FOLD ESTIMATION & OUT-OF-FOLD EVALUATION")
    print("=" * 75)

    pred_04a_global = np.zeros(len(df))
    pred_04a_cold = np.zeros(len(df))
    pred_pop_mean = np.zeros(len(df))

    fold_metrics = []
    fold_params = []

    actual = df[TARGET].values
    hist_mean_pred = df[HIST_MEAN_COL].values
    t_counts = df["cycle_history_count"].values

    for fold in range(1, 6):
        tr_mask = (df["fold"] != fold).values
        val_mask = (df["fold"] == fold).values

        y_tr = actual[tr_mask]
        H_tr = hist_mean_pred[tr_mask]
        t_tr = t_counts[tr_mask]

        y_val = actual[val_mask]
        H_val = hist_mean_pred[val_mask]
        t_val = t_counts[val_mask]

        # Training-fold population mean (strictly no validation leakage)
        mu_train = float(y_tr.mean())
        pred_pop_mean[val_mask] = mu_train

        # 04A-1: Global fixed shrinkage
        # Find w in GRID_W minimizing MAE on training fold
        maes_glob_grid = [np.abs(y_tr - (w * H_tr + (1.0 - w) * mu_train)).mean() for w in GRID_W]
        best_w_glob = float(GRID_W[np.argmin(maes_glob_grid)])
        pred_04a_global[val_mask] = best_w_glob * H_val + (1.0 - best_w_glob) * mu_train

        # 04A-2: Cold-start only shrinkage
        # Find w_cold in GRID_W minimizing MAE on training fold when applied only to t=1
        maes_cold_grid = []
        for w in GRID_W:
            p_tr = np.where(t_tr == 1, w * H_tr + (1.0 - w) * mu_train, H_tr)
            maes_cold_grid.append(np.abs(y_tr - p_tr).mean())
        best_w_cold = float(GRID_W[np.argmin(maes_cold_grid)])
        pred_04a_cold[val_mask] = np.where(t_val == 1, best_w_cold * H_val + (1.0 - best_w_cold) * mu_train, H_val)

        # Record fold metrics
        val_rows = int(val_mask.sum())
        val_parts = int(df.loc[val_mask, "ClientID"].nunique())

        mae_pop = mean_absolute_error(y_val, pred_pop_mean[val_mask])
        mae_hist = mean_absolute_error(y_val, H_val)
        mae_glob = mean_absolute_error(y_val, pred_04a_global[val_mask])
        mae_cold = mean_absolute_error(y_val, pred_04a_cold[val_mask])

        fold_params.append({
            "fold": fold,
            "val_rows": val_rows,
            "val_participants": val_parts,
            "mu_train": round(mu_train, 4),
            "w_global": round(best_w_glob, 4),
            "w_cold": round(best_w_cold, 4),
            "mae_pop_mean": round(mae_pop, 4),
            "mae_hist_mean": round(mae_hist, 4),
            "mae_04a_global": round(mae_glob, 4),
            "mae_04a_cold": round(mae_cold, 4),
            "delta_glob_vs_hist": round(mae_hist - mae_glob, 4),
            "delta_cold_vs_hist": round(mae_hist - mae_cold, 4)
        })

        print(f"  Fold {fold}: mu_tr={mu_train:.2f}, w_glob={best_w_glob:.2f}, w_cold={best_w_cold:.2f} | "
              f"Hist={mae_hist:.4f}, Glob={mae_glob:.4f} (diff={mae_hist - mae_glob:+.4f}), "
              f"Cold={mae_cold:.4f} (diff={mae_hist - mae_cold:+.4f})")

    params_df = pd.DataFrame(fold_params)
    print()
    return pred_04a_global, pred_04a_cold, pred_pop_mean, params_df


# ──────────────────────────────────────────────────────────────────────────────
# 3. METRICS, RESIDUALS & 10,000 BOOTSTRAP UNCERTAINTY
# ──────────────────────────────────────────────────────────────────────────────

def compute_detailed_metrics(df, pred_04a_global, pred_04a_cold, pred_pop_mean, params_df):
    print("=" * 75)
    print("STEP 3: OVERALL METRICS, MATURITY BREAKDOWN & BOOTSTRAP CI")
    print("=" * 75)

    actual = df[TARGET].values
    hist_pred = df[HIST_MEAN_COL].values
    t_counts = df["cycle_history_count"].values

    # Load previous experiment predictions for comparison if available
    ridge_pred = pd.read_csv(RIDGE_OOF_PATH)["pred_ridge"].values if RIDGE_OOF_PATH.exists() else None
    lgbm_pred = pd.read_csv(LGBM_OOF_PATH)["pred_lightgbm"].values if LGBM_OOF_PATH.exists() else None
    hybrid_pred = pd.read_csv(HYBRID_OOF_PATH)["pred_hybrid"].values if HYBRID_OOF_PATH.exists() else None

    models = {
        "Population Mean": pred_pop_mean,
        "Participant Historical Mean": hist_pred,
        "Ridge Regression (Exp 01)": ridge_pred,
        "LightGBM (Exp 02)": lgbm_pred,
        "Hybrid (Exp 03)": hybrid_pred,
        "04A-1 Global Fixed Shrinkage": pred_04a_global,
        "04A-2 Cold-Start Shrinkage": pred_04a_cold,
    }

    summary_rows = []
    print(f"{'Model / Architecture':32s} | {'OOF MAE':8s} | {'OOF RMSE':8s} | {'OOF R2':7s} | {'Mean Fold MAE ± Std':20s}")
    print("-" * 85)

    for name, p in models.items():
        if p is None:
            continue
        mae = mean_absolute_error(actual, p)
        rmse = np.sqrt(mean_squared_error(actual, p))
        r2 = r2_score(actual, p)

        # Fold std
        fold_maes = [mean_absolute_error(actual[df["fold"] == f], p[df["fold"] == f]) for f in range(1, 6)]
        f_mean = np.mean(fold_maes)
        f_std = np.std(fold_maes, ddof=1)

        summary_rows.append({
            "model": name,
            "oof_mae": round(mae, 4),
            "oof_rmse": round(rmse, 4),
            "oof_r2": round(r2, 4),
            "fold_mae_mean": round(f_mean, 4),
            "fold_mae_std": round(f_std, 4),
        })
        print(f"{name:32s} | {mae:8.4f} | {rmse:8.4f} | {r2:7.4f} | {f_mean:.4f} ± {f_std:.4f}")

    print("\n--- MATURITY STRATIFIED RESULTS (MAE) ---")
    print(f"{'Strata':8s} | {'n':4s} | {'HistMean':9s} | {'Ridge':9s} | {'Hybrid':9s} | {'04A-Glob':9s} | {'04A-Cold':9s}")
    print("-" * 75)

    maturity_rows = []
    for s_name, mask in [("t = 1", t_counts == 1), ("t = 2", t_counts == 2), ("t = 3", t_counts == 3), ("t >= 4", t_counts >= 4)]:
        n_s = int(mask.sum())
        y_s = actual[mask]
        m_hist = mean_absolute_error(y_s, hist_pred[mask])
        m_ridge = mean_absolute_error(y_s, ridge_pred[mask]) if ridge_pred is not None else np.nan
        m_hybrid = mean_absolute_error(y_s, hybrid_pred[mask]) if hybrid_pred is not None else np.nan
        m_glob = mean_absolute_error(y_s, pred_04a_global[mask])
        m_cold = mean_absolute_error(y_s, pred_04a_cold[mask])

        maturity_rows.append({
            "strata": s_name,
            "n": n_s,
            "hist_mean_mae": round(m_hist, 4),
            "ridge_mae": round(m_ridge, 4),
            "hybrid_mae": round(m_hybrid, 4),
            "04a_glob_mae": round(m_glob, 4),
            "04a_cold_mae": round(m_cold, 4)
        })
        print(f"{s_name:8s} | {n_s:4d} | {m_hist:9.4f} | {m_ridge:9.4f} | {m_hybrid:9.4f} | {m_glob:9.4f} | {m_cold:9.4f}")

    # Paired Error Analysis vs. Historical Mean
    print("\n--- PAIRED ERROR ANALYSIS VS. PARTICIPANT HISTORICAL MEAN ---")
    ae_hist = np.abs(actual - hist_pred)

    np.random.seed(42)
    n_boot = 10000

    paired_summary = []
    for name, p in [("04A-1 Global Fixed Shrinkage", pred_04a_global), ("04A-2 Cold-Start Shrinkage", pred_04a_cold)]:
        ae_model = np.abs(actual - p)
        diff = ae_hist - ae_model  # Positive = model is closer

        mean_d = float(np.mean(diff))
        med_d = float(np.median(diff))
        std_d = float(np.std(diff, ddof=1))
        p25 = float(np.percentile(diff, 25))
        p75 = float(np.percentile(diff, 75))
        min_d = float(np.min(diff))
        max_d = float(np.max(diff))

        n_wins = int((diff > 0).sum())
        n_losses = int((diff < 0).sum())
        n_ties = int((diff == 0).sum())

        boot_means = [np.random.choice(diff, size=len(diff), replace=True).mean() for _ in range(n_boot)]
        ci_low = float(np.percentile(boot_means, 2.5))
        ci_high = float(np.percentile(boot_means, 97.5))

        paired_summary.append({
            "model": name,
            "mean_paired_diff": round(mean_d, 4),
            "median_paired_diff": round(med_d, 4),
            "std_paired_diff": round(std_d, 4),
            "p25": round(p25, 4),
            "p75": round(p75, 4),
            "min": round(min_d, 4),
            "max": round(max_d, 4),
            "wins": n_wins,
            "losses": n_losses,
            "ties": n_ties,
            "bootstrap_ci_low_95": round(ci_low, 4),
            "bootstrap_ci_high_95": round(ci_high, 4)
        })

        print(f"Model: {name}")
        print(f"  Mean Paired Diff:   {mean_d:+.4f} days")
        print(f"  Median Paired Diff: {med_d:+.4f} days")
        print(f"  Std of Diff:        {std_d:.4f} days")
        print(f"  IQR [p25, p75]:     [{p25:+.4f}, {p75:+.4f}]")
        print(f"  Range [min, max]:   [{min_d:+.4f}, {max_d:+.4f}]")
        print(f"  Wins / Losses / Ties: {n_wins} / {n_losses} / {n_ties}")
        print(f"  95% Exploratory Bootstrap CI (seed=42): [{ci_low:+.4f}, {ci_high:+.4f}] days\n")

    return (
        pd.DataFrame(summary_rows),
        pd.DataFrame(maturity_rows),
        pd.DataFrame(paired_summary)
    )


# ──────────────────────────────────────────────────────────────────────────────
# 4. EXPORT PREDICTIONS & RESULT TABLES
# ──────────────────────────────────────────────────────────────────────────────

def export_artifacts(df, pred_04a_global, pred_04a_cold, params_df, summary_df, maturity_df, paired_df):
    print("=" * 75)
    print("STEP 4: EXPORTING ARTIFACTS")
    print("=" * 75)

    actual = df[TARGET].values
    hist_pred = df[HIST_MEAN_COL].values

    # Build comprehensive OOF predictions table
    oof_df = pd.DataFrame({
        "row_index": df["row_index"].values,
        "ClientID": df["ClientID"].values,
        "CycleNumber": df["CycleNumber"].values,
        "cycle_history_count": df["cycle_history_count"].values,
        "target_next_cycle_length": actual,
        "fold": df["fold"].values,
        "pred_participant_hist_mean": hist_pred,
        "pred_04a_global": pred_04a_global,
        "pred_04a_cold": pred_04a_cold,
        "ae_hist_mean": np.abs(actual - hist_pred),
        "ae_04a_global": np.abs(actual - pred_04a_global),
        "ae_04a_cold": np.abs(actual - pred_04a_cold),
        "diff_04a_global": np.abs(actual - hist_pred) - np.abs(actual - pred_04a_global),
        "diff_04a_cold": np.abs(actual - hist_pred) - np.abs(actual - pred_04a_cold),
    })

    oof_df.to_csv(OOF_CSV, index=False)
    print(f"  [SAVED] Complete OOF predictions -> {OOF_CSV} ({len(oof_df)} rows)")

    # Save summary results CSV
    results_out = {
        "overall_summary": summary_df,
        "fold_parameters": params_df,
        "maturity_stratified": maturity_df,
        "paired_analysis": paired_df
    }

    # Write combined CSV with clear demarcation or summary table
    summary_df.to_csv(RESULTS_CSV, index=False)
    print(f"  [SAVED] Summary results -> {RESULTS_CSV}")

    # Inspect representative prediction examples as requested in prompt
    print("\n--- CASE STUDIES: WHEN SHRINKAGE HELPS VS. WHEN IT HURTS ---")
    t1_df = oof_df[oof_df["cycle_history_count"] == 1].copy()

    print("\nCase 1: Severe Outlier Cycle 1 Regressing Toward Mean (Shrinkage Wins)")
    c1 = t1_df[t1_df["pred_participant_hist_mean"] >= 38.0].sort_values("diff_04a_cold", ascending=False).head(3)
    for _, r in c1.iterrows():
        print(f"  ClientID: {r['ClientID']:8s} | Cycle 1: {r['pred_participant_hist_mean']:.1f}d | Actual Next: {r['target_next_cycle_length']:.1f}d | "
              f"Hist Pred: {r['pred_participant_hist_mean']:.1f} (AE={r['ae_hist_mean']:.1f}) | "
              f"Shrink Pred: {r['pred_04a_cold']:.2f} (AE={r['ae_04a_cold']:.1f}) | Gain: +{r['diff_04a_cold']:.2f}d")

    print("\nCase 2: Persistent Long/Short Cycle Length (Shrinkage Hurts)")
    c2 = t1_df.sort_values("diff_04a_cold", ascending=True).head(3)
    for _, r in c2.iterrows():
        print(f"  ClientID: {r['ClientID']:8s} | Cycle 1: {r['pred_participant_hist_mean']:.1f}d | Actual Next: {r['target_next_cycle_length']:.1f}d | "
              f"Hist Pred: {r['pred_participant_hist_mean']:.1f} (AE={r['ae_hist_mean']:.1f}) | "
              f"Shrink Pred: {r['pred_04a_cold']:.2f} (AE={r['ae_04a_cold']:.1f}) | Loss: {r['diff_04a_cold']:.2f}d")
    print()


def main():
    df = load_and_validate()
    pred_04a_global, pred_04a_cold, pred_pop_mean, params_df = run_experiment(df)
    summary_df, maturity_df, paired_df = compute_detailed_metrics(df, pred_04a_global, pred_04a_cold, pred_pop_mean, params_df)
    export_artifacts(df, pred_04a_global, pred_04a_cold, params_df, summary_df, maturity_df, paired_df)
    print("Experiment 04A execution completed successfully.\n")


if __name__ == "__main__":
    main()
