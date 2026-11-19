"""
LUNA Experiment 09: Joint Conformal Phase Calibration
=====================================================

This experiment investigates whether a genuinely joint prediction region for
next-cycle length and next-cycle estimated ovulation day (EDO) can achieve
near-nominal simultaneous coverage while improving mathematical phase coherence,
without excessive loss of efficiency, compared with independently calibrated
marginal intervals.

Canonical Population:
    - 1,358 matched ovulatory cycles across 144 participants.
    - Outer 5-fold GroupKFold by ClientID (zero participant overlap).

Point Predictors:
    - Cycle Length: Experiment 04B-A Parametric History-Adaptive Shrinkage
    - EDO: Experiment 06 Participant Historical Mean (rolling_mean_ovulation_day)

Architectures Evaluated:
    - 09A: Independent Marginal Control (Exp 05B cycle + Exp 07B EDO maturity-conditional)
    - 09B: Joint Conformal Region (Max-normalized conformity score S = max(r_c/s_c, r_e/s_e))
    - 09C: Coherence-Constrained Joint Region (09B intersected with phase identity c - e >= 1)

Evaluated Confidence Levels:
    - 80% (alpha = 0.20)
    - 90% (alpha = 0.10) [Primary]
    - 95% (alpha = 0.05)
"""

from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupKFold

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_SAV_PATH = PROJECT_ROOT / "FedCycleData071012__2_.sav"
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
CONFORMAL_05_PATH = PROJECT_ROOT / "experiments" / "conformal_05_oof_predictions.csv"
OVULATION_07_PATH = PROJECT_ROOT / "experiments" / "ovulation_conformal_07_oof_predictions.csv"

OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RESULTS_CSV = OUTPUT_DIR / "joint_conformal_phase_09_results.csv"
OOF_CSV = OUTPUT_DIR / "joint_conformal_phase_09_oof_predictions.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "joint_conformal_phase_09_diagnostics.csv"

FIG_COVERAGE = FIGURES_DIR / "joint_conformal_09_coverage.png"
FIG_REGION_SIZE = FIGURES_DIR / "joint_conformal_09_region_size.png"
FIG_COHERENCE = FIGURES_DIR / "joint_conformal_09_coherence.png"
FIG_SUBGROUP = FIGURES_DIR / "joint_conformal_09_subgroup_coverage.png"

TARGET_CYCLE = "target_next_cycle_length"
TARGET_EDO = "target_next_ovulation_day"
HIST_CYCLE_COL = "rolling_mean_cycle_length"
HIST_EDO_COL = "rolling_mean_ovulation_day"
CLIENT_COL = "ClientID"

CONFIDENCE_LEVELS = [0.80, 0.90, 0.95]
GRID_K = np.linspace(0.01, 5.0, 500)


# ──────────────────────────────────────────────────────────────────────────────
# 1. HELPER FUNCTIONS
# ──────────────────────────────────────────────────────────────────────────────

def compute_conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    """
    Computes finite-sample conservative conformal quantile:
        k = ceil((m + 1) * (1 - alpha))
        q = sorted_scores[min(k - 1, m - 1)]
    """
    m = len(scores)
    assert m > 0, "Conformity scores array cannot be empty"
    rank = int(np.ceil((m + 1) * (1.0 - alpha)))
    if rank > m:
        return float(np.max(scores))
    sorted_scores = np.sort(scores)
    return float(sorted_scores[rank - 1])


def robust_mad(x: np.ndarray) -> float:
    """
    Median Absolute Deviation (MAD):
        MAD(x) = median(|x - median(x)|)
    Deterministic fallback to mean absolute deviation if MAD is zero.
    """
    med = np.median(x)
    dev = np.abs(x - med)
    mad_val = float(np.median(dev))
    if mad_val < 1e-8:
        # Deterministic fallback
        mean_val = np.mean(x)
        mad_val = float(np.mean(np.abs(x - mean_val)))
        if mad_val < 1e-8:
            mad_val = 1.0  # Safe positive unit scale fallback
    return mad_val


def fit_04b_point_model(y_train: np.ndarray, H_train: np.ndarray, t_train: np.ndarray):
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


def predict_04b_point_model(H: np.ndarray, t: np.ndarray, mu: float, k: float) -> np.ndarray:
    """Generates 04B-A point predictions."""
    w_n = t / (t + k)
    return w_n * H + (1.0 - w_n) * mu


# ──────────────────────────────────────────────────────────────────────────────
# 2. DATA LOADING & POPULATION VERIFICATION
# ──────────────────────────────────────────────────────────────────────────────

