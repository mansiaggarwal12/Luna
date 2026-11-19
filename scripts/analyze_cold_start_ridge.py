"""
Pre-Experiment 04A Diagnostic: Explain Cold-Start Ridge Improvement
===================================================================

This script performs a rigorous, deterministic diagnostic analysis of why
Ridge regression improves cold-start (t=1, cycle_history_count == 1) cycle
length predictions over the Participant Historical Mean (Naive Persistence) baseline.

Key diagnostic inquiries:
1. Feature availability audit (Intake vs. Cycle History vs. Excluded).
2. Ridge coefficient inspection and stability across canonical 5 folds.
3. Univariate association between intake features and target_next_cycle_length at t=1.
4. Counterfactual prediction decomposition (Shrinkage + Cycle 1 vs. Intake).
5. Paired error distribution, stability checks, and 10,000 bootstrap CI (seed=42).
6. Missingness analysis for onboarding attributes.

Outputs:
- experiments/cold_start_ridge_diagnostic.csv
- experiments/cold_start_subgroup_diagnostic.csv
- experiments/cold_start_ablation_diagnostic.csv
"""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.linear_model import Ridge

# ──────────────────────────────────────────────────────────────────────────────
# 0. CONFIGURATION & PATHS
# ──────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
BASELINE_OOF_PATH = PROJECT_ROOT / "experiments" / "baseline_oof_predictions.csv"
RIDGE_OOF_PATH = PROJECT_ROOT / "experiments" / "ridge_oof_predictions.csv"
RIDGE_COEF_PATH = PROJECT_ROOT / "experiments" / "ridge_coefficients.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"

FEATURE_DIAG_CSV = OUTPUT_DIR / "cold_start_ridge_diagnostic.csv"
SUBGROUP_DIAG_CSV = OUTPUT_DIR / "cold_start_subgroup_diagnostic.csv"
ABLATION_DIAG_CSV = OUTPUT_DIR / "cold_start_ablation_diagnostic.csv"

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

ALL_RIDGE_FEATURES = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
TARGET = "target_next_cycle_length"

INTAKE_NUMERICAL = ["client_age", "client_bmi", "client_pregnancies", "study_group"]
INTAKE_CATEGORICAL = ["client_breastfeeding", "client_method_nfp", "client_ethnicity"]
ALL_INTAKE = INTAKE_NUMERICAL + INTAKE_CATEGORICAL

EXCLUDED_INTAKE = [
    "client_height",
    "client_weight",
    "client_living_children",
    "client_miscarriages",
    "client_abortions",
    "client_marital_status",
    "client_education_years",
]


# ──────────────────────────────────────────────────────────────────────────────
# 1. LOAD DATA & VERIFY INTEGRITY
# ──────────────────────────────────────────────────────────────────────────────

def load_data():
    print("=" * 70)
    print("STEP 1: LOADING DATA & VERIFYING COLD-START REPRODUCTION")
    print("=" * 70)

    df = pd.read_csv(DATA_PATH)
    base_oof = pd.read_csv(BASELINE_OOF_PATH)
    ridge_oof = pd.read_csv(RIDGE_OOF_PATH)
    coefs = pd.read_csv(RIDGE_COEF_PATH)

    df["fold"] = base_oof["fold"].values

    t1_mask = df["cycle_history_count"] == 1
    t1_df = df[t1_mask].copy()
    t1_base = base_oof[t1_mask].copy()
    t1_ridge = ridge_oof[t1_mask].copy()

    assert len(t1_df) == 148, f"Expected 148 cold start rows, got {len(t1_df)}"

    actual = t1_df[TARGET].values
    hist_pred = t1_base["pred_participant_hist_mean"].values
    ridge_pred = t1_ridge["pred_ridge"].values

    mae_hist = np.abs(actual - hist_pred).mean()
    mae_ridge = np.abs(actual - ridge_pred).mean()
    diff = mae_hist - mae_ridge

    print(f"Cold-start observations (t=1): {len(t1_df)}")
    print(f"Participant Historical Mean MAE: {mae_hist:.4f} days")
    print(f"Ridge Regression MAE:          {mae_ridge:.4f} days")
    print(f"Ridge Improvement (delta MAE): {diff:.4f} days")

    assert np.isclose(mae_hist, 2.79054054, atol=1e-4)
    assert np.isclose(mae_ridge, 2.60858639, atol=1e-4)
    assert np.isclose(diff, 0.18195415, atol=1e-4)
    print("  [OK] Canonical cold-start metrics successfully replicated exactly.\n")

    return df, t1_df, coefs, actual, hist_pred, ridge_pred


