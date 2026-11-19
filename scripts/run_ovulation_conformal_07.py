"""
LUNA Experiment 07: Conformal Uncertainty for Ovulation Timing
==============================================================

This script implements and prospectively evaluates Experiment 07 for project LUNA:
constructing and evaluating calibrated prediction intervals around the selected
Participant Historical Mean baseline for next-cycle ovulation timing:
    Target: target_next_ovulation_day (EDO_{t+1})
    Point Predictor: Participant Historical Mean (rolling_mean_ovulation_day)
    Usable Population: 1,358 ovulatory cycles across 144 unique participants.

Primary Method (07A):
    Nested Group-Aware Split Conformal Prediction.
    - Outer 5-fold GroupKFold by ClientID.
    - Inside outer training set, an inner 5-fold GroupKFold by ClientID generates
      leakage-safe out-of-fold calibration conformity scores s_i = |y_i - y_hat_i|.
    - Finite-sample conservative conformal quantiles are computed:
        q = Quantile_{(ceil((m+1)*(1-alpha))/m)}(s)
    - Prediction intervals [y_hat - q, y_hat + q] evaluated on outer validation set.

Secondary Method (07B):
    Maturity-Conditional Conformal Calibration.
    - Strata: t=1, t=2, t=3, t>=4.
    - Deterministic fallback to global quantile if stratum m < 100 or ceil((m+1)*(1-alpha)) > m.

Target-Bin Analysis (07C):
    - Evaluates coverage across EDO timing bins (Early <=14d, Typical 15-17d, Later >=18d).

Tail Asymmetry Analysis (07D):
    - Evaluates lower-side vs. upper-side miss proportions under positive skewness.

Evaluated Confidence Levels:
    - 80% (alpha = 0.20)
    - 90% (alpha = 0.10)
    - 95% (alpha = 0.05)
"""

from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_SAV_PATH = PROJECT_ROOT / "FedCycleData071012__2_.sav"
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
PHASE_06_OOF_PATH = PROJECT_ROOT / "experiments" / "phase_06_oof_predictions.csv"

OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RESULTS_CSV = OUTPUT_DIR / "ovulation_conformal_07_results.csv"
OOF_CSV = OUTPUT_DIR / "ovulation_conformal_07_oof_predictions.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "ovulation_conformal_07_diagnostics.csv"

TARGET_COL = "target_next_ovulation_day"
HIST_MEAN_COL = "rolling_mean_ovulation_day"
CLIENT_COL = "ClientID"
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


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA PREPARATION & FOLD VERIFICATION
# ──────────────────────────────────────────────────────────────────────────────

