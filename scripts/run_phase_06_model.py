"""
LUNA Experiment 06: Physiological Phase Duration & Ovulation Estimation
======================================================================

This script implements the primary physiological prediction experiment:
Predicting next-cycle ovulation timing (target_next_ovulation_day / EDO_{t+1})
from historical cycle information available before cycle t+1 begins.

Dataset:
  - Canonical dataset: data/processed/luna_ml_ready.csv
  - Merged with deduplicated next-cycle EDO from FedCycleData071012__2_.sav
  - Evaluated on valid ovulatory cycles (N = 1,358 across 147 participants)
  - Canonical 5-fold GroupKFold by ClientID (zero participant overlap)

Baselines:
  - Baseline A: Training Population Mean
  - Baseline B: Naive Persistence (prev_ovulation_day)
  - Baseline C: Participant Historical Mean (rolling_mean_ovulation_day)
  - Baseline D: Participant Historical Median
  - Baseline E: Physiological Cycle-Length Decomposition (04B-A pred - mean luteal)

Machine Learning Models:
  - Model 1: Leakage-Safe Ridge Regression (alpha=1.0)
  - Model 2: Conservative LightGBM Regressor (depth=3, leaves=7, lr=0.03)
"""

from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import lightgbm as lgb

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_SAV_PATH = PROJECT_ROOT / "FedCycleData071012__2_.sav"
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
SHRINKAGE_04B_OOF_PATH = PROJECT_ROOT / "experiments" / "shrinkage_04b_oof_predictions.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

RESULTS_CSV = OUTPUT_DIR / "phase_06_results.csv"
OOF_CSV = OUTPUT_DIR / "phase_06_oof_predictions.csv"
DIAGNOSTICS_CSV = OUTPUT_DIR / "phase_06_diagnostics.csv"

TARGET_COL = "target_next_ovulation_day"
CLIENT_COL = "ClientID"


# ──────────────────────────────────────────────────────────────────────────────
# 1. LOAD & ALIGN PHYSIOLOGICAL TARGET WITH CANONICAL FOLDS
# ──────────────────────────────────────────────────────────────────────────────

