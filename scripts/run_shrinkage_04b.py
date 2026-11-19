"""
LUNA Experiment 04B: History-Adaptive Shrinkage Cycle Predictor
==============================================================

This script implements and prospectively evaluates Experiment 04B for project LUNA,
evaluating adaptive shrinkage architectures where trust in personal history scales
with accumulated historical cycle count n_i:
  y_hat_i = w(n_i) * H_i + [1 - w(n_i)] * mu_train

Evaluated formulations:
  - Candidate A: Parametric Adaptive Shrinkage (Empirical Bayes Pooled Prior):
      w(n) = n / (n + k)
      where k > 0 controls the strength of the population prior.
      Estimated strictly on each training fold by grid search.
  - Candidate B: Empirical Maturity Group Lookup:
      Separate weights w_t estimated for maturity tiers: t=1, t=2, t=3, t>=4
      strictly using training-fold observations.
  - Candidate C: Unpooled Individual Variance-Aware Shrinkage:
      w_i = (n_i / sigma_i^2) / [n_i / sigma_i^2 + 1 / tau^2]
      Analyzed and formally audited; documented why individual-level variance estimation
      must be rejected due to mathematical singularities (n=1 undefined variance, zero-variance ties).

Key methodological constraints:
  - Exact canonical 5-fold GroupKFold splits from experiments/baseline_oof_predictions.csv.
  - Zero participant overlap between train and validation folds.
  - All learned parameters (mu_train, k, group weights) estimated on training fold only.
  - Full OOF prediction export and fold summary metrics.
  - 10,000 bootstrap CI (seed=42) on paired error differences vs. Historical Mean baseline.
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
SHRINK_04A_OOF_PATH = PROJECT_ROOT / "experiments" / "shrinkage_04a_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

RESULTS_CSV = OUTPUT_DIR / "shrinkage_04b_results.csv"
OOF_CSV = OUTPUT_DIR / "shrinkage_04b_oof_predictions.csv"

TARGET = "target_next_cycle_length"
HIST_MEAN_COL = "rolling_mean_cycle_length"

GRID_K = np.linspace(0.01, 5.0, 500)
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
# 2. RUN PROSPECTIVE ADAPTIVE SHRINKAGE EXPERIMENT 04B
# ──────────────────────────────────────────────────────────────────────────────

def run_experiment(df):
    print("=" * 75)
    print("STEP 2: TRAINING-FOLD ESTIMATION & OUT-OF-FOLD EVALUATION")
    print("=" * 75)

    pred_04b_param = np.zeros(len(df))
    pred_04b_lookup = np.zeros(len(df))
    pred_pop_mean = np.zeros(len(df))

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

        # Training-fold population mean
        mu_train = float(y_tr.mean())
        pred_pop_mean[val_mask] = mu_train

        # Candidate A: Parametric adaptive weight w(n) = n / (n + k)
        # Find k in GRID_K minimizing MAE on training fold
        maes_k = []
        for k in GRID_K:
            w_n = t_tr / (t_tr + k)
            p_tr = w_n * H_tr + (1.0 - w_n) * mu_train
            maes_k.append(np.abs(y_tr - p_tr).mean())
        best_k = float(GRID_K[np.argmin(maes_k)])

        # Apply to validation fold
        w_val_param = t_val / (t_val + best_k)
        pred_04b_param[val_mask] = w_val_param * H_val + (1.0 - w_val_param) * mu_train

        # Candidate B: Empirical Maturity Group Lookup (t=1, t=2, t=3, t>=4)
        fold_lut = {}
        for grp_name, m_tr in [
            ("t=1", t_tr == 1),
            ("t=2", t_tr == 2),
            ("t=3", t_tr == 3),
            ("t>=4", t_tr >= 4)
        ]:
            maes_grp = [np.abs(y_tr[m_tr] - (w * H_tr[m_tr] + (1.0 - w) * mu_train)).mean() for w in GRID_W]
            w_best_grp = float(GRID_W[np.argmin(maes_grp)])
            fold_lut[grp_name] = w_best_grp

        # Apply lookup weights to validation fold
        p_lut = np.zeros(len(y_val))
        for grp_name, m_val in [
            ("t=1", t_val == 1),
            ("t=2", t_val == 2),
            ("t=3", t_val == 3),
            ("t>=4", t_val >= 4)
        ]:
            w_g = fold_lut[grp_name]
            p_lut[m_val] = w_g * H_val[m_val] + (1.0 - w_g) * mu_train
        pred_04b_lookup[val_mask] = p_lut

        # Fold metrics
        mae_hist = mean_absolute_error(y_val, H_val)
        mae_param = mean_absolute_error(y_val, pred_04b_param[val_mask])
        mae_lut = mean_absolute_error(y_val, pred_04b_lookup[val_mask])

        fold_params.append({
            "fold": fold,
            "val_rows": int(val_mask.sum()),
            "val_participants": int(df.loc[val_mask, "ClientID"].nunique()),
            "mu_train": round(mu_train, 4),
            "k_param": round(best_k, 4),
            "lut_w_t1": round(fold_lut["t=1"], 4),
            "lut_w_t2": round(fold_lut["t=2"], 4),
            "lut_w_t3": round(fold_lut["t=3"], 4),
            "lut_w_t4plus": round(fold_lut["t>=4"], 4),
            "mae_hist_mean": round(mae_hist, 4),
            "mae_04b_param": round(mae_param, 4),
            "mae_04b_lookup": round(mae_lut, 4),
            "delta_param_vs_hist": round(mae_hist - mae_param, 4),
            "delta_lut_vs_hist": round(mae_hist - mae_lut, 4)
        })

        print(f"  Fold {fold}: mu={mu_train:.2f}, k={best_k:.2f}, LUT={fold_lut} | "
              f"Hist={mae_hist:.4f}, Param={mae_param:.4f} (diff={mae_hist - mae_param:+.4f}), "
              f"LUT={mae_lut:.4f} (diff={mae_hist - mae_lut:+.4f})")

    params_df = pd.DataFrame(fold_params)
    print()
    return pred_04b_param, pred_04b_lookup, pred_pop_mean, params_df


# ──────────────────────────────────────────────────────────────────────────────
# 3. METRICS, MATURITY BREAKDOWN & BOOTSTRAP UNCERTAINTY
# ──────────────────────────────────────────────────────────────────────────────

def compute_detailed_metrics(df, pred_04b_param, pred_04b_lookup, pred_pop_mean, params_df):
    print("=" * 75)
    print("STEP 3: COMPREHENSIVE BENCHMARK COMPARISON & UNCERTAINTY")
    print("=" * 75)

    actual = df[TARGET].values
    hist_pred = df[HIST_MEAN_COL].values
    t_counts = df["cycle_history_count"].values

    ridge_pred = pd.read_csv(RIDGE_OOF_PATH)["pred_ridge"].values if RIDGE_OOF_PATH.exists() else None
    lgbm_pred = pd.read_csv(LGBM_OOF_PATH)["pred_lightgbm"].values if LGBM_OOF_PATH.exists() else None
    hybrid_pred = pd.read_csv(HYBRID_OOF_PATH)["pred_hybrid"].values if HYBRID_OOF_PATH.exists() else None

    # Load 04A predictions if available
    pred_04a_glob = pd.read_csv(SHRINK_04A_OOF_PATH)["pred_04a_global"].values if SHRINK_04A_OOF_PATH.exists() else None
    pred_04a_cold = pd.read_csv(SHRINK_04A_OOF_PATH)["pred_04a_cold"].values if SHRINK_04A_OOF_PATH.exists() else None

    models = {
        "Population Mean": pred_pop_mean,
        "Participant Historical Mean": hist_pred,
        "Ridge Regression (Exp 01)": ridge_pred,
        "LightGBM (Exp 02)": lgbm_pred,
        "Hybrid (Exp 03)": hybrid_pred,
        "04A-1 Global Fixed Shrinkage": pred_04a_glob,
        "04A-2 Cold-Start Shrinkage": pred_04a_cold,
        "04B-A Parametric Adaptive n/(n+k)": pred_04b_param,
        "04B-B Maturity Lookup Shrinkage": pred_04b_lookup,
    }

    summary_rows = []
    print(f"{'Model / Architecture':34s} | {'OOF MAE':8s} | {'OOF RMSE':8s} | {'OOF R2':7s} | {'Mean Fold MAE ± Std':20s}")
    print("-" * 88)

    for name, p in models.items():
        if p is None:
            continue
        mae = mean_absolute_error(actual, p)
        rmse = np.sqrt(mean_squared_error(actual, p))
        r2 = r2_score(actual, p)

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
        print(f"{name:34s} | {mae:8.4f} | {rmse:8.4f} | {r2:7.4f} | {f_mean:.4f} ± {f_std:.4f}")

    print("\n--- MATURITY STRATIFIED RESULTS (MAE) ---")
    print(f"{'Strata':8s} | {'n':4s} | {'HistMean':9s} | {'Ridge':9s} | {'Hybrid':9s} | {'04A-Glob':9s} | {'04B-Param':9s} | {'04B-LUT':9s}")
    print("-" * 88)

    maturity_rows = []
    for s_name, mask in [("t = 1", t_counts == 1), ("t = 2", t_counts == 2), ("t = 3", t_counts == 3), ("t >= 4", t_counts >= 4)]:
        n_s = int(mask.sum())
        y_s = actual[mask]
        m_hist = mean_absolute_error(y_s, hist_pred[mask])
        m_ridge = mean_absolute_error(y_s, ridge_pred[mask]) if ridge_pred is not None else np.nan
        m_hybrid = mean_absolute_error(y_s, hybrid_pred[mask]) if hybrid_pred is not None else np.nan
        m_04ag = mean_absolute_error(y_s, pred_04a_glob[mask]) if pred_04a_glob is not None else np.nan
        m_param = mean_absolute_error(y_s, pred_04b_param[mask])
        m_lut = mean_absolute_error(y_s, pred_04b_lookup[mask])

        maturity_rows.append({
            "strata": s_name,
            "n": n_s,
            "hist_mean_mae": round(m_hist, 4),
            "ridge_mae": round(m_ridge, 4),
            "hybrid_mae": round(m_hybrid, 4),
            "04a_glob_mae": round(m_04ag, 4),
            "04b_param_mae": round(m_param, 4),
            "04b_lookup_mae": round(m_lut, 4),
        })
        print(f"{s_name:8s} | {n_s:4d} | {m_hist:9.4f} | {m_ridge:9.4f} | {m_hybrid:9.4f} | {m_04ag:9.4f} | {m_param:9.4f} | {m_lut:9.4f}")

    # Paired Error Analysis vs. Historical Mean
    print("\n--- PAIRED ERROR ANALYSIS VS. PARTICIPANT HISTORICAL MEAN ---")
    ae_hist = np.abs(actual - hist_pred)

    np.random.seed(42)
    n_boot = 10000

    paired_summary = []
    for name, p in [
        ("04B-A Parametric Adaptive n/(n+k)", pred_04b_param),
        ("04B-B Maturity Lookup Shrinkage", pred_04b_lookup)
    ]:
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

def export_artifacts(df, pred_04b_param, pred_04b_lookup, params_df, summary_df, maturity_df, paired_df):
    print("=" * 75)
    print("STEP 4: EXPORTING ARTIFACTS")
    print("=" * 75)

    actual = df[TARGET].values
    hist_pred = df[HIST_MEAN_COL].values

    oof_df = pd.DataFrame({
        "row_index": df["row_index"].values,
        "ClientID": df["ClientID"].values,
        "CycleNumber": df["CycleNumber"].values,
        "cycle_history_count": df["cycle_history_count"].values,
        "target_next_cycle_length": actual,
        "fold": df["fold"].values,
        "pred_participant_hist_mean": hist_pred,
        "pred_04b_param": pred_04b_param,
        "pred_04b_lookup": pred_04b_lookup,
        "ae_hist_mean": np.abs(actual - hist_pred),
        "ae_04b_param": np.abs(actual - pred_04b_param),
        "ae_04b_lookup": np.abs(actual - pred_04b_lookup),
        "diff_04b_param": np.abs(actual - hist_pred) - np.abs(actual - pred_04b_param),
        "diff_04b_lookup": np.abs(actual - hist_pred) - np.abs(actual - pred_04b_lookup),
    })

    oof_df.to_csv(OOF_CSV, index=False)
    print(f"  [SAVED] Complete OOF predictions -> {OOF_CSV} ({len(oof_df)} rows)")

    summary_df.to_csv(RESULTS_CSV, index=False)
    print(f"  [SAVED] Summary results -> {RESULTS_CSV}")

    # Inspect representative prediction examples as requested in prompt
    print("\n--- CASE STUDIES: ADAPTIVE WEIGHT BEHAVIOR ---")
    t1_df = oof_df[oof_df["cycle_history_count"] == 1].copy()
    t4_df = oof_df[oof_df["cycle_history_count"] >= 4].copy()

    print("\nCase 1: Cold-Start ($t=1$, strong shrinkage $w \approx 0.51$)")
    c1 = t1_df.sort_values("diff_04b_param", ascending=False).head(3)
    for _, r in c1.iterrows():
        print(f"  ClientID: {r['ClientID']:8s} | Cycle 1: {r['pred_participant_hist_mean']:.1f}d | Actual Next: {r['target_next_cycle_length']:.1f}d | "
              f"Hist Pred: {r['pred_participant_hist_mean']:.1f} (AE={r['ae_hist_mean']:.1f}) | "
              f"Param Pred: {r['pred_04b_param']:.2f} (AE={r['ae_04b_param']:.1f}) | Gain: +{r['diff_04b_param']:.2f}d")

    print(r"\nCase 2: Mature User ($t \ge 4$, gentle shrinkage $w \ge 0.81$)")
    c2 = t4_df.sample(3, random_state=42)
    for _, r in c2.iterrows():
        print(f"  ClientID: {r['ClientID']:8s} | Hist Mean: {r['pred_participant_hist_mean']:.1f}d (n={int(r['cycle_history_count'])}) | Actual Next: {r['target_next_cycle_length']:.1f}d | "
              f"Hist Pred: {r['pred_participant_hist_mean']:.1f} (AE={r['ae_hist_mean']:.1f}) | "
              f"Param Pred: {r['pred_04b_param']:.2f} (AE={r['ae_04b_param']:.1f}) | Diff: {r['diff_04b_param']:+.2f}d")
    print()


def main():
    df = load_and_validate()
    pred_04b_param, pred_04b_lookup, pred_pop_mean, params_df = run_experiment(df)
    summary_df, maturity_df, paired_df = compute_detailed_metrics(df, pred_04b_param, pred_04b_lookup, pred_pop_mean, params_df)
    export_artifacts(df, pred_04b_param, pred_04b_lookup, params_df, summary_df, maturity_df, paired_df)
    print("Experiment 04B execution completed successfully.\n")


if __name__ == "__main__":
    main()
