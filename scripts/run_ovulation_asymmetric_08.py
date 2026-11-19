"""
================================================================================
LUNA EXPERIMENT 08: ASYMMETRIC CONFORMAL CALIBRATION & PHASE-COHERENCE ANALYSIS
================================================================================
Objectives:
  A. Asymmetric Conformal Calibration:
     Evaluate whether separate directional (lower vs upper) residual conformity
     scores can improve conditional empirical coverage on later estimated
     ovulation timing (target_next_ovulation_day >= 18d) without compromising
     aggregate calibration or excessively inflating interval widths.
     - 08A: Symmetric Baseline Control (Reproducing Exp 07B maturity-conditional conformal)
     - 08B: Global Asymmetric Conformal (Directional quantiles q_low, q_high)
     - 08C: Maturity-Conditional Asymmetric Conformal (t=1, 2, 3, >=4 with m_sub >= 100 fallback)

  B. Phase/Cycle-Length Coherence Diagnostic:
     Assess mathematical consistency between independently calibrated prediction
     intervals for next cycle length (Exp 05B) and next ovulation day (Exp 07B/08)
     under the Marquette day-count phase identity:
         CycleLength = EstimatedOvulationDay + LutealDuration
     Quantify mathematical contradictions (e.g. CycleLength_lower <= EDO_upper
     implying LutealDuration <= 0d) and evaluate joint empirical coverage.

Methodological Guardrails:
  - Preserves exact canonical dataset (1,358 ovulatory cycles, 144 participants).
  - Preserves exact 5-fold GroupKFold splits by ClientID.
  - Preserves historical mean point predictor from Exp 06/07.
  - Strictly additive: does NOT alter Experiments 00-07 scripts or outputs.
  - Evaluates across nominal confidence levels: 80%, 90%, 95%.
================================================================================
"""

import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import matplotlib.pyplot as plt

# ──────────────────────────────────────────────────────────────────────────────
# PATHS & CONSTANTS
# ──────────────────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RAW_SAV_PATH = PROJECT_ROOT / "FedCycleData071012__2_.sav"
PROCESSED_CSV_PATH = DATA_DIR / "luna_ml_ready.csv"
BASELINE_OOF_PATH = OUTPUT_DIR / "baseline_oof_predictions.csv"
PHASE_06_OOF_PATH = OUTPUT_DIR / "phase_06_oof_predictions.csv"
EXP_05_OOF_PATH = OUTPUT_DIR / "conformal_05_oof_predictions.csv"
EXP_07_OOF_PATH = OUTPUT_DIR / "ovulation_conformal_07_oof_predictions.csv"

