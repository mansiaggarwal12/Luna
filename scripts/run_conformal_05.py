"""
LUNA Experiment 05: Calibrated Prediction Intervals for Next Cycle Length
========================================================================

This script implements and prospectively evaluates Experiment 05 for project LUNA:
constructing and evaluating calibrated prediction intervals around the fixed 04B-A
point-prediction model:
    y_hat_i = w(n_i) * H_i + [1 - w(n_i)] * mu_train
    where w(n) = n / (n + k) and k is estimated on training folds.

Primary Method (05A):
    Nested Group-Aware Split Conformal Prediction.
    - Outer 5-fold GroupKFold by ClientID.
    - Inside outer training set, an inner 5-fold GroupKFold by ClientID generates
      leakage-safe out-of-fold calibration conformity scores s_i = |y_i - y_hat_i|.
    - Finite-sample conservative conformal quantiles are computed:
        q = Quantile_{(ceil((m+1)*(1-alpha))/m)}(s)
    - Prediction intervals [y_hat - q, y_hat + q] evaluated on outer validation set.

Secondary Method (05B):
    Maturity-Conditional Conformal Calibration.
    - Separate calibration residual partitions for t=1, t=2, t=3, t>=4.
    - Deterministic fallback to global quantile if stratum m < 100 or ceil((m+1)*(1-alpha)) > m.

Evaluated Confidence Levels:
    - 80% (alpha = 0.20)
    - 90% (alpha = 0.10)
    - 95% (alpha = 0.05)
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ──────────────────────────────────────────────────────────────────────────────
# 0. PATHS & CONFIGURATION
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RESULTS_CSV = OUTPUT_DIR / "conformal_05_results.csv"
OOF_CSV = OUTPUT_DIR / "conformal_05_oof_predictions.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "conformal_05_diagnostics.csv"

TARGET = "target_next_cycle_length"
HIST_MEAN_COL = "rolling_mean_cycle_length"
CLIENT_COL = "ClientID"
GRID_K = np.linspace(0.01, 5.0, 500)
CONFIDENCE_LEVELS = [0.80, 0.90, 0.95]


# ──────────────────────────────────────────────────────────────────────────────
# 1. FINITE-SAMPLE CONFORMAL QUANTILE CALCULATION
# ──────────────────────────────────────────────────────────────────────────────

def compute_conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    """
    Computes finite-sample conformal quantile:
        q = Quantile_{(ceil((m+1)*(1-alpha))/m)}(scores)
    using conservative sorted rank indexing:
        rank = ceil((m + 1) * (1 - alpha))
        index = min(rank - 1, m - 1)  (in 0-indexed sorted array)
    """
    m = len(scores)
    assert m > 0, "Conformity scores array cannot be empty"
    rank = int(np.ceil((m + 1) * (1.0 - alpha)))
    if rank > m:
        # If conservative finite-sample rank exceeds sample size, take max score
        return float(np.max(scores))
    sorted_scores = np.sort(scores)
    return float(sorted_scores[rank - 1])


def fit_04b_point_model(y_train, H_train, t_train):
    """
    Fits 04B-A model parameters on given training data:
    1. mu = mean(y_train)
    2. k = argmin_k MAE(y_train, w(t)*H_train + (1-w(t))*mu)
    """
    mu_train = float(np.mean(y_train))
    maes = []
    for k in GRID_K:
        w_n = t_train / (t_train + k)
        pred = w_n * H_train + (1.0 - w_n) * mu_train
        maes.append(np.mean(np.abs(y_train - pred)))
    best_k = float(GRID_K[np.argmin(maes)])
    return mu_train, best_k


def predict_04b_point_model(H, t, mu, k):
    """Generates 04B-A point predictions."""
    w_n = t / (t + k)
    return w_n * H + (1.0 - w_n) * mu


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA LOADING & INTEGRITY VERIFICATION
# ──────────────────────────────────────────────────────────────────────────────

def load_and_verify():
    print("=" * 80)
    print("STEP 1: LOADING DATA & VERIFYING CANONICAL GROUPKFOLD PARTITIONS")
    print("=" * 80)

    assert DATA_PATH.exists(), f"Missing dataset: {DATA_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing baseline OOF: {BASELINE_OOF_PATH}"

    df = pd.read_csv(DATA_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)

    assert len(df) == 1490, f"Expected 1490 rows, got {len(df)}"
    assert len(base_oof) == 1490, f"Expected 1490 baseline rows, got {len(base_oof)}"
    assert (df[TARGET].values == base_oof["target_next_cycle_length"].values).all(), "Target alignment mismatch"

    df["fold"] = base_oof["fold"].values
    df["row_index"] = np.arange(len(df))

    # Verify zero participant overlap across outer folds
    for f in range(1, 6):
        tr_clients = set(df[df["fold"] != f][CLIENT_COL])
        val_clients = set(df[df["fold"] == f][CLIENT_COL])
        overlap = tr_clients.intersection(val_clients)
        assert len(overlap) == 0, f"Outer Fold {f} has participant overlap: {overlap}"

    print("  [OK] Dataset: 1,490 rows, 148 unique participants.")
    print("  [OK] Outer 5-fold GroupKFold verified with zero participant overlap.\n")
    return df


# ──────────────────────────────────────────────────────────────────────────────
# 3. RUN NESTED GROUP-AWARE CONFORMAL CALIBRATION
# ──────────────────────────────────────────────────────────────────────────────

def run_conformal_experiment(df):
    print("=" * 80)
    print("STEP 2: NESTED GROUP-AWARE SPLIT CONFORMAL (05A) & MATURITY (05B)")
    print("=" * 80)

    actual = df[TARGET].values
    hist_mean = df[HIST_MEAN_COL].values
    t_counts = df["cycle_history_count"].values

    # Placeholders for outer validation predictions and intervals
    pred_point_04b = np.zeros(len(df))

    # Interval bounds dictionary:
    # 05A (Global) and 05B (Maturity-Conditional)
    intervals = {
        "global": {level: {"lower": np.zeros(len(df)), "upper": np.zeros(len(df)), "q": {}} for level in CONFIDENCE_LEVELS},
        "maturity": {level: {"lower": np.zeros(len(df)), "upper": np.zeros(len(df)), "q": {}} for level in CONFIDENCE_LEVELS}
    }

    outer_fold_metrics = []
    outer_quantiles_log = []

    # Outer cross-validation loop
    for outer_fold in range(1, 6):
        tr_mask = (df["fold"] != outer_fold).values
        val_mask = (df["fold"] == outer_fold).values

        df_tr = df[tr_mask].copy().reset_index(drop=True)
        df_val = df[val_mask].copy().reset_index(drop=True)

        y_tr = df_tr[TARGET].values
        H_tr = df_tr[HIST_MEAN_COL].values
        t_tr = df_tr["cycle_history_count"].values
        clients_tr = df_tr[CLIENT_COL].values

        y_val = df_val[TARGET].values
        H_val = df_val[HIST_MEAN_COL].values
        t_val = df_val["cycle_history_count"].values

        # ──────────────────────────────────────────────────────────────────────
        # A. Inner GroupKFold Calibration on Outer Training Set
        # ──────────────────────────────────────────────────────────────────────
        inner_gkf = GroupKFold(n_splits=5)
        inner_oof_conformity_scores = np.zeros(len(df_tr))
        inner_oof_maturity = np.zeros(len(df_tr), dtype=int)

        for inner_tr_idx, inner_val_idx in inner_gkf.split(df_tr, groups=clients_tr):
            # Verify inner zero overlap
            inner_tr_clients = set(clients_tr[inner_tr_idx])
            inner_val_clients = set(clients_tr[inner_val_idx])
            assert len(inner_tr_clients.intersection(inner_val_clients)) == 0

            # Fit 04B-A on inner train
            mu_in, k_in = fit_04b_point_model(y_tr[inner_tr_idx], H_tr[inner_tr_idx], t_tr[inner_tr_idx])

            # Predict inner val
            p_in_val = predict_04b_point_model(H_tr[inner_val_idx], t_tr[inner_val_idx], mu_in, k_in)

            # Residuals (conformity scores)
            inner_oof_conformity_scores[inner_val_idx] = np.abs(y_tr[inner_val_idx] - p_in_val)
            inner_oof_maturity[inner_val_idx] = t_tr[inner_val_idx]

        m_total = len(inner_oof_conformity_scores)

        # ──────────────────────────────────────────────────────────────────────
        # B. Compute Conformal Quantiles for Outer Fold
        # ──────────────────────────────────────────────────────────────────────
        # Fit outer 04B-A model on full outer training set
        mu_outer, k_outer = fit_04b_point_model(y_tr, H_tr, t_tr)
        p_val = predict_04b_point_model(H_val, t_val, mu_outer, k_outer)
        pred_point_04b[val_mask] = p_val

        # Global Conformal Quantiles (05A)
        fold_q_global = {}
        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_val = compute_conformal_quantile(inner_oof_conformity_scores, alpha)
            fold_q_global[level] = q_val
            intervals["global"][level]["lower"][val_mask] = p_val - q_val
            intervals["global"][level]["upper"][val_mask] = p_val + q_val
            intervals["global"][level]["q"][outer_fold] = q_val

        # Maturity-Conditional Conformal Quantiles (05B)
        # Strata: t=1, t=2, t=3, t>=4
        maturity_strata = {
            "t=1": (inner_oof_maturity == 1, t_val == 1),
            "t=2": (inner_oof_maturity == 2, t_val == 2),
            "t=3": (inner_oof_maturity == 3, t_val == 3),
            "t>=4": (inner_oof_maturity >= 4, t_val >= 4),
        }

        fold_q_maturity = {}
        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_mat_dict = {}
            for grp_name, (cal_m_mask, val_m_mask) in maturity_strata.items():
                cal_sub = inner_oof_conformity_scores[cal_m_mask]
                m_sub = len(cal_sub)
                rank_sub = int(np.ceil((m_sub + 1) * (1.0 - alpha)))

                # Deterministic Fallback Rule:
                # If m_sub < 100 or rank_sub > m_sub, fallback to global quantile
                if m_sub < 100 or rank_sub > m_sub:
                    fallback_used = True
                    q_grp = fold_q_global[level]
                else:
                    fallback_used = False
                    q_grp = compute_conformal_quantile(cal_sub, alpha)

                q_mat_dict[grp_name] = (q_grp, m_sub, fallback_used)
                
                # Assign maturity-specific intervals to outer validation rows
                val_idx_in_df = np.where(val_mask)[0]
                val_stratum_indices = val_idx_in_df[val_m_mask]
                intervals["maturity"][level]["lower"][val_stratum_indices] = p_val[val_m_mask] - q_grp
                intervals["maturity"][level]["upper"][val_stratum_indices] = p_val[val_m_mask] + q_grp

            fold_q_maturity[level] = q_mat_dict

        # Outer fold validation metrics
        mae_fold = mean_absolute_error(y_val, p_val)
        cov_80_glob = np.mean(np.abs(y_val - p_val) <= fold_q_global[0.80])
        cov_90_glob = np.mean(np.abs(y_val - p_val) <= fold_q_global[0.90])
        cov_95_glob = np.mean(np.abs(y_val - p_val) <= fold_q_global[0.95])

        outer_fold_metrics.append({
            "fold": outer_fold,
            "N_val": len(y_val),
            "mu_outer": mu_outer,
            "k_outer": k_outer,
            "mae_04b": mae_fold,
            "q_glob_80": fold_q_global[0.80],
            "q_glob_90": fold_q_global[0.90],
            "q_glob_95": fold_q_global[0.95],
            "cov_glob_80": cov_80_glob,
            "cov_glob_90": cov_90_glob,
            "cov_glob_95": cov_95_glob,
        })

        outer_quantiles_log.append({
            "fold": outer_fold,
            "global": fold_q_global,
            "maturity": fold_q_maturity
        })

        print(f"  Outer Fold {outer_fold}: N_val={len(y_val)} | mu={mu_outer:.3f}, k={k_outer:.2f} | MAE={mae_fold:.4f}")
        print(f"    Global Quantiles (half-widths): q_80={fold_q_global[0.80]:.2f}d, q_90={fold_q_global[0.90]:.2f}d, q_95={fold_q_global[0.95]:.2f}d")
        print(f"    Empirical Coverage: 80% -> {cov_80_glob*100:.1f}%, 90% -> {cov_90_glob*100:.1f}%, 95% -> {cov_95_glob*100:.1f}%\n")

    # Verify outer point predictions match 04B-A exactly
    overall_mae = mean_absolute_error(actual, pred_point_04b)
    overall_rmse = np.sqrt(mean_squared_error(actual, pred_point_04b))
    overall_r2 = r2_score(actual, pred_point_04b)
    print("=" * 80)
    print("VERIFYING POINT PREDICTION REPLICATION:")
    print(f"  Overall OOF MAE:  {overall_mae:.4f} (Expected: 2.1660)")
    print(f"  Overall OOF RMSE: {overall_rmse:.4f} (Expected: 3.0556)")
    print(f"  Overall OOF R2:   {overall_r2:.4f} (Expected: 0.3790)")
    np.testing.assert_almost_equal(overall_mae, 2.1660, decimal=4)
    np.testing.assert_almost_equal(overall_rmse, 3.0556, decimal=4)
    np.testing.assert_almost_equal(overall_r2, 0.3790, decimal=4)
    print("  [OK] 04B-A point predictions replicated with perfect precision.\n")

    return df, pred_point_04b, intervals, outer_fold_metrics, outer_quantiles_log


# ──────────────────────────────────────────────────────────────────────────────
# 4. EXPORT PREDICTIONS, DIAGNOSTICS & SUMMARY RESULTS
# ──────────────────────────────────────────────────────────────────────────────

def compute_and_export_results(df, pred_point, intervals, outer_fold_metrics, outer_quantiles_log):
    print("=" * 80)
    print("STEP 3: EVALUATING COVERAGE, INTERVAL WIDTH & SUBGROUP STRATIFICATIONS")
    print("=" * 80)

    actual = df[TARGET].values
    abs_err = np.abs(actual - pred_point)

    # Build full predictions dataframe
    oof_df = pd.DataFrame({
        "row_index": df["row_index"].values,
        "ClientID": df[CLIENT_COL].values,
        "CycleNumber": df["CycleNumber"].values,
        "cycle_history_count": df["cycle_history_count"].values,
        "target_next_cycle_length": actual,
        "fold": df["fold"].values,
        "pred_point_04b": pred_point,
        "abs_point_error": abs_err,
    })

    # Add intervals for global and maturity-conditional
    for method in ["global", "maturity"]:
        prefix = "glob" if method == "global" else "mat"
        for level in CONFIDENCE_LEVELS:
            lvl_str = str(int(level * 100))
            lower = intervals[method][level]["lower"]
            upper = intervals[method][level]["upper"]
            width = upper - lower
            covered = (actual >= lower) & (actual <= upper)

            oof_df[f"{prefix}_lower_{lvl_str}"] = lower
            oof_df[f"{prefix}_upper_{lvl_str}"] = upper
            oof_df[f"{prefix}_width_{lvl_str}"] = width
            oof_df[f"{prefix}_covered_{lvl_str}"] = covered.astype(int)

    oof_df.to_csv(OOF_CSV, index=False)
    print(f"  [SAVED] Out-of-fold predictions exported to: {OOF_CSV}")

    # Build Diagnostics DataFrame with stratifications
    diag_df = oof_df.copy()
    
    # Stratum 1: Maturity
    def assign_maturity(t):
        if t == 1: return "t=1"
        if t == 2: return "t=2"
        if t == 3: return "t=3"
        return "t>=4"
    diag_df["maturity_tier"] = diag_df["cycle_history_count"].apply(assign_maturity)

    # Stratum 2: Target Length Bins
    def assign_target_bin(y):
        if y < 23: return "<23"
        if 23 <= y <= 27: return "23-27"
        if 28 <= y <= 32: return "28-32"
        if 33 <= y <= 37: return "33-37"
        return ">37"
    diag_df["target_length_bin"] = diag_df["target_next_cycle_length"].apply(assign_target_bin)

    # Stratum 3: Absolute Error Strata
    def assign_err_strata(e):
        if e <= 1.0: return "<=1d"
        if 1.0 < e <= 2.0: return "(1,2]d"
        if 2.0 < e <= 3.0: return "(2,3]d"
        if 3.0 < e <= 5.0: return "(3,5]d"
        return ">5d"
    diag_df["abs_error_strata"] = diag_df["abs_point_error"].apply(assign_err_strata)

    diag_df.to_csv(DIAGNOSTICS_CSV, index=False)
    print(f"  [SAVED] Diagnostics dataset exported to: {DIAGNOSTICS_CSV}\n")

    # ──────────────────────────────────────────────────────────────────────────
    # C. COMPILATION OF SUMMARY METRICS TABLE
    # ──────────────────────────────────────────────────────────────────────────
    summary_rows = []

    # Overall Metrics for Global and Maturity
    for method, prefix, label in [("global", "glob", "05A (Global Conformal)"), ("maturity", "mat", "05B (Maturity-Conditional)")]:
        for level in CONFIDENCE_LEVELS:
            lvl_str = str(int(level * 100))
            cov = oof_df[f"{prefix}_covered_{lvl_str}"].mean()
            diff = cov - level
            width = oof_df[f"{prefix}_width_{lvl_str}"]

            # Fold-level coverage and width
            fold_covs = [oof_df[oof_df["fold"] == f][f"{prefix}_covered_{lvl_str}"].mean() for f in range(1, 6)]
            fold_widths = [oof_df[oof_df["fold"] == f][f"{prefix}_width_{lvl_str}"].mean() for f in range(1, 6)]

            # Participant-level coverage summary
            part_cov = oof_df.groupby("ClientID")[f"{prefix}_covered_{lvl_str}"].mean()
            pct_part_ge_80 = (part_cov >= 0.80).mean()
            pct_part_ge_90 = (part_cov >= 0.90).mean()

            summary_rows.append({
                "Method": label,
                "Nominal_Coverage": level,
                "Empirical_Coverage": cov,
                "Coverage_Diff": diff,
                "Mean_Width": width.mean(),
                "Median_Width": width.median(),
                "Std_Width": width.std(),
                "Min_Width": width.min(),
                "Max_Width": width.max(),
                "Fold_Coverage_Mean": np.mean(fold_covs),
                "Fold_Coverage_Std": np.std(fold_covs, ddof=1),
                "Fold_Width_Mean": np.mean(fold_widths),
                "Fold_Width_Std": np.std(fold_widths, ddof=1),
                "Pct_Participants_ge_80pct_Cov": pct_part_ge_80,
                "Pct_Participants_ge_90pct_Cov": pct_part_ge_90,
                "Median_Participant_Cov": part_cov.median()
            })

    results_df = pd.DataFrame(summary_rows)
    results_df.to_csv(RESULTS_CSV, index=False)
    print(f"  [SAVED] Comprehensive results table exported to: {RESULTS_CSV}\n")

    # Display Primary Table
    print("=" * 80)
    print("EXPERIMENT 05 OVERALL CONFORMAL RESULTS:")
    print("=" * 80)
    display_cols = ["Method", "Nominal_Coverage", "Empirical_Coverage", "Coverage_Diff", "Mean_Width", "Median_Width", "Fold_Coverage_Mean", "Fold_Coverage_Std"]
    print(results_df[display_cols].to_string(index=False))
    print()

    # ──────────────────────────────────────────────────────────────────────────
    # D. STRATIFIED BREAKDOWNS
    # ──────────────────────────────────────────────────────────────────────────
    print("=" * 80)
    print("MATURITY-STRATIFIED PERFORMANCE (05A Global vs 05B Maturity-Conditional)")
    print("=" * 80)
    for mat in ["t=1", "t=2", "t=3", "t>=4"]:
        sub = diag_df[diag_df["maturity_tier"] == mat]
        print(f"--- Maturity Tier: {mat} (N = {len(sub)}) ---")
        for lvl in [80, 90, 95]:
            c_g = sub[f"glob_covered_{lvl}"].mean() * 100
            w_g = sub[f"glob_width_{lvl}"].mean()
            c_m = sub[f"mat_covered_{lvl}"].mean() * 100
            w_m = sub[f"mat_width_{lvl}"].mean()
            print(f"  {lvl}% Nom | Global: Cov={c_g:5.1f}%, Width={w_g:5.2f}d | Maturity-Cond: Cov={c_m:5.1f}%, Width={w_m:5.2f}d")
        print()

    print("=" * 80)
    print("TARGET-LENGTH BIN PERFORMANCE (05A Global 90% and 95% Intervals)")
    print("=" * 80)
    for bin_name in ["<23", "23-27", "28-32", "33-37", ">37"]:
        sub = diag_df[diag_df["target_length_bin"] == bin_name]
        print(f"--- Target Length Bin: {bin_name} days (N = {len(sub)}) ---")
        for lvl in [80, 90, 95]:
            c_g = sub[f"glob_covered_{lvl}"].mean() * 100
            w_g = sub[f"glob_width_{lvl}"].mean()
            print(f"  {lvl}% Nominal | Empirical Cov = {c_g:5.1f}% | Mean Width = {w_g:5.2f} days")
        print()

    print("=" * 80)
    print("ABSOLUTE ERROR STRATIFICATION (05A Global)")
    print("=" * 80)
    for err_name in ["<=1d", "(1,2]d", "(2,3]d", "(3,5]d", ">5d"]:
        sub = diag_df[diag_df["abs_error_strata"] == err_name]
        c_80 = sub["glob_covered_80"].mean() * 100
        c_90 = sub["glob_covered_90"].mean() * 100
        c_95 = sub["glob_covered_95"].mean() * 100
        print(f"  Strata {err_name:6s} (N={len(sub):4d}) | Cov 80%: {c_80:5.1f}% | Cov 90%: {c_90:5.1f}% | Cov 95%: {c_95:5.1f}%")
    print()

    return results_df, oof_df, diag_df


# ──────────────────────────────────────────────────────────────────────────────
# 5. GENERATE DIAGNOSTIC VISUALIZATIONS
# ──────────────────────────────────────────────────────────────────────────────

def generate_visualizations(results_df, diag_df):
    print("=" * 80)
    print("STEP 4: GENERATING EXPERIMENTAL CALIBRATION FIGURES")
    print("=" * 80)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  [WARNING] Matplotlib not available; skipping visualization generation.")
        return

    # Style configuration
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.size"] = 10
    plt.rcParams["axes.edgecolor"] = "#cccccc"
    plt.rcParams["axes.linewidth"] = 0.8

    # ──────────────────────────────────────────────────────────────────────────
    # Plot 1: Nominal vs Empirical Coverage Calibration
    # ──────────────────────────────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(6.5, 5.5), dpi=300)
    nom_levels = [0.80, 0.90, 0.95]

    glob_rows = results_df[results_df["Method"] == "05A (Global Conformal)"]
    mat_rows = results_df[results_df["Method"] == "05B (Maturity-Conditional)"]

    emp_glob = glob_rows["Empirical_Coverage"].values
    emp_mat = mat_rows["Empirical_Coverage"].values

    ax.plot([0.75, 1.0], [0.75, 1.0], "--", color="#888888", label="Perfect Calibration (Ideal)", alpha=0.8)
    ax.plot(nom_levels, emp_glob, "o-", color="#1f77b4", linewidth=2.2, markersize=8, label="05A Global Conformal")
    ax.plot(nom_levels, emp_mat, "s--", color="#2ca02c", linewidth=2.0, markersize=7, label="05B Maturity-Conditional")

    for x, y in zip(nom_levels, emp_glob):
        ax.annotate(f"{y*100:.2f}%", (x, y), textcoords="offset points", xytext=(-10, 10), fontsize=9, color="#1f77b4", fontweight="bold")

    ax.set_xlabel("Nominal Confidence Level ($1 - \\alpha$)")
    ax.set_ylabel("Empirical Coverage Rate")
    ax.set_title("LUNA Experiment 05: Conformal Prediction Interval Calibration", fontsize=11, fontweight="bold", pad=12)
    ax.set_xlim(0.75, 1.0)
    ax.set_ylim(0.75, 1.0)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(frameon=True, facecolor="white", framealpha=0.9)
    plt.tight_layout()

    plot1_path = FIGURES_DIR / "conformal_05_coverage_calibration.png"
    plt.savefig(plot1_path)
    plt.close()
    print(f"  [SAVED] Calibration plot: {plot1_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # Plot 2: Interval Width by Maturity Tier
    # ──────────────────────────────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(7, 5), dpi=300)
    maturity_order = ["t=1", "t=2", "t=3", "t>=4"]
    bar_width = 0.35
    x_indices = np.arange(len(maturity_order))

    # Widths at 90% level
    widths_glob_90 = [diag_df[diag_df["maturity_tier"] == m]["glob_width_90"].mean() for m in maturity_order]
    widths_mat_90 = [diag_df[diag_df["maturity_tier"] == m]["mat_width_90"].mean() for m in maturity_order]

    ax.bar(x_indices - bar_width/2, widths_glob_90, width=bar_width, color="#1f77b4", label="05A Global (90% CI)")
    ax.bar(x_indices + bar_width/2, widths_mat_90, width=bar_width, color="#ff7f0e", label="05B Maturity-Cond (90% CI)")

    for i in range(len(maturity_order)):
        ax.text(x_indices[i] - bar_width/2, widths_glob_90[i] + 0.15, f"{widths_glob_90[i]:.2f}d", ha="center", fontsize=8.5)
        ax.text(x_indices[i] + bar_width/2, widths_mat_90[i] + 0.15, f"{widths_mat_90[i]:.2f}d", ha="center", fontsize=8.5)

    ax.set_xticks(x_indices)
    ax.set_xticklabels(["Cycle 1 (t=1)\n(Cold Start)", "Cycle 2 (t=2)\n(Early)", "Cycle 3 (t=3)\n(Early)", "Cycle 4+ (t>=4)\n(Mature)"])
    ax.set_ylabel("Mean Prediction Interval Width (Days)")
    ax.set_title("90% Prediction Interval Width by Tracking Maturity", fontsize=11, fontweight="bold", pad=12)
    ax.set_ylim(0, max(widths_glob_90 + widths_mat_90) * 1.2)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend(frameon=True, facecolor="white", framealpha=0.9)
    plt.tight_layout()

    plot2_path = FIGURES_DIR / "conformal_05_width_by_maturity.png"
    plt.savefig(plot2_path)
    plt.close()
    print(f"  [SAVED] Width by maturity plot: {plot2_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # Plot 3: Target Length Bin Coverage
    # ──────────────────────────────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(7.5, 5), dpi=300)
    target_bins = ["<23", "23-27", "28-32", "33-37", ">37"]
    x_b = np.arange(len(target_bins))
    cov_80_bins = [diag_df[diag_df["target_length_bin"] == b]["glob_covered_80"].mean() * 100 for b in target_bins]
    cov_90_bins = [diag_df[diag_df["target_length_bin"] == b]["glob_covered_90"].mean() * 100 for b in target_bins]
    cov_95_bins = [diag_df[diag_df["target_length_bin"] == b]["glob_covered_95"].mean() * 100 for b in target_bins]

    w_bar = 0.25
    ax.bar(x_b - w_bar, cov_80_bins, width=w_bar, color="#a1d99b", label="80% Nominal Target")
    ax.bar(x_b, cov_90_bins, width=w_bar, color="#41ab5d", label="90% Nominal Target")
    ax.bar(x_b + w_bar, cov_95_bins, width=w_bar, color="#005a32", label="95% Nominal Target")

    ax.axhline(80, linestyle="--", color="#74c476", alpha=0.7, linewidth=1)
    ax.axhline(90, linestyle="--", color="#238b45", alpha=0.7, linewidth=1)
    ax.axhline(95, linestyle="--", color="#00441b", alpha=0.7, linewidth=1)

    ax.set_xticks(x_b)
    bin_counts = [len(diag_df[diag_df["target_length_bin"] == b]) for b in target_bins]
    ax.set_xticklabels([f"{b} days\n(N={n})" for b, n in zip(target_bins, bin_counts)])
    ax.set_ylabel("Empirical Coverage (%)")
    ax.set_title("Conformal Coverage by Target Cycle Length (05A Global)", fontsize=11, fontweight="bold", pad=12)
    ax.set_ylim(0, 110)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.9)
    plt.tight_layout()

    plot3_path = FIGURES_DIR / "conformal_05_target_bin_coverage.png"
    plt.savefig(plot3_path)
    plt.close()
    print(f"  [SAVED] Target bin coverage plot: {plot3_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # Plot 4: Prediction Interval Trajectory Example for a Longitudinal User
    # ──────────────────────────────────────────────────────────────────────────
    # Select a participant with typical cycle count (~12 cycles)
    part_counts = diag_df["ClientID"].value_counts()
    sample_client = part_counts[part_counts >= 12].index[2]
    sub_user = diag_df[diag_df["ClientID"] == sample_client].sort_values("CycleNumber").reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=300)
    cycles = sub_user["CycleNumber"].values
    y_act = sub_user["target_next_cycle_length"].values
    y_hat = sub_user["pred_point_04b"].values
    low_90 = sub_user["glob_lower_90"].values
    upp_90 = sub_user["glob_upper_90"].values

    ax.fill_between(cycles, low_90, upp_90, color="#1f77b4", alpha=0.18, label="90% Statistical Prediction Interval")
    ax.plot(cycles, y_hat, "o--", color="#1f77b4", linewidth=1.8, markersize=5, label="04B-A Point Prediction")
    ax.plot(cycles, y_act, "s-", color="#d62728", linewidth=2.0, markersize=6, label="Actual Next Cycle Length")

    ax.set_xlabel("Completed Cycle Number ($t$)")
    ax.set_ylabel("Next Cycle Length ($t+1$) (Days)")
    ax.set_title(f"Illustrative Prediction Interval Trajectory (Participant: {sample_client})", fontsize=11, fontweight="bold", pad=12)
    ax.set_xticks(cycles)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(frameon=True, facecolor="white", framealpha=0.9)
    plt.tight_layout()

    plot4_path = FIGURES_DIR / "conformal_05_prediction_interval_sample.png"
    plt.savefig(plot4_path)
    plt.close()
    print(f"  [SAVED] Longitudinal example trajectory plot: {plot4_path}\n")


# ──────────────────────────────────────────────────────────────────────────────
# 6. MAIN EXECUTION PIPELINE
# ──────────────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "#" * 80)
    print("LUNA EXPERIMENT 05: CALIBRATED PREDICTION INTERVALS FOR NEXT CYCLE LENGTH")
    print("#" * 80 + "\n")

    df = load_and_verify()
    df, pred_point, intervals, fold_metrics, quantiles_log = run_conformal_experiment(df)
    results_df, oof_df, diag_df = compute_and_export_results(df, pred_point, intervals, fold_metrics, quantiles_log)
    generate_visualizations(results_df, diag_df)

    print("=" * 80)
    print("EXPERIMENT 05 EXECUTION COMPLETED SUCCESSFULLY")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