# ──────────────────────────────────────────────────────────────────────────────
# 2. FEATURE AVAILABILITY AUDIT
# ──────────────────────────────────────────────────────────────────────────────

def audit_features(df):
    print("=" * 70)
    print("STEP 2: COLD-START FEATURE AVAILABILITY AUDIT")
    print("=" * 70)

    audit_records = []
    for col in df.columns:
        if col in ["ClientID", "CycleNumber", "cycle_history_count", "row_index", "fold"]:
            category = "GROUPING_TRACEABILITY"
            intake_status = "NOT_INTAKE"
            notes = "Identifier or sequence tracking variable."
        elif col == TARGET:
            category = "TARGET"
            intake_status = "NOT_INTAKE"
            notes = "Prediction objective (duration of cycle t+1)."
        elif col in ALL_INTAKE:
            category = "MODEL_FEATURE_INTAKE"
            intake_status = "GENUINE_INTAKE"
            notes = "Recorded on study enrollment questionnaire before cycle tracking."
        elif col in EXCLUDED_INTAKE:
            category = "EXCLUDED_INTAKE"
            intake_status = "GENUINE_INTAKE_EXCLUDED"
            notes = "Recorded on baseline intake survey, but excluded from Ridge model contract."
        elif col == "prev_reproductive_category":
            category = "CYCLE_OBSERVATION_EXCLUDED"
            intake_status = "NOT_INTAKE"
            notes = "Cycle t reproductive category classified by study protocol during cycle t."
        else:
            category = "CYCLE_OBSERVATION_FEATURE"
            intake_status = "NOT_INTAKE"
            notes = "Derived from completed cycle observations (lengths, monitor readings, intercourse)."

        audit_records.append({
            "column": col,
            "category": category,
            "intake_status": intake_status,
            "in_ridge_model": col in ALL_RIDGE_FEATURES,
            "notes": notes
        })

    audit_df = pd.DataFrame(audit_records)
    intake_count = (audit_df["intake_status"] == "GENUINE_INTAKE").sum()
    excluded_intake_count = (audit_df["intake_status"] == "GENUINE_INTAKE_EXCLUDED").sum()
    not_intake_count = (audit_df["intake_status"] == "NOT_INTAKE").sum()
    print(f"Total columns audited: {len(audit_df)}")
    print(f"  - Genuine intake features in Ridge: {intake_count}")
    print(f"  - Genuine intake features excluded from Ridge: {excluded_intake_count}")
    print(f"  - Non-intake cycle/target/metadata columns: {not_intake_count}\n")
    return audit_df


# ──────────────────────────────────────────────────────────────────────────────
# 3. UNIVARIATE ANALYSIS ON COLD-START SAMPLE (t=1, n=148)
# ──────────────────────────────────────────────────────────────────────────────

def univariate_analysis(t1_df):
    print("=" * 70)
    print("STEP 3: UNIVARIATE DESCRIPTIVE ANALYSIS (t=1, n=148)")
    print("=" * 70)

    target = t1_df[TARGET]
    records = []

    # Numerical features in Ridge
    for col in INTAKE_NUMERICAL:
        s = t1_df[col]
        valid_idx = s.dropna().index
        n_valid = len(valid_idx)
        n_miss = s.isna().sum()
        pct_miss = s.isna().mean() * 100

        pr, pp = stats.pearsonr(s.loc[valid_idx], target.loc[valid_idx])
        sr, sp = stats.spearmanr(s.loc[valid_idx], target.loc[valid_idx])

        records.append({
            "feature": col,
            "feature_type": "NUMERICAL",
            "in_ridge": True,
            "n_valid": n_valid,
            "n_missing": n_miss,
            "pct_missing": round(pct_miss, 2),
            "pearson_r": round(pr, 4),
            "pearson_p": round(pp, 4),
            "spearman_rho": round(sr, 4),
            "spearman_p": round(sp, 4),
            "notes": "Intake numerical predictor in Ridge"
        })
        print(f"  {col:20s}: n={n_valid:3d}, miss={n_miss:2d} ({pct_miss:4.1f}%), r={pr:+.4f}, rho={sr:+.4f}")

    # Excluded numerical features
    for col in EXCLUDED_INTAKE:
        s = t1_df[col]
        valid_idx = s.dropna().index
        n_valid = len(valid_idx)
        n_miss = s.isna().sum()
        pct_miss = s.isna().mean() * 100

        pr, pp = stats.pearsonr(s.loc[valid_idx], target.loc[valid_idx])
        sr, sp = stats.spearmanr(s.loc[valid_idx], target.loc[valid_idx])

        records.append({
            "feature": col,
            "feature_type": "NUMERICAL_EXCLUDED",
            "in_ridge": False,
            "n_valid": n_valid,
            "n_missing": n_miss,
            "pct_missing": round(pct_miss, 2),
            "pearson_r": round(pr, 4),
            "pearson_p": round(pp, 4),
            "spearman_rho": round(sr, 4),
            "spearman_p": round(sp, 4),
            "notes": "Baseline intake survey variable excluded from Ridge"
        })
        print(f"  {col:20s}: n={n_valid:3d}, miss={n_miss:2d} ({pct_miss:4.1f}%), r={pr:+.4f}, rho={sr:+.4f} (EXCLUDED)")

    diag_df = pd.DataFrame(records)
    print()
    return diag_df


