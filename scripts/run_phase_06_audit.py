"""
LUNA Experiment 06: Phase 1 & 2 - Data & Target Feasibility Audit
================================================================

This script audits the raw Marquette dataset (FedCycleData071012__2_.sav)
and the processed modeling dataset (luna_ml_ready.csv) to evaluate the
feasibility, quality, and leakage safety of physiological targets:
  - Ovulation day (EstimatedDayofOvulation)
  - Luteal phase length (LengthofLutealPhase)
  - Follicular phase length
  - Fertile window markers
"""

from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_SAV_PATH = PROJECT_ROOT / "FedCycleData071012__2_.sav"
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "luna_ml_ready.csv"
OUTPUT_DIR = PROJECT_ROOT / "experiments"
FIGURES_DIR = OUTPUT_DIR / "figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

AUDIT_CSV = OUTPUT_DIR / "phase_06_target_audit.csv"


def run_audit():
    print("=" * 80)
    print("LUNA EXPERIMENT 06: PHYSIOLOGICAL TARGET FEASIBILITY & DATA AUDIT")
    print("=" * 80)

    # 1. Load Raw and Processed Datasets
    assert RAW_SAV_PATH.exists(), f"Missing raw file: {RAW_SAV_PATH}"
    assert PROCESSED_CSV_PATH.exists(), f"Missing processed file: {PROCESSED_CSV_PATH}"

    df_raw, meta = pyreadstat.read_sav(str(RAW_SAV_PATH))
    df_proc = pd.read_csv(PROCESSED_CSV_PATH)

    print(f"Raw SPSS dataset shape: {df_raw.shape}")
    print(f"Processed ML dataset shape: {df_proc.shape}")

    # Deduplicate raw dataset matching canonical logic
    df_dedup = df_raw.drop_duplicates(subset=["ClientID", "CycleNumber"], keep="first").copy()
    df_dedup = df_dedup.sort_values(["ClientID", "CycleNumber"]).reset_index(drop=True)
    print(f"Deduplicated raw cycles: {len(df_dedup)} across {df_dedup['ClientID'].nunique()} participants")

    # Shift raw physiological variables within ClientID to obtain next-cycle (t+1) outcomes
    for col in ["LengthofCycle", "EstimatedDayofOvulation", "LengthofLutealPhase", "CycleWithPeakorNot", 
                "FirstDayofHigh", "TotalNumberofHighDays", "TotalNumberofPeakDays", "TotalDaysofFertility", "LengthofMenses"]:
        df_dedup[f"next_{col}"] = df_dedup.groupby("ClientID")[col].shift(-1)

    # Align with the 1,490 processed observations in df_proc
    m = pd.merge(
        df_proc[["ClientID", "CycleNumber", "cycle_history_count", "prev_cycle_length", "prev_ovulation_day", "prev_luteal_phase_length", "target_next_cycle_length"]],
        df_dedup[["ClientID", "CycleNumber", "LengthofCycle", "EstimatedDayofOvulation", "LengthofLutealPhase", "CycleWithPeakorNot",
                  "next_LengthofCycle", "next_EstimatedDayofOvulation", "next_LengthofLutealPhase", "next_CycleWithPeakorNot",
                  "next_FirstDayofHigh", "next_TotalNumberofHighDays", "next_TotalNumberofPeakDays", "next_TotalDaysofFertility"]],
        on=["ClientID", "CycleNumber"],
        how="left"
    )

    assert len(m) == 1490, f"Expected 1490 merged rows, got {len(m)}"
    assert (m["target_next_cycle_length"] == m["next_LengthofCycle"]).all(), "Shifted cycle length target mismatch!"
    print("  [OK] Successfully merged next-cycle physiological outcomes with 1,490 canonical observations.\n")

    # 2. Comprehensive Inventory Table for Physiological Variables
    variables_audit = [
        {
            "Variable": "target_next_ovulation_day (next_EDO)",
            "Meaning": "Monitor-estimated ovulation day (ClearBlue LH peak day) in cycle t+1",
            "Source": "Raw EstimatedDayofOvulation (shifted -1)",
            "Unit": "Cycle Day (Integer)",
            "Missing_Count": int(m["next_EstimatedDayofOvulation"].isnull().sum()),
            "Missing_Pct": float(m["next_EstimatedDayofOvulation"].isnull().mean() * 100),
            "Available_Cycles": int(m["next_EstimatedDayofOvulation"].notnull().sum()),
            "Available_Participants": int(m[m["next_EstimatedDayofOvulation"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "NO (Future cycle t+1 outcome)",
            "Can_be_Target": "YES (Primary candidate for cycle t+1 ovulation timing)",
            "Leakage_Risk": "SAFE as target; LEAKAGE if used as feature"
        },
        {
            "Variable": "target_next_luteal_phase (next_LLUTEAL)",
            "Meaning": "Luteal phase duration (days from ovulation to next menses) in cycle t+1",
            "Source": "Raw LengthofLutealPhase (shifted -1)",
            "Unit": "Days (Integer)",
            "Missing_Count": int(m["next_LengthofLutealPhase"].isnull().sum()),
            "Missing_Pct": float(m["next_LengthofLutealPhase"].isnull().mean() * 100),
            "Available_Cycles": int(m["next_LengthofLutealPhase"].notnull().sum()),
            "Available_Participants": int(m[m["next_LengthofLutealPhase"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "NO (Future cycle t+1 outcome)",
            "Can_be_Target": "YES (Secondary candidate for phase duration)",
            "Leakage_Risk": "SAFE as target; LEAKAGE if used as feature"
        },
        {
            "Variable": "target_next_had_peak (next_PEAKYES)",
            "Meaning": "Binary indicator whether cycle t+1 had a detected monitor LH peak",
            "Source": "Raw CycleWithPeakorNot (shifted -1)",
            "Unit": "Binary {0, 1}",
            "Missing_Count": int(m["next_CycleWithPeakorNot"].isnull().sum()),
            "Missing_Pct": float(m["next_CycleWithPeakorNot"].isnull().mean() * 100),
            "Available_Cycles": int(m["next_CycleWithPeakorNot"].notnull().sum()),
            "Available_Participants": int(m[m["next_CycleWithPeakorNot"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "NO (Future cycle t+1 outcome)",
            "Can_be_Target": "YES (Classification target for ovulatory status)",
            "Leakage_Risk": "SAFE as target; LEAKAGE if used as feature"
        },
        {
            "Variable": "target_next_first_high (next_FSTHIGH)",
            "Meaning": "Cycle day of first detected High estrogen on ClearBlue monitor in cycle t+1",
            "Source": "Raw FirstDayofHigh (shifted -1)",
            "Unit": "Cycle Day (Integer)",
            "Missing_Count": int(m["next_FirstDayofHigh"].isnull().sum()),
            "Missing_Pct": float(m["next_FirstDayofHigh"].isnull().mean() * 100),
            "Available_Cycles": int(m["next_FirstDayofHigh"].notnull().sum()),
            "Available_Participants": int(m[m["next_FirstDayofHigh"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "NO (Future cycle t+1 outcome)",
            "Can_be_Target": "DEFERRED (Sparse, 15.6% missing, protocol-dependent)",
            "Leakage_Risk": "SAFE as target; LEAKAGE if used as feature"
        },
        {
            "Variable": "target_next_fertile_window",
            "Meaning": "Estimated biological fertile window (5 days pre-ovulation + ovulation day)",
            "Source": "Calculated reference interval",
            "Unit": "Interval [EDO-5, EDO]",
            "Missing_Count": int(m["next_EstimatedDayofOvulation"].isnull().sum()),
            "Missing_Pct": float(m["next_EstimatedDayofOvulation"].isnull().mean() * 100),
            "Available_Cycles": int(m["next_EstimatedDayofOvulation"].notnull().sum()),
            "Available_Participants": int(m[m["next_EstimatedDayofOvulation"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "NO",
            "Can_be_Target": "DEFERRED (Protocol lacks ultrasound-verified ovulation gold standard)",
            "Leakage_Risk": "LEAKAGE if inferred from target EDO"
        },
        {
            "Variable": "prev_ovulation_day",
            "Meaning": "Observed monitor ovulation day in completed cycle t",
            "Source": "df_proc (from EstimatedDayofOvulation)",
            "Unit": "Cycle Day",
            "Missing_Count": int(m["prev_ovulation_day"].isnull().sum()),
            "Missing_Pct": float(m["prev_ovulation_day"].isnull().mean() * 100),
            "Available_Cycles": int(m["prev_ovulation_day"].notnull().sum()),
            "Available_Participants": int(m[m["prev_ovulation_day"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "YES (Available at prediction time)",
            "Can_be_Target": "NO (Historical feature)",
            "Leakage_Risk": "SAFE"
        },
        {
            "Variable": "rolling_mean_ovulation_day",
            "Meaning": "Cumulative expanding mean of ovulation day up to cycle t",
            "Source": "df_proc (expanding mean)",
            "Unit": "Cycle Day",
            "Missing_Count": int(df_proc["rolling_mean_ovulation_day"].isnull().sum()),
            "Missing_Pct": float(df_proc["rolling_mean_ovulation_day"].isnull().mean() * 100),
            "Available_Cycles": int(df_proc["rolling_mean_ovulation_day"].notnull().sum()),
            "Available_Participants": int(df_proc[df_proc["rolling_mean_ovulation_day"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "YES (Available at prediction time)",
            "Can_be_Target": "NO (Historical baseline)",
            "Leakage_Risk": "SAFE"
        },
        {
            "Variable": "prev_luteal_phase_length",
            "Meaning": "Luteal phase duration in completed cycle t",
            "Source": "df_proc (from LengthofLutealPhase)",
            "Unit": "Days",
            "Missing_Count": int(m["prev_luteal_phase_length"].isnull().sum()),
            "Missing_Pct": float(m["prev_luteal_phase_length"].isnull().mean() * 100),
            "Available_Cycles": int(m["prev_luteal_phase_length"].notnull().sum()),
            "Available_Participants": int(m[m["prev_luteal_phase_length"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "YES (Available at prediction time)",
            "Can_be_Target": "NO (Historical feature)",
            "Leakage_Risk": "SAFE"
        },
        {
            "Variable": "rolling_mean_luteal_phase",
            "Meaning": "Cumulative expanding mean of luteal phase up to cycle t",
            "Source": "df_proc (expanding mean)",
            "Unit": "Days",
            "Missing_Count": int(df_proc["rolling_mean_luteal_phase"].isnull().sum()),
            "Missing_Pct": float(df_proc["rolling_mean_luteal_phase"].isnull().mean() * 100),
            "Available_Cycles": int(df_proc["rolling_mean_luteal_phase"].notnull().sum()),
            "Available_Participants": int(df_proc[df_proc["rolling_mean_luteal_phase"].notnull()]["ClientID"].nunique()),
            "Can_be_Feature": "YES (Available at prediction time)",
            "Can_be_Target": "NO (Historical baseline)",
            "Leakage_Risk": "SAFE"
        }
    ]

    audit_df = pd.DataFrame(variables_audit)
    audit_df.to_csv(AUDIT_CSV, index=False)
    print(f"  [SAVED] Target audit inventory exported to: {AUDIT_CSV}\n")
    print(audit_df[["Variable", "Available_Cycles", "Missing_Pct", "Can_be_Target", "Leakage_Risk"]].to_string(index=False))
    print()

    # 3. Statistical Distribution Analysis of Candidate Targets
    print("=" * 80)
    print("TARGET DISTRIBUTION ANALYSIS (Valid Next-Cycle Observations)")
    print("=" * 80)
    edo_valid = m["next_EstimatedDayofOvulation"].dropna()
    lut_valid = m["next_LengthofLutealPhase"].dropna()
    loc_valid = m["target_next_cycle_length"]

    for name, s in [("Ovulation Day (next_EDO)", edo_valid), ("Luteal Phase (next_LLUTEAL)", lut_valid), ("Cycle Length (target_next_LOC)", loc_valid)]:
        q25, q50, q75 = s.quantile(0.25), s.quantile(0.50), s.quantile(0.75)
        iqr = q75 - q25
        print(f"--- {name} (N = {len(s)}) ---")
        print(f"  Mean ± Std:   {s.mean():.2f} ± {s.std():.2f}")
        print(f"  Median (IQR): {q50:.2f} ({q25:.2f} – {q75:.2f}, IQR={iqr:.2f})")
        print(f"  Min – Max:    {s.min():.1f} – {s.max():.1f}")
        print(f"  Skewness:     {s.skew():.3f} (Kurtosis: {s.kurt():.3f})")
        print(f"  Variance:     {s.var():.2f} days^2")
        print()

    # 4. Variance Decomposition of Menstrual Cycle Duration
    var_loc = loc_valid.var()
    var_edo = edo_valid.var()
    var_lut = lut_valid.var()
    cov_edo_lut = np.cov(edo_valid, lut_valid)[0, 1] if len(edo_valid) == len(lut_valid) else np.nan
    # Joint pairs
    joint = m[["next_EstimatedDayofOvulation", "next_LengthofLutealPhase", "target_next_cycle_length"]].dropna()
    cov_j = np.cov(joint["next_EstimatedDayofOvulation"], joint["next_LengthofLutealPhase"])[0, 1]
    r_edo_loc = joint["next_EstimatedDayofOvulation"].corr(joint["target_next_cycle_length"])
    r_lut_loc = joint["next_LengthofLutealPhase"].corr(joint["target_next_cycle_length"])
    r_edo_lut = joint["next_EstimatedDayofOvulation"].corr(joint["next_LengthofLutealPhase"])

    print("=" * 80)
    print("PHYSIOLOGICAL CO-VARIATION & VARIANCE DECOMPOSITION (Joint N = 1,357):")
    print(f"  Var(Cycle Length):        {joint['target_next_cycle_length'].var():.2f} days^2")
    print(f"  Var(Ovulation Day / EDO): {joint['next_EstimatedDayofOvulation'].var():.2f} days^2 ({joint['next_EstimatedDayofOvulation'].var()/joint['target_next_cycle_length'].var()*100:.1f}% of LOC variance)")
    print(f"  Var(Luteal Phase Length): {joint['next_LengthofLutealPhase'].var():.2f} days^2 ({joint['next_LengthofLutealPhase'].var()/joint['target_next_cycle_length'].var()*100:.1f}% of LOC variance)")
    print(f"  2 * Cov(EDO, Luteal):     {2 * cov_j:.2f} days^2")
    print(f"  Correlation r(EDO, LOC):     {r_edo_loc:.4f}")
    print(f"  Correlation r(Luteal, LOC):  {r_lut_loc:.4f}")
    print(f"  Correlation r(EDO, Luteal):  {r_edo_lut:.4f}")
    print("=" * 80 + "\n")

    # 5. Availability Across Maturity Tiers
    print("TARGET AVAILABILITY BY CYCLE MATURITY:")
    def assign_mat(t):
        if t == 1: return "t=1"
        if t == 2: return "t=2"
        if t == 3: return "t=3"
        return "t>=4"
    m["maturity"] = m["cycle_history_count"].apply(assign_mat)

    for mat in ["t=1", "t=2", "t=3", "t>=4"]:
        sub = m[m["maturity"] == mat]
        n_tot = len(sub)
        n_edo = sub["next_EstimatedDayofOvulation"].notnull().sum()
        pct_edo = n_edo / n_tot * 100
        mean_edo = sub["next_EstimatedDayofOvulation"].mean()
        std_edo = sub["next_EstimatedDayofOvulation"].std()
        print(f"  Maturity {mat:4s}: Total={n_tot:4d} | Ovulation Avail={n_edo:4d} ({pct_edo:5.1f}%) | Mean EDO={mean_edo:.2f} ± {std_edo:.2f}d")
    print()

    # 6. Generate Diagnostic Plots
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        # Plot 1: Target Distributions
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), dpi=300)
        axes[0].hist(edo_valid, bins=np.arange(7.5, 30.5, 1), color="#1f77b4", edgecolor="black", alpha=0.7)
        axes[0].axvline(edo_valid.mean(), color="red", linestyle="--", linewidth=1.5, label=f"Mean: {edo_valid.mean():.1f}d")
        axes[0].axvline(edo_valid.median(), color="darkgreen", linestyle="-", linewidth=1.5, label=f"Median: {edo_valid.median():.1f}d")
        axes[0].set_title("Estimated Day of Ovulation ($EDO_{t+1}$)", fontweight="bold")
        axes[0].set_xlabel("Cycle Day")
        axes[0].set_ylabel("Frequency")
        axes[0].legend()
        axes[0].grid(axis="y", linestyle=":", alpha=0.6)

        axes[1].hist(lut_valid, bins=np.arange(3.5, 42.5, 1), color="#2ca02c", edgecolor="black", alpha=0.7)
        axes[1].axvline(lut_valid.mean(), color="red", linestyle="--", linewidth=1.5, label=f"Mean: {lut_valid.mean():.1f}d")
        axes[1].axvline(lut_valid.median(), color="darkgreen", linestyle="-", linewidth=1.5, label=f"Median: {lut_valid.median():.1f}d")
        axes[1].set_title("Luteal Phase Duration ($LLUTEAL_{t+1}$)", fontweight="bold")
        axes[1].set_xlabel("Days")
        axes[1].set_ylabel("Frequency")
        axes[1].legend()
        axes[1].grid(axis="y", linestyle=":", alpha=0.6)
        plt.tight_layout()
        p1 = FIGURES_DIR / "phase_06_target_distribution.png"
        plt.savefig(p1)
        plt.close()
        print(f"  [SAVED] Figure 1: {p1}")

        # Plot 2: Ovulation Day vs Cycle Length
        fig, ax = plt.subplots(figsize=(6.5, 5), dpi=300)
        ax.scatter(joint["next_EstimatedDayofOvulation"], joint["target_next_cycle_length"], alpha=0.25, color="#1f77b4", edgecolors="none")
        m_sl, b_sl = np.polyfit(joint["next_EstimatedDayofOvulation"], joint["target_next_cycle_length"], 1)
        x_line = np.linspace(8, 30, 100)
        ax.plot(x_line, m_sl * x_line + b_sl, color="red", linewidth=2.0, label=f"Fit: Slope={m_sl:.2f}, r={r_edo_loc:.2f}")
        ax.plot(x_line, x_line + 14.0, "--", color="#555555", linewidth=1.2, label="Theoretical (EDO + 14d Luteal)")
        ax.set_xlabel("Estimated Day of Ovulation ($EDO_{t+1}$)")
        ax.set_ylabel("Total Cycle Length ($LOC_{t+1}$)")
        ax.set_title("Ovulation Day vs. Total Cycle Length", fontweight="bold")
        ax.legend()
        ax.grid(True, linestyle=":", alpha=0.6)
        plt.tight_layout()
        p2 = FIGURES_DIR / "phase_06_target_vs_cycle_length.png"
        plt.savefig(p2)
        plt.close()
        print(f"  [SAVED] Figure 2: {p2}")

        # Plot 3: Target Autoregressive Persistence (EDO_{t+1} vs EDO_t)
        joint_ar = m[["prev_ovulation_day", "next_EstimatedDayofOvulation"]].dropna()
        fig, ax = plt.subplots(figsize=(6.5, 5), dpi=300)
        ax.scatter(joint_ar["prev_ovulation_day"], joint_ar["next_EstimatedDayofOvulation"], alpha=0.25, color="#ff7f0e")
        r_ar = joint_ar["prev_ovulation_day"].corr(joint_ar["next_EstimatedDayofOvulation"])
        m_ar, b_ar = np.polyfit(joint_ar["prev_ovulation_day"], joint_ar["next_EstimatedDayofOvulation"], 1)
        ax.plot(x_line, m_ar * x_line + b_ar, color="black", linewidth=2.0, label=f"Linear Fit (r={r_ar:.2f})")
        ax.plot([8, 30], [8, 30], "--", color="#888888", label="Identity (Perfect Persistence)")
        ax.set_xlabel("Previous Ovulation Day ($EDO_t$)")
        ax.set_ylabel("Next Ovulation Day ($EDO_{t+1}$)")
        ax.set_title("Ovulation Day Autoregressive Relationship", fontweight="bold")
        ax.legend()
        ax.grid(True, linestyle=":", alpha=0.6)
        plt.tight_layout()
        p3 = FIGURES_DIR / "phase_06_ovulation_vs_prev_ovulation.png"
        plt.savefig(p3)
        plt.close()
        print(f"  [SAVED] Figure 3: {p3}\n")

    except Exception as e:
        print(f"  [WARNING] Plot generation failed: {e}\n")

    return m, audit_df


if __name__ == "__main__":
    run_audit()