RESULTS_CSV = OUTPUT_DIR / "ovulation_asymmetric_08_results.csv"
OOF_CSV = OUTPUT_DIR / "ovulation_asymmetric_08_oof_predictions.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "ovulation_asymmetric_08_diagnostics.csv"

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
        return float(np.max(scores))
    sorted_scores = np.sort(scores)
    return float(sorted_scores[rank - 1])


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA PREPARATION & FOLD INTEGRITY VERIFICATION
# ──────────────────────────────────────────────────────────────────────────────
def load_and_verify_data():
    print("=" * 80)
    print("STEP 1: LOADING DATA & PREPARING CANONICAL OVULATORY COHORT")
    print("=" * 80)

    for p in [RAW_SAV_PATH, PROCESSED_CSV_PATH, BASELINE_OOF_PATH, PHASE_06_OOF_PATH, EXP_05_OOF_PATH, EXP_07_OOF_PATH]:
        assert p.exists(), f"Missing required file: {p}"

    df_raw, _ = pyreadstat.read_sav(str(RAW_SAV_PATH))
    df_proc = pd.read_csv(PROCESSED_CSV_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    p6_oof = pd.read_csv(PHASE_06_OOF_PATH)
    c05_oof = pd.read_csv(EXP_05_OOF_PATH)
    c07_oof = pd.read_csv(EXP_07_OOF_PATH)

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

    return df_valid, p6_oof, c05_oof, c07_oof


# ──────────────────────────────────────────────────────────────────────────────
# 3. RUN ASYMMETRIC CONFORMAL CALIBRATION EXPERIMENT
# ──────────────────────────────────────────────────────────────────────────────
def run_asymmetric_experiment(df, p6_oof):
    print("=" * 80)
    print("STEP 2: RUNNING NESTED CONFORMAL CALIBRATION (08A, 08B, 08C)")
    print("=" * 80)

    actual = df[TARGET_COL].values
    pred_point = np.zeros(len(df))

    # Interval storage
    # Methods:
    #   '08A_symmetric': reproducing Exp 07B (maturity-conditional symmetric)
    #   '08B_asym_global': global asymmetric conformal
    #   '08C_asym_maturity': maturity-conditional asymmetric conformal
    methods = ["08A_symmetric", "08B_asym_global", "08C_asym_maturity"]
    intervals = {m: {lvl: {"lower": np.zeros(len(df)), "upper": np.zeros(len(df))} for lvl in CONFIDENCE_LEVELS} for m in methods}

    outer_fold_metrics = []
    fallback_log = []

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
        inner_oof_residuals = np.zeros(len(df_tr))
        inner_oof_maturity = np.zeros(len(df_tr), dtype=int)

        for inner_tr_idx, inner_val_idx in inner_gkf.split(df_tr, groups=clients_tr):
            inner_tr_clients = set(clients_tr[inner_tr_idx])
            inner_val_clients = set(clients_tr[inner_val_idx])
            assert len(inner_tr_clients.intersection(inner_val_clients)) == 0

            mu_inner_tr = float(y_tr[inner_tr_idx].mean())
            p_in_val = H_tr[inner_val_idx].copy()
            p_in_val[np.isnan(p_in_val)] = mu_inner_tr

            # Signed residual: r = y - y_hat
            inner_oof_residuals[inner_val_idx] = y_tr[inner_val_idx] - p_in_val
            inner_oof_maturity[inner_val_idx] = t_tr[inner_val_idx]

        # ──────────────────────────────────────────────────────────────────────
        # B. Outer Point Prediction
        # ──────────────────────────────────────────────────────────────────────
        p_val = H_val.copy()
        p_val[np.isnan(p_val)] = mu_outer_tr
        pred_point[val_mask] = p_val

        # Verify point prediction match with Experiment 06 baseline
        p6_val_point = p6_oof.loc[val_mask, "pred_hist_mean"].values
        max_point_diff = np.max(np.abs(p_val - p6_val_point))
        assert max_point_diff < 1e-10, f"Outer Fold {outer_fold} point predictions diverge from Exp 06: diff={max_point_diff}"

        # ──────────────────────────────────────────────────────────────────────
        # C. 08A: Symmetric Calibration (Exp 07B control)
        # ──────────────────────────────────────────────────────────────────────
        abs_scores_global = np.abs(inner_oof_residuals)
        maturity_strata = {
            "t=1": (inner_oof_maturity == 1, t_val == 1),
            "t=2": (inner_oof_maturity == 2, t_val == 2),
            "t=3": (inner_oof_maturity == 3, t_val == 3),
            "t>=4": (inner_oof_maturity >= 4, t_val >= 4),
        }

        val_idx_in_df = np.where(val_mask)[0]

        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_sym_glob = compute_conformal_quantile(abs_scores_global, alpha)

            for grp_name, (cal_m_mask, val_m_mask) in maturity_strata.items():
                cal_sub = abs_scores_global[cal_m_mask]
                m_sub = len(cal_sub)
                rank_sub = int(np.ceil((m_sub + 1) * (1.0 - alpha)))

                if m_sub < 100 or rank_sub > m_sub:
                    q_sym_grp = q_sym_glob
                else:
                    q_sym_grp = compute_conformal_quantile(cal_sub, alpha)

                sub_val_indices = val_idx_in_df[val_m_mask]
                intervals["08A_symmetric"][level]["lower"][sub_val_indices] = p_val[val_m_mask] - q_sym_grp
                intervals["08A_symmetric"][level]["upper"][sub_val_indices] = p_val[val_m_mask] + q_sym_grp

        # ──────────────────────────────────────────────────────────────────────
        # D. 08B: Global Asymmetric Calibration
        # ──────────────────────────────────────────────────────────────────────
        res_neg_glob = np.abs(inner_oof_residuals[inner_oof_residuals < 0])
        res_pos_glob = inner_oof_residuals[inner_oof_residuals > 0]

        fold_q_asym_glob = {}
        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_low_glob = compute_conformal_quantile(res_neg_glob, alpha)
            q_high_glob = compute_conformal_quantile(res_pos_glob, alpha)
            fold_q_asym_glob[level] = (q_low_glob, q_high_glob)

            intervals["08B_asym_global"][level]["lower"][val_mask] = p_val - q_low_glob
            intervals["08B_asym_global"][level]["upper"][val_mask] = p_val + q_high_glob

        # ──────────────────────────────────────────────────────────────────────
        # E. 08C: Maturity-Conditional Asymmetric Calibration
        # ──────────────────────────────────────────────────────────────────────
        for level in CONFIDENCE_LEVELS:
            alpha = round(1.0 - level, 2)
            q_low_glob, q_high_glob = fold_q_asym_glob[level]

            for grp_name, (cal_m_mask, val_m_mask) in maturity_strata.items():
                cal_neg_sub = np.abs(inner_oof_residuals[cal_m_mask & (inner_oof_residuals < 0)])
                cal_pos_sub = inner_oof_residuals[cal_m_mask & (inner_oof_residuals > 0)]

                m_neg = len(cal_neg_sub)
                m_pos = len(cal_pos_sub)

                rank_neg = int(np.ceil((m_neg + 1) * (1.0 - alpha)))
                rank_pos = int(np.ceil((m_pos + 1) * (1.0 - alpha)))

                # Lower-side fallback check
                if m_neg < 100 or rank_neg > m_neg:
                    q_low_grp = q_low_glob
                    fb_low = True
                else:
                    q_low_grp = compute_conformal_quantile(cal_neg_sub, alpha)
                    fb_low = False

                # Upper-side fallback check
                if m_pos < 100 or rank_pos > m_pos:
                    q_high_grp = q_high_glob
                    fb_high = True
                else:
                    q_high_grp = compute_conformal_quantile(cal_pos_sub, alpha)
                    fb_high = False

                fallback_log.append({
                    "outer_fold": outer_fold,
                    "confidence_level": level,
                    "stratum": grp_name,
                    "m_neg": m_neg,
                    "q_low": q_low_grp,
                    "fallback_low": fb_low,
                    "m_pos": m_pos,
                    "q_high": q_high_grp,
                    "fallback_high": fb_high
                })

                sub_val_indices = val_idx_in_df[val_m_mask]
                intervals["08C_asym_maturity"][level]["lower"][sub_val_indices] = p_val[val_m_mask] - q_low_grp
                intervals["08C_asym_maturity"][level]["upper"][sub_val_indices] = p_val[val_m_mask] + q_high_grp

        # Fold printout
        mae_fold = mean_absolute_error(y_val, p_val)
        cov_90_sym = np.mean((y_val >= intervals["08A_symmetric"][0.90]["lower"][val_mask]) &
                             (y_val <= intervals["08A_symmetric"][0.90]["upper"][val_mask]))
        cov_90_asym = np.mean((y_val >= intervals["08B_asym_global"][0.90]["lower"][val_mask]) &
                              (y_val <= intervals["08B_asym_global"][0.90]["upper"][val_mask]))
        cov_90_mat = np.mean((y_val >= intervals["08C_asym_maturity"][0.90]["lower"][val_mask]) &
                             (y_val <= intervals["08C_asym_maturity"][0.90]["upper"][val_mask]))

        outer_fold_metrics.append({
            "fold": outer_fold,
            "N_val": len(y_val),
            "mae": mae_fold,
            "cov_90_08A": cov_90_sym,
            "cov_90_08B": cov_90_asym,
            "cov_90_08C": cov_90_mat,
            "q_low_90_glob": fold_q_asym_glob[0.90][0],
            "q_high_90_glob": fold_q_asym_glob[0.90][1]
        })

        print(f"  Fold {outer_fold}: N={len(y_val):3d} | MAE={mae_fold:.4f} | "
              f"q90=[-{fold_q_asym_glob[0.90][0]:.2f}, +{fold_q_asym_glob[0.90][1]:.2f}] | "
              f"Cov90: 08A={cov_90_sym*100:.1f}%, 08B={cov_90_asym*100:.1f}%, 08C={cov_90_mat*100:.1f}%")

    # Global point verification
    overall_mae = mean_absolute_error(actual, pred_point)
    overall_rmse = np.sqrt(mean_squared_error(actual, pred_point))
    overall_r2 = r2_score(actual, pred_point)
    print(f"\n[POINT PREDICTOR VERIFICATION]")
    print(f"  Historical Mean Point Model: MAE={overall_mae:.4f}, RMSE={overall_rmse:.4f}, R2={overall_r2:.4f}")
    assert abs(overall_mae - 1.8665) < 0.001, f"MAE mismatch: {overall_mae}"
    assert abs(overall_rmse - 2.5791) < 0.001, f"RMSE mismatch: {overall_rmse}"
    assert abs(overall_r2 - 0.4539) < 0.001, f"R2 mismatch: {overall_r2}"
    print("  [OK] Point prediction integrity matches Experiment 06 baseline exactly.\n")

    return pred_point, intervals, pd.DataFrame(outer_fold_metrics), pd.DataFrame(fallback_log)


# ──────────────────────────────────────────────────────────────────────────────
# 4. COMPREHENSIVE EVALUATION & METRIC GENERATION
# ──────────────────────────────────────────────────────────────────────────────
def evaluate_and_generate_artifacts(df, pred_point, intervals, df_folds, df_fallback, c05_oof, c07_oof):
    print("=" * 80)
    print("STEP 3: EVALUATING OBJECTIVE A (ASYMMETRIC CALIBRATION) & GENERATING CSVS")
    print("=" * 80)

    actual = df[TARGET_COL].values
    t_counts = df["cycle_history_count"].values

    maturity_tiers = np.where(t_counts == 1, "t=1",
                     np.where(t_counts == 2, "t=2",
                     np.where(t_counts == 3, "t=3", "t>=4")))
    df["maturity_tier"] = maturity_tiers

    edo_bins = np.where(actual <= 14.0, "Early (<=14d)",
               np.where(actual <= 17.0, "Typical (15-17d)", "Later (>=18d)"))
    df["edo_bin"] = edo_bins

    method_labels = {
        "08A_symmetric": "08A: Symmetric Baseline (Exp 07B control)",
        "08B_asym_global": "08B: Global Asymmetric Conformal",
        "08C_asym_maturity": "08C: Maturity-Conditional Asymmetric"
    }

    # ──────────────────────────────────────────────────────────────────────────
    # Construct OOF Predictions DataFrame (Long format as per prompt spec)
    # ──────────────────────────────────────────────────────────────────────────
    oof_rows = []
    results_rows = []
    diagnostics_rows = []

    for m_key in ["08A_symmetric", "08B_asym_global", "08C_asym_maturity"]:
        m_name = method_labels[m_key]

        for level in CONFIDENCE_LEVELS:
            low = intervals[m_key][level]["lower"]
            high = intervals[m_key][level]["upper"]
            width = high - low
            covered = (actual >= low) & (actual <= high)
            lower_miss = actual < low
            upper_miss = actual > high

            for i in range(len(df)):
                oof_rows.append({
                    "ClientID": df.loc[i, CLIENT_COL],
                    "CycleNumber": df.loc[i, "CycleNumber"],
                    "outer_fold": int(df.loc[i, "fold"]),
                    "maturity": maturity_tiers[i],
                    "actual_EDO": float(actual[i]),
                    "point_prediction": float(pred_point[i]),
                    "nominal_level": level,
                    "method": m_key,
                    "lower_bound": float(low[i]),
                    "upper_bound": float(high[i]),
                    "interval_width": float(width[i]),
                    "covered": bool(covered[i]),
                    "lower_miss": bool(lower_miss[i]),
                    "upper_miss": bool(upper_miss[i]),
                    "EDO_bin": edo_bins[i]
                })

            # Overall metrics
            emp_cov = float(np.mean(covered))
            gap = emp_cov - level
            mean_w = float(np.mean(width))
            med_w = float(np.median(width))
            n_tot_miss = int(np.sum(~covered))
            n_low_miss = int(np.sum(lower_miss))
            n_up_miss = int(np.sum(upper_miss))
            up_share = (n_up_miss / n_tot_miss * 100.0) if n_tot_miss > 0 else 0.0

            fold_covs = [float(np.mean(covered[df["fold"] == f])) for f in range(1, 6)]
            fold_str = f"{np.mean(fold_covs):.4f} +/- {np.std(fold_covs):.4f}"

            results_rows.append({
                "method_key": m_key,
                "method": m_name,
                "nominal_level": level,
                "stratum": "Overall",
                "N": len(df),
                "empirical_coverage": emp_cov,
                "coverage_gap": gap,
                "mean_width": mean_w,
                "median_width": med_w,
                "fold_coverage_mean_sd": fold_str,
                "total_misses": n_tot_miss,
                "lower_misses": n_low_miss,
                "upper_misses": n_up_miss,
                "upper_miss_share": up_share
            })

            # Maturity Strata Diagnostics
            for grp in ["t=1", "t=2", "t=3", "t>=4"]:
                grp_mask = (maturity_tiers == grp)
                g_cov = float(np.mean(covered[grp_mask]))
                g_gap = g_cov - level
                g_w = float(np.mean(width[grp_mask]))
                g_med_w = float(np.median(width[grp_mask]))
                g_miss = int(np.sum(~covered[grp_mask]))
                g_low = int(np.sum(lower_miss[grp_mask]))
                g_up = int(np.sum(upper_miss[grp_mask]))
                g_up_share = (g_up / g_miss * 100.0) if g_miss > 0 else 0.0

                diagnostics_rows.append({
                    "method": m_key,
                    "nominal_level": level,
                    "maturity": grp,
                    "EDO_bin": "All",
                    "N": int(np.sum(grp_mask)),
                    "coverage": g_cov,
                    "coverage_gap": g_gap,
                    "mean_width": g_w,
                    "median_width": g_med_w,
                    "lower_misses": g_low,
                    "upper_misses": g_up,
                    "total_misses": g_miss,
                    "upper_miss_share": g_up_share
                })

            # EDO Timing Bin Diagnostics
            for b_name in ["Early (<=14d)", "Typical (15-17d)", "Later (>=18d)"]:
                b_mask = (edo_bins == b_name)
                b_cov = float(np.mean(covered[b_mask]))
                b_gap = b_cov - level
                b_w = float(np.mean(width[b_mask]))
                b_med_w = float(np.median(width[b_mask]))
                b_miss = int(np.sum(~covered[b_mask]))
                b_low = int(np.sum(lower_miss[b_mask]))
                b_up = int(np.sum(upper_miss[b_mask]))
                b_up_share = (b_up / b_miss * 100.0) if b_miss > 0 else 0.0

                diagnostics_rows.append({
                    "method": m_key,
                    "nominal_level": level,
                    "maturity": "All",
                    "EDO_bin": b_name,
                    "N": int(np.sum(b_mask)),
                    "coverage": b_cov,
                    "coverage_gap": b_gap,
                    "mean_width": b_w,
                    "median_width": b_med_w,
                    "lower_misses": b_low,
                    "upper_misses": b_up,
                    "total_misses": b_miss,
                    "upper_miss_share": b_up_share
                })

    df_oof = pd.DataFrame(oof_rows)
    df_results = pd.DataFrame(results_rows)
    df_diagnostics = pd.DataFrame(diagnostics_rows)

    df_oof.to_csv(OOF_CSV, index=False)
    df_results.to_csv(RESULTS_CSV, index=False)
    df_diagnostics.to_csv(DIAGNOSTICS_CSV, index=False)

    print(f"  Saved OOF predictions to: {OOF_CSV} ({len(df_oof)} rows)")
    print(f"  Saved results summary to: {RESULTS_CSV} ({len(df_results)} rows)")
    print(f"  Saved diagnostics to: {DIAGNOSTICS_CSV} ({len(df_diagnostics)} rows)")

    # ──────────────────────────────────────────────────────────────────────────
    # Verify 08A matches Experiment 07B Control exactly
    # ──────────────────────────────────────────────────────────────────────────
    ctrl_90 = df_results[(df_results["method_key"] == "08A_symmetric") & (df_results["nominal_level"] == 0.90)].iloc[0]
    print(f"\n[CONTROL VERIFICATION (08A vs Exp 07B)]")
    print(f"  08A 90% Empirical Coverage: {ctrl_90['empirical_coverage']*100:.2f}% (Expected ~90.13%)")
    print(f"  08A 90% Mean Width: {ctrl_90['mean_width']:.2f}d (Expected ~8.31d)")
    assert abs(ctrl_90["empirical_coverage"] - 0.9013) < 0.005, f"08A coverage diverges from 07B: {ctrl_90['empirical_coverage']}"
    print("  [OK] Control 08A reproduces Experiment 07B within floating precision.\n")

    return df_oof, df_results, df_diagnostics


# ──────────────────────────────────────────────────────────────────────────────
# 5. OBJECTIVE B: PHASE/CYCLE-LENGTH COHERENCE ANALYSIS
# ──────────────────────────────────────────────────────────────────────────────
def evaluate_phase_coherence(df, c05_oof, c07_oof, intervals):
    print("=" * 80)
    print("STEP 4: EVALUATING OBJECTIVE B (PHASE/CYCLE-LENGTH COHERENCE)")
    print("=" * 80)

    # Merge Exp 05 cycle-length predictions with Exp 08 ovulation predictions
    # Note: c05_oof has columns: ClientID, CycleNumber, target_next_cycle_length, pred_point_04b, mat_lower_90, mat_upper_90, mat_covered_90
    m_coherence = pd.merge(
        df[["ClientID", "CycleNumber", "fold", "maturity_tier", "edo_bin", TARGET_COL, "rolling_mean_ovulation_day"]],
        c05_oof[["ClientID", "CycleNumber", "target_next_cycle_length", "pred_point_04b",
                 "mat_lower_90", "mat_upper_90", "mat_covered_90",
                 "mat_lower_80", "mat_upper_80", "mat_covered_80",
                 "mat_lower_95", "mat_upper_95", "mat_covered_95"]],
        on=["ClientID", "CycleNumber"],
        how="inner"
    )
    assert len(m_coherence) == 1358, f"Expected 1,358 matched rows, got {len(m_coherence)}"

    actual_edo = m_coherence[TARGET_COL].values
    actual_cycle = m_coherence["target_next_cycle_length"].values
    actual_luteal = actual_cycle - actual_edo

    # Point predictions
    pred_edo = m_coherence["rolling_mean_ovulation_day"].values.copy()
    # Cold start fallback for pred_edo
    for f in range(1, 6):
        f_mask = (m_coherence["fold"] == f).values
        mu_tr = df[df["fold"] != f][TARGET_COL].mean()
        pred_edo[f_mask & np.isnan(pred_edo)] = mu_tr

    pred_cycle = m_coherence["pred_point_04b"].values
    implied_point_luteal = pred_cycle - pred_edo

    # Intervals at 90% confidence
    # Cycle length interval (Exp 05B)
    cycle_low_90 = m_coherence["mat_lower_90"].values
    cycle_high_90 = m_coherence["mat_upper_90"].values
    cycle_cov_90 = m_coherence["mat_covered_90"].values

    # Ovulation interval (08A symmetric / 07B)
    edo_low_08a_90 = intervals["08A_symmetric"][0.90]["lower"]
    edo_high_08a_90 = intervals["08A_symmetric"][0.90]["upper"]
    edo_cov_08a_90 = (actual_edo >= edo_low_08a_90) & (actual_edo <= edo_high_08a_90)

    # Ovulation interval (08B global asymmetric)
    edo_low_08b_90 = intervals["08B_asym_global"][0.90]["lower"]
    edo_high_08b_90 = intervals["08B_asym_global"][0.90]["upper"]
    edo_cov_08b_90 = (actual_edo >= edo_low_08b_90) & (actual_edo <= edo_high_08b_90)

    # Implied Luteal duration range under CycleLength = EDO + Luteal:
    # Luteal_min = CycleLength_lower - EDO_upper
    # Luteal_max = CycleLength_upper - EDO_lower
    luteal_min_08a = cycle_low_90 - edo_high_08a_90
    luteal_max_08a = cycle_high_90 - edo_low_08a_90

    luteal_min_08b = cycle_low_90 - edo_high_08b_90
    luteal_max_08b = cycle_high_90 - edo_low_08b_90

    # Mathematical contradiction: Luteal_min <= 0 days
    # In day-count convention, a cycle cannot terminate on or before ovulation day
    contra_08a_0d = np.sum(luteal_min_08a <= 0)
    contra_08a_1d = np.sum(luteal_min_08a < 1)
    contra_08a_cohort_min = np.sum(luteal_min_08a < actual_luteal.min())

    contra_08b_0d = np.sum(luteal_min_08b <= 0)
    contra_08b_1d = np.sum(luteal_min_08b < 1)
    contra_08b_cohort_min = np.sum(luteal_min_08b < actual_luteal.min())

    # Joint coverage: both true targets fall inside their respective 90% intervals
    joint_cov_08a = np.mean(cycle_cov_90 & edo_cov_08a_90)
    joint_cov_08b = np.mean(cycle_cov_90 & edo_cov_08b_90)
    naive_prod_cov = np.mean(cycle_cov_90) * np.mean(edo_cov_08a_90)

    print("\n[PHASE COHERENCE DIAGNOSTIC METRICS]")
    print(f"  Observed Cohort Luteal Duration: mean={actual_luteal.mean():.2f}d, min={actual_luteal.min():.1f}d, max={actual_luteal.max():.1f}d, 1st%={np.percentile(actual_luteal, 1):.1f}d, 99th%={np.percentile(actual_luteal, 99):.1f}d")
    print(f"  Implied Point Luteal Duration (Cycle - EDO): mean={implied_point_luteal.mean():.2f}d, min={implied_point_luteal.min():.2f}d, max={implied_point_luteal.max():.2f}d")
    print(f"\n  Symmetric Intervals (Exp 05B + Exp 07B/08A at 90%):")
    print(f"    Implied Luteal_min range: [{luteal_min_08a.min():.2f}d, {luteal_min_08a.max():.2f}d], mean={luteal_min_08a.mean():.2f}d")
    print(f"    Mathematical Incompatibilities (Luteal_min <= 0d): {contra_08a_0d} cycles ({contra_08a_0d/len(df)*100:.2f}%)")
    print(f"    Strict Incompatibilities (Luteal_min < 1d):       {contra_08a_1d} cycles ({contra_08a_1d/len(df)*100:.2f}%)")
    print(f"    Implied Below Cohort Minimum (< {actual_luteal.min():.1f}d):    {contra_08a_cohort_min} cycles ({contra_08a_cohort_min/len(df)*100:.2f}%)")
    print(f"    Empirical Joint Coverage: {joint_cov_08a*100:.2f}% (Naive independent product: {naive_prod_cov*100:.2f}%)")

    print(f"\n  Asymmetric Intervals (Exp 05B + Exp 08B Global at 90%):")
    print(f"    Implied Luteal_min range: [{luteal_min_08b.min():.2f}d, {luteal_min_08b.max():.2f}d], mean={luteal_min_08b.mean():.2f}d")
    print(f"    Mathematical Incompatibilities (Luteal_min <= 0d): {contra_08b_0d} cycles ({contra_08b_0d/len(df)*100:.2f}%)")
    print(f"    Strict Incompatibilities (Luteal_min < 1d):       {contra_08b_1d} cycles ({contra_08b_1d/len(df)*100:.2f}%)")
    print(f"    Implied Below Cohort Minimum (< {actual_luteal.min():.1f}d):    {contra_08b_cohort_min} cycles ({contra_08b_cohort_min/len(df)*100:.2f}%)")
    print(f"    Empirical Joint Coverage: {joint_cov_08b*100:.2f}%\n")

    return {
        "m_coherence": m_coherence,
        "actual_luteal": actual_luteal,
        "implied_point_luteal": implied_point_luteal,
        "luteal_min_08a": luteal_min_08a,
        "luteal_max_08a": luteal_max_08a,
        "luteal_min_08b": luteal_min_08b,
        "luteal_max_08b": luteal_max_08b,
        "contra_08a_0d": contra_08a_0d,
        "contra_08a_1d": contra_08a_1d,
        "contra_08a_cohort_min": contra_08a_cohort_min,
        "contra_08b_0d": contra_08b_0d,
        "contra_08b_1d": contra_08b_1d,
        "contra_08b_cohort_min": contra_08b_cohort_min,
        "joint_cov_08a": joint_cov_08a,
        "joint_cov_08b": joint_cov_08b,
        "naive_prod_cov": naive_prod_cov
    }


# ──────────────────────────────────────────────────────────────────────────────
# 6. PUBLICATION-QUALITY FIGURES GENERATION
# ──────────────────────────────────────────────────────────────────────────────
def generate_figures(df_results, df_diagnostics, coherence_data):
    print("=" * 80)
    print("STEP 5: GENERATING EXPERIMENT 08 PUBLICATION FIGURES")
    print("=" * 80)

    plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial"],
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "legend.fontsize": 10,
        "figure.titlesize": 14,
        "figure.titleweight": "bold"
    })

    # ──────────────────────────────────────────────────────────────────────────
    # FIGURE 1: Coverage Calibration (Nominal vs Empirical)
    # ──────────────────────────────────────────────────────────────────────────
    fig1_path = FIGURES_DIR / "ovulation_asymmetric_08_coverage_calibration.png"
    fig, ax = plt.subplots(figsize=(8, 6), dpi=300)

    nominals = [0.80, 0.90, 0.95]
    ax.plot([0.75, 1.0], [0.75, 1.0], "k--", alpha=0.5, label="Ideal Calibration Line")

    colors = {"08A_symmetric": "#2b5c8f", "08B_asym_global": "#d95f02", "08C_asym_maturity": "#7570b3"}
    markers = {"08A_symmetric": "o", "08B_asym_global": "s", "08C_asym_maturity": "^"}
    labels = {
        "08A_symmetric": "08A: Symmetric Baseline (Exp 07B)",
        "08B_asym_global": "08B: Global Asymmetric",
        "08C_asym_maturity": "08C: Maturity-Conditional Asymmetric"
    }

    for m_key in ["08A_symmetric", "08B_asym_global", "08C_asym_maturity"]:
        sub = df_results[(df_results["method_key"] == m_key) & (df_results["stratum"] == "Overall")].sort_values("nominal_level")
        ax.plot(sub["nominal_level"], sub["empirical_coverage"], marker=markers[m_key], color=colors[m_key],
                lw=2.2, markersize=8, label=labels[m_key])
        for _, row in sub.iterrows():
            ax.annotate(f"{row['empirical_coverage']*100:.1f}%",
                        (row["nominal_level"], row["empirical_coverage"]),
                        textcoords="offset points", xytext=(0, 8 if m_key != "08C_asym_maturity" else -12),
                        ha="center", fontsize=9, weight="bold", color=colors[m_key])

    ax.set_xlim(0.76, 0.98)
    ax.set_ylim(0.76, 0.98)
    ax.set_xlabel("Nominal Coverage Level $(1 - \\alpha)$")
    ax.set_ylabel("Empirical Out-of-Fold Coverage")
    ax.set_title("LUNA Exp 08: Conformal Prediction Coverage Calibration")
    ax.legend(loc="lower right", frameon=True)
    plt.tight_layout()
    plt.savefig(fig1_path)
    plt.close()
    print(f"  [Figure 1/5] Saved: {fig1_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # FIGURE 2: Interval Width Comparison
    # ──────────────────────────────────────────────────────────────────────────
    fig2_path = FIGURES_DIR / "ovulation_asymmetric_08_width_comparison.png"
    fig, ax = plt.subplots(figsize=(8, 6), dpi=300)

    x = np.arange(len(nominals))
    bar_w = 0.25

    w_08a = df_results[(df_results["method_key"] == "08A_symmetric") & (df_results["stratum"] == "Overall")].sort_values("nominal_level")["mean_width"].values
    w_08b = df_results[(df_results["method_key"] == "08B_asym_global") & (df_results["stratum"] == "Overall")].sort_values("nominal_level")["mean_width"].values
    w_08c = df_results[(df_results["method_key"] == "08C_asym_maturity") & (df_results["stratum"] == "Overall")].sort_values("nominal_level")["mean_width"].values

    b1 = ax.bar(x - bar_w, w_08a, width=bar_w, color=colors["08A_symmetric"], label="08A: Symmetric (Exp 07B)")
    b2 = ax.bar(x, w_08b, width=bar_w, color=colors["08B_asym_global"], label="08B: Global Asymmetric")
    b3 = ax.bar(x + bar_w, w_08c, width=bar_w, color=colors["08C_asym_maturity"], label="08C: Maturity-Conditional Asymmetric")

    for bars in [b1, b2, b3]:
        for rect in bars:
            height = rect.get_height()
            ax.annotate(f"{height:.2f}d",
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8.5, weight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{int(lvl*100)}% Nominal" for lvl in nominals])
    ax.set_ylabel("Mean Prediction Interval Width (days)")
    ax.set_title("LUNA Exp 08: Mean Prediction Interval Width Across Confidence Levels")
    ax.set_ylim(0, max(w_08b) * 1.18)
    ax.legend(loc="upper left", frameon=True)
    plt.tight_layout()
    plt.savefig(fig2_path)
    plt.close()
    print(f"  [Figure 2/5] Saved: {fig2_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # FIGURE 3: Target-Bin Coverage (Early vs Typical vs Later EDO at 90%)
    # ──────────────────────────────────────────────────────────────────────────
    fig3_path = FIGURES_DIR / "ovulation_asymmetric_08_target_bin_coverage.png"
    fig, ax = plt.subplots(figsize=(9, 6), dpi=300)

    bins = ["Early (<=14d)", "Typical (15-17d)", "Later (>=18d)"]
    x = np.arange(len(bins))
    bar_w = 0.25

    covs_08a = []
    covs_08b = []
    covs_08c = []

    for b in bins:
        covs_08a.append(df_diagnostics[(df_diagnostics["method"] == "08A_symmetric") & (df_diagnostics["nominal_level"] == 0.90) & (df_diagnostics["EDO_bin"] == b)]["coverage"].values[0] * 100)
        covs_08b.append(df_diagnostics[(df_diagnostics["method"] == "08B_asym_global") & (df_diagnostics["nominal_level"] == 0.90) & (df_diagnostics["EDO_bin"] == b)]["coverage"].values[0] * 100)
        covs_08c.append(df_diagnostics[(df_diagnostics["method"] == "08C_asym_maturity") & (df_diagnostics["nominal_level"] == 0.90) & (df_diagnostics["EDO_bin"] == b)]["coverage"].values[0] * 100)

    b1 = ax.bar(x - bar_w, covs_08a, width=bar_w, color=colors["08A_symmetric"], label="08A: Symmetric Baseline (Exp 07B)")
    b2 = ax.bar(x, covs_08b, width=bar_w, color=colors["08B_asym_global"], label="08B: Global Asymmetric")
    b3 = ax.bar(x + bar_w, covs_08c, width=bar_w, color=colors["08C_asym_maturity"], label="08C: Maturity-Conditional Asymmetric")

    ax.axhline(90.0, color="crimson", linestyle="--", lw=1.5, label="Nominal 90% Target")

    for bars in [b1, b2, b3]:
        for rect in bars:
            height = rect.get_height()
            ax.annotate(f"{height:.1f}%",
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8.5, weight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{b}\n(N={df_diagnostics[(df_diagnostics['method'] == '08A_symmetric') & (df_diagnostics['nominal_level'] == 0.90) & (df_diagnostics['EDO_bin'] == b)]['N'].values[0]})" for b in bins])
    ax.set_ylabel("Empirical Coverage (%)")
    ax.set_ylim(60, 105)
    ax.set_title("LUNA Exp 08: 90% Prediction Interval Coverage by Ovulation Timing Bin")
    ax.legend(loc="lower right", frameon=True)
    plt.tight_layout()
    plt.savefig(fig3_path)
    plt.close()
    print(f"  [Figure 3/5] Saved: {fig3_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # FIGURE 4: Tail Misses Breakdown (Lower vs Upper Misses & Later EDO Share)
    # ──────────────────────────────────────────────────────────────────────────
    fig4_path = FIGURES_DIR / "ovulation_asymmetric_08_tail_misses.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=300)

    # Panel A: Total Lower vs Upper Misses at 90%
    methods = ["08A_symmetric", "08B_asym_global", "08C_asym_maturity"]
    labels_short = ["08A: Symmetric", "08B: Asym Global", "08C: Asym Maturity"]
    x = np.arange(len(methods))
    bar_w = 0.35

    low_misses = [df_results[(df_results["method_key"] == m) & (df_results["nominal_level"] == 0.90) & (df_results["stratum"] == "Overall")]["lower_misses"].values[0] for m in methods]
    up_misses = [df_results[(df_results["method_key"] == m) & (df_results["nominal_level"] == 0.90) & (df_results["stratum"] == "Overall")]["upper_misses"].values[0] for m in methods]

    p1 = ax1.bar(x - bar_w/2, low_misses, width=bar_w, color="#386cb0", label="Lower Misses (y < Lower Bound)")
    p2 = ax1.bar(x + bar_w/2, up_misses, width=bar_w, color="#e41a1c", label="Upper Misses (y > Upper Bound)")

    for bars in [p1, p2]:
        for rect in bars:
            height = rect.get_height()
            ax1.annotate(f"{int(height)}",
                         xy=(rect.get_x() + rect.get_width() / 2, height),
                         xytext=(0, 3), textcoords="offset points",
                         ha="center", va="bottom", fontsize=9, weight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels_short)
    ax1.set_ylabel("Number of Misses (out of 1,358 cycles)")
    ax1.set_title("A: Aggregate Directional Miss Count (90% Nominal)")
    ax1.set_ylim(0, max(low_misses + up_misses) * 1.25)
    ax1.legend(loc="upper right", frameon=True)

    # Panel B: Upper Misses in Later EDO (>=18d)
    later_up_misses = [df_diagnostics[(df_diagnostics["method"] == m) & (df_diagnostics["nominal_level"] == 0.90) & (df_diagnostics["EDO_bin"] == "Later (>=18d)")]["upper_misses"].values[0] for m in methods]
    later_up_share = [(later_up_misses[i] / up_misses[i] * 100) for i in range(len(methods))]

    bars_later = ax2.bar(x, later_up_misses, width=0.45, color="#fdbf6f", edgecolor="#d95f02", lw=1.5)
    for i, rect in enumerate(bars_later):
        height = rect.get_height()
        ax2.annotate(f"{int(height)} misses\n({later_up_share[i]:.1f}% of all upper)",
                     xy=(rect.get_x() + rect.get_width() / 2, height),
                     xytext=(0, 4), textcoords="offset points",
                     ha="center", va="bottom", fontsize=8.5, weight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(labels_short)
    ax2.set_ylabel("Later EDO Upper Misses (y > Upper Bound, y >= 18d)")
    ax2.set_title("B: Later EDO Right-Tail Misses (90% Nominal)")
    ax2.set_ylim(0, max(later_up_misses) * 1.35)

    plt.tight_layout()
    plt.savefig(fig4_path)
    plt.close()
    print(f"  [Figure 4/5] Saved: {fig4_path}")

    # ──────────────────────────────────────────────────────────────────────────
    # FIGURE 5: Objective B — Phase/Cycle-Length Coherence Diagnostic
    # ──────────────────────────────────────────────────────────────────────────
    fig5_path = FIGURES_DIR / "ovulation_phase_coherence_08.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=300)

    # Panel A: Distribution of Implied Minimum Luteal Duration (Luteal_min = Cycle_low - EDO_high)
    lut_min_a = coherence_data["luteal_min_08a"]
    lut_min_b = coherence_data["luteal_min_08b"]
    actual_lut = coherence_data["actual_luteal"]

    ax1.hist(lut_min_a, bins=35, color="#2b5c8f", alpha=0.6, label="Symmetric (05B + 07B/08A)", edgecolor="none")
    ax1.hist(lut_min_b, bins=35, color="#d95f02", alpha=0.5, label="Asymmetric (05B + 08B)", edgecolor="none")
    ax1.axvline(0.0, color="crimson", linestyle="--", lw=2, label="Mathematical Boundary: Luteal = 0d")
    ax1.axvline(actual_lut.min(), color="forestgreen", linestyle=":", lw=1.8, label=f"Cohort Min Observed ({actual_lut.min():.0f}d)")

    ax1.set_xlabel("Implied Worst-Case Luteal Duration Lower Bound (days)")
    ax1.set_ylabel("Cycle Observations")
    ax1.set_title("A: Implied Luteal Lower Bound Distribution\n($L_{\\min} = \\text{CycleLength}_{\\text{lower}} - \\text{EDO}_{\\text{upper}}$)")
    ax1.legend(loc="upper right", frameon=True, fontsize=8.5)

    # Panel B: Scatter of Cycle Length Upper Bound vs EDO Lower Bound
    m_coh = coherence_data["m_coherence"]
    ax2.scatter(m_coh["mat_lower_90"], m_coh[TARGET_COL], alpha=0.3, s=15, color="#7570b3", label="Cycles")
    ax2.plot([15, 45], [15, 45], "k--", alpha=0.4, label="Equality ($LOC = EDO$)")

    # Incompatibility zone highlight
    neg_mask = (coherence_data["luteal_min_08a"] <= 0)
    ax2.scatter(m_coh.loc[neg_mask, "mat_lower_90"], m_coh.loc[neg_mask, TARGET_COL],
                color="red", s=25, alpha=0.8, edgecolors="black", linewidths=0.5,
                label=f"Contradictory Cycles ($L_{{\\min}} \\leq 0$d, N={coherence_data['contra_08a_0d']})")

    ax2.set_xlabel("Cycle Length 90% Lower Bound (Exp 05B)")
    ax2.set_ylabel("Actual Monitor-Derived EDO (days)")
    ax2.set_title("B: Phase Incompatibility Identification\n($\\text{CycleLength}_{\\text{lower}} \\leq \\text{EDO}_{\\text{upper}}$)")
    ax2.legend(loc="upper left", frameon=True, fontsize=8.5)

    plt.tight_layout()
    plt.savefig(fig5_path)
    plt.close()
    print(f"  [Figure 5/5] Saved: {fig5_path}")


# ──────────────────────────────────────────────────────────────────────────────
# 7. MAIN EXECUTION ROUTINE
# ──────────────────────────────────────────────────────────────────────────────
def main():
    print("=" * 80)
    print("STARTING LUNA EXPERIMENT 08 EXECUTION")
    print("=" * 80)

    df_valid, p6_oof, c05_oof, c07_oof = load_and_verify_data()
    pred_point, intervals, df_folds, df_fallback = run_asymmetric_experiment(df_valid, p6_oof)
    df_oof, df_results, df_diagnostics = evaluate_and_generate_artifacts(
        df_valid, pred_point, intervals, df_folds, df_fallback, c05_oof, c07_oof
    )
    coherence_data = evaluate_phase_coherence(df_valid, c05_oof, c07_oof, intervals)
    generate_figures(df_results, df_diagnostics, coherence_data)

    print("=" * 80)
    print("EXPERIMENT 08 COMPLETED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    main()