# ──────────────────────────────────────────────────────────────────────────────
# 4. RIDGE COEFFICIENT DIAGNOSTIC ACROSS FOLDS
# ──────────────────────────────────────────────────────────────────────────────

def coefficient_diagnostic(coefs, t1_df):
    print("=" * 70)
    print("STEP 4: RIDGE COEFFICIENT DIAGNOSTIC ACROSS 5 FOLDS")
    print("=" * 70)

    # Filter to intake-related features in coef table
    intake_patterns = INTAKE_NUMERICAL + INTAKE_CATEGORICAL
    intake_coefs = coefs[coefs["feature"].apply(lambda x: any(p in x for p in intake_patterns))].copy()

    piv = intake_coefs.pivot(index="feature", columns="fold", values="coefficient")
    piv["mean_coef"] = piv.mean(axis=1)
    piv["std_coef"] = piv.std(axis=1)
    piv["abs_mean_coef"] = piv["mean_coef"].abs()
    piv = piv.sort_values("abs_mean_coef", ascending=False).reset_index()

    # Calculate missingness rate among t=1 for each feature
    missingness_map = {}
    for feat in piv["feature"]:
        base_name = feat.replace("num__", "").replace("cat__", "")
        if "missingindicator_" in feat:
            raw_col = feat.split("missingindicator_")[-1]
            missingness_map[feat] = t1_df[raw_col].isna().mean() * 100
        elif any(base_name.startswith(f"{cat}_") for cat in INTAKE_CATEGORICAL):
            for cat in INTAKE_CATEGORICAL:
                if base_name.startswith(f"{cat}_"):
                    missingness_map[feat] = t1_df[cat].isna().mean() * 100
                    break
        elif base_name in t1_df.columns:
            missingness_map[feat] = t1_df[base_name].isna().mean() * 100
        else:
            missingness_map[feat] = 0.0

    piv["pct_missing_t1"] = piv["feature"].map(missingness_map).round(2)

    print(f"{'Feature':42s} | {'Mean Coef':10s} | {'Std Coef':9s} | {'Miss% t=1':9s}")
    print("-" * 75)
    for _, r in piv.iterrows():
        print(f"{r['feature']:42s} | {r['mean_coef']:+10.4f} | {r['std_coef']:9.4f} | {r['pct_missing_t1']:8.1f}%")
    print()
    return piv


# ──────────────────────────────────────────────────────────────────────────────
# 5. COUNTERFACTUAL DECOMPOSITION / ABLATION ANALYSIS
# ──────────────────────────────────────────────────────────────────────────────