def load_and_prepare_data():
    print("=" * 80)
    print("STEP 1: LOADING DATA & ALIGNING PHYSIOLOGICAL TARGET")
    print("=" * 80)

    assert RAW_SAV_PATH.exists(), f"Missing raw file: {RAW_SAV_PATH}"
    assert PROCESSED_CSV_PATH.exists(), f"Missing processed file: {PROCESSED_CSV_PATH}"
    assert BASELINE_OOF_PATH.exists(), f"Missing baseline OOF file: {BASELINE_OOF_PATH}"

    df_raw, _ = pyreadstat.read_sav(str(RAW_SAV_PATH))
    df_proc = pd.read_csv(PROCESSED_CSV_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)

    df_proc["fold"] = base_oof["fold"].values
    df_proc["row_index"] = np.arange(len(df_proc))

    # Deduplicate raw dataset matching canonical logic
    df_dedup = df_raw.drop_duplicates(subset=["ClientID", "CycleNumber"], keep="first").copy()
    df_dedup = df_dedup.sort_values(["ClientID", "CycleNumber"]).reset_index(drop=True)

    # Shift raw physiological variables within ClientID
    df_dedup[TARGET_COL] = df_dedup.groupby("ClientID")["EstimatedDayofOvulation"].shift(-1)
    df_dedup["target_next_luteal_phase"] = df_dedup.groupby("ClientID")["LengthofLutealPhase"].shift(-1)
    df_dedup["target_next_had_peak"] = df_dedup.groupby("ClientID")["CycleWithPeakorNot"].shift(-1)

    # Merge onto df_proc
    m = pd.merge(
        df_proc,
        df_dedup[["ClientID", "CycleNumber", TARGET_COL, "target_next_luteal_phase", "target_next_had_peak"]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )

    # Add 04B-A cycle prediction if available
    if SHRINKAGE_04B_OOF_PATH.exists():
        oof_04b = pd.read_csv(SHRINKAGE_04B_OOF_PATH)
        m["pred_cycle_length_04b"] = oof_04b["pred_04b_param"].values
    else:
        m["pred_cycle_length_04b"] = m["rolling_mean_cycle_length"].values

    print(f"Total canonical cycle rows: {len(m)}")
    print(f"Rows with non-null target_next_ovulation_day: {m[TARGET_COL].notnull().sum()} ({m[TARGET_COL].notnull().mean()*100:.2f}%)")
    print(f"Rows missing target (anovulatory/no peak): {m[TARGET_COL].isnull().sum()} ({m[TARGET_COL].isnull().mean()*100:.2f}%)")

    # Filter to valid ovulatory cycles for modeling
    df_valid = m[m[TARGET_COL].notnull()].copy().reset_index(drop=True)
    print(f"Usable ovulatory dataset for Experiment 06: {len(df_valid)} rows across {df_valid[CLIENT_COL].nunique()} participants.")

    # Verify zero participant overlap across canonical folds
    for f in range(1, 6):
        tr_clients = set(df_valid[df_valid["fold"] != f][CLIENT_COL])
        val_clients = set(df_valid[df_valid["fold"] == f][CLIENT_COL])
        overlap = tr_clients.intersection(val_clients)
        assert len(overlap) == 0, f"Fold {f} has participant overlap: {overlap}"
    print("  [OK] Zero participant overlap verified across all 5 folds.\n")

    return df_valid


# ──────────────────────────────────────────────────────────────────────────────
# 2. FEATURE SELECTION & LEAKAGE QUARANTINE
# ──────────────────────────────────────────────────────────────────────────────

def get_feature_columns():
    """
    Returns leakage-safe feature subsets available at the end of cycle t.
    Target variables (cycle t+1 outcomes) are strictly excluded.
    """
    numeric_features = [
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
        "prev_menses_length",
        "rolling_mean_menses_length",
        "prev_ovulation_day",
        "rolling_mean_ovulation_day",
        "prev_luteal_phase_length",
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
        "client_height",
        "client_weight",
        "client_pregnancies",
        "client_living_children",
        "client_miscarriages",
        "client_abortions",
        "client_breastfeeding",
        "client_education_years",
    ]

    categorical_features = [
        "prev_reproductive_category",
        "client_method_nfp",
        "client_marital_status",
        "client_ethnicity",
        "study_group",
    ]

    return numeric_features, categorical_features


# ──────────────────────────────────────────────────────────────────────────────
# 3. RUN BASELINES & ML MODELS ON CANONICAL 5-FOLD GROUPKFOLD
# ──────────────────────────────────────────────────────────────────────────────

def run_experiment(df):
    print("=" * 80)
    print("STEP 2: RUNNING BASELINES & MACHINE LEARNING MODELS")
    print("=" * 80)

    actual = df[TARGET_COL].values
    num_cols, cat_cols = get_feature_columns()

    # Pre-allocate prediction arrays
    pred_pop_mean = np.zeros(len(df))
    pred_naive_persistence = np.zeros(len(df))
    pred_hist_mean = np.zeros(len(df))
    pred_hist_median = np.zeros(len(df))
    pred_physio_decomp = np.zeros(len(df))
    pred_ridge = np.zeros(len(df))
    pred_lgb = np.zeros(len(df))

    fold_metrics = []
    lgb_feature_importances = []

    for fold in range(1, 6):
        tr_mask = (df["fold"] != fold).values
        val_mask = (df["fold"] == fold).values

        df_tr = df[tr_mask].copy()
        df_val = df[val_mask].copy()

        y_tr = actual[tr_mask]
        y_val = actual[val_mask]

        # ──────────────────────────────────────────────────────────────────────
        # A. Baseline Models
        # ──────────────────────────────────────────────────────────────────────
        # Baseline A: Population Mean
        mu_tr = float(y_tr.mean())
        pred_pop_mean[val_mask] = mu_tr

        # Baseline B: Naive Persistence (prev_ovulation_day)
        # If prev_ovulation_day is NaN (e.g. prior cycle anovulatory), fallback to participant rolling mean or mu_tr
        prev_ov_val = df_val["prev_ovulation_day"].values.copy()
        for idx in range(len(prev_ov_val)):
            if np.isnan(prev_ov_val[idx]):
                rm = df_val["rolling_mean_ovulation_day"].values[idx]
                prev_ov_val[idx] = rm if not np.isnan(rm) else mu_tr
        pred_naive_persistence[val_mask] = prev_ov_val

        # Baseline C: Participant Historical Mean (rolling_mean_ovulation_day)
        # If NaN (cold start), fallback to training population mean
        hist_m_val = df_val["rolling_mean_ovulation_day"].values.copy()
        hist_m_val[np.isnan(hist_m_val)] = mu_tr
        pred_hist_mean[val_mask] = hist_m_val

        # Baseline D: Participant Historical Median
        # Compute expanding median of prev_ovulation_day for each participant
        hist_med_val = np.zeros(len(df_val))
        for i, (_, row) in enumerate(df_val.iterrows()):
            c_id = row[CLIENT_COL]
            c_num = row["CycleNumber"]
            # Look up past observed ovulation days of this participant up to cycle t
            client_history = df[(df[CLIENT_COL] == c_id) & (df["CycleNumber"] <= c_num)]["prev_ovulation_day"].dropna()
            if len(client_history) > 0:
                hist_med_val[i] = client_history.median()
            else:
                hist_med_val[i] = mu_tr
        pred_hist_median[val_mask] = hist_med_val

        # Baseline E: Physiological Heuristic (04B-A Cycle Prediction - Mean Luteal Phase)
        mean_luteal_tr = float(df_tr["prev_luteal_phase_length"].dropna().mean())
        pred_physio_decomp[val_mask] = df_val["pred_cycle_length_04b"].values - mean_luteal_tr

        # ──────────────────────────────────────────────────────────────────────
        # B. Machine Learning Models
        # ──────────────────────────────────────────────────────────────────────
        # Prepare tabular features
        X_tr_raw = df_tr[num_cols + cat_cols].copy()
        X_val_raw = df_val[num_cols + cat_cols].copy()

        # One-hot encode categoricals using training categories
        X_tr_dummies = pd.get_dummies(X_tr_raw, columns=cat_cols, drop_first=True)
        X_val_dummies = pd.get_dummies(X_val_raw, columns=cat_cols, drop_first=True)
        X_val_dummies = X_val_dummies.reindex(columns=X_tr_dummies.columns, fill_value=0)

        # Impute and Scale for Ridge
        imputer = SimpleImputer(strategy="median")
        scaler = StandardScaler()

        X_tr_imp = imputer.fit_transform(X_tr_dummies)
        X_val_imp = imputer.transform(X_val_dummies)

        X_tr_scaled = scaler.fit_transform(X_tr_imp)
        X_val_scaled = scaler.transform(X_val_imp)

        # Fit Ridge Regression
        ridge = Ridge(alpha=1.0, random_state=42)
        ridge.fit(X_tr_scaled, y_tr)
        pred_ridge[val_mask] = ridge.predict(X_val_scaled)

        # Fit Conservative LightGBM
        # LightGBM handles missing values natively
        lgb_params = {
            "objective": "regression",
            "metric": "mae",
            "learning_rate": 0.03,
            "max_depth": 3,
            "num_leaves": 7,
            "min_child_samples": 20,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "random_state": 42,
            "verbose": -1,
            "n_estimators": 100
        }
        lgb_model = lgb.LGBMRegressor(**lgb_params)
        lgb_model.fit(X_tr_dummies, y_tr)
        pred_lgb[val_mask] = lgb_model.predict(X_val_dummies)

        lgb_feature_importances.append(pd.Series(lgb_model.feature_importances_, index=X_tr_dummies.columns))

        # Fold MAE tracking
        fold_metrics.append({
            "fold": fold,
            "N_val": len(y_val),
            "mae_pop_mean": mean_absolute_error(y_val, pred_pop_mean[val_mask]),
            "mae_naive_persistence": mean_absolute_error(y_val, pred_naive_persistence[val_mask]),
            "mae_hist_mean": mean_absolute_error(y_val, pred_hist_mean[val_mask]),
            "mae_hist_median": mean_absolute_error(y_val, pred_hist_median[val_mask]),
            "mae_physio_decomp": mean_absolute_error(y_val, pred_physio_decomp[val_mask]),
            "mae_ridge": mean_absolute_error(y_val, pred_ridge[val_mask]),
            "mae_lgb": mean_absolute_error(y_val, pred_lgb[val_mask]),
        })

        print(f"  Fold {fold} (N={len(y_val)}): HistMean MAE={fold_metrics[-1]['mae_hist_mean']:.4f} | Physio MAE={fold_metrics[-1]['mae_physio_decomp']:.4f} | Ridge MAE={fold_metrics[-1]['mae_ridge']:.4f} | LightGBM MAE={fold_metrics[-1]['mae_lgb']:.4f}")

    print("\n" + "=" * 80)
    print("STEP 3: EVALUATING FULL OUT-OF-FOLD METRICS (N = 1,358)")
    print("=" * 80)

    models_preds = {
        "Population Mean": pred_pop_mean,
        "Naive Persistence": pred_naive_persistence,
        "Participant Historical Mean": pred_hist_mean,
        "Participant Historical Median": pred_hist_median,
        "Physiological Heuristic (LOC - 13.3d)": pred_physio_decomp,
        "Ridge Regression (alpha=1.0)": pred_ridge,
        "LightGBM Regressor": pred_lgb,
    }

    summary_rows = []
    for name, p in models_preds.items():
        mae = mean_absolute_error(actual, p)
        rmse = np.sqrt(mean_squared_error(actual, p))
        r2 = r2_score(actual, p)

        # Accuracies
        err = np.abs(actual - p)
        exact_acc = (err < 0.5).mean() * 100
        pm1_acc = (err <= 1.0).mean() * 100
        pm2_acc = (err <= 2.0).mean() * 100

        # Fold mean and std
        fold_maes = [fold_metrics[f-1][f"mae_{'pop_mean' if 'Pop' in name else ('naive_persistence' if 'Naive' in name else ('hist_mean' if 'Mean' in name and 'Hist' in name else ('hist_median' if 'Median' in name else ('physio_decomp' if 'Physio' in name else ('ridge' if 'Ridge' in name else 'lgb')))))}"] for f in range(1, 6)]

        summary_rows.append({
            "Model": name,
            "OOF_MAE": mae,
            "OOF_RMSE": rmse,
            "OOF_R2": r2,
            "Fold_MAE_Mean": np.mean(fold_maes),
            "Fold_MAE_Std": np.std(fold_maes, ddof=1),
            "Exact_Day_Pct": exact_acc,
            "PlusMinus_1d_Pct": pm1_acc,
            "PlusMinus_2d_Pct": pm2_acc,
        })

    results_df = pd.DataFrame(summary_rows)
    results_df.to_csv(RESULTS_CSV, index=False)
    print(f"  [SAVED] Experiment 06 results table exported to: {RESULTS_CSV}\n")
    print(results_df[["Model", "OOF_MAE", "OOF_RMSE", "OOF_R2", "PlusMinus_1d_Pct", "PlusMinus_2d_Pct"]].to_string(index=False))
    print()

    # ──────────────────────────────────────────────────────────────────────────
    # C. Maturity Stratification Analysis
    # ──────────────────────────────────────────────────────────────────────────
    print("=" * 80)
    print("MATURITY-STRATIFIED PERFORMANCE (MAE in Days):")
    print("=" * 80)
    def assign_mat(t):
        if t == 1: return "t=1"
        if t == 2: return "t=2"
        if t == 3: return "t=3"
        return "t>=4"
    df["maturity"] = df["cycle_history_count"].apply(assign_mat)

    maturity_rows = []
    for mat in ["t=1", "t=2", "t=3", "t>=4"]:
        sub_mask = (df["maturity"] == mat).values
        n_sub = sub_mask.sum()
        y_sub = actual[sub_mask]

        m_res = {"Maturity": mat, "N": n_sub}
        for name, p in models_preds.items():
            m_res[name] = mean_absolute_error(y_sub, p[sub_mask])
        maturity_rows.append(m_res)

    mat_df = pd.DataFrame(maturity_rows)
    print(mat_df[["Maturity", "N", "Population Mean", "Naive Persistence", "Participant Historical Mean", "Physiological Heuristic (LOC - 13.3d)", "Ridge Regression (alpha=1.0)", "LightGBM Regressor"]].to_string(index=False))
    print()

    # ──────────────────────────────────────────────────────────────────────────
    # D. Save OOF Predictions & Detailed Diagnostics
    # ──────────────────────────────────────────────────────────────────────────
    oof_df = pd.DataFrame({
        "row_index": df["row_index"].values,
        "ClientID": df[CLIENT_COL].values,
        "CycleNumber": df["CycleNumber"].values,
        "cycle_history_count": df["cycle_history_count"].values,
        "maturity": df["maturity"].values,
        "fold": df["fold"].values,
        "target_next_ovulation_day": actual,
        "pred_pop_mean": pred_pop_mean,
        "pred_naive_persistence": pred_naive_persistence,
        "pred_hist_mean": pred_hist_mean,
        "pred_hist_median": pred_hist_median,
        "pred_physio_decomp": pred_physio_decomp,
        "pred_ridge": pred_ridge,
        "pred_lgb": pred_lgb,
        "abs_err_hist_mean": np.abs(actual - pred_hist_mean),
        "abs_err_physio": np.abs(actual - pred_physio_decomp),
        "abs_err_ridge": np.abs(actual - pred_ridge),
        "abs_err_lgb": np.abs(actual - pred_lgb),
    })
    oof_df.to_csv(OOF_CSV, index=False)
    oof_df.to_csv(DIAGNOSTICS_CSV, index=False)
    print(f"  [SAVED] Out-of-fold predictions exported to: {OOF_CSV}")
    print(f"  [SAVED] Diagnostics dataset exported to: {DIAGNOSTICS_CSV}\n")

    # ──────────────────────────────────────────────────────────────────────────
    # E. Feature Importance Analysis for LightGBM
    # ──────────────────────────────────────────────────────────────────────────
    mean_fi = pd.concat(lgb_feature_importances, axis=1).mean(axis=1).sort_values(ascending=False)
    print("=" * 80)
    print("LIGHTGBM TOP 15 PREDICTIVE FEATURES (Mean Split Gain / Count):")
    print("=" * 80)
    for feat, imp in mean_fi.head(15).items():
        print(f"  {feat:35s}: {imp:6.2f}")
    print()

    # ──────────────────────────────────────────────────────────────────────────
    # F. Visualizations
    # ──────────────────────────────────────────────────────────────────────────
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        # Plot 4: Baseline vs Model MAE comparison
        fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)
        models_order = [
            "Pop Mean", "Persistence", "Hist Mean", "Hist Median", 
            "Physio Decomp", "Ridge", "LightGBM"
        ]
        maes = results_df["OOF_MAE"].values
        colors = ["#888888", "#aaaaaa", "#1f77b4", "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]

        bars = ax.bar(models_order, maes, color=colors, edgecolor="black", alpha=0.85)
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, h + 0.03, f"{h:.3f}d", ha="center", fontsize=8.5)

        ax.set_ylabel("Out-of-Fold MAE (Days)")
        ax.set_title("Ovulation Day Prediction Error Across Models (N = 1,358)", fontweight="bold")
        ax.set_ylim(0, max(maes) * 1.15)
        ax.grid(axis="y", linestyle=":", alpha=0.6)
        plt.xticks(rotation=20, ha="right")
        plt.tight_layout()
        p4 = FIGURES_DIR / "phase_06_model_comparison_mae.png"
        plt.savefig(p4)
        plt.close()
        print(f"  [SAVED] Figure 4: {p4}")

        # Plot 5: MAE by Maturity
        fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=300)
        m_tiers = ["t=1", "t=2", "t=3", "t>=4"]
        x_m = np.arange(len(m_tiers))
        w = 0.2
        ax.bar(x_m - 1.5*w, mat_df["Participant Historical Mean"], width=w, label="Hist Mean", color="#1f77b4")
        ax.bar(x_m - 0.5*w, mat_df["Physiological Heuristic (LOC - 13.3d)"], width=w, label="Physio Decomp", color="#ff7f0e")
        ax.bar(x_m + 0.5*w, mat_df["Ridge Regression (alpha=1.0)"], width=w, label="Ridge", color="#2ca02c")
        ax.bar(x_m + 1.5*w, mat_df["LightGBM Regressor"], width=w, label="LightGBM", color="#d62728")

        ax.set_xticks(x_m)
        ax.set_xticklabels(["Cycle 1 (t=1)\n(N=133)", "Cycle 2 (t=2)\n(N=124)", "Cycle 3 (t=3)\n(N=115)", "Cycle 4+ (t>=4)\n(N=986)"])
        ax.set_ylabel("MAE (Days)")
        ax.set_title("Ovulation Day Prediction Error by Tracking Maturity", fontweight="bold")
        ax.legend()
        ax.grid(axis="y", linestyle=":", alpha=0.6)
        plt.tight_layout()
        p5 = FIGURES_DIR / "phase_06_maturity_mae.png"
        plt.savefig(p5)
        plt.close()
        print(f"  [SAVED] Figure 5: {p5}\n")

    except Exception as e:
        print(f"  [WARNING] Plot generation failed: {e}\n")

    return results_df, mat_df, oof_df


if __name__ == "__main__":
    df_valid = load_and_prepare_data()
    run_experiment(df_valid)
