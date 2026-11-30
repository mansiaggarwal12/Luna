"""
LUNA Experiment 10: Calibration Stress Testing and Error Stratification
======================================================================

This script performs comprehensive stress testing and error stratification on the
frozen prediction outputs of Experiments 04B–09:
    - Usable Matched Cohort: 1,358 ovulatory cycles across 144 unique participants
    - Cycle Point Predictor: Experiment 04B-A Parametric History-Adaptive Shrinkage
    - EDO Point Predictor: Experiment 06 Participant Historical Mean
    - Uncertainty Architectures:
        * Cycle: Exp 05B Maturity-Conditional Conformal
        * EDO: Exp 07B Maturity-Conditional Conformal
        * Joint: Exp 09B Max-Normalized Joint Conformal Region
        * Constrained Joint: Exp 09C Coherence-Constrained Modification

Analyses Implemented:
    - 10A: Point-Prediction Error Stratification (Cycle Length)
    - 10B: Point-Prediction Error Stratification (EDO)
    - 10C: Calibration Stress Testing across 80%, 90%, and 95% levels
    - 10D: Coverage vs. Interval Width & Region Area Analysis (Quartiles & Correlation)
    - 10E: Joint-Region Stress Testing (Simultaneous Coverage, Area, & Phase Coherence)
    - 10F: Error Directionality Analysis (Over- vs. Under-Prediction Rates)
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import pearsonr, spearmanr

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXP_09_OOF_PATH = PROJECT_ROOT / "experiments" / "joint_conformal_phase_09_oof_predictions.csv"

OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RESULTS_CSV = OUTPUT_DIR / "calibration_stress_10_results.csv"
STRATIFICATION_CSV = OUTPUT_DIR / "calibration_stress_10_stratification.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "calibration_stress_10_diagnostics.csv"

FIG_CYCLE_MAE_MAT = FIGURES_DIR / "calibration_stress_10_cycle_mae_maturity.png"
FIG_EDO_MAE_MAT = FIGURES_DIR / "calibration_stress_10_edo_mae_maturity.png"
FIG_COV_SUBGROUP = FIGURES_DIR / "calibration_stress_10_coverage_subgroups.png"
FIG_ERR_VS_WIDTH = FIGURES_DIR / "calibration_stress_10_error_vs_width.png"
FIG_SIGNED_ERR_STRATA = FIGURES_DIR / "calibration_stress_10_signed_error_strata.png"
FIG_JOINT_AREA_SUBGROUP = FIGURES_DIR / "calibration_stress_10_joint_area_subgroups.png"

CONFIDENCE_LEVELS = [0.80, 0.90, 0.95]


# ──────────────────────────────────────────────────────────────────────────────
# 1. PARTICIPANT-LEVEL CLUSTER BOOTSTRAP HELPER
# ──────────────────────────────────────────────────────────────────────────────

def participant_bootstrap_ci(df: pd.DataFrame, metric_fn, n_boot: int = 1000, seed: int = 42) -> tuple:
    """
    Computes 95% confidence intervals using cluster bootstrap at the participant level.
    Resamples ClientID with replacement.
    """
    rng = np.random.default_rng(seed)
    unique_clients = df["ClientID"].unique()
    n_clients = len(unique_clients)
    
    # Pre-index data by client for rapid sampling
    client_groups = {cid: sub for cid, sub in df.groupby("ClientID")}
    
    boot_stats = []
    for _ in range(n_boot):
        sample_clients = rng.choice(unique_clients, size=n_clients, replace=True)
        boot_df = pd.concat([client_groups[c] for c in sample_clients], ignore_index=True)
        stat = metric_fn(boot_df)
        if not np.isnan(stat):
            boot_stats.append(stat)
            
    if len(boot_stats) < 50:
        return np.nan, np.nan
    return float(np.percentile(boot_stats, 2.5)), float(np.percentile(boot_stats, 97.5))


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA LOADING & INTEGRITY AUDIT
# ──────────────────────────────────────────────────────────────────────────────

def load_and_audit_data():
    print("=" * 80)
    print("STEP 1: LOADING FROZEN INPUTS & VERIFYING LEAKAGE SAFEGUARDS")
    print("=" * 80)

    assert EXP_09_OOF_PATH.exists(), f"Missing frozen OOF file: {EXP_09_OOF_PATH}"
    df = pd.read_csv(EXP_09_OOF_PATH)

    assert len(df) == 1358, f"Expected 1,358 rows, got {len(df)}"
    assert df["ClientID"].nunique() == 144, f"Expected 144 participants, got {df['ClientID'].nunique()}"

    # Verify frozen point prediction metrics on cycle length
    y_c = df["target_next_cycle_length"].values
    p_c = df["pred_cycle_04b"].values
    mae_c = np.mean(np.abs(y_c - p_c))
    rmse_c = np.sqrt(np.mean((y_c - p_c)**2))
    assert abs(mae_c - 2.0825) < 1e-3, f"Cycle MAE mismatch: {mae_c:.4f} vs 2.0825"
    assert abs(rmse_c - 2.9163) < 1e-3, f"Cycle RMSE mismatch: {rmse_c:.4f} vs 2.9163"

    # Verify frozen point prediction metrics on EDO
    y_e = df["target_next_ovulation_day"].values
    p_e = df["pred_edo_hist_mean"].values
    mae_e = np.mean(np.abs(y_e - p_e))
    rmse_e = np.sqrt(np.mean((y_e - p_e)**2))
    assert abs(mae_e - 1.8665) < 1e-3, f"EDO MAE mismatch: {mae_e:.4f} vs 1.8665"
    assert abs(rmse_e - 2.5791) < 1e-3, f"EDO RMSE mismatch: {rmse_e:.4f} vs 2.5791"

    # Verify frozen 90% simultaneous coverage
    sim_cov_90 = df["sim_covered_09b_90"].mean()
    assert abs(sim_cov_90 - 0.899116) < 1e-4, f"90% simultaneous coverage mismatch: {sim_cov_90:.6f}"

    print(f"  [AUDIT PASSED] 1,358 cycles across 144 participants verified.")
    print(f"  [AUDIT PASSED] Cycle Point Predictor MAE={mae_c:.4f}, RMSE={rmse_c:.4f}")
    print(f"  [AUDIT PASSED] EDO Point Predictor MAE={mae_e:.4f}, RMSE={rmse_e:.4f}")
    print(f"  [AUDIT PASSED] Frozen 90% Joint Coverage={sim_cov_90*100:.2f}%\n")

    return df


# ──────────────────────────────────────────────────────────────────────────────
# 3. EXPERIMENT 10A & 10B: POINT-PREDICTION ERROR STRATIFICATION
# ──────────────────────────────────────────────────────────────────────────────

def run_point_error_stratification(df: pd.DataFrame):
    print("=" * 80)
    print("STEP 2: POINT-PREDICTION ERROR STRATIFICATION (10A & 10B)")
    print("=" * 80)

    results_main = []
    
    y_c = df["target_next_cycle_length"].values
    p_c = df["pred_cycle_04b"].values
    abs_err_c = np.abs(y_c - p_c)
    signed_err_c = p_c - y_c  # over-prediction if > 0, under-prediction if < 0
    sq_err_c = (y_c - p_c)**2
    
    y_e = df["target_next_ovulation_day"].values
    p_e = df["pred_edo_hist_mean"].values
    abs_err_e = np.abs(y_e - p_e)
    signed_err_e = p_e - y_e
    sq_err_e = (y_e - p_e)**2
    pm1_e = (abs_err_e <= 1.0)
    pm2_e = (abs_err_e <= 2.0)

    # 1. Cycle Length Strata
    cycle_strata = [
        ("Overall", np.ones(len(df), dtype=bool)),
        ("Maturity: t=1", df["maturity_tier"] == "t=1"),
        ("Maturity: t=2", df["maturity_tier"] == "t=2"),
        ("Maturity: t=3", df["maturity_tier"] == "t=3"),
        ("Maturity: t>=4", df["maturity_tier"] == "t>=4"),
        ("Cycle: Short (<26d)", df["cycle_bin"] == "Short (<26d)"),
        ("Cycle: Typical (26-32d)", df["cycle_bin"] == "Typical (26-32d)"),
        ("Cycle: Long (>=33d)", df["cycle_bin"] == "Long (>=33d)"),
        ("Error Magnitude: <=1d", abs_err_c <= 1.0),
        ("Error Magnitude: 1-2d", (abs_err_c > 1.0) & (abs_err_c <= 2.0)),
        ("Error Magnitude: 2-3d", (abs_err_c > 2.0) & (abs_err_c <= 3.0)),
        ("Error Magnitude: >3d", abs_err_c > 3.0),
    ]

    for label, mask in cycle_strata:
        sub_df = df[mask]
        n_sub = len(sub_df)
        if n_sub == 0: continue
        
        sub_abs = abs_err_c[mask]
        sub_sq = sq_err_c[mask]
        sub_signed = signed_err_c[mask]
        sub_cov_90 = df.loc[mask, "c_covered_09a_90"].mean()
        sub_w_90 = (df.loc[mask, "c_upper_09a_90"] - df.loc[mask, "c_lower_09a_90"]).mean()

        mae = float(np.mean(sub_abs))
        rmse = float(np.sqrt(np.mean(sub_sq)))
        signed_mean = float(np.mean(sub_signed))
        med_abs = float(np.median(sub_abs))

        # Bootstrap CI for MAE
        ci_low, ci_high = participant_bootstrap_ci(sub_df, lambda d: float(np.mean(np.abs(d["target_next_cycle_length"] - d["pred_cycle_04b"]))))

        results_main.append({
            "target": "Cycle Length",
            "stratum": label,
            "N": n_sub,
            "MAE": mae,
            "MAE_ci_low": ci_low,
            "MAE_ci_high": ci_high,
            "RMSE": rmse,
            "mean_signed_error": signed_mean,
            "med_abs_error": med_abs,
            "marginal_cov_90": sub_cov_90,
            "mean_interval_width_90": sub_w_90,
            "pm1_accuracy": np.nan,
            "pm2_accuracy": np.nan,
        })

    # 2. EDO Strata
    edo_strata = [
        ("Overall", np.ones(len(df), dtype=bool)),
        ("Maturity: t=1", df["maturity_tier"] == "t=1"),
        ("Maturity: t=2", df["maturity_tier"] == "t=2"),
        ("Maturity: t=3", df["maturity_tier"] == "t=3"),
        ("Maturity: t>=4", df["maturity_tier"] == "t>=4"),
        ("EDO: Early (<=14d)", df["edo_bin"] == "Early (<=14d)"),
        ("EDO: Typical (15-17d)", df["edo_bin"] == "Typical (15-17d)"),
        ("EDO: Later (>=18d)", df["edo_bin"] == "Later (>=18d)"),
        ("Error Magnitude: <=1d", abs_err_e <= 1.0),
        ("Error Magnitude: 1-2d", (abs_err_e > 1.0) & (abs_err_e <= 2.0)),
        ("Error Magnitude: 2-3d", (abs_err_e > 2.0) & (abs_err_e <= 3.0)),
        ("Error Magnitude: >3d", abs_err_e > 3.0),
    ]

    for label, mask in edo_strata:
        sub_df = df[mask]
        n_sub = len(sub_df)
        if n_sub == 0: continue

        sub_abs = abs_err_e[mask]
        sub_sq = sq_err_e[mask]
        sub_signed = signed_err_e[mask]
        sub_cov_90 = df.loc[mask, "e_covered_09a_90"].mean()
        sub_w_90 = (df.loc[mask, "e_upper_09a_90"] - df.loc[mask, "e_lower_09a_90"]).mean()
        sub_pm1 = float(np.mean(pm1_e[mask]))
        sub_pm2 = float(np.mean(pm2_e[mask]))

        mae = float(np.mean(sub_abs))
        rmse = float(np.sqrt(np.mean(sub_sq)))
        signed_mean = float(np.mean(sub_signed))
        med_abs = float(np.median(sub_abs))

        ci_low, ci_high = participant_bootstrap_ci(sub_df, lambda d: float(np.mean(np.abs(d["target_next_ovulation_day"] - d["pred_edo_hist_mean"]))))

        results_main.append({
            "target": "Estimated Ovulation Day",
            "stratum": label,
            "N": n_sub,
            "MAE": mae,
            "MAE_ci_low": ci_low,
            "MAE_ci_high": ci_high,
            "RMSE": rmse,
            "mean_signed_error": signed_mean,
            "med_abs_error": med_abs,
            "marginal_cov_90": sub_cov_90,
            "mean_interval_width_90": sub_w_90,
            "pm1_accuracy": sub_pm1,
            "pm2_accuracy": sub_pm2,
        })

    results_main_df = pd.DataFrame(results_main)
    results_main_df.to_csv(RESULTS_CSV, index=False)
    print(f"  [SAVED] Main Results Table: {RESULTS_CSV}")

    return results_main_df


# ──────────────────────────────────────────────────────────────────────────────
# 4. EXPERIMENT 10C & 10E: CALIBRATION & JOINT REGION STRESS TESTING
# ──────────────────────────────────────────────────────────────────────────────

def run_calibration_stress_testing(df: pd.DataFrame):
    print("=" * 80)
    print("STEP 3: CALIBRATION & JOINT-REGION STRESS TESTING (10C & 10E)")
    print("=" * 80)

    strat_rows = []

    subgroups = [
        ("Cohort Overall", "all", np.ones(len(df), dtype=bool)),
        ("t=1 (Cold-Start)", "maturity", df["maturity_tier"] == "t=1"),
        ("t=2", "maturity", df["maturity_tier"] == "t=2"),
        ("t=3", "maturity", df["maturity_tier"] == "t=3"),
        ("t>=4 (Established)", "maturity", df["maturity_tier"] == "t>=4"),
        ("Early (<=14d)", "edo_timing", df["edo_bin"] == "Early (<=14d)"),
        ("Typical (15-17d)", "edo_timing", df["edo_bin"] == "Typical (15-17d)"),
        ("Later (>=18d)", "edo_timing", df["edo_bin"] == "Later (>=18d)"),
        ("Short (<26d)", "cycle_length", df["cycle_bin"] == "Short (<26d)"),
        ("Typical (26-32d)", "cycle_length", df["cycle_bin"] == "Typical (26-32d)"),
        ("Long (>=33d)", "cycle_length", df["cycle_bin"] == "Long (>=33d)"),
    ]

    for sub_label, sub_family, mask in subgroups:
        sub_df = df[mask]
        n_sub = len(sub_df)
        if n_sub == 0: continue

        for lvl in CONFIDENCE_LEVELS:
            lvl_int = int(lvl * 100)

            # 1. 05B Cycle Marginal
            cov_c = float(sub_df[f"c_covered_09a_{lvl_int}"].mean())
            w_c = sub_df[f"c_upper_09a_{lvl_int}"] - sub_df[f"c_lower_09a_{lvl_int}"]
            strat_rows.append({
                "architecture": "05B_Cycle_Marginal",
                "subgroup_family": sub_family,
                "subgroup": sub_label,
                "N": n_sub,
                "nominal_level": lvl,
                "empirical_coverage": cov_c,
                "coverage_gap": cov_c - lvl,
                "mean_width": float(w_c.mean()),
                "median_width": float(w_c.median()),
                "mean_region_area": np.nan,
                "l_min_le0_rate": np.nan,
                "l_min_lt1_rate": np.nan,
            })

            # 2. 07B EDO Marginal
            cov_e = float(sub_df[f"e_covered_09a_{lvl_int}"].mean())
            w_e = sub_df[f"e_upper_09a_{lvl_int}"] - sub_df[f"e_lower_09a_{lvl_int}"]
            strat_rows.append({
                "architecture": "07B_EDO_Marginal",
                "subgroup_family": sub_family,
                "subgroup": sub_label,
                "N": n_sub,
                "nominal_level": lvl,
                "empirical_coverage": cov_e,
                "coverage_gap": cov_e - lvl,
                "mean_width": float(w_e.mean()),
                "median_width": float(w_e.median()),
                "mean_region_area": np.nan,
                "l_min_le0_rate": np.nan,
                "l_min_lt1_rate": np.nan,
            })

            # 3. 09A Independent Marginal Control (Simultaneous)
            sim_cov_09a = float(sub_df[f"sim_covered_09a_{lvl_int}"].mean())
            area_09a = sub_df[f"area_09a_{lvl_int}"]
            l_min_09a = sub_df[f"l_min_09a_{lvl_int}"]
            strat_rows.append({
                "architecture": "09A_Marginal_Control_Simultaneous",
                "subgroup_family": sub_family,
                "subgroup": sub_label,
                "N": n_sub,
                "nominal_level": lvl,
                "empirical_coverage": sim_cov_09a,
                "coverage_gap": sim_cov_09a - lvl,
                "mean_width": float(w_c.mean()),
                "median_width": float(w_c.median()),
                "mean_region_area": float(area_09a.mean()),
                "l_min_le0_rate": float((l_min_09a <= 0).mean()),
                "l_min_lt1_rate": float((l_min_09a < 1.0).mean()),
            })

            # 4. 09B Joint Conformal Region (Simultaneous)
            sim_cov_09b = float(sub_df[f"sim_covered_09b_{lvl_int}"].mean())
            w_c_09b = sub_df[f"c_upper_09b_{lvl_int}"] - sub_df[f"c_lower_09b_{lvl_int}"]
            area_09b = sub_df[f"area_09b_{lvl_int}"]
            l_min_09b = sub_df[f"l_min_09b_{lvl_int}"]
            strat_rows.append({
                "architecture": "09B_Joint_Conformal",
                "subgroup_family": sub_family,
                "subgroup": sub_label,
                "N": n_sub,
                "nominal_level": lvl,
                "empirical_coverage": sim_cov_09b,
                "coverage_gap": sim_cov_09b - lvl,
                "mean_width": float(w_c_09b.mean()),
                "median_width": float(w_c_09b.median()),
                "mean_region_area": float(area_09b.mean()),
                "l_min_le0_rate": float((l_min_09b <= 0).mean()),
                "l_min_lt1_rate": float((l_min_09b < 1.0).mean()),
            })

            # 5. 09C Coherence-Constrained Joint Region
            sim_cov_09c = float(sub_df[f"sim_covered_09c_{lvl_int}"].mean())
            area_09c = sub_df[f"area_09c_{lvl_int}"]
            l_min_09c = sub_df[f"l_min_09c_{lvl_int}"]
            strat_rows.append({
                "architecture": "09C_Coherence_Constrained",
                "subgroup_family": sub_family,
                "subgroup": sub_label,
                "N": n_sub,
                "nominal_level": lvl,
                "empirical_coverage": sim_cov_09c,
                "coverage_gap": sim_cov_09c - lvl,
                "mean_width": float(w_c_09b.mean()),
                "median_width": float(w_c_09b.median()),
                "mean_region_area": float(area_09c.mean()),
                "l_min_le0_rate": float((l_min_09c <= 0).mean()),
                "l_min_lt1_rate": float((l_min_09c < 1.0).mean()),
            })

    strat_df = pd.DataFrame(strat_rows)
    strat_df.to_csv(STRATIFICATION_CSV, index=False)
    print(f"  [SAVED] Stratification Table: {STRATIFICATION_CSV}")

    return strat_df


# ──────────────────────────────────────────────────────────────────────────────
# 5. EXPERIMENT 10D & 10F: WIDTH-ERROR CORRELATION & ERROR DIRECTIONALITY
# ──────────────────────────────────────────────────────────────────────────────

def run_diagnostics_and_directionality(df: pd.DataFrame):
    print("=" * 80)
    print("STEP 4: WIDTH-ERROR CORRELATION & ERROR DIRECTIONALITY (10D & 10F)")
    print("=" * 80)

    diag_rows = []

    # ──────────────────────────────────────────────────────────────────────────
    # 10D: Width vs. Error Analysis
    # ──────────────────────────────────────────────────────────────────────────
    # 1. Cycle Length (Exp 05B intervals at 90%)
    w_c = df["c_upper_09a_90"] - df["c_lower_09a_90"]
    abs_err_c = np.abs(df["target_next_cycle_length"] - df["pred_cycle_04b"])
    cov_c = df["c_covered_09a_90"]
    r_p_c, p_p_c = pearsonr(w_c, abs_err_c)
    r_s_c, p_s_c = spearmanr(w_c, abs_err_c)

    q_c_labels = pd.qcut(w_c, 4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        m = (q_c_labels == q)
        diag_rows.append({
            "analysis_type": "width_quartile_cycle",
            "stratum": f"Cycle_Width_{q}",
            "N": int(m.sum()),
            "width_min": float(w_c[m].min()),
            "width_max": float(w_c[m].max()),
            "mean_width": float(w_c[m].mean()),
            "MAE": float(abs_err_c[m].mean()),
            "coverage_90": float(cov_c[m].mean()),
            "pearson_r": r_p_c,
            "spearman_r": r_s_c,
            "mean_signed_error": np.nan,
            "pct_overpredicted": np.nan,
            "pct_underpredicted": np.nan,
        })

    # 2. EDO (Exp 07B intervals at 90%)
    w_e = df["e_upper_09a_90"] - df["e_lower_09a_90"]
    abs_err_e = np.abs(df["target_next_ovulation_day"] - df["pred_edo_hist_mean"])
    cov_e = df["e_covered_09a_90"]
    r_p_e, p_p_e = pearsonr(w_e, abs_err_e)
    r_s_e, p_s_e = spearmanr(w_e, abs_err_e)

    q_e_labels = pd.qcut(w_e, 4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        m = (q_e_labels == q)
        diag_rows.append({
            "analysis_type": "width_quartile_edo",
            "stratum": f"EDO_Width_{q}",
            "N": int(m.sum()),
            "width_min": float(w_e[m].min()),
            "width_max": float(w_e[m].max()),
            "mean_width": float(w_e[m].mean()),
            "MAE": float(abs_err_e[m].mean()),
            "coverage_90": float(cov_e[m].mean()),
            "pearson_r": r_p_e,
            "spearman_r": r_s_e,
            "mean_signed_error": np.nan,
            "pct_overpredicted": np.nan,
            "pct_underpredicted": np.nan,
        })

    # 3. Joint Region 09B Area
    area_09b = df["area_09b_90"]
    sim_cov_09b = df["sim_covered_09b_90"]
    joint_err_sum = abs_err_c + abs_err_e
    r_p_area, _ = pearsonr(area_09b, joint_err_sum)
    r_s_area, _ = spearmanr(area_09b, joint_err_sum)

    q_area_labels = pd.qcut(area_09b, 4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        m = (q_area_labels == q)
        diag_rows.append({
            "analysis_type": "area_quartile_joint",
            "stratum": f"Joint_Area_{q}",
            "N": int(m.sum()),
            "width_min": float(area_09b[m].min()),
            "width_max": float(area_09b[m].max()),
            "mean_width": float(area_09b[m].mean()),
            "MAE": float(joint_err_sum[m].mean()),
            "coverage_90": float(sim_cov_09b[m].mean()),
            "pearson_r": r_p_area,
            "spearman_r": r_s_area,
            "mean_signed_error": np.nan,
            "pct_overpredicted": np.nan,
            "pct_underpredicted": np.nan,
        })

    # ──────────────────────────────────────────────────────────────────────────
    # 10F: Error Directionality Analysis
    # ──────────────────────────────────────────────────────────────────────────
    # Target 1: Cycle Length (e = p - y)
    signed_c = df["pred_cycle_04b"] - df["target_next_cycle_length"]
    # Target 2: EDO (e = p - y)
    signed_e = df["pred_edo_hist_mean"] - df["target_next_ovulation_day"]

    direction_strata = [
        ("Cycle: Overall", signed_c, np.ones(len(df), dtype=bool)),
        ("Cycle: Maturity t=1", signed_c, df["maturity_tier"] == "t=1"),
        ("Cycle: Maturity t=2", signed_c, df["maturity_tier"] == "t=2"),
        ("Cycle: Maturity t=3", signed_c, df["maturity_tier"] == "t=3"),
        ("Cycle: Maturity t>=4", signed_c, df["maturity_tier"] == "t>=4"),
        ("Cycle: Short (<26d)", signed_c, df["cycle_bin"] == "Short (<26d)"),
        ("Cycle: Typical (26-32d)", signed_c, df["cycle_bin"] == "Typical (26-32d)"),
        ("Cycle: Long (>=33d)", signed_c, df["cycle_bin"] == "Long (>=33d)"),
        ("EDO: Overall", signed_e, np.ones(len(df), dtype=bool)),
        ("EDO: Maturity t=1", signed_e, df["maturity_tier"] == "t=1"),
        ("EDO: Maturity t=2", signed_e, df["maturity_tier"] == "t=2"),
        ("EDO: Maturity t=3", signed_e, df["maturity_tier"] == "t=3"),
        ("EDO: Maturity t>=4", signed_e, df["maturity_tier"] == "t>=4"),
        ("EDO: Early (<=14d)", signed_e, df["edo_bin"] == "Early (<=14d)"),
        ("EDO: Typical (15-17d)", signed_e, df["edo_bin"] == "Typical (15-17d)"),
        ("EDO: Later (>=18d)", signed_e, df["edo_bin"] == "Later (>=18d)"),
    ]

    for label, s_arr, m in direction_strata:
        sub_s = s_arr[m]
        diag_rows.append({
            "analysis_type": "error_directionality",
            "stratum": label,
            "N": int(m.sum()),
            "width_min": np.nan,
            "width_max": np.nan,
            "mean_width": np.nan,
            "MAE": np.nan,
            "coverage_90": np.nan,
            "pearson_r": np.nan,
            "spearman_r": np.nan,
            "mean_signed_error": float(np.mean(sub_s)),
            "med_signed_error": float(np.median(sub_s)),
            "pct_overpredicted": float(np.mean(sub_s > 0) * 100),
            "pct_underpredicted": float(np.mean(sub_s < 0) * 100),
            "pct_exact": float(np.mean(sub_s == 0) * 100),
        })

    diag_df = pd.DataFrame(diag_rows)
    diag_df.to_csv(DIAGNOSTICS_CSV, index=False)
    print(f"  [SAVED] Diagnostics Table: {DIAGNOSTICS_CSV}")

    return diag_df


# ──────────────────────────────────────────────────────────────────────────────
# 6. VISUALIZATION GENERATION (6 PRE-SPECIFIED FIGURES)
# ──────────────────────────────────────────────────────────────────────────────

def generate_visualizations(df: pd.DataFrame, main_df: pd.DataFrame, strat_df: pd.DataFrame, diag_df: pd.DataFrame):
    print("=" * 80)
    print("STEP 5: GENERATING EXPERIMENT 10 STRESS TEST VISUALIZATIONS")
    print("=" * 80)

    # 1. FIGURE 1: Cycle MAE by Maturity
    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)
    mat_cycle = main_df[(main_df["target"] == "Cycle Length") & (main_df["stratum"].str.startswith("Maturity:"))]
    x_labels = [s.replace("Maturity: ", "") for s in mat_cycle["stratum"]]
    maes = mat_cycle["MAE"].values
    ci_lows = mat_cycle["MAE_ci_low"].values
    ci_highs = mat_cycle["MAE_ci_high"].values
    yerr = [maes - ci_lows, ci_highs - maes]

    bars = ax.bar(x_labels, maes, yerr=yerr, capsize=5, color="#2b5c8f", width=0.5, edgecolor="#1a365d")
    ax.set_ylabel("Cycle Length MAE (Days)", fontsize=11, fontweight="bold")
    ax.set_title("Experiment 10A: Cycle Length Point Prediction Error by Maturity Tier\n(With Participant-Clustered 95% Bootstrap CI)", fontsize=11, fontweight="bold", pad=12)
    ax.set_ylim(0, 4.0)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:.2f}d", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 18), textcoords="offset points", ha="center", va="bottom", fontsize=10, fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIG_CYCLE_MAE_MAT)
    plt.close()
    print(f"  [SAVED] {FIG_CYCLE_MAE_MAT}")

    # 2. FIGURE 2: EDO MAE by Maturity
    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)
    mat_edo = main_df[(main_df["target"] == "Estimated Ovulation Day") & (main_df["stratum"].str.startswith("Maturity:"))]
    x_labels = [s.replace("Maturity: ", "") for s in mat_edo["stratum"]]
    maes_e = mat_edo["MAE"].values
    ci_lows_e = mat_edo["MAE_ci_low"].values
    ci_highs_e = mat_edo["MAE_ci_high"].values
    yerr_e = [maes_e - ci_lows_e, ci_highs_e - maes_e]

    bars = ax.bar(x_labels, maes_e, yerr=yerr_e, capsize=5, color="#d95f02", width=0.5, edgecolor="#a63603")
    ax.set_ylabel("EDO MAE (Days)", fontsize=11, fontweight="bold")
    ax.set_title("Experiment 10B: EDO Point Prediction Error by Maturity Tier\n(With Participant-Clustered 95% Bootstrap CI)", fontsize=11, fontweight="bold", pad=12)
    ax.set_ylim(0, 4.0)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:.2f}d", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 18), textcoords="offset points", ha="center", va="bottom", fontsize=10, fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIG_EDO_MAE_MAT)
    plt.close()
    print(f"  [SAVED] {FIG_EDO_MAE_MAT}")

    # 3. FIGURE 3: Coverage by Subgroup (Comparing 09A vs 09B at 90% Primary Level)
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 5), dpi=300)

    # A. Maturity
    s_mat = strat_df[(strat_df["subgroup_family"] == "maturity") & (strat_df["nominal_level"] == 0.90)]
    m_labels = [s.split(" ")[0] for s in s_mat[s_mat["architecture"] == "09A_Marginal_Control_Simultaneous"]["subgroup"]]
    cov_09a_m = s_mat[s_mat["architecture"] == "09A_Marginal_Control_Simultaneous"]["empirical_coverage"].values * 100
    cov_09b_m = s_mat[s_mat["architecture"] == "09B_Joint_Conformal"]["empirical_coverage"].values * 100
    x_m = np.arange(len(m_labels))

    ax1.bar(x_m - 0.15, cov_09a_m, 0.3, label="09A Marginal Control", color="#7f7f7f")
    ax1.bar(x_m + 0.15, cov_09b_m, 0.3, label="09B Joint Conformal", color="#1f77b4")
    ax1.axhline(90, color="red", linestyle="--", linewidth=1.2, label="90% Nominal")
    ax1.set_xticks(x_m)
    ax1.set_xticklabels(m_labels, fontsize=10)
    ax1.set_ylabel("Simultaneous Coverage (%)", fontsize=10, fontweight="bold")
    ax1.set_title("Tracking Maturity Tiers", fontsize=11, fontweight="bold")
    ax1.set_ylim(60, 100)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.legend(loc="lower right")

    # B. EDO Timing
    s_edo = strat_df[(strat_df["subgroup_family"] == "edo_timing") & (strat_df["nominal_level"] == 0.90)]
    e_labels = [s.split(" ")[0] for s in s_edo[s_edo["architecture"] == "09A_Marginal_Control_Simultaneous"]["subgroup"]]
    cov_09a_e = s_edo[s_edo["architecture"] == "09A_Marginal_Control_Simultaneous"]["empirical_coverage"].values * 100
    cov_09b_e = s_edo[s_edo["architecture"] == "09B_Joint_Conformal"]["empirical_coverage"].values * 100
    x_e = np.arange(len(e_labels))

    ax2.bar(x_e - 0.15, cov_09a_e, 0.3, label="09A Marginal Control", color="#7f7f7f")
    ax2.bar(x_e + 0.15, cov_09b_e, 0.3, label="09B Joint Conformal", color="#1f77b4")
    ax2.axhline(90, color="red", linestyle="--", linewidth=1.2)
    ax2.set_xticks(x_e)
    ax2.set_xticklabels(e_labels, fontsize=10)
    ax2.set_title("EDO Timing Strata", fontsize=11, fontweight="bold")
    ax2.set_ylim(60, 100)
    ax2.grid(axis="y", linestyle=":", alpha=0.6)

    # C. Cycle Length
    s_cyc = strat_df[(strat_df["subgroup_family"] == "cycle_length") & (strat_df["nominal_level"] == 0.90)]
    c_labels = [s.split(" ")[0] for s in s_cyc[s_cyc["architecture"] == "09A_Marginal_Control_Simultaneous"]["subgroup"]]
    cov_09a_c = s_cyc[s_cyc["architecture"] == "09A_Marginal_Control_Simultaneous"]["empirical_coverage"].values * 100
    cov_09b_c = s_cyc[s_cyc["architecture"] == "09B_Joint_Conformal"]["empirical_coverage"].values * 100
    x_c = np.arange(len(c_labels))

    ax3.bar(x_c - 0.15, cov_09a_c, 0.3, label="09A Marginal Control", color="#7f7f7f")
    ax3.bar(x_c + 0.15, cov_09b_c, 0.3, label="09B Joint Conformal", color="#1f77b4")
    ax3.axhline(90, color="red", linestyle="--", linewidth=1.2)
    ax3.set_xticks(x_c)
    ax3.set_xticklabels(c_labels, fontsize=10)
    ax3.set_title("Cycle Length Strata", fontsize=11, fontweight="bold")
    ax3.set_ylim(60, 100)
    ax3.grid(axis="y", linestyle=":", alpha=0.6)

    plt.suptitle("Experiment 10C: Calibration Stress Across Subgroups (90% Nominal Level)", fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(FIG_COV_SUBGROUP)
    plt.close()
    print(f"  [SAVED] {FIG_COV_SUBGROUP}")

    # 4. FIGURE 4: Absolute Error vs Interval Width
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)

    # Left: Cycle scatter & width quartile
    w_c = df["c_upper_09a_90"] - df["c_lower_09a_90"]
    abs_err_c = np.abs(df["target_next_cycle_length"] - df["pred_cycle_04b"])
    r_p_c, _ = pearsonr(w_c, abs_err_c)
    ax1.scatter(w_c, abs_err_c, alpha=0.25, color="#1f77b4", edgecolors="none", s=25)
    ax1.set_xlabel("Cycle Prediction Interval Width (Days)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Cycle Absolute Error (Days)", fontsize=11, fontweight="bold")
    ax1.set_title(f"Cycle Length: Width vs Absolute Error\n(Pearson r = {r_p_c:.4f}, virtually uncoupled)", fontsize=11, fontweight="bold")
    ax1.grid(True, linestyle=":", alpha=0.6)

    # Right: EDO scatter & width quartile
    w_e = df["e_upper_09a_90"] - df["e_lower_09a_90"]
    abs_err_e = np.abs(df["target_next_ovulation_day"] - df["pred_edo_hist_mean"])
    r_p_e, _ = pearsonr(w_e, abs_err_e)
    ax2.scatter(w_e, abs_err_e, alpha=0.25, color="#d95f02", edgecolors="none", s=25)
    ax2.set_xlabel("EDO Prediction Interval Width (Days)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("EDO Absolute Error (Days)", fontsize=11, fontweight="bold")
    ax2.set_title(f"EDO: Width vs Absolute Error\n(Pearson r = {r_p_e:.4f}, virtually uncoupled)", fontsize=11, fontweight="bold")
    ax2.grid(True, linestyle=":", alpha=0.6)

    plt.tight_layout()
    plt.savefig(FIG_ERR_VS_WIDTH)
    plt.close()
    print(f"  [SAVED] {FIG_ERR_VS_WIDTH}")

    # 5. FIGURE 5: Signed Error by Target Stratum (Directionality)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5), dpi=300)

    # Left: Cycle Signed Error across Cycle Length Strata
    cycle_cats = ["Short (<26d)", "Typical (26-32d)", "Long (>=33d)"]
    c_signed_vals = [df[df["cycle_bin"] == b]["pred_cycle_04b"] - df[df["cycle_bin"] == b]["target_next_cycle_length"] for b in cycle_cats]
    ax1.boxplot(c_signed_vals, tick_labels=["Short\n(<26d)", "Typical\n(26-32d)", "Long\n(>=33d)"], patch_artist=True,
                boxprops=dict(facecolor="#aec7e8", color="#1f77b4"),
                medianprops=dict(color="red", linewidth=1.5))
    ax1.axhline(0, color="black", linestyle="--", linewidth=1.2)
    ax1.set_ylabel(r"Signed Error: $\hat{y} - y$ (Days)", fontsize=11, fontweight="bold")
    ax1.set_title("Cycle Length: Systematic Error Shift\n(Positive = Over-prediction, Negative = Under-prediction)", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Right: EDO Signed Error across EDO Strata
    edo_cats = ["Early (<=14d)", "Typical (15-17d)", "Later (>=18d)"]
    e_signed_vals = [df[df["edo_bin"] == b]["pred_edo_hist_mean"] - df[df["edo_bin"] == b]["target_next_ovulation_day"] for b in edo_cats]
    ax2.boxplot(e_signed_vals, tick_labels=["Early\n(<=14d)", "Typical\n(15-17d)", "Later\n(>=18d)"], patch_artist=True,
                boxprops=dict(facecolor="#fed9a6", color="#d95f02"),
                medianprops=dict(color="red", linewidth=1.5))
    ax2.axhline(0, color="black", linestyle="--", linewidth=1.2)
    ax2.set_ylabel(r"Signed Error: $\hat{y} - y$ (Days)", fontsize=11, fontweight="bold")
    ax2.set_title("EDO: Systematic Error Shift\n(Positive = Over-prediction, Negative = Under-prediction)", fontsize=11, fontweight="bold")
    ax2.grid(axis="y", linestyle=":", alpha=0.6)

    plt.tight_layout()
    plt.savefig(FIG_SIGNED_ERR_STRATA)
    plt.close()
    print(f"  [SAVED] {FIG_SIGNED_ERR_STRATA}")

    # 6. FIGURE 6: Joint-Region Area by Subgroup
    fig, ax = plt.subplots(figsize=(10, 5), dpi=300)
    subgroups_area = [
        ("Maturity: t=1", df["maturity_tier"] == "t=1"),
        ("Maturity: t=2", df["maturity_tier"] == "t=2"),
        ("Maturity: t=3", df["maturity_tier"] == "t=3"),
        ("Maturity: t>=4", df["maturity_tier"] == "t>=4"),
        ("Early (<=14d)", df["edo_bin"] == "Early (<=14d)"),
        ("Later (>=18d)", df["edo_bin"] == "Later (>=18d)"),
        ("Short (<26d)", df["cycle_bin"] == "Short (<26d)"),
        ("Long (>=33d)", df["cycle_bin"] == "Long (>=33d)"),
    ]
    labels_a = [s[0] for s in subgroups_area]
    areas_09a = [df.loc[s[1], "area_09a_90"].mean() for s in subgroups_area]
    areas_09b = [df.loc[s[1], "area_09b_90"].mean() for s in subgroups_area]
    areas_09c = [df.loc[s[1], "area_09c_90"].mean() for s in subgroups_area]
    x_a = np.arange(len(labels_a))
    w_bar = 0.25

    ax.bar(x_a - w_bar, areas_09a, w_bar, label="09A Marginal Control", color="#7f7f7f")
    ax.bar(x_a, areas_09b, w_bar, label="09B Joint Conformal", color="#1f77b4")
    ax.bar(x_a + w_bar, areas_09c, w_bar, label="09C Coherence-Constrained", color="#2ca02c")
    ax.set_ylabel(r"Mean Prediction Region Area ($days^2$)", fontsize=11, fontweight="bold")
    ax.set_title("Experiment 10E: Joint Prediction Region Area Across Strata (90% Level)", fontsize=11, fontweight="bold", pad=12)
    ax.set_xticks(x_a)
    ax.set_xticklabels(labels_a, rotation=25, ha="right", fontsize=9)
    ax.legend(loc="upper right")
    ax.grid(axis="y", linestyle=":", alpha=0.6)

    plt.tight_layout()
    plt.savefig(FIG_JOINT_AREA_SUBGROUP)
    plt.close()
    print(f"  [SAVED] {FIG_JOINT_AREA_SUBGROUP}")


# ──────────────────────────────────────────────────────────────────────────────
# 7. MAIN EXECUTION ROUTINE
# ──────────────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "#" * 80)
    print("LUNA EXPERIMENT 10: CALIBRATION STRESS TESTING & ERROR STRATIFICATION")
    print("#" * 80 + "\n")

    # Step 1: Load and audit data
    df = load_and_audit_data()

    # Step 2: Point prediction error stratification (10A & 10B)
    results_main_df = run_point_error_stratification(df)

    # Step 3: Calibration & Joint-region stress testing (10C & 10E)
    strat_df = run_calibration_stress_testing(df)

    # Step 4: Diagnostics, Width vs. Error, Directionality (10D & 10F)
    diag_df = run_diagnostics_and_directionality(df)

    # Step 5: Generate 6 stress test visualizations
    generate_visualizations(df, results_main_df, strat_df, diag_df)
    

    print("\n" + "=" * 80)
    print("LUNA EXPERIMENT 10 EXECUTION COMPLETED SUCCESSFULLY")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