def counterfactual_ablation(df, t1_df):
    print("=" * 70)
    print("STEP 5: COUNTERFACTUAL PREDICTION ABLATION AT t=1")
    print("=" * 70)

    records = []
    for fold in range(1, 6):
        train_df = df[df["fold"] != fold]
        val_df = df[(df["fold"] == fold) & (df["cycle_history_count"] == 1)]

        num_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", StandardScaler())
        ])
        cat_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False))
        ])
        preprocessor = ColumnTransformer([
            ("num", num_pipeline, NUMERICAL_FEATURES),
            ("cat", cat_pipeline, CATEGORICAL_FEATURES)
        ])
        model = Pipeline([
            ("preprocessor", preprocessor),
            ("regressor", Ridge(alpha=1.0))
        ])
        model.fit(train_df[ALL_RIDGE_FEATURES], train_df[TARGET])

        reg = model.named_steps["regressor"]
        prep = model.named_steps["preprocessor"]

        num_trans = prep.named_transformers_["num"]
        num_imputer = num_trans.named_steps["imputer"]
        num_feature_names = list(NUMERICAL_FEATURES)
        if hasattr(num_imputer, "indicator_") and num_imputer.indicator_ is not None:
            ind_cols = [f"missingindicator_{NUMERICAL_FEATURES[i]}" for i in num_imputer.indicator_.features_]
            num_feature_names += ind_cols

        cat_trans = prep.named_transformers_["cat"]
        cat_encoder = cat_trans.named_steps["encoder"]
        cat_feature_names = cat_encoder.get_feature_names_out(CATEGORICAL_FEATURES).tolist()

        all_feature_names = [f"num__{f}" for f in num_feature_names] + [f"cat__{f}" for f in cat_feature_names]

        X_val_trans = prep.transform(val_df[ALL_RIDGE_FEATURES])
        preds = model.predict(val_df[ALL_RIDGE_FEATURES])
        comp = X_val_trans * reg.coef_
        intercept = reg.intercept_

        for i, idx in enumerate(val_df.index):
            c_cycle1 = 0.0
            c_intake = 0.0
            c_ind = 0.0
            for j, fname in enumerate(all_feature_names):
                val = comp[i, j]
                is_ind = "missingindicator" in fname
                is_in = any(f"num__{k}" == fname or fname.startswith(f"cat__{k}_") for k in ALL_INTAKE)
                if is_ind:
                    c_ind += val
                elif is_in:
                    c_intake += val
                else:
                    c_cycle1 += val

            records.append({
                "ClientID": val_df.loc[idx, "ClientID"],
                "fold": fold,
                "actual": val_df.loc[idx, TARGET],
                "pred_hist_mean": val_df.loc[idx, "rolling_mean_cycle_length"],
                "pred_full_ridge": preds[i],
                "pred_pop_mean": intercept,
                "pred_ridge_no_intake": intercept + c_cycle1 + c_ind,
                "pred_ridge_intake_only": intercept + c_intake,
                "contrib_cycle1": c_cycle1,
                "contrib_intake": c_intake,
                "contrib_ind": c_ind,
                "intercept": intercept
            })

    abl_df = pd.DataFrame(records)
    actual = abl_df["actual"].values

    mae_hist = np.abs(actual - abl_df["pred_hist_mean"].values).mean()
    mae_pop = np.abs(actual - abl_df["pred_pop_mean"].values).mean()
    mae_full = np.abs(actual - abl_df["pred_full_ridge"].values).mean()
    mae_no_intake = np.abs(actual - abl_df["pred_ridge_no_intake"].values).mean()
    mae_intake_only = np.abs(actual - abl_df["pred_ridge_intake_only"].values).mean()

    print(f"1. Participant Historical Mean (Cycle 1 Naive Persistence): MAE = {mae_hist:.4f} days")
    print(f"2. Training Population Mean (Intercept only):               MAE = {mae_pop:.4f} days")
    print(f"3. Ridge WITHOUT Intake (Intercept + Cycle 1 only):          MAE = {mae_no_intake:.4f} days")
    print(f"4. Full Ridge (Exp 01: Intercept + Cycle 1 + Intake):       MAE = {mae_full:.4f} days")
    print(f"5. Ridge Intake Only (Intercept + Intake, No Cycle 1):      MAE = {mae_intake_only:.4f} days")

    delta_total = mae_hist - mae_full
    delta_cycle1_shrinkage = mae_hist - mae_no_intake
    delta_intake_incremental = mae_no_intake - mae_full
    pct_cycle1 = (delta_cycle1_shrinkage / delta_total) * 100
    pct_intake = (delta_intake_incremental / delta_total) * 100

    print("\nDecomposition of Ridge's 0.1819-day cold-start improvement:")
    print(f"  - Total Ridge Improvement over Hist Mean:      {delta_total:+.4f} days (100.0%)")
    print(f"  - Cycle 1 Autoregression + Shrinkage to Mean:  {delta_cycle1_shrinkage:+.4f} days ({pct_cycle1:.1f}%)")
    print(f"  - Incremental Contribution of Intake Features: {delta_intake_incremental:+.4f} days ({pct_intake:.1f}%)")
    print()

    summary_rows = [
        {"configuration": "Participant Historical Mean (Naive Pers)", "mae": round(mae_hist, 4), "delta_vs_hist": 0.0, "pct_of_ridge_gain": 0.0},
        {"configuration": "Training Population Mean (Intercept only)", "mae": round(mae_pop, 4), "delta_vs_hist": round(mae_hist - mae_pop, 4), "pct_of_ridge_gain": round(((mae_hist - mae_pop) / delta_total) * 100, 1)},
        {"configuration": "Ridge WITHOUT Intake (Cycle 1 + Shrinkage)", "mae": round(mae_no_intake, 4), "delta_vs_hist": round(delta_cycle1_shrinkage, 4), "pct_of_ridge_gain": round(pct_cycle1, 1)},
        {"configuration": "Full Ridge (Exp 01)", "mae": round(mae_full, 4), "delta_vs_hist": round(delta_total, 4), "pct_of_ridge_gain": 100.0},
        {"configuration": "Ridge Intake Only (No Cycle 1)", "mae": round(mae_intake_only, 4), "delta_vs_hist": round(mae_hist - mae_intake_only, 4), "pct_of_ridge_gain": round(((mae_hist - mae_intake_only) / delta_total) * 100, 1)},
    ]
    summary_df = pd.DataFrame(summary_rows)
    return abl_df, summary_df


