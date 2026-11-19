"""
LUNA ML Preprocessing Pipeline
==============================
Processes the Marquette Menstrual Cycle dataset (FedCycleData071012__2_.sav)
to generate a clean, leak-free, longitudinal ML-ready CSV for predicting next-cycle length.

Usage:
    python ml/preprocess.py
"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pyreadstat


def load_raw_dataset(sav_path: Path):
    """Load and validate the raw SPSS dataset."""
    if not sav_path.exists():
        raise FileNotFoundError(f"Raw dataset file not found at: {sav_path}")
    
    df, meta = pyreadstat.read_sav(str(sav_path))
    if df.empty:
        raise ValueError("Raw dataset is empty.")
    
    required_core_cols = ["ClientID", "CycleNumber", "LengthofCycle", "Group"]
    for col in required_core_cols:
        if col not in df.columns:
            raise KeyError(f"Required raw column '{col}' missing from dataset.")
            
    return df, meta


def preprocess_luna_data(raw_df: pd.DataFrame, meta) -> pd.DataFrame:
    """
    Execute end-to-end cleaning, baseline reconstruction,
    backward-looking feature engineering, and target creation.
    """
    raw_rows_count = len(raw_df)
    
    # -------------------------------------------------------------
    # Step 1: Deduplication & Longitudinal Sorting
    # -------------------------------------------------------------
    # Sort strictly by ClientID and CycleNumber in ascending order
    df = raw_df.sort_values(["ClientID", "CycleNumber"]).copy()
    
    # Deduplicate on (ClientID, CycleNumber)
    initial_dups = df.duplicated(subset=["ClientID", "CycleNumber"]).sum()
    df = df.drop_duplicates(subset=["ClientID", "CycleNumber"], keep="first").reset_index(drop=True)
    
    # -------------------------------------------------------------
    # Step 2: Quality Corrections (Physiological Integrity)
    # -------------------------------------------------------------
    # Fix entry errors: Weight = 0.0 is physiologically impossible
    df.loc[df["Weight"] == 0, "Weight"] = np.nan
    
    # -------------------------------------------------------------
    # Step 3: Baseline Intake Demographic Forward-Fill
    # Baseline survey variables were collected once at intake (Cycle 1).
    # Since these are pre-study static characteristics of the woman,
    # forward-filling within ClientID restores the profile without leakage.
    # -------------------------------------------------------------
    baseline_cols = [
        "Age", "BMI", "Height", "Weight", "Numberpreg", "Livingkids",
        "Miscarriages", "Abortions", "Breastfeeding", "Method",
        "Maristatus", "Ethnicity", "Schoolyears"
    ]
    for col in baseline_cols:
        if col in df.columns:
            df[col] = df.groupby("ClientID")[col].ffill()
            
    # -------------------------------------------------------------
    # Step 4: Target Creation (Next-Cycle Length)
    # target_next_cycle_length = LengthofCycle of Cycle t+1
    # -------------------------------------------------------------
    df["target_next_cycle_length"] = df.groupby("ClientID")["LengthofCycle"].shift(-1)
    
    # -------------------------------------------------------------
    # Step 5: Strictly Backward-Looking Historical Feature Engineering
    # Features for cycle t ONLY use observations from cycle 1 to t.
    # -------------------------------------------------------------
    g = df.groupby("ClientID")
    
    # Lagged cycle lengths
    df["prev_cycle_length"] = df["LengthofCycle"]
    df["prev_cycle_length_lag2"] = g["LengthofCycle"].shift(1)
    df["prev_cycle_length_lag3"] = g["LengthofCycle"].shift(2)
    
    # Longitudinal history index
    df["cycle_history_count"] = g.cumcount() + 1
    
    # Cumulative rolling / expanding metrics strictly up to cycle t
    df["rolling_mean_cycle_length"] = (
        g["LengthofCycle"].expanding().mean().reset_index(level=0, drop=True)
    )
    df["rolling_median_cycle_length"] = (
        g["LengthofCycle"].expanding().median().reset_index(level=0, drop=True)
    )
    df["rolling_std_cycle_length"] = (
        g["LengthofCycle"].expanding().std().reset_index(level=0, drop=True)
    )
    df["rolling_min_cycle_length"] = (
        g["LengthofCycle"].expanding().min().reset_index(level=0, drop=True)
    )
    df["rolling_max_cycle_length"] = (
        g["LengthofCycle"].expanding().max().reset_index(level=0, drop=True)
    )
    df["cycle_length_range"] = (
        df["rolling_max_cycle_length"] - df["rolling_min_cycle_length"]
    )
    df["cycle_length_variability"] = (
        df["rolling_std_cycle_length"] / df["rolling_mean_cycle_length"]
    )
    df["recent_cycle_trend"] = (
        df["prev_cycle_length"] - df["rolling_mean_cycle_length"]
    )
    
    # Previous cycle physiological markers
    df["prev_menses_length"] = df["LengthofMenses"]
    df["rolling_mean_menses_length"] = (
        g["LengthofMenses"].expanding().mean().reset_index(level=0, drop=True)
    )
    
    df["prev_ovulation_day"] = df["EstimatedDayofOvulation"]
    df["rolling_mean_ovulation_day"] = (
        g["EstimatedDayofOvulation"].expanding().mean().reset_index(level=0, drop=True)
    )
    
    df["prev_luteal_phase_length"] = df["LengthofLutealPhase"]
    df["rolling_mean_luteal_phase"] = (
        g["LengthofLutealPhase"].expanding().mean().reset_index(level=0, drop=True)
    )
    
    df["prev_total_menses_score"] = df["TotalMensesScore"]
    df["prev_intercourse_days"] = df["NumberofDaysofIntercourse"]
    df["prev_intercourse_fertile_window"] = df["IntercourseInFertileWindow"]
    df["prev_unusual_bleeding"] = df["UnusualBleeding"]
    df["prev_had_peak"] = df["CycleWithPeakorNot"]
    df["prev_reproductive_category"] = df["ReproductiveCategory"]
    df["prev_first_day_of_high"] = df["FirstDayofHigh"]
    df["prev_total_high_days"] = df["TotalNumberofHighDays"]
    df["prev_total_peak_days"] = df["TotalNumberofPeakDays"]
    df["prev_total_fertile_days"] = df["TotalDaysofFertility"]
    
    # Static client baseline attributes
    df["client_age"] = df["Age"]
    df["client_bmi"] = df["BMI"]
    df["client_height"] = df["Height"]
    df["client_weight"] = df["Weight"]
    df["client_pregnancies"] = df["Numberpreg"]
    df["client_living_children"] = df["Livingkids"]
    df["client_miscarriages"] = df["Miscarriages"]
    df["client_abortions"] = df["Abortions"]
    df["client_breastfeeding"] = df["Breastfeeding"]
    df["client_method_nfp"] = df["Method"]
    df["client_marital_status"] = df["Maristatus"]
    df["client_ethnicity"] = df["Ethnicity"]
    df["client_education_years"] = df["Schoolyears"]
    df["study_group"] = df["Group"]
    
    # -------------------------------------------------------------
    # Step 6: Select ML-Ready Schema & Filter Training Observations
    # -------------------------------------------------------------
    ml_cols = [
        # Identifiers
        "ClientID",
        "CycleNumber",
        # Backward-looking cycle historical features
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
        "prev_reproductive_category",
        "prev_first_day_of_high",
        "prev_total_high_days",
        "prev_total_peak_days",
        "prev_total_fertile_days",
        # Client baseline features
        "client_age",
        "client_bmi",
        "client_height",
        "client_weight",
        "client_pregnancies",
        "client_living_children",
        "client_miscarriages",
        "client_abortions",
        "client_breastfeeding",
        "client_method_nfp",
        "client_marital_status",
        "client_ethnicity",
        "client_education_years",
        "study_group",
        # Target column
        "target_next_cycle_length",
    ]
    
    # Filter for ML training: rows that have a valid target (next cycle length)
    ml_df = df[ml_cols][df["target_next_cycle_length"].notnull()].copy()
    ml_df = ml_df.reset_index(drop=True)
    
    return ml_df, raw_rows_count, len(raw_df.columns), initial_dups


def run_validation_checks(ml_df: pd.DataFrame):
    """Execute strict automated validation assertions before saving."""
    # 1. Non-empty DataFrame
    assert len(ml_df) > 0, "Validation failed: Processed DataFrame is empty."
    
    # 2. Target column verification
    assert "target_next_cycle_length" in ml_df.columns, (
        "Validation failed: target_next_cycle_length column missing."
    )
    assert ml_df["target_next_cycle_length"].isnull().sum() == 0, (
        "Validation failed: Target column contains null values in training set."
    )
    assert pd.api.types.is_numeric_dtype(ml_df["target_next_cycle_length"]), (
        "Validation failed: Target column is not numeric."
    )
    
    # 3. Target physiological range
    target_min = ml_df["target_next_cycle_length"].min()
    target_max = ml_df["target_next_cycle_length"].max()
    assert 15 <= target_min <= 25, (
        f"Validation failed: Target min ({target_min}) outside plausible range [15, 25]."
    )
    assert 40 <= target_max <= 65, (
        f"Validation failed: Target max ({target_max}) outside plausible range [40, 65]."
    )
    
    # 4. No duplicate training observations
    dup_count = ml_df.duplicated(subset=["ClientID", "CycleNumber"]).sum()
    assert dup_count == 0, f"Validation failed: Found {dup_count} duplicate training observations."
    
    # 5. Strict target leakage check
    # Ensure prev_cycle_length != target_next_cycle_length universally
    # (a constant equality would mean target was copied directly)
    identical_ratio = (ml_df["prev_cycle_length"] == ml_df["target_next_cycle_length"]).mean()
    assert identical_ratio < 0.45, (
        f"Validation failed: Suspiciously high identity ({identical_ratio:.2%}) between feature and target."
    )
    
    # 6. Ensure no columns are 100% missing
    for col in ml_df.columns:
        null_pct = ml_df[col].isnull().mean()
        assert null_pct < 1.0, f"Validation failed: Column '{col}' is 100% missing."
        
    # 7. Check that historical features are backward-looking
    # For cycle 1, lag 2 and lag 3 must be NaN
    c1_rows = ml_df[ml_df["CycleNumber"] == 1]
    assert c1_rows["prev_cycle_length_lag2"].isnull().all(), (
        "Validation failed: Lag 2 contains non-null values for Cycle 1."
    )
    assert c1_rows["prev_cycle_length_lag3"].isnull().all(), (
        "Validation failed: Lag 3 contains non-null values for Cycle 1."
    )
    assert (c1_rows["cycle_history_count"] == 1).all(), (
        "Validation failed: cycle_history_count != 1 for Cycle 1."
    )


def main():
    workspace_root = Path(__file__).resolve().parent.parent
    sav_path = workspace_root / "FedCycleData071012__2_.sav"
    output_dir = workspace_root / "data" / "processed"
    output_file = output_dir / "luna_ml_ready.csv"
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load raw
    raw_df, meta = load_raw_dataset(sav_path)
    
    # Preprocess
    ml_df, raw_rows, raw_cols, dups_removed = preprocess_luna_data(raw_df, meta)
    
    # Validate
    run_validation_checks(ml_df)
    
    # Save processed CSV
    ml_df.to_csv(output_file, index=False)
    
    # Verify saved file
    assert output_file.exists(), f"Output file was not created at {output_file}"
    assert output_file.stat().st_size > 0, "Output file is 0 bytes."
    
    # Calculate summary metrics
    rows_removed = raw_rows - len(ml_df)
    features_created = len(ml_df.columns) - 1  # Excluding target
    
    print("\n" + "=" * 32)
    print("LUNA DATA PREPROCESSING")
    print("=" * 32)
    print(f"Raw rows: {raw_rows}")
    print(f"Raw columns: {raw_cols}")
    print(f"\nProcessed rows: {len(ml_df)}")
    print(f"Processed columns: {len(ml_df.columns)}")
    print(f"\nRows removed: {rows_removed} ({dups_removed} duplicates + {raw_rows - dups_removed - len(ml_df)} terminal unobserved cycles)")
    print(f"Missing values handled: Forward-filled 13 baseline intake features per client")
    print(f"Features created: {features_created}")
    print("Target: target_next_cycle_length")
    print("\nOutput:")
    print(f"data/processed/{output_file.name}")
    print("=" * 32 + "\n")


if __name__ == "__main__":
    main()