def load_and_verify_data():
    print("=" * 80)
    print("STEP 1: LOADING DATA & PREPARING OVULATORY COHORT")
    print("=" * 80)

    assert RAW_SAV_PATH.exists(), f"Missing raw file: {RAW_SAV_PATH}"
    assert PROCESSED_CSV_PATH.exists(), f"Missing processed file: {PROCESSED_CSV_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing baseline OOF file: {BASELINE_OOF_PATH}"
    assert PHASE_06_OOF_PATH.exists(), f"Missing Phase 06 OOF file: {PHASE_06_OOF_PATH}"

    df_raw, _ = pyreadstat.read_sav(str(RAW_SAV_PATH))
    df_proc = pd.read_csv(PROCESSED_CSV_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    p6_oof = pd.read_csv(PHASE_06_OOF_PATH)

    df_proc["fold"] = base_oof["fold"].values
    df_proc["row_index"] = np.arange(len(df_proc))

    # Deduplicate raw dataset matching canonical logic
    df_dedup = df_raw.drop_duplicates(subset=["ClientID", "CycleNumber"], keep="first").copy()
    df_dedup = df_dedup.sort_values(["ClientID", "CycleNumber"]).reset_index(drop=True)

    # Shift raw EDO within ClientID
    df_dedup[TARGET_COL] = df_dedup.groupby("ClientID")["EstimatedDayofOvulation"].shift(-1)

    m = pd.merge(
        df_proc,
        df_dedup[["ClientID", "CycleNumber", TARGET_COL]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )

    # Filter to valid ovulatory cycles
    df_valid = m[m[TARGET_COL].notnull()].copy().reset_index(drop=True)
    print(f"Total processed rows: {len(df_proc)}")
    print(f"Usable ovulatory cycles: {len(df_valid)} across {df_valid[CLIENT_COL].nunique()} participants.")
    assert len(df_valid) == 1358, f"Expected 1,358 rows, got {len(df_valid)}"
    assert df_valid[CLIENT_COL].nunique() == 144, f"Expected 144 participants, got {df_valid[CLIENT_COL].nunique()}"

    # Verify zero participant overlap across canonical outer folds
    for f in range(1, 6):
        tr_clients = set(df_valid[df_valid["fold"] != f][CLIENT_COL])
        val_clients = set(df_valid[df_valid["fold"] == f][CLIENT_COL])
        overlap = tr_clients.intersection(val_clients)
        assert len(overlap) == 0, f"Outer Fold {f} has participant overlap: {overlap}"
    print("  [OK] Outer 5-fold GroupKFold verified with zero participant overlap.\n")

    return df_valid, p6_oof


# ──────────────────────────────────────────────────────────────────────────────
# 3. RUN NESTED GROUP-AWARE CONFORMAL CALIBRATION
# ──────────────────────────────────────────────────────────────────────────────

def run_ovulation_conformal_experiment(df, p6_oof):
    print("=" * 80)
    print("STEP 2: NESTED GROUP-AWARE CONFORMAL CALIBRATION (07A & 07B)")
    print("=" * 80)

    actual = df[TARGET_COL].values
    hist_mean_raw = df[HIST_MEAN_COL].values
    t_counts = df["cycle_history_count"].values

    # Pre-allocate point predictions and interval bounds
    pred_point_hist_mean = np.zeros(len(df))

    intervals = {
        "global": {level: {"lower": np.zeros(len(df)), "upper": np.zeros(len(df)), "q": {}} for level in CONFIDENCE_LEVELS},
        "maturity": {level: {"lower": np.zeros(len(df)), "upper": np.zeros(len(df)), "q": {}} for level in CONFIDENCE_LEVELS}
    }

    outer_fold_metrics = []
    inner_calibration_log = []

    for outer_fold in range(1, 6):
        tr_mask = (df["fold"] != outer_fold).values
        val_mask = (df["fold"] == outer_fold).values

        df_tr = df[tr_mask].copy().reset_index(drop=True)
        df_val = df[val_mask].copy().reset_index(drop=True)

        y_tr = df_tr[TARGET_COL].values
        H_tr = df_tr[HIST_MEAN_COL].values
        t_tr = df_tr["cycle_history_count"].values
        clients_tr = df_tr[CLIENT_COL].values

        y_val = df_val[TARGET_COL].values
        H_val = df_val[HIST_MEAN_COL].values
        t_val = df_val["cycle_history_count"].values

        mu_outer_tr = float(y_tr.mean())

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

            # Training mean on inner training partition
            mu_inner_tr = float(y_tr[inner_tr_idx].mean())

            # Baseline point prediction on inner validation rows
            p_in_val = H_tr[inner_val_idx].copy()
            # Cold start fallback to inner training mean
            p_in_val[np.isnan(p_in_val)] = mu_inner_tr

            # Residuals (conformity scores)
            inner_oof_conformity_scores[inner_val_idx] = np.abs(y_tr[inner_val_idx] - p_in_val)
            inner_oof_maturity[inner_val_idx] = t_tr[inner_val_idx]

        m_total = len(inner_oof_conformity_scores)

        # ──────────────────────────────────────────────────────────────────────
        # B. Outer Point Prediction & Global Conformal Quantiles (07A)
        # ──────────────────────────────────────────────────────────────────────
        p_val = H_val.copy()
        p_val[np.isnan(p_val)] = mu_outer_tr
        pred_point_hist_mean[val_mask] = p_val

        # Verify point prediction match with Experiment 06 OOF
        p6_val_point = p6_oof.loc[val_mask, "pred_hist_mean"].values
        max_point_diff = np.max(np.abs(p_val - p6_val_point))
        assert max_point_diff < 1e-10, f"Outer Fold {outer_fold} point predictions diverge from Exp 06: diff={max_point_diff}"

        fold_q_global = {}
        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_val = compute_conformal_quantile(inner_oof_conformity_scores, alpha)
            fold_q_global[level] = q_val
            intervals["global"][level]["lower"][val_mask] = p_val - q_val
            intervals["global"][level]["upper"][val_mask] = p_val + q_val
            intervals["global"][level]["q"][outer_fold] = q_val

        # ──────────────────────────────────────────────────────────────────────
        # C. Maturity-Conditional Conformal Quantiles (07B)
        # ──────────────────────────────────────────────────────────────────────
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

        # Record fold metrics
        mae_fold = mean_absolute_error(y_val, p_val)
        rmse_fold = np.sqrt(mean_squared_error(y_val, p_val))
        cov_80_glob = np.mean((y_val >= p_val - fold_q_global[0.80]) & (y_val <= p_val + fold_q_global[0.80]))
        cov_90_glob = np.mean((y_val >= p_val - fold_q_global[0.90]) & (y_val <= p_val + fold_q_global[0.90]))
        cov_95_glob = np.mean((y_val >= p_val - fold_q_global[0.95]) & (y_val <= p_val + fold_q_global[0.95]))

        outer_fold_metrics.append({
            "fold": outer_fold,
            "N_val": len(y_val),
            "mu_outer_tr": mu_outer_tr,
            "mae_hist_mean": mae_fold,
            "rmse_hist_mean": rmse_fold,
            "q_glob_80": fold_q_global[0.80],
            "q_glob_90": fold_q_global[0.90],
            "q_glob_95": fold_q_global[0.95],
            "cov_glob_80": cov_80_glob,
            "cov_glob_90": cov_90_glob,
            "cov_glob_95": cov_95_glob,
        })

        for level in CONFIDENCE_LEVELS:
            for grp_name, (q_grp, m_sub, fallback_used) in fold_q_maturity[level].items():
                inner_calibration_log.append({
                    "outer_fold": outer_fold,
                    "confidence_level": level,
                    "stratum": grp_name,
                    "m_calibration": m_sub,
                    "quantile_q": q_grp,
                    "fallback_used": fallback_used
                })

        print(f"  Outer Fold {outer_fold}: N_val={len(y_val):3d} | MAE={mae_fold:.4f} | q90={fold_q_global[0.90]:.2f}d | Cov90={cov_90_glob*100:.1f}%")

    # Point model global verification
    overall_mae = mean_absolute_error(actual, pred_point_hist_mean)
    overall_rmse = np.sqrt(mean_squared_error(actual, pred_point_hist_mean))
    overall_r2 = r2_score(actual, pred_point_hist_mean)
    print(f"\n[POINT MODEL INTEGRITY CHECK]")
    print(f"  Reproduced Historical Mean: MAE={overall_mae:.4f}, RMSE={overall_rmse:.4f}, R2={overall_r2:.4f}")
    assert abs(overall_mae - 1.8665) < 0.001, f"MAE mismatch: {overall_mae}"
    assert abs(overall_rmse - 2.5791) < 0.001, f"RMSE mismatch: {overall_rmse}"
    assert abs(overall_r2 - 0.4539) < 0.001, f"R2 mismatch: {overall_r2}"
    print("  [OK] Point prediction integrity verified against Experiment 06 baseline.\n")

    return pred_point_hist_mean, intervals, pd.DataFrame(outer_fold_metrics), pd.DataFrame(inner_calibration_log)


# ──────────────────────────────────────────────────────────────────────────────
# 4. EVALUATE COVERAGE, INTERVAL WIDTHS, MATURITY & TAIL ASYMMETRY
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_conformal_results(df, pred_point, intervals, df_folds, df_cal_log):
    print("=" * 80)
    print("STEP 3: EVALUATING CONFORMAL COVERAGE, WIDTHS, MATURITY & TAIL ASYMMETRY")
    print("=" * 80)

    actual = df[TARGET_COL].values
    t_counts = df["cycle_history_count"].values

    # Add maturity categories
    maturity_tiers = np.where(t_counts == 1, "t=1",
                     np.where(t_counts == 2, "t=2",
                     np.where(t_counts == 3, "t=3", "t>=4")))
    df["maturity_tier"] = maturity_tiers

    # Add training-safe EDO timing bins (Tertiles: Early <=14d, Typical 15-17d, Later >=18d)
    edo_bins = np.where(actual <= 14.0, "Early (<=14d)",
               np.where(actual <= 17.0, "Typical (15-17d)", "Later (>=18d)"))
    df["edo_bin"] = edo_bins

    results_summary = []
    tail_diagnostics = []

    # ──────────────────────────────────────────────────────────────────────────
    # 07A: Global Conformal Evaluation
    # ──────────────────────────────────────────────────────────────────────────
    print("\n--- 07A: GLOBAL CONFORMAL RESULTS ---")
    for level in CONFIDENCE_LEVELS:
        low = intervals["global"][level]["lower"]
        high = intervals["global"][level]["upper"]
        widths = high - low
        covered = (actual >= low) & (actual <= high)
        emp_cov = np.mean(covered)
        gap = emp_cov - level
        mean_w = np.mean(widths)
        med_w = np.median(widths)

        fold_covs = [df_folds.loc[df_folds["fold"] == f, f"cov_glob_{int(level*100)}"].values[0] for f in range(1, 6)]
        fold_cov_str = f"{np.mean(fold_covs):.4f} +/- {np.std(fold_covs):.4f}"

        # Miss breakdown (Tail analysis)
        under_pred = actual > high   # Actual EDO was higher than interval upper bound
        over_pred = actual < low     # Actual EDO was lower than interval lower bound
        n_miss = np.sum(~covered)
        n_upper_miss = np.sum(under_pred)
        n_lower_miss = np.sum(over_pred)
        upper_miss_pct = (n_upper_miss / n_miss * 100.0) if n_miss > 0 else 0.0

        results_summary.append({
            "experiment_id": "07A_global",
            "method": "Global Conformal",
            "confidence_level": level,
            "stratum": "Overall",
            "N": len(df),
            "empirical_coverage": emp_cov,
            "coverage_gap": gap,
            "mean_width": mean_w,
            "median_width": med_w,
            "fold_coverage_mean_sd": fold_cov_str,
            "n_misses": int(n_miss),
            "n_lower_misses": int(n_lower_miss),
            "n_upper_misses": int(n_upper_miss),
            "upper_miss_pct": upper_miss_pct
        })

        tail_diagnostics.append({
            "method": "Global Conformal",
            "nominal_level": level,
            "total_observations": len(df),
            "total_misses": int(n_miss),
            "lower_misses": int(n_lower_miss),
            "upper_misses": int(n_upper_miss),
            "lower_miss_pct_of_total": (n_lower_miss / len(df) * 100.0),
            "upper_miss_pct_of_total": (n_upper_miss / len(df) * 100.0),
            "upper_share_of_misses": upper_miss_pct
        })

        print(f"  Nominal {int(level*100)}%: Coverage={emp_cov*100:.2f}% (Gap={gap*100:+.2f}%) | Mean Width={mean_w:.2f}d | Misses: {n_miss} (Lower: {n_lower_miss}, Upper: {n_upper_miss}, Upper Share: {upper_miss_pct:.1f}%)")

    # ──────────────────────────────────────────────────────────────────────────
    # 07B: Maturity-Conditional Conformal Evaluation
    # ──────────────────────────────────────────────────────────────────────────
    print("\n--- 07B: MATURITY-CONDITIONAL CONFORMAL RESULTS ---")
    for level in CONFIDENCE_LEVELS:
        low = intervals["maturity"][level]["lower"]
        high = intervals["maturity"][level]["upper"]
        widths = high - low
        covered = (actual >= low) & (actual <= high)
        emp_cov = np.mean(covered)
        gap = emp_cov - level
        mean_w = np.mean(widths)
        med_w = np.median(widths)

        # Fold coverage
        fold_covs = []
        for f in range(1, 6):
            f_mask = (df["fold"] == f).values
            fold_covs.append(np.mean(covered[f_mask]))
        fold_cov_str = f"{np.mean(fold_covs):.4f} +/- {np.std(fold_covs):.4f}"

        under_pred = actual > high
        over_pred = actual < low
        n_miss = np.sum(~covered)
        n_upper_miss = np.sum(under_pred)
        n_lower_miss = np.sum(over_pred)
        upper_miss_pct = (n_upper_miss / n_miss * 100.0) if n_miss > 0 else 0.0

        results_summary.append({
            "experiment_id": "07B_maturity",
            "method": "Maturity-Conditional Conformal",
            "confidence_level": level,
            "stratum": "Overall",
            "N": len(df),
            "empirical_coverage": emp_cov,
            "coverage_gap": gap,
            "mean_width": mean_w,
            "median_width": med_w,
            "fold_coverage_mean_sd": fold_cov_str,
            "n_misses": int(n_miss),
            "n_lower_misses": int(n_lower_miss),
            "n_upper_misses": int(n_upper_miss),
            "upper_miss_pct": upper_miss_pct
        })
        print(f"  Overall Maturity {int(level*100)}%: Coverage={emp_cov*100:.2f}% | Mean Width={mean_w:.2f}d")

        # Stratum-specific breakdown
        for tier in ["t=1", "t=2", "t=3", "t>=4"]:
            t_mask = (df["maturity_tier"] == tier).values
            t_cov = np.mean(covered[t_mask])
            t_mean_w = np.mean(widths[t_mask])
            t_med_w = np.median(widths[t_mask])
            t_n_miss = np.sum(~covered[t_mask])
            t_n_upper = np.sum(under_pred[t_mask])
            t_n_lower = np.sum(over_pred[t_mask])
            t_upper_pct = (t_n_upper / t_n_miss * 100.0) if t_n_miss > 0 else 0.0

            results_summary.append({
                "experiment_id": "07B_maturity_stratum",
                "method": f"Maturity-Conditional ({tier})",
                "confidence_level": level,
                "stratum": tier,
                "N": int(t_mask.sum()),
                "empirical_coverage": t_cov,
                "coverage_gap": t_cov - level,
                "mean_width": t_mean_w,
                "median_width": t_med_w,
                "fold_coverage_mean_sd": "N/A",
                "n_misses": int(t_n_miss),
                "n_lower_misses": int(t_n_lower),
                "n_upper_misses": int(t_n_upper),
                "upper_miss_pct": t_upper_pct
            })
            if level == 0.90:
                print(f"    Tier {tier} (N={t_mask.sum():3d}): Cov90={t_cov*100:.2f}% | Mean Width={t_mean_w:.2f}d | Med Width={t_med_w:.2f}d")

    # ──────────────────────────────────────────────────────────────────────────
    # 07C: Target-Bin Coverage (90% Nominal)
    # ──────────────────────────────────────────────────────────────────────────
    print("\n--- 07C: TARGET-BIN COVERAGE (90% NOMINAL LEVEL) ---")
    low_90_glob = intervals["global"][0.90]["lower"]
    high_90_glob = intervals["global"][0.90]["upper"]
    cov_90_glob_arr = (actual >= low_90_glob) & (actual <= high_90_glob)

    target_bin_results = []
    for b in ["Early (<=14d)", "Typical (15-17d)", "Later (>=18d)"]:
        b_mask = (df["edo_bin"] == b).values
        b_cov = np.mean(cov_90_glob_arr[b_mask])
        b_mean_w = np.mean((high_90_glob - low_90_glob)[b_mask])
        target_bin_results.append({
            "target_bin": b,
            "N": int(b_mask.sum()),
            "empirical_coverage_90": b_cov,
            "mean_width_90": b_mean_w,
            "lower_misses": int(np.sum((actual < low_90_glob)[b_mask])),
            "upper_misses": int(np.sum((actual > high_90_glob)[b_mask]))
        })
        print(f"  Bin {b:16s} (N={b_mask.sum():3d}): Cov90={b_cov*100:.2f}% | Mean Width={b_mean_w:.2f}d")

    df_results = pd.DataFrame(results_summary)
    df_tail = pd.DataFrame(tail_diagnostics)
    df_bins = pd.DataFrame(target_bin_results)

    return df_results, df_tail, df_bins


# ──────────────────────────────────────────────────────────────────────────────
# 5. GENERATE OUTPUT CSVS & DIAGNOSTICS
# ──────────────────────────────────────────────────────────────────────────────

def save_experiment_outputs(df, pred_point, intervals, df_results, df_tail, df_bins, df_cal_log):
    print("=" * 80)
    print("STEP 4: SAVING ARTIFACTS & OOF PREDICTION TABLES")
    print("=" * 80)

    # Save summary results
    df_results.to_csv(RESULTS_CSV, index=False)
    print(f"  Saved results summary: {RESULTS_CSV}")

    # Build comprehensive OOF predictions dataframe
    oof_df = pd.DataFrame({
        "row_index": df["row_index"],
        "ClientID": df[CLIENT_COL],
        "CycleNumber": df["CycleNumber"],
        "cycle_history_count": df["cycle_history_count"],
        "maturity_tier": df["maturity_tier"],
        "fold": df["fold"],
        "target_next_ovulation_day": df[TARGET_COL],
        "edo_bin": df["edo_bin"],
        "pred_hist_mean": pred_point,
        "abs_error_hist_mean": np.abs(df[TARGET_COL] - pred_point),

        # 07A Global bounds
        "glob_80_lower": intervals["global"][0.80]["lower"],
        "glob_80_upper": intervals["global"][0.80]["upper"],
        "glob_80_covered": (df[TARGET_COL] >= intervals["global"][0.80]["lower"]) & (df[TARGET_COL] <= intervals["global"][0.80]["upper"]),

        "glob_90_lower": intervals["global"][0.90]["lower"],
        "glob_90_upper": intervals["global"][0.90]["upper"],
        "glob_90_covered": (df[TARGET_COL] >= intervals["global"][0.90]["lower"]) & (df[TARGET_COL] <= intervals["global"][0.90]["upper"]),

        "glob_95_lower": intervals["global"][0.95]["lower"],
        "glob_95_upper": intervals["global"][0.95]["upper"],
        "glob_95_covered": (df[TARGET_COL] >= intervals["global"][0.95]["lower"]) & (df[TARGET_COL] <= intervals["global"][0.95]["upper"]),

        # 07B Maturity bounds
        "mat_80_lower": intervals["maturity"][0.80]["lower"],
        "mat_80_upper": intervals["maturity"][0.80]["upper"],
        "mat_80_covered": (df[TARGET_COL] >= intervals["maturity"][0.80]["lower"]) & (df[TARGET_COL] <= intervals["maturity"][0.80]["upper"]),

        "mat_90_lower": intervals["maturity"][0.90]["lower"],
        "mat_90_upper": intervals["maturity"][0.90]["upper"],
        "mat_90_covered": (df[TARGET_COL] >= intervals["maturity"][0.90]["lower"]) & (df[TARGET_COL] <= intervals["maturity"][0.90]["upper"]),

        "mat_95_lower": intervals["maturity"][0.95]["lower"],
        "mat_95_upper": intervals["maturity"][0.95]["upper"],
        "mat_95_covered": (df[TARGET_COL] >= intervals["maturity"][0.95]["lower"]) & (df[TARGET_COL] <= intervals["maturity"][0.95]["upper"]),
    })

    oof_df.to_csv(OOF_CSV, index=False)
    print(f"  Saved OOF predictions table: {OOF_CSV}")

    # Diagnostics CSV combining tail analysis, bin coverage, and calibration logs
    diag_summary = pd.concat([
        pd.DataFrame([{"section": "TAIL_ASYMMETRY", **row} for row in df_tail.to_dict(orient="records")]),
        pd.DataFrame([{"section": "TARGET_BIN_COVERAGE", **row} for row in df_bins.to_dict(orient="records")]),
        pd.DataFrame([{"section": "CALIBRATION_FALLBACK_LOG", **row} for row in df_cal_log.to_dict(orient="records")])
    ], ignore_index=True)
    diag_summary.to_csv(DIAGNOSTICS_CSV, index=False)
    print(f"  Saved diagnostics file: {DIAGNOSTICS_CSV}\n")


# ──────────────────────────────────────────────────────────────────────────────
# 6. GENERATE ANALYTICAL FIGURES
# ──────────────────────────────────────────────────────────────────────────────

def generate_visualizations(df, pred_point, intervals, df_results, df_bins):
    print("=" * 80)
    print("STEP 5: GENERATING ANALYTICAL FIGURES")
    print("=" * 80)

    actual = df[TARGET_COL].values

    # FIGURE 1: Coverage Calibration Curve (Nominal vs. Empirical)
    fig, ax = plt.subplots(figsize=(7, 6))
    nom_levels = [0.80, 0.90, 0.95]
    emp_glob = [df_results.loc[(df_results["method"] == "Global Conformal") & (df_results["confidence_level"] == l), "empirical_coverage"].values[0] for l in nom_levels]
    emp_mat = [df_results.loc[(df_results["method"] == "Maturity-Conditional Conformal") & (df_results["confidence_level"] == l), "empirical_coverage"].values[0] for l in nom_levels]

    ax.plot([0.75, 1.0], [0.75, 1.0], "k--", label="Ideal Calibration (Diagonal)", alpha=0.7)
    ax.plot(nom_levels, emp_glob, "o-", color="#1f77b4", linewidth=2, markersize=8, label="07A Global Conformal")
    ax.plot(nom_levels, emp_mat, "s--", color="#ff7f0e", linewidth=2, markersize=8, label="07B Maturity-Conditional")

    for x, y_g, y_m in zip(nom_levels, emp_glob, emp_mat):
        ax.annotate(f"{y_g*100:.1f}%", (x, y_g), textcoords="offset points", xytext=(-15, 10), fontsize=9, color="#1f77b4", fontweight="bold")
        ax.annotate(f"{y_m*100:.1f}%", (x, y_m), textcoords="offset points", xytext=(10, -15), fontsize=9, color="#ff7f0e", fontweight="bold")

    ax.set_title("Ovulation Timing: Conformal Coverage Calibration Curve", fontsize=12, fontweight="bold")
    ax.set_xlabel("Nominal Confidence Level ($1 - \\alpha$)", fontsize=11)
    ax.set_ylabel("Empirical Coverage (Outer OOF)", fontsize=11)
    ax.set_xlim(0.76, 0.98)
    ax.set_ylim(0.76, 0.98)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left")
    plt.tight_layout()
    fig1_path = FIGURES_DIR / "ovulation_conformal_07_coverage_calibration.png"
    plt.savefig(fig1_path, dpi=300)
    plt.close()
    print(f"  [Figure 1] {fig1_path}")

    # FIGURE 2: Interval Width by Maturity Tier (90% Nominal Level)
    fig, ax = plt.subplots(figsize=(8, 5))
    tiers = ["t=1", "t=2", "t=3", "t>=4"]
    widths_glob_90 = [np.mean((intervals["global"][0.90]["upper"] - intervals["global"][0.90]["lower"])[df["maturity_tier"] == t]) for t in tiers]
    widths_mat_90 = [np.mean((intervals["maturity"][0.90]["upper"] - intervals["maturity"][0.90]["lower"])[df["maturity_tier"] == t]) for t in tiers]

    x = np.arange(len(tiers))
    width = 0.35
    rects1 = ax.bar(x - width/2, widths_glob_90, width, label="07A Global (Uniform q=5.0d)", color="#1f77b4", alpha=0.85)
    rects2 = ax.bar(x + width/2, widths_mat_90, width, label="07B Maturity-Conditional", color="#2ca02c", alpha=0.85)

    ax.set_ylabel("Mean Interval Width (Days)", fontsize=11)
    ax.set_title("90% Prediction Interval Width Across Tracking Maturity", fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{t}\n(N={np.sum(df['maturity_tier']==t)})" for t in tiers], fontsize=10)
    ax.legend()
    ax.grid(True, axis="y", alpha=0.3)

    for rect in rects1:
        h = rect.get_height()
        ax.annotate(f"{h:.2f}d", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9)
    for rect in rects2:
        h = rect.get_height()
        ax.annotate(f"{h:.2f}d", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9)

    plt.tight_layout()
    fig2_path = FIGURES_DIR / "ovulation_conformal_07_width_by_maturity.png"
    plt.savefig(fig2_path, dpi=300)
    plt.close()
    print(f"  [Figure 2] {fig2_path}")

    # FIGURE 3: Target-Bin Coverage (90% Nominal Level)
    fig, ax = plt.subplots(figsize=(8, 5))
    bins = df_bins["target_bin"].tolist()
    covs_bin = (df_bins["empirical_coverage_90"] * 100.0).tolist()
    counts_bin = df_bins["N"].tolist()

    bars = ax.bar(bins, covs_bin, color=["#3498db", "#2ecc71", "#e74c3c"], alpha=0.85, edgecolor="black")
    ax.axhline(90.0, color="black", linestyle="--", linewidth=1.5, label="Nominal Target (90%)")
    ax.set_ylabel("Empirical Coverage (%)", fontsize=11)
    ax.set_title("07A Global 90% Coverage Across EDO Timing Bins", fontsize=12, fontweight="bold")
    ax.set_ylim(60, 105)
    ax.grid(True, axis="y", alpha=0.3)

    for bar, c, n in zip(bars, covs_bin, counts_bin):
        ax.annotate(f"{c:.1f}%\n(N={n})", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()), xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=10, fontweight="bold")

    ax.legend(loc="lower left")
    plt.tight_layout()
    fig3_path = FIGURES_DIR / "ovulation_conformal_07_target_bin_coverage.png"
    plt.savefig(fig3_path, dpi=300)
    plt.close()
    print(f"  [Figure 3] {fig3_path}")

    # FIGURE 4: Prediction Interval Sample Visualizer (60 Consecutive Cycles)
    fig, ax = plt.subplots(figsize=(12, 5))
    sample_idx = slice(50, 110)
    sample_actual = actual[sample_idx]
    sample_point = pred_point[sample_idx]
    sample_low = intervals["global"][0.90]["lower"][sample_idx]
    sample_high = intervals["global"][0.90]["upper"][sample_idx]
    sample_x = np.arange(len(sample_actual))

    ax.fill_between(sample_x, sample_low, sample_high, color="#3498db", alpha=0.25, label="90% Conformal Interval (Width ~10d)")
    ax.plot(sample_x, sample_point, "b--", label="Historical Mean Point Prediction", alpha=0.8)
    ax.plot(sample_x, sample_actual, "ro", markersize=5, label="Actual EDO (Monitor LH Peak)")

    # Highlight misses
    misses = (sample_actual < sample_low) | (sample_actual > sample_high)
    if np.any(misses):
        ax.plot(sample_x[misses], sample_actual[misses], "ko", markersize=8, fillstyle="none", markeredgewidth=2, label="Interval Miss")

    ax.set_title("Illustrative Longitudinal Sequence: 90% Prediction Intervals on Outer Validation Cycles", fontsize=12, fontweight="bold")
    ax.set_xlabel("Sequential Cycle Index in Sample", fontsize=11)
    ax.set_ylabel("Day of Cycle (EDO)", fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", framealpha=0.9)
    plt.tight_layout()
    fig4_path = FIGURES_DIR / "ovulation_conformal_07_prediction_interval_sample.png"
    plt.savefig(fig4_path, dpi=300)
    plt.close()
    print(f"  [Figure 4] {fig4_path}\n")


# ──────────────────────────────────────────────────────────────────────────────
# 7. MAIN EXECUTION CONTROLLER
# ──────────────────────────────────────────────────────────────────────────────

def main():
    print("#" * 80)
    print("STARTING LUNA EXPERIMENT 07: CONFORMAL UNCERTAINTY FOR OVULATION TIMING")
    print("#" * 80)

    df_valid, p6_oof = load_and_verify_data()
    pred_point, intervals, df_folds, df_cal_log = run_ovulation_conformal_experiment(df_valid, p6_oof)
    df_results, df_tail, df_bins = evaluate_conformal_results(df_valid, pred_point, intervals, df_folds, df_cal_log)
    save_experiment_outputs(df_valid, pred_point, intervals, df_results, df_tail, df_bins, df_cal_log)
    generate_visualizations(df_valid, pred_point, intervals, df_results, df_bins)

    print("#" * 80)
    print("EXPERIMENT 07 EXECUTION COMPLETED SUCCESSFULLY")
    print("#" * 80)


if __name__ == "__main__":
    main()