# ──────────────────────────────────────────────────────────────────────────────
# 6. STABILITY, RESIDUAL DISTRIBUTION & 10,000 BOOTSTRAP CI
# ──────────────────────────────────────────────────────────────────────────────

def stability_analysis(t1_df, actual, hist_pred, ridge_pred):
    print("=" * 70)
    print("STEP 6: ERROR DISTRIBUTION & STABILITY CHECKS (t=1, n=148)")
    print("=" * 70)

    ae_hist = np.abs(actual - hist_pred)
    ae_ridge = np.abs(actual - ridge_pred)
    diff = ae_hist - ae_ridge

    n_ridge_wins = int((diff > 0).sum())
    n_hist_wins = int((diff < 0).sum())
    n_ties = int((diff == 0).sum())

    mean_diff = float(diff.mean())
    median_diff = float(np.median(diff))
    std_diff = float(diff.std(ddof=1))
    p25 = float(np.percentile(diff, 25))
    p75 = float(np.percentile(diff, 75))

    print(f"Sample size: {len(diff)}")
    print(f"Ridge beats Historical Mean: {n_ridge_wins} rows ({n_ridge_wins / len(diff) * 100:.1f}%)")
    print(f"Historical Mean beats Ridge: {n_hist_wins} rows ({n_hist_wins / len(diff) * 100:.1f}%)")
    print(f"Ties:                        {n_ties} rows")
    print(f"Mean Paired Improvement:     {mean_diff:+.4f} days")
    print(f"Median Paired Improvement:   {median_diff:+.4f} days")
    print(f"Std of Paired Improvement:   {std_diff:.4f} days")
    print(f"25th Percentile:             {p25:+.4f} days")
    print(f"75th Percentile:             {p75:+.4f} days")

    # 10,000 bootstrap iterations
    np.random.seed(42)
    n_boot = 10000
    boot_means = []
    for _ in range(n_boot):
        sample = np.random.choice(diff, size=len(diff), replace=True)
        boot_means.append(sample.mean())

    ci_low = float(np.percentile(boot_means, 2.5))
    ci_high = float(np.percentile(boot_means, 97.5))
    print(f"95% Bootstrap CI on t=1 paired diff: [{ci_low:+.4f}, {ci_high:+.4f}] days (seed=42)")

    # Top wins / regressions
    t1_df["diff"] = diff
    t1_df["ae_hist"] = ae_hist
    t1_df["ae_ridge"] = ae_ridge
    t1_df["actual"] = actual
    t1_df["pred_hist"] = hist_pred
    t1_df["pred_ridge"] = ridge_pred

    cols_inspect = ["ClientID", "prev_cycle_length", "actual", "pred_hist", "pred_ridge", "diff"]
    top_wins = t1_df.sort_values("diff", ascending=False)[cols_inspect].head(5)
    top_losses = t1_df.sort_values("diff", ascending=True)[cols_inspect].head(5)

    print("\nTop 5 Largest Ridge Improvements (Wins):")
    print(top_wins.to_string(index=False))

    print("\nTop 5 Largest Ridge Regressions (Losses):")
    print(top_losses.to_string(index=False))
    print()

    return {
        "n_ridge_wins": n_ridge_wins,
        "n_hist_wins": n_hist_wins,
        "n_ties": n_ties,
        "mean_diff": mean_diff,
        "median_diff": median_diff,
        "std_diff": std_diff,
        "p25": p25,
        "p75": p75,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "top_wins": top_wins,
        "top_losses": top_losses
    }


