"""
FinGuard Dataset Inspection & Validation Module.

Inspects and validates the two immutable project datasets without modifying them:
1. dataset/FinGuard_Cleaned_Historical_Dataset.xlsx
2. dataset/FinGuard_ML_Training_Dataset.csv

Checks performed:
- Excel sheets existence and schemas
- Dimensions, column names, and data types
- Missing values (never silently filled with zero)
- Duplicate (Bank_Name, Financial_Year) record detection
- Unique bank counts, financial year coverage, and quarterly availability check
- Bank category distribution and historical reclassifications (e.g., IDBI Bank)
- FinGuard score and score-band distribution
- ML train/test split verification, chronological ordering, and target-year alignment
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HISTORICAL_XLSX = PROJECT_ROOT / "dataset" / "FinGuard_Cleaned_Historical_Dataset.xlsx"
DEFAULT_ML_CSV = PROJECT_ROOT / "dataset" / "FinGuard_ML_Training_Dataset.csv"

EXPECTED_EXCEL_SHEETS = [
    "Original_Data",
    "Cleaned_Data",
    "FinGuard_Scored_Data",
    "Scoring_Methodology",
    "Data_Quality_Report",
]

REQUIRED_ML_COLUMNS = [
    "Bank_Name",
    "Financial_Year",
    "Bank_Type",
    "Net_NPA_Ratio",
    "CAR",
    "ROA",
    "Cost_to_Income",
    "Current_FinGuard_Score",
    "Previous_Year_FinGuard_Score",
    "Previous_Year_Score_Change",
    "Next_Year_FinGuard_Score",
    "Target_Financial_Year",
    "Bank_Type_Public",
    "Bank_Type_Private",
    "Bank_Type_SFB",
    "Split",
]


def parse_fy_start(fy: str) -> int:
    """Parse '2024-25' into integer start year 2024."""
    return int(str(fy).strip().split("-")[0])


def next_financial_year(fy: str) -> str:
    """Return the consecutive next Indian financial year string (e.g., '2023-24' -> '2024-25')."""
    start = parse_fy_start(fy)
    nxt = start + 1
    return f"{nxt}-{str(nxt + 1)[-2:]}"


def prev_financial_year(fy: str) -> str:
    """Return the consecutive previous Indian financial year string (e.g., '2023-24' -> '2022-23')."""
    start = parse_fy_start(fy)
    prv = start - 1
    return f"{prv}-{str(prv + 1)[-2:]}"


def validate_datasets(
    historical_xlsx_path: Path | str = DEFAULT_HISTORICAL_XLSX,
    ml_csv_path: Path | str = DEFAULT_ML_CSV,
) -> dict[str, Any]:
    """
    Run full structural, statistical, and integrity validation on both supplied datasets.
    Does not mutate any file or drop/impute records.
    """
    xlsx_path = Path(historical_xlsx_path)
    csv_path = Path(ml_csv_path)

    if not xlsx_path.exists():
        raise FileNotFoundError(f"Historical dataset not found: {xlsx_path}")
    if not csv_path.exists():
        raise FileNotFoundError(f"ML dataset not found: {csv_path}")

    xl = pd.ExcelFile(xlsx_path)
    sheets = list(xl.sheet_names)
    missing_sheets = [s for s in EXPECTED_EXCEL_SHEETS if s not in sheets]

    original_df = xl.parse("Original_Data")
    cleaned_df = xl.parse("Cleaned_Data")
    scored_df = xl.parse("FinGuard_Scored_Data")
    ml_df = pd.read_csv(csv_path)

    # Quarterly data check: FinGuard_Cleaned_Historical_Dataset contains annual FY strings like '2024-25'
    fy_values = cleaned_df["Financial_Year"].dropna().astype(str).unique().tolist()
    has_quarterly_records = any("Q" in fy.upper() for fy in fy_values)

    # Duplicate detection
    cleaned_dups = int(cleaned_df.duplicated(subset=["Bank_Name", "Financial_Year"]).sum())
    scored_dups = int(scored_df.duplicated(subset=["Bank_Name", "Financial_Year"]).sum())
    ml_dups = int(ml_df.duplicated(subset=["Bank_Name", "Financial_Year"]).sum())

    # Bank category reclassifications across time
    cat_changes = (
        cleaned_df.groupby("Bank_Name")["Bank_Type"]
        .nunique()
        .loc[lambda s: s > 1]
        .index.tolist()
    )
    category_transitions: dict[str, list[dict[str, str]]] = {}
    for bank in cat_changes:
        sub = (
            cleaned_df[cleaned_df["Bank_Name"] == bank]
            .sort_values("FY_Start_Year")[["Financial_Year", "Bank_Type"]]
            .to_dict("records")
        )
        transitions = []
        last_type = None
        for rec in sub:
            if rec["Bank_Type"] != last_type:
                transitions.append({"from_fy": rec["Financial_Year"], "bank_type": rec["Bank_Type"]})
                last_type = rec["Bank_Type"]
        category_transitions[bank] = transitions

    # Score distribution
    band_counts = scored_df["Score_Band"].value_counts().to_dict()
    score_summary = {
        "count": int(scored_df["FinGuard_Score"].count()),
        "mean": round(float(scored_df["FinGuard_Score"].mean()), 4),
        "std": round(float(scored_df["FinGuard_Score"].std()), 4),
        "min": round(float(scored_df["FinGuard_Score"].min()), 4),
        "median": round(float(scored_df["FinGuard_Score"].median()), 4),
        "max": round(float(scored_df["FinGuard_Score"].max()), 4),
    }

    # Verify ML CSV alignment with FinGuard_Scored_Data
    missing_ml_cols = [c for c in REQUIRED_ML_COLUMNS if c not in ml_df.columns]
    score_lookup = scored_df.set_index(["Bank_Name", "Financial_Year"])["FinGuard_Score"].to_dict()

    fy_target_mismatches = 0
    current_score_diffs: list[float] = []
    prev_score_diffs: list[float] = []
    next_score_diffs: list[float] = []
    unmatched_targets = 0

    for _, row in ml_df.iterrows():
        bank = row["Bank_Name"]
        fy = row["Financial_Year"]
        tfy = row["Target_Financial_Year"]
        if next_financial_year(fy) != tfy:
            fy_target_mismatches += 1

        c_exp = score_lookup.get((bank, fy))
        p_exp = score_lookup.get((bank, prev_financial_year(fy)))
        n_exp = score_lookup.get((bank, tfy))

        if c_exp is None or p_exp is None or n_exp is None:
            unmatched_targets += 1
        else:
            current_score_diffs.append(abs(float(row["Current_FinGuard_Score"]) - float(c_exp)))
            prev_score_diffs.append(abs(float(row["Previous_Year_FinGuard_Score"]) - float(p_exp)))
            next_score_diffs.append(abs(float(row["Next_Year_FinGuard_Score"]) - float(n_exp)))

    # Chronological split check
    train_df = ml_df[ml_df["Split"] == "Train"]
    test_df = ml_df[ml_df["Split"] == "Test"]
    train_max_target_start = max(parse_fy_start(fy) for fy in train_df["Target_Financial_Year"]) if len(train_df) else 0
    test_min_feature_start = min(parse_fy_start(fy) for fy in test_df["Financial_Year"]) if len(test_df) else 0
    test_min_target_start = min(parse_fy_start(fy) for fy in test_df["Target_Financial_Year"]) if len(test_df) else 0

    # Check persistence baseline on Test
    test_err = test_df["Next_Year_FinGuard_Score"] - test_df["Current_FinGuard_Score"]
    persistence_mae = float(np.abs(test_err).mean())
    persistence_rmse = float(np.sqrt((test_err ** 2).mean()))

    issues: list[str] = []
    if missing_sheets:
        issues.append(f"Missing expected Excel sheets: {missing_sheets}")
    if missing_ml_cols:
        issues.append(f"Missing required ML columns: {missing_ml_cols}")
    if cleaned_dups > 0 or scored_dups > 0 or ml_dups > 0:
        issues.append(f"Duplicate records detected: cleaned={cleaned_dups}, scored={scored_dups}, ml={ml_dups}")
    if fy_target_mismatches > 0 or unmatched_targets > 0:
        issues.append(f"Target alignment issues: fy_mismatches={fy_target_mismatches}, unmatched={unmatched_targets}")
    if not has_quarterly_records:
        issues.append(
            "Quarterly data limitation: Datasets contain annual financial year records only (no quarterly ratios). "
            "Two-quarter financial warnings must not be fabricated; financial forecasts are labeled as annual."
        )
    if len(train_df[train_df["Bank_Type"] == "Small Finance Bank"]) < 20:
        issues.append(
            f"Small Finance Bank (SFB) ML limitation: Only {len(train_df[train_df['Bank_Type'] == 'Small Finance Bank'])} "
            "training rows exist for SFBs (vs 32 test rows); SFB prediction performance must be surfaced with caution."
        )

    report = {
        "files": {
            "historical_xlsx": str(xlsx_path),
            "ml_csv": str(csv_path),
        },
        "excel": {
            "sheets": sheets,
            "missing_sheets": missing_sheets,
            "original_shape": list(original_df.shape),
            "cleaned_shape": list(cleaned_df.shape),
            "scored_shape": list(scored_df.shape),
            "cleaned_columns": list(cleaned_df.columns),
            "scored_columns": list(scored_df.columns),
            "cleaned_dtypes": {k: str(v) for k, v in cleaned_df.dtypes.items()},
            "cleaned_missing_values": {k: int(v) for k, v in cleaned_df.isnull().sum().items() if v > 0},
            "scored_missing_values": {k: int(v) for k, v in scored_df.isnull().sum().items() if v > 0},
            "unique_banks_cleaned": int(cleaned_df["Bank_Name"].nunique()),
            "unique_banks_scored": int(scored_df["Bank_Name"].nunique()),
            "financial_years": sorted(fy_values, key=parse_fy_start),
            "has_quarterly_records": has_quarterly_records,
            "bank_categories_cleaned": cleaned_df["Bank_Type"].value_counts().to_dict(),
            "bank_categories_scored": scored_df["Bank_Type"].value_counts().to_dict(),
            "exclusion_reasons": {
                str(k): int(v)
                for k, v in cleaned_df[cleaned_df["Score_Eligible"] == "No"]["Exclusion_Reason"].value_counts().items()
            },
            "duplicates_cleaned": cleaned_dups,
            "duplicates_scored": scored_dups,
            "category_transitions": category_transitions,
            "score_summary": score_summary,
            "score_band_distribution": band_counts,
        },
        "ml_csv": {
            "shape": list(ml_df.shape),
            "columns": list(ml_df.columns),
            "missing_required_columns": missing_ml_cols,
            "dtypes": {k: str(v) for k, v in ml_df.dtypes.items()},
            "missing_values": {k: int(v) for k, v in ml_df.isnull().sum().items() if v > 0},
            "duplicates": ml_dups,
            "unique_banks": int(ml_df["Bank_Name"].nunique()),
            "target_variable": "Next_Year_FinGuard_Score",
            "splits": {
                "Train": {
                    "rows": int(len(train_df)),
                    "feature_fy_min": str(train_df["Financial_Year"].min()),
                    "feature_fy_max": str(train_df["Financial_Year"].max()),
                    "target_fy_min": str(train_df["Target_Financial_Year"].min()),
                    "target_fy_max": str(train_df["Target_Financial_Year"].max()),
                    "bank_types": train_df["Bank_Type"].value_counts().to_dict(),
                    "target_mean": round(float(train_df["Next_Year_FinGuard_Score"].mean()), 4),
                    "target_std": round(float(train_df["Next_Year_FinGuard_Score"].std()), 4),
                },
                "Test": {
                    "rows": int(len(test_df)),
                    "feature_fy_min": str(test_df["Financial_Year"].min()),
                    "feature_fy_max": str(test_df["Financial_Year"].max()),
                    "target_fy_min": str(test_df["Target_Financial_Year"].min()),
                    "target_fy_max": str(test_df["Target_Financial_Year"].max()),
                    "bank_types": test_df["Bank_Type"].value_counts().to_dict(),
                    "target_mean": round(float(test_df["Next_Year_FinGuard_Score"].mean()), 4),
                    "target_std": round(float(test_df["Next_Year_FinGuard_Score"].std()), 4),
                    "persistence_baseline_mae": round(persistence_mae, 4),
                    "persistence_baseline_rmse": round(persistence_rmse, 4),
                },
            },
            "target_alignment": {
                "fy_target_mismatches": fy_target_mismatches,
                "unmatched_targets": unmatched_targets,
                "max_diff_current_score": float(max(current_score_diffs)) if current_score_diffs else None,
                "max_diff_previous_score": float(max(prev_score_diffs)) if prev_score_diffs else None,
                "max_diff_next_score": float(max(next_score_diffs)) if next_score_diffs else None,
                "chronological_target_non_overlapping": train_max_target_start < test_min_target_start,
                "train_max_target_start": train_max_target_start,
                "test_min_feature_start": test_min_feature_start,
                "test_min_target_start": test_min_target_start,
            },
        },
        "documented_notes_and_limitations": issues,
        "valid": (
            not missing_sheets
            and not missing_ml_cols
            and cleaned_dups == 0
            and scored_dups == 0
            and ml_dups == 0
            and fy_target_mismatches == 0
            and unmatched_targets == 0
        ),
    }
    return report


if __name__ == "__main__":
    import json

    result = validate_datasets()
    print(json.dumps(result, indent=2))