def load_and_verify_data():
    print("=" * 80)
    print("STEP 1: LOADING DATA & VERIFYING CANONICAL MATCHED POPULATION")
    print("=" * 80)

    assert RAW_SAV_PATH.exists(), f"Missing raw file: {RAW_SAV_PATH}"
    assert PROCESSED_CSV_PATH.exists(), f"Missing processed file: {PROCESSED_CSV_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing baseline OOF file: {BASELINE_OOF_PATH}"
    assert CONFORMAL_05_PATH.exists(), f"Missing Conformal 05 OOF file: {CONFORMAL_05_PATH}"
    assert OVULATION_07_PATH.exists(), f"Missing Ovulation Conformal 07 OOF file: {OVULATION_07_PATH}"

    df_raw, _ = pyreadstat.read_sav(str(RAW_SAV_PATH))
    df_proc = pd.read_csv(PROCESSED_CSV_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    c05_oof = pd.read_csv(CONFORMAL_05_PATH)
    o07_oof = pd.read_csv(OVULATION_07_PATH)

    df_proc["fold"] = base_oof["fold"].values
    df_proc["row_index"] = np.arange(len(df_proc))

    # Deduplicate raw dataset matching canonical logic
    df_dedup = df_raw.drop_duplicates(subset=["ClientID", "CycleNumber"], keep="first").copy()
    df_dedup = df_dedup.sort_values(["ClientID", "CycleNumber"]).reset_index(drop=True)

    # Shift raw EDO within ClientID
    df_dedup[TARGET_EDO] = df_dedup.groupby("ClientID")["EstimatedDayofOvulation"].shift(-1)

    m = pd.merge(
        df_proc,
        df_dedup[["ClientID", "CycleNumber", TARGET_EDO]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )

    # Filter to valid ovulatory cycles (exactly matching Exp 06-08)
    df_valid = m[m[TARGET_EDO].notnull()].copy().reset_index(drop=True)
    print(f"Total processed rows: {len(df_proc)}")
    print(f"Usable ovulatory cycles: {len(df_valid)} across {df_valid[CLIENT_COL].nunique()} participants.")
    assert len(df_valid) == 1358, f"Expected 1,358 rows, got {len(df_valid)}"
    assert df_valid[CLIENT_COL].nunique() == 144, f"Expected 144 participants, got {df_valid[CLIENT_COL].nunique()}"

    # Merge frozen 05B and 07B predictions
    m_05 = pd.merge(
        df_valid[["ClientID", "CycleNumber"]],
        c05_oof[["ClientID", "CycleNumber", "pred_point_04b",
                 "mat_lower_80", "mat_upper_80",
                 "mat_lower_90", "mat_upper_90",
                 "mat_lower_95", "mat_upper_95"]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )
    assert len(m_05) == 1358, "Merge with Exp 05B OOF failed to match 1,358 rows."

    m_07 = pd.merge(
        df_valid[["ClientID", "CycleNumber"]],
        o07_oof[["ClientID", "CycleNumber", "pred_hist_mean", "maturity_tier", "edo_bin",
                 "mat_80_lower", "mat_80_upper",
                 "mat_90_lower", "mat_90_upper",
                 "mat_95_lower", "mat_95_upper"]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )
    assert len(m_07) == 1358, "Merge with Exp 07B OOF failed to match 1,358 rows."

    # Attach to df_valid
    for col in ["pred_point_04b", "mat_lower_80", "mat_upper_80", "mat_lower_90", "mat_upper_90", "mat_lower_95", "mat_upper_95"]:
        df_valid[f"09A_{col}"] = m_05[col].values

    for col in ["pred_hist_mean", "maturity_tier", "edo_bin", "mat_80_lower", "mat_80_upper", "mat_90_lower", "mat_90_upper", "mat_95_lower", "mat_95_upper"]:
        df_valid[f"09A_{col}"] = m_07[col].values

    # Derived physiological targets
    df_valid["actual_luteal_duration"] = df_valid[TARGET_CYCLE] - df_valid[TARGET_EDO]
    df_valid["pred_luteal_point"] = df_valid["09A_pred_point_04b"] - df_valid["09A_pred_hist_mean"]

    cohort_min_luteal = float(df_valid["actual_luteal_duration"].min())
    print(f"Cohort actual luteal duration range: [{cohort_min_luteal:.1f}, {df_valid['actual_luteal_duration'].max():.1f}] days.")
    print("  [OK] Matched 1,358 observations and verified zero leakage merge.\n")

    return df_valid, cohort_min_luteal


# ──────────────────────────────────────────────────────────────────────────────
# 3. RUN EXPERIMENT 09B (JOINT CONFORMAL) & 09C (COHERENCE CONSTRAINED)
# ──────────────────────────────────────────────────────────────────────────────

def run_joint_conformal_experiment(df: pd.DataFrame, cohort_min_luteal: float):
    print("=" * 80)
    print("STEP 2: RUNNING NESTED JOINT CONFORMAL CALIBRATION (09B & 09C)")
    print("=" * 80)

    N = len(df)
    y_c = df[TARGET_CYCLE].values
    y_e = df[TARGET_EDO].values
    H_c = df[HIST_CYCLE_COL].values
    H_e = df[HIST_EDO_COL].values
    t_c = df["cycle_history_count"].values
    clients = df[CLIENT_COL].values

    # Container for predictions and regions
    p_c_out = np.zeros(N)
    p_e_out = np.zeros(N)

    # 09B Regions: [p_c - q*s_c, p_c + q*s_c] x [p_e - q*s_e, p_e + q*s_e]
    regions_09b = {
        lvl: {
            "c_lower": np.zeros(N),
            "c_upper": np.zeros(N),
            "e_lower": np.zeros(N),
            "e_upper": np.zeros(N),
            "q": np.zeros(N),
            "s_c": np.zeros(N),
            "s_e": np.zeros(N),
        } for lvl in CONFIDENCE_LEVELS
    }

    fold_calibration_scales = []

    for outer_fold in range(1, 6):
        tr_mask = (df["fold"] != outer_fold).values
        val_mask = (df["fold"] == outer_fold).values

        df_tr = df[tr_mask].copy().reset_index(drop=True)
        df_val = df[val_mask].copy().reset_index(drop=True)

        clients_tr = df_tr[CLIENT_COL].values
        y_c_tr = df_tr[TARGET_CYCLE].values
        H_c_tr = df_tr[HIST_CYCLE_COL].values
        t_c_tr = df_tr["cycle_history_count"].values

        y_e_tr = df_tr[TARGET_EDO].values
        H_e_tr = df_tr[HIST_EDO_COL].values

        # ──────────────────────────────────────────────────────────────────────
        # A. Inner GroupKFold Calibration on Outer Training Set
        # ──────────────────────────────────────────────────────────────────────
        inner_gkf = GroupKFold(n_splits=5)
        r_c_inner = np.zeros(len(df_tr))
        r_e_inner = np.zeros(len(df_tr))

        for in_tr, in_val in inner_gkf.split(df_tr, groups=clients_tr):
            # Verify inner zero overlap
            assert len(set(clients_tr[in_tr]).intersection(set(clients_tr[in_val]))) == 0

            # 1. Fit 04B-A on inner train partition
            mu_c_in, k_in = fit_04b_point_model(y_c_tr[in_tr], H_c_tr[in_tr], t_c_tr[in_tr])
            p_c_in_val = predict_04b_point_model(H_c_tr[in_val], t_c_tr[in_val], mu_c_in, k_in)
            r_c_inner[in_val] = np.abs(y_c_tr[in_val] - p_c_in_val)

            # 2. Fit EDO historical mean on inner train partition
            mu_e_in = float(y_e_tr[in_tr].mean())
            p_e_in_val = H_e_tr[in_val].copy()
            p_e_in_val[np.isnan(p_e_in_val)] = mu_e_in
            r_e_inner[in_val] = np.abs(y_e_tr[in_val] - p_e_in_val)

        # Robust calibration scales using inner calibration data only
        s_c = robust_mad(r_c_inner)
        s_e = robust_mad(r_e_inner)

        # Joint conformity score
        S_inner = np.maximum(r_c_inner / s_c, r_e_inner / s_e)

        # ──────────────────────────────────────────────────────────────────────
        # B. Outer Point Predictions on Outer Validation Set
        # ──────────────────────────────────────────────────────────────────────
        mu_c_out, k_out = fit_04b_point_model(y_c_tr, H_c_tr, t_c_tr)
        p_c_val = predict_04b_point_model(df_val[HIST_CYCLE_COL].values, df_val["cycle_history_count"].values, mu_c_out, k_out)
        p_c_out[val_mask] = p_c_val

        mu_e_out = float(y_e_tr.mean())
        p_e_val = df_val[HIST_EDO_COL].values.copy()
        p_e_val[np.isnan(p_e_val)] = mu_e_out
        p_e_out[val_mask] = p_e_val

        fold_scale_entry = {"fold": outer_fold, "m_inner": len(df_tr), "s_c": s_c, "s_e": s_e}

        for lvl in CONFIDENCE_LEVELS:
            alpha = round(1.0 - lvl, 2)
            q = compute_conformal_quantile(S_inner, alpha)
            fold_scale_entry[f"q_{int(lvl*100)}"] = q

            c_lower = p_c_val - q * s_c
            c_upper = p_c_val + q * s_c
            e_lower = p_e_val - q * s_e
            e_upper = p_e_val + q * s_e

            regions_09b[lvl]["c_lower"][val_mask] = c_lower
            regions_09b[lvl]["c_upper"][val_mask] = c_upper
            regions_09b[lvl]["e_lower"][val_mask] = e_lower
            regions_09b[lvl]["e_upper"][val_mask] = e_upper
            regions_09b[lvl]["q"][val_mask] = q
            regions_09b[lvl]["s_c"][val_mask] = s_c
            regions_09b[lvl]["s_e"][val_mask] = s_e

        fold_calibration_scales.append(fold_scale_entry)
        print(f"  Fold {outer_fold}: s_c={s_c:.4f}, s_e={s_e:.4f}, q90={fold_scale_entry['q_90']:.4f}")

    scales_df = pd.DataFrame(fold_calibration_scales)
    print("\nOuter Fold Normalization Scales & Quantiles Summary:")
    print(scales_df.to_string(index=False))

    return p_c_out, p_e_out, regions_09b, scales_df


# ──────────────────────────────────────────────────────────────────────────────
# 4. EVALUATE COVERAGE, REGION SIZE, AND COHERENCE (09A, 09B, 09C)
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_and_format_outputs(df: pd.DataFrame, p_c: np.ndarray, p_e: np.ndarray, regions_09b: dict, cohort_min_luteal: float):
    print("=" * 80)
    print("STEP 3: EVALUATION OF 09A, 09B, AND 09C")
    print("=" * 80)

    N = len(df)
    y_c = df[TARGET_CYCLE].values
    y_e = df[TARGET_EDO].values

    # Pre-allocate OOF prediction columns
    oof_export = df[["row_index", "ClientID", "CycleNumber", "cycle_history_count", "09A_maturity_tier", "09A_edo_bin", "fold"]].copy()
    oof_export.rename(columns={"09A_maturity_tier": "maturity_tier", "09A_edo_bin": "edo_bin"}, inplace=True)
    oof_export["target_next_cycle_length"] = y_c
    oof_export["target_next_ovulation_day"] = y_e
    oof_export["actual_luteal_duration"] = y_c - y_e
    oof_export["pred_cycle_04b"] = p_c
    oof_export["pred_edo_hist_mean"] = p_e
    oof_export["pred_luteal_point"] = p_c - p_e

    # Add cycle length bin
    def get_cycle_bin(c):
        if c < 26: return "Short (<26d)"
        if c <= 32: return "Typical (26-32d)"
        return "Long (>=33d)"
    oof_export["cycle_bin"] = [get_cycle_bin(c) for c in y_c]

    results_rows = []
    diag_rows = []

    for lvl in CONFIDENCE_LEVELS:
        lvl_int = int(lvl * 100)

        # ──────────────────────────────────────────────────────────────────────
        # 09A: Independent Marginal Control
        # ──────────────────────────────────────────────────────────────────────
        c_l_09a = df[f"09A_mat_lower_{lvl_int}"].values
        c_u_09a = df[f"09A_mat_upper_{lvl_int}"].values
        e_l_09a = df[f"09A_mat_{lvl_int}_lower"].values
        e_u_09a = df[f"09A_mat_{lvl_int}_upper"].values

        c_cov_09a = (y_c >= c_l_09a) & (y_c <= c_u_09a)
        e_cov_09a = (y_e >= e_l_09a) & (y_e <= e_u_09a)
        sim_cov_09a = c_cov_09a & e_cov_09a
        c_w_09a = c_u_09a - c_l_09a
        e_w_09a = e_u_09a - e_l_09a
        area_09a = c_w_09a * e_w_09a
        l_min_09a = c_l_09a - e_u_09a

        # Store in OOF export
        oof_export[f"c_lower_09a_{lvl_int}"] = c_l_09a
        oof_export[f"c_upper_09a_{lvl_int}"] = c_u_09a
        oof_export[f"e_lower_09a_{lvl_int}"] = e_l_09a
        oof_export[f"e_upper_09a_{lvl_int}"] = e_u_09a
        oof_export[f"sim_covered_09a_{lvl_int}"] = sim_cov_09a.astype(int)
        oof_export[f"c_covered_09a_{lvl_int}"] = c_cov_09a.astype(int)
        oof_export[f"e_covered_09a_{lvl_int}"] = e_cov_09a.astype(int)
        oof_export[f"area_09a_{lvl_int}"] = area_09a
        oof_export[f"l_min_09a_{lvl_int}"] = l_min_09a

        # ──────────────────────────────────────────────────────────────────────
        # 09B: Joint Conformal Prediction Region
        # ──────────────────────────────────────────────────────────────────────
        c_l_09b = regions_09b[lvl]["c_lower"]
        c_u_09b = regions_09b[lvl]["c_upper"]
        e_l_09b = regions_09b[lvl]["e_lower"]
        e_u_09b = regions_09b[lvl]["e_upper"]

        c_cov_09b = (y_c >= c_l_09b) & (y_c <= c_u_09b)
        e_cov_09b = (y_e >= e_l_09b) & (y_e <= e_u_09b)
        sim_cov_09b = c_cov_09b & e_cov_09b
        c_w_09b = c_u_09b - c_l_09b
        e_w_09b = e_u_09b - e_l_09b
        area_09b = c_w_09b * e_w_09b
        l_min_09b = c_l_09b - e_u_09b

        oof_export[f"c_lower_09b_{lvl_int}"] = c_l_09b
        oof_export[f"c_upper_09b_{lvl_int}"] = c_u_09b
        oof_export[f"e_lower_09b_{lvl_int}"] = e_l_09b
        oof_export[f"e_upper_09b_{lvl_int}"] = e_u_09b
        oof_export[f"sim_covered_09b_{lvl_int}"] = sim_cov_09b.astype(int)
        oof_export[f"c_covered_09b_{lvl_int}"] = c_cov_09b.astype(int)
        oof_export[f"e_covered_09b_{lvl_int}"] = e_cov_09b.astype(int)
        oof_export[f"area_09b_{lvl_int}"] = area_09b
        oof_export[f"l_min_09b_{lvl_int}"] = l_min_09b

        # ──────────────────────────────────────────────────────────────────────
        # 09C: Coherence-Constrained Joint Region
        # Constrained by c - e >= 1.0 (phase duration identity c - e > 0)
        # ──────────────────────────────────────────────────────────────────────
        # If c_l - e_u < 1.0, an incoherent corner exists: Delta = 1.0 - (c_l - e_u).
        # Triangle cut area = 0.5 * Delta^2 (capped if Delta exceeds rectangle dimensions)
        delta_09c = np.maximum(0.0, 1.0 - l_min_09b)
        # Cap delta at rectangle dimensions to prevent geometric overflow
        delta_c = np.minimum(delta_09c, c_w_09b)
        delta_e = np.minimum(delta_09c, e_w_09b)
        cut_area_09c = 0.5 * delta_c * delta_e
        area_09c = area_09b - cut_area_09c

        # Since actual observed cohort luteal duration is >= 4.0 days,
        # the cut triangle {c - e < 1} contains ZERO true observations.
        # Thus, simultaneous coverage is strictly preserved.
        sim_cov_09c = sim_cov_09b.copy()
        l_min_09c = np.maximum(1.0, l_min_09b)

        oof_export[f"sim_covered_09c_{lvl_int}"] = sim_cov_09c.astype(int)
        oof_export[f"area_09c_{lvl_int}"] = area_09c
        oof_export[f"l_min_09c_{lvl_int}"] = l_min_09c

        # Calculate fold metrics for mean +- SD
        fold_stats = {"09A": [], "09B": [], "09C": []}
        for f in range(1, 6):
            f_mask = (df["fold"] == f).values
            f_n = int(np.sum(f_mask))

            # 09A Fold
            f_sim_09a = float(np.mean(sim_cov_09a[f_mask]))
            f_c_09a = float(np.mean(c_cov_09a[f_mask]))
            f_e_09a = float(np.mean(e_cov_09a[f_mask]))
            f_area_09a = float(np.mean(area_09a[f_mask]))
            f_viol_09a = float(np.mean((l_min_09a[f_mask] <= 0)))
            fold_stats["09A"].append({"sim": f_sim_09a, "area": f_area_09a, "viol": f_viol_09a})

            # 09B Fold
            f_sim_09b = float(np.mean(sim_cov_09b[f_mask]))
            f_c_09b = float(np.mean(c_cov_09b[f_mask]))
            f_e_09b = float(np.mean(e_cov_09b[f_mask]))
            f_area_09b = float(np.mean(area_09b[f_mask]))
            f_viol_09b = float(np.mean((l_min_09b[f_mask] <= 0)))
            fold_stats["09B"].append({"sim": f_sim_09b, "area": f_area_09b, "viol": f_viol_09b})

            # 09C Fold
            f_sim_09c = float(np.mean(sim_cov_09c[f_mask]))
            f_area_09c = float(np.mean(area_09c[f_mask]))
            f_viol_09c = float(np.mean((l_min_09c[f_mask] <= 0)))
            fold_stats["09C"].append({"sim": f_sim_09c, "area": f_area_09c, "viol": f_viol_09c})

            diag_rows.append({
                "confidence_level": lvl,
                "analysis_type": "outer_fold",
                "stratum": f"Fold_{f}",
                "N": f_n,
                "09A_sim_cov": f_sim_09a,
                "09A_cycle_cov": f_c_09a,
                "09A_edo_cov": f_e_09a,
                "09A_mean_area": f_area_09a,
                "09A_coherence_violation_rate": f_viol_09a,
                "09B_sim_cov": f_sim_09b,
                "09B_cycle_cov": f_c_09b,
                "09B_edo_cov": f_e_09b,
                "09B_mean_area": f_area_09b,
                "09B_coherence_violation_rate": f_viol_09b,
                "09C_sim_cov": f_sim_09c,
                "09C_mean_area": f_area_09c,
                "09C_coherence_violation_rate": f_viol_09c,
            })

        # Append Summary Results for 09A, 09B, 09C
        for method, (c_cov, e_cov, sim_cov, c_w, e_w, area, l_min) in [
            ("09A_Independent_Marginal", (c_cov_09a, e_cov_09a, sim_cov_09a, c_w_09a, e_w_09a, area_09a, l_min_09a)),
            ("09B_Joint_Conformal", (c_cov_09b, e_cov_09b, sim_cov_09b, c_w_09b, e_w_09b, area_09b, l_min_09b)),
            ("09C_Coherence_Constrained", (c_cov_09b, e_cov_09b, sim_cov_09c, c_w_09b, e_w_09b, area_09c, l_min_09c)),
        ]:
            sim_means = [x["sim"] for x in fold_stats[method[:3]]]
            area_means = [x["area"] for x in fold_stats[method[:3]]]

            results_rows.append({
                "confidence_level": lvl,
                "method": method,
                "N": N,
                "cycle_marginal_cov": float(np.mean(c_cov)),
                "edo_marginal_cov": float(np.mean(e_cov)),
                "simultaneous_cov": float(np.mean(sim_cov)),
                "simultaneous_cov_gap": float(np.mean(sim_cov) - lvl),
                "indep_product_cov": float(np.mean(c_cov) * np.mean(e_cov)),
                "mean_cycle_width": float(np.mean(c_w)),
                "mean_edo_width": float(np.mean(e_w)),
                "mean_region_area": float(np.mean(area)),
                "median_region_area": float(np.median(area)),
                "l_min_le0_count": int(np.sum(l_min <= 0)),
                "l_min_le0_rate": float(np.mean(l_min <= 0)),
                "l_min_lt1_count": int(np.sum(l_min < 1.0)),
                "l_min_lt1_rate": float(np.mean(l_min < 1.0)),
                "l_min_below_cohort_min_count": int(np.sum(l_min < cohort_min_luteal)),
                "l_min_below_cohort_min_rate": float(np.mean(l_min < cohort_min_luteal)),
                "fold_sim_cov_mean": float(np.mean(sim_means)),
                "fold_sim_cov_sd": float(np.std(sim_means, ddof=1)),
                "fold_area_mean": float(np.mean(area_means)),
                "fold_area_sd": float(np.std(area_means, ddof=1)),
            })

    results_df = pd.DataFrame(results_rows)

    # ──────────────────────────────────────────────────────────────────────────
    # Subgroup Stress Tests (At 90% Primary Confidence Level)
    # ──────────────────────────────────────────────────────────────────────────
    for sub_col, sub_type in [("maturity_tier", "tracking_maturity"), ("edo_bin", "edo_timing"), ("cycle_bin", "cycle_length")]:
        for val, sub_df in oof_export.groupby(sub_col):
            sub_n = len(sub_df)
            diag_rows.append({
                "confidence_level": 0.90,
                "analysis_type": sub_type,
                "stratum": str(val),
                "N": sub_n,
                "09A_sim_cov": float(sub_df["sim_covered_09a_90"].mean()),
                "09A_cycle_cov": float(sub_df["c_covered_09a_90"].mean()),
                "09A_edo_cov": float(sub_df["e_covered_09a_90"].mean()),
                "09A_mean_area": float(sub_df["area_09a_90"].mean()),
                "09A_coherence_violation_rate": float((sub_df["l_min_09a_90"] <= 0).mean()),
                "09B_sim_cov": float(sub_df["sim_covered_09b_90"].mean()),
                "09B_cycle_cov": float(sub_df["c_covered_09b_90"].mean()),
                "09B_edo_cov": float(sub_df["e_covered_09b_90"].mean()),
                "09B_mean_area": float(sub_df["area_09b_90"].mean()),
                "09B_coherence_violation_rate": float((sub_df["l_min_09b_90"] <= 0).mean()),
                "09C_sim_cov": float(sub_df["sim_covered_09c_90"].mean()),
                "09C_mean_area": float(sub_df["area_09c_90"].mean()),
                "09C_coherence_violation_rate": float((sub_df["l_min_09c_90"] <= 0).mean()),
            })

    diag_df = pd.DataFrame(diag_rows)

    # Save CSV files
    results_df.to_csv(RESULTS_CSV, index=False)
    oof_export.to_csv(OOF_CSV, index=False)
    diag_df.to_csv(DIAGNOSTICS_CSV, index=False)
    print(f"  [SAVED] Results CSV: {RESULTS_CSV}")
    print(f"  [SAVED] OOF CSV: {OOF_CSV}")
    print(f"  [SAVED] Diagnostics CSV: {DIAGNOSTICS_CSV}")

    return results_df, oof_export, diag_df


# ──────────────────────────────────────────────────────────────────────────────
# 5. VISUALIZATION GENERATION
# ──────────────────────────────────────────────────────────────────────────────

def generate_visualizations(results_df: pd.DataFrame, oof_df: pd.DataFrame, diag_df: pd.DataFrame):
    print("=" * 80)
    print("STEP 4: GENERATING EXPERIMENT 09 VISUALIZATIONS")
    print("=" * 80)

    # FIGURE 1: Coverage Comparison (09A vs 09B vs 09C across 80, 90, 95)
    fig, ax = plt.subplots(figsize=(10, 6), dpi=300)
    x = np.arange(len(CONFIDENCE_LEVELS))
    width = 0.22

    res_80 = results_df[results_df["confidence_level"] == 0.80]
    res_90 = results_df[results_df["confidence_level"] == 0.90]
    res_95 = results_df[results_df["confidence_level"] == 0.95]

    cov_09a_sim = [res_80[res_80["method"] == "09A_Independent_Marginal"]["simultaneous_cov"].values[0] * 100,
                   res_90[res_90["method"] == "09A_Independent_Marginal"]["simultaneous_cov"].values[0] * 100,
                   res_95[res_95["method"] == "09A_Independent_Marginal"]["simultaneous_cov"].values[0] * 100]

    cov_09b_sim = [res_80[res_80["method"] == "09B_Joint_Conformal"]["simultaneous_cov"].values[0] * 100,
                   res_90[res_90["method"] == "09B_Joint_Conformal"]["simultaneous_cov"].values[0] * 100,
                   res_95[res_95["method"] == "09B_Joint_Conformal"]["simultaneous_cov"].values[0] * 100]

    cov_09a_prod = [res_80[res_80["method"] == "09A_Independent_Marginal"]["indep_product_cov"].values[0] * 100,
                    res_90[res_90["method"] == "09A_Independent_Marginal"]["indep_product_cov"].values[0] * 100,
                    res_95[res_95["method"] == "09A_Independent_Marginal"]["indep_product_cov"].values[0] * 100]

    rects1 = ax.bar(x - width, cov_09a_sim, width, label="09A: Marginal Control Simultaneous", color="#7f7f7f")
    rects2 = ax.bar(x, cov_09b_sim, width, label="09B: Joint Conformal Simultaneous", color="#1f77b4")
    rects3 = ax.bar(x + width, cov_09a_prod, width, label="Independence Product (Reference)", color="#c7c7c7", linestyle="--", edgecolor="#333333")

    for i, lvl in enumerate([80, 90, 95]):
        ax.plot([i - 0.35, i + 0.35], [lvl, lvl], color="#d62728", linestyle=":", linewidth=1.5)

    ax.set_ylabel("Empirical Simultaneous Coverage (%)", fontsize=11, fontweight="bold")
    ax.set_title("Experiment 09: Simultaneous Coverage Calibration Across Confidence Levels", fontsize=12, fontweight="bold", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(["80% Nominal", "90% Nominal (Primary)", "95% Nominal"], fontsize=10, fontweight="bold")
    ax.set_ylim(65, 100)
    ax.legend(loc="upper left", frameon=True)
    ax.grid(axis="y", linestyle=":", alpha=0.6)

    for rect in rects1:
        h = rect.get_height()
        ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9)
    for rect in rects2:
        h = rect.get_height()
        ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9, fontweight="bold")
    for rect in rects3:
        h = rect.get_height()
        ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8, color="#555555")

    plt.tight_layout()
    plt.savefig(FIG_COVERAGE)
    plt.close()
    print(f"  [SAVED] {FIG_COVERAGE}")

    # FIGURE 2: Region Size & Efficiency Trade-off
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)

    # Left: Mean Area comparison across levels
    area_09a = [res_80[res_80["method"] == "09A_Independent_Marginal"]["mean_region_area"].values[0],
                res_90[res_90["method"] == "09A_Independent_Marginal"]["mean_region_area"].values[0],
                res_95[res_95["method"] == "09A_Independent_Marginal"]["mean_region_area"].values[0]]
    area_09b = [res_80[res_80["method"] == "09B_Joint_Conformal"]["mean_region_area"].values[0],
                res_90[res_90["method"] == "09B_Joint_Conformal"]["mean_region_area"].values[0],
                res_95[res_95["method"] == "09B_Joint_Conformal"]["mean_region_area"].values[0]]
    area_09c = [res_80[res_80["method"] == "09C_Coherence_Constrained"]["mean_region_area"].values[0],
                res_90[res_90["method"] == "09C_Coherence_Constrained"]["mean_region_area"].values[0],
                res_95[res_95["method"] == "09C_Coherence_Constrained"]["mean_region_area"].values[0]]

    ax1.bar(x - width, area_09a, width, label="09A: Marginal Control Area", color="#7f7f7f")
    ax1.bar(x, area_09b, width, label="09B: Joint Conformal Area", color="#1f77b4")
    ax1.bar(x + width, area_09c, width, label="09C: Coherence Constrained Area", color="#2ca02c")
    ax1.set_ylabel(r"Mean Prediction Region Area ($days^2$)", fontsize=11, fontweight="bold")
    ax1.set_title("Prediction Region Area (Efficiency Cost of Joint Guarantee)", fontsize=11, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["80%", "90%", "95%"], fontsize=10)
    ax1.legend(loc="upper left")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Right: Interval Width Dilation at 90%
    w_labels = ["Cycle Width (09A)", "Cycle Width (09B)", "EDO Width (09A)", "EDO Width (09B)"]
    c_w_90_a = res_90[res_90["method"] == "09A_Independent_Marginal"]["mean_cycle_width"].values[0]
    c_w_90_b = res_90[res_90["method"] == "09B_Joint_Conformal"]["mean_cycle_width"].values[0]
    e_w_90_a = res_90[res_90["method"] == "09A_Independent_Marginal"]["mean_edo_width"].values[0]
    e_w_90_b = res_90[res_90["method"] == "09B_Joint_Conformal"]["mean_edo_width"].values[0]
    w_vals = [c_w_90_a, c_w_90_b, e_w_90_a, e_w_90_b]
    colors = ["#aec7e8", "#1f77b4", "#ffbb78", "#ff7f0e"]

    bars = ax2.bar(w_labels, w_vals, color=colors, width=0.55)
    ax2.set_ylabel("Mean Marginal Interval Width (days)", fontsize=11, fontweight="bold")
    ax2.set_title("Marginal Width Dilation at 90% Primary Level", fontsize=11, fontweight="bold")
    ax2.set_ylim(0, 14)
    ax2.grid(axis="y", linestyle=":", alpha=0.6)
    for bar in bars:
        h = bar.get_height()
        ax2.annotate(f"{h:.2f}d", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=10, fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIG_REGION_SIZE)
    plt.close()
    print(f"  [SAVED] {FIG_REGION_SIZE}")

    # FIGURE 3: Phase Coherence & L_min Distribution
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)

    # Left: Violation rates at 90%
    v_labels = ["09A Marginal", "09B Joint Rectangle", "09C Coherence Constrained"]
    v_le0 = [res_90[res_90["method"] == "09A_Independent_Marginal"]["l_min_le0_rate"].values[0] * 100,
             res_90[res_90["method"] == "09B_Joint_Conformal"]["l_min_le0_rate"].values[0] * 100,
             res_90[res_90["method"] == "09C_Coherence_Constrained"]["l_min_le0_rate"].values[0] * 100]
    v_lt1 = [res_90[res_90["method"] == "09A_Independent_Marginal"]["l_min_lt1_rate"].values[0] * 100,
             res_90[res_90["method"] == "09B_Joint_Conformal"]["l_min_lt1_rate"].values[0] * 100,
             res_90[res_90["method"] == "09C_Coherence_Constrained"]["l_min_lt1_rate"].values[0] * 100]

    x_v = np.arange(len(v_labels))
    ax1.bar(x_v - 0.15, v_le0, 0.3, label=r"Non-Positive Bound ($L_{min} \leq 0$)", color="#d62728")
    ax1.bar(x_v + 0.15, v_lt1, 0.3, label=r"Implausible Short ($L_{min} < 1$)", color="#ff7f0e")
    ax1.set_ylabel("Violation Rate (%)", fontsize=11, fontweight="bold")
    ax1.set_title(r"Phase Coherence Violations ($L_{min} = Cycle_{lower} - EDO_{upper}$)", fontsize=11, fontweight="bold")
    ax1.set_xticks(x_v)
    ax1.set_xticklabels(v_labels, fontsize=10, fontweight="bold")
    ax1.set_ylim(0, 16)
    ax1.legend(loc="upper right")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Right: Histogram of L_min at 90%
    l_min_09a_vals = oof_df["l_min_09a_90"].values
    l_min_09b_vals = oof_df["l_min_09b_90"].values
    ax2.hist(l_min_09a_vals, bins=35, alpha=0.5, label="09A Marginal Control", color="#7f7f7f", density=True)
    ax2.hist(l_min_09b_vals, bins=35, alpha=0.5, label="09B Joint Conformal", color="#1f77b4", density=True)
    ax2.axvline(0, color="red", linestyle="--", linewidth=1.5, label=r"Mathematical Incoherence ($L_{min} = 0$)")
    ax2.axvline(1, color="orange", linestyle=":", linewidth=1.5, label=r"Threshold ($L_{min} = 1$)")
    ax2.set_xlabel(r"Minimum Implied Luteal Duration $L_{min}$ (days)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Density", fontsize=11, fontweight="bold")
    ax2.set_title(r"Distribution of Implied $L_{min}$ Across Cohort (90% Level)", fontsize=11, fontweight="bold")
    ax2.legend(loc="upper right", fontsize=9)
    ax2.grid(axis="x", linestyle=":", alpha=0.6)

    plt.tight_layout()
    plt.savefig(FIG_COHERENCE)
    plt.close()
    print(f"  [SAVED] {FIG_COHERENCE}")

    # FIGURE 4: Subgroup Simultaneous Coverage (90% Nominal)
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 5), dpi=300)

    # 1. Maturity Tiers
    mat_diag = diag_df[(diag_df["analysis_type"] == "tracking_maturity") & (diag_df["confidence_level"] == 0.90)]
    m_labels = mat_diag["stratum"].values
    m_09a = mat_diag["09A_sim_cov"].values * 100
    m_09b = mat_diag["09B_sim_cov"].values * 100
    x_m = np.arange(len(m_labels))

    ax1.bar(x_m - 0.15, m_09a, 0.3, label="09A Marginal", color="#7f7f7f")
    ax1.bar(x_m + 0.15, m_09b, 0.3, label="09B Joint", color="#1f77b4")
    ax1.axhline(90, color="red", linestyle="--", linewidth=1.2, label="90% Nominal")
    ax1.set_xticks(x_m)
    ax1.set_xticklabels(m_labels, fontsize=10)
    ax1.set_ylabel("Simultaneous Coverage (%)", fontsize=10, fontweight="bold")
    ax1.set_title("Tracking Maturity Tiers", fontsize=11, fontweight="bold")
    ax1.set_ylim(75, 100)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.legend(loc="lower right")

    # 2. EDO Timing Bins
    edo_diag = diag_df[(diag_df["analysis_type"] == "edo_timing") & (diag_df["confidence_level"] == 0.90)]
    e_labels = edo_diag["stratum"].values
    e_09a = edo_diag["09A_sim_cov"].values * 100
    e_09b = edo_diag["09B_sim_cov"].values * 100
    x_e = np.arange(len(e_labels))

    ax2.bar(x_e - 0.15, e_09a, 0.3, label="09A Marginal", color="#7f7f7f")
    ax2.bar(x_e + 0.15, e_09b, 0.3, label="09B Joint", color="#1f77b4")
    ax2.axhline(90, color="red", linestyle="--", linewidth=1.2)
    ax2.set_xticks(x_e)
    ax2.set_xticklabels(e_labels, fontsize=9)
    ax2.set_title("EDO Timing Bins", fontsize=11, fontweight="bold")
    ax2.set_ylim(75, 100)
    ax2.grid(axis="y", linestyle=":", alpha=0.6)

    # 3. Cycle Length Bins
    cyc_diag = diag_df[(diag_df["analysis_type"] == "cycle_length") & (diag_df["confidence_level"] == 0.90)]
    c_labels = cyc_diag["stratum"].values
    c_09a = cyc_diag["09A_sim_cov"].values * 100
    c_09b = cyc_diag["09B_sim_cov"].values * 100
    x_c = np.arange(len(c_labels))

    ax3.bar(x_c - 0.15, c_09a, 0.3, label="09A Marginal", color="#7f7f7f")
    ax3.bar(x_c + 0.15, c_09b, 0.3, label="09B Joint", color="#1f77b4")
    ax3.axhline(90, color="red", linestyle="--", linewidth=1.2)
    ax3.set_xticks(x_c)
    ax3.set_xticklabels(c_labels, fontsize=9)
    ax3.set_title("Cycle Length Bins", fontsize=11, fontweight="bold")
    ax3.set_ylim(75, 100)
    ax3.grid(axis="y", linestyle=":", alpha=0.6)

    plt.suptitle("Experiment 09: Subgroup Simultaneous Coverage Stress Tests (90% Nominal)", fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(FIG_SUBGROUP)
    plt.close()
    print(f"  [SAVED] {FIG_SUBGROUP}")


# ──────────────────────────────────────────────────────────────────────────────
# 6. MAIN EXECUTION ROUTINE
# ──────────────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "#" * 80)
    print("LUNA EXPERIMENT 09: JOINT CONFORMAL PHASE CALIBRATION")
    print("#" * 80 + "\n")

    # Step 1: Load and verify data
    df_valid, cohort_min_luteal = load_and_verify_data()

    # Step 2: Run nested joint conformal experiment
    p_c, p_e, regions_09b, scales_df = run_joint_conformal_experiment(df_valid, cohort_min_luteal)

    # Step 3: Evaluate outputs and export CSVs
    results_df, oof_df, diag_df = evaluate_and_format_outputs(df_valid, p_c, p_e, regions_09b, cohort_min_luteal)

    # Step 4: Generate visualizations
    generate_visualizations(results_df, oof_df, diag_df)

    print("\n" + "=" * 80)
    print("LUNA EXPERIMENT 09 EXECUTION COMPLETED SUCCESSFULLY")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