# ──────────────────────────────────────────────────────────────────────────────
# 7. SUBGROUP ERROR ANALYSIS
# ──────────────────────────────────────────────────────────────────────────────

def subgroup_analysis(t1_df):
    print("=" * 70)
    print("STEP 7: SUBGROUP PAIRED ERROR ANALYSIS")
    print("=" * 70)

    subgroup_records = []

    def evaluate_grouping(group_col, group_name, bin_func=None):
        series = bin_func(t1_df[group_col]) if bin_func else t1_df[group_col].fillna("Missing")
        for val, grp in t1_df.groupby(series, observed=False):
            h_mae = grp["ae_hist"].mean()
            r_mae = grp["ae_ridge"].mean()
            d_mean = grp["diff"].mean()
            subgroup_records.append({
                "grouping_variable": group_name,
                "category_or_bin": str(val),
                "n": len(grp),
                "hist_mean_mae": round(h_mae, 4),
                "ridge_mae": round(r_mae, 4),
                "difference": round(d_mean, 4),
            })
            print(f"  {group_name:22s} | {str(val):18s} | n={len(grp):3d} | Hist={h_mae:.4f} | Ridge={r_mae:.4f} | Diff={d_mean:+.4f}")

    # Study Group
    evaluate_grouping("study_group", "study_group")

    # Client Age (Tertiles + Missing)
    def age_binner(s):
        s_cut = pd.qcut(s, q=3, labels=["Younger (<=29)", "Mid (30-33)", "Older (34+)"])
        return s_cut.astype(str).replace("nan", "Missing")
    evaluate_grouping("client_age", "client_age_tertiles", age_binner)

    # Client BMI (Tertiles + Missing)
    def bmi_binner(s):
        s_cut = pd.qcut(s, q=3, labels=["Lower (<=21.3)", "Mid (21.4-24.2)", "Higher (24.3+)"])
        return s_cut.astype(str).replace("nan", "Missing")
    evaluate_grouping("client_bmi", "client_bmi_tertiles", bmi_binner)

    # Client Pregnancies
    def preg_binner(s):
        s_cut = pd.cut(s, bins=[-0.5, 0.5, 1.5, 20.0], labels=["0", "1", "2+"])
        return s_cut.astype(str).replace("nan", "Missing")
    evaluate_grouping("client_pregnancies", "client_pregnancies", preg_binner)

    # Categoricals
    evaluate_grouping("client_breastfeeding", "client_breastfeeding")
    evaluate_grouping("client_ethnicity", "client_ethnicity")

    sub_df = pd.DataFrame(subgroup_records)
    print()
    return sub_df


# ──────────────────────────────────────────────────────────────────────────────
# 8. MAIN EXECUTION & ARTIFACT EXPORT
# ──────────────────────────────────────────────────────────────────────────────

def main():
    df, t1_df, coefs, actual, hist_pred, ridge_pred = load_data()
    audit_df = audit_features(df)
    univariate_df = univariate_analysis(t1_df)
    coef_piv = coefficient_diagnostic(coefs, t1_df)
    abl_df, summary_ablation = counterfactual_ablation(df, t1_df)
    stability_res = stability_analysis(t1_df, actual, hist_pred, ridge_pred)
    sub_df = subgroup_analysis(t1_df)

    # Save outputs
    print("=" * 70)
    print("STEP 8: SAVING DIAGNOSTIC ARTIFACTS")
    print("=" * 70)

    # 1. Feature level diagnostic CSV: merge univariate & coefs
    # Rename coef_piv feature to match univariate feature
    coef_summary = coef_piv.copy()
    coef_summary.to_csv(FEATURE_DIAG_CSV, index=False)
    print(f"  [SAVED] Feature diagnostic -> {FEATURE_DIAG_CSV}")

    # 2. Subgroup diagnostic CSV
    sub_df.to_csv(SUBGROUP_DIAG_CSV, index=False)
    print(f"  [SAVED] Subgroup diagnostic -> {SUBGROUP_DIAG_CSV}")

    # 3. Ablation diagnostic CSV
    summary_ablation.to_csv(ABLATION_DIAG_CSV, index=False)
    print(f"  [SAVED] Ablation diagnostic -> {ABLATION_DIAG_CSV}")

    print("\nDiagnostic complete! Proceed to compile documentation report.\n")

if __name__ == "__main__":
    main()
