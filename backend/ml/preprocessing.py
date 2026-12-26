"""
FinGuard Leakage-Free ML Preprocessing Module.

Enforces strict chronological splitting and verified feature selection:
- Allowed predictive features (verified from FinGuard_ML_Training_Dataset.csv):
  - Net_NPA_Ratio
  - CAR
  - ROA
  - Cost_to_Income
  - Current_FinGuard_Score
  - Previous_Year_FinGuard_Score
  - Previous_Year_Score_Change
  - Bank_Type_Public
  - Bank_Type_Private
  - Bank_Type_SFB
- Forbidden columns (identifiers, split tags, future targets):
  - Bank_Name, Financial_Year, Bank_Type, Target_Financial_Year, Split, Next_Year_FinGuard_Score
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.data_validation import DEFAULT_ML_CSV, next_financial_year, parse_fy_start, prev_financial_year

FEATURE_COLUMNS: list[str] = [
    "Net_NPA_Ratio",
    "CAR",
    "ROA",
    "Cost_to_Income",
    "Current_FinGuard_Score",
    "Previous_Year_FinGuard_Score",
    "Previous_Year_Score_Change",
    "Bank_Type_Public",
    "Bank_Type_Private",
    "Bank_Type_SFB",
]

FORBIDDEN_COLUMNS: set[str] = {
    "Bank_Name",
    "Financial_Year",
    "Bank_Type",
    "Target_Financial_Year",
    "Split",
    "Next_Year_FinGuard_Score",
}

TARGET_COLUMN = "Next_Year_FinGuard_Score"


def assert_no_leakage(columns: list[str]) -> None:
    """Verify no identifier, split label, or future target column appears in feature matrix."""
    leaked = set(columns).intersection(FORBIDDEN_COLUMNS)
    if leaked:
        raise ValueError(f"Data leakage detected! Forbidden columns in features: {sorted(leaked)}")
    if list(columns) != FEATURE_COLUMNS:
        raise ValueError(f"Unexpected feature columns: {columns} != {FEATURE_COLUMNS}")


def load_chronological_splits(
    ml_csv_path: Path | str = DEFAULT_ML_CSV,
) -> dict[str, Any]:
    """
    Load Train and Test sets using the chronological Split column.
    Never uses random train-test splitting.
    """
    df = pd.read_csv(ml_csv_path)
    df["FY_Start"] = df["Financial_Year"].map(parse_fy_start)
    df = df.sort_values(["FY_Start", "Bank_Name"]).reset_index(drop=True)

    train_df = df[df["Split"] == "Train"].copy().reset_index(drop=True)
    test_df = df[df["Split"] == "Test"].copy().reset_index(drop=True)

    if len(train_df) == 0 or len(test_df) == 0:
        raise ValueError("Train or Test split is empty.")

    # Verify strict chronological separation on target years
    max_train_target = max(parse_fy_start(x) for x in train_df["Target_Financial_Year"])
    min_test_target = min(parse_fy_start(x) for x in test_df["Target_Financial_Year"])
    if max_train_target >= min_test_target:
        raise ValueError(
            f"Chronological leak: train max target ({max_train_target}) >= test min target ({min_test_target})"
        )

    X_train = train_df[FEATURE_COLUMNS].copy()
    y_train = train_df[TARGET_COLUMN].copy()
    X_test = test_df[FEATURE_COLUMNS].copy()
    y_test = test_df[TARGET_COLUMN].copy()

    assert_no_leakage(list(X_train.columns))
    assert_no_leakage(list(X_test.columns))

    return {
        "full_df": df,
        "train_df": train_df,
        "test_df": test_df,
        "X_train": X_train,
        "y_train": y_train,
        "X_test": X_test,
        "y_test": y_test,
    }


def make_year_cv_splits(train_df: pd.DataFrame, min_train_years: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """
    Expanding-window year-grouped cross-validation splits inside Train only.
    All records of year y+1 are validated strictly on models trained on years <= y.
    """
    years = sorted(train_df["FY_Start"].unique().tolist())
    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for i in range(min_train_years, len(years)):
        val_year = years[i]
        tr_idx = train_df.index[train_df["FY_Start"] < val_year].to_numpy()
        val_idx = train_df.index[train_df["FY_Start"] == val_year].to_numpy()
        if len(tr_idx) > 0 and len(val_idx) > 0:
            splits.append((tr_idx, val_idx))
    return splits


def build_inference_row(scored_bank_history: pd.DataFrame) -> dict[str, Any]:
    """
    Build a leakage-free inference feature row from a single bank's chronologically sorted
    FinGuard_Scored_Data records (for predicting next FY from its latest available scored FY).
    Returns eligibility + clear limitation if consecutive prior-year data is missing.
    """
    if scored_bank_history.empty:
        return {"eligible": False, "reason": "No scored FinGuard records available for this bank."}

    df = scored_bank_history.copy()
    df["FY_Start"] = df["Financial_Year"].map(parse_fy_start)
    df = df.sort_values("FY_Start").reset_index(drop=True)

    latest = df.iloc[-1]
    latest_fy = str(latest["Financial_Year"])
    expected_prev_fy = prev_financial_year(latest_fy)
    prev_rows = df[df["Financial_Year"] == expected_prev_fy]

    if prev_rows.empty:
        return {
            "eligible": False,
            "reason": (
                f"Consecutive previous financial year ({expected_prev_fy}) scored record is unavailable "
                f"for {latest['Bank_Name']} (latest scored FY: {latest_fy}). Cannot compute lag features without inventing data."
            ),
            "latest_financial_year": latest_fy,
        }

    prev = prev_rows.iloc[-1]
    btype = str(latest["Bank_Type"])
    if btype not in {"Public Sector Bank", "Private Sector Bank", "Small Finance Bank"}:
        return {
            "eligible": False,
            "reason": f"Bank category '{btype}' is outside the trained model categories.",
            "latest_financial_year": latest_fy,
        }

    current_score = float(latest["FinGuard_Score"])
    prev_score = float(prev["FinGuard_Score"])

    features = {
        "Net_NPA_Ratio": float(latest["Net_NPA_Ratio"]),
        "CAR": float(latest["CAR"]),
        "ROA": float(latest["ROA"]),
        "Cost_to_Income": float(latest["Cost_to_Income"]),
        "Current_FinGuard_Score": current_score,
        "Previous_Year_FinGuard_Score": prev_score,
        "Previous_Year_Score_Change": round(current_score - prev_score, 4),
        "Bank_Type_Public": 1 if btype == "Public Sector Bank" else 0,
        "Bank_Type_Private": 1 if btype == "Private Sector Bank" else 0,
        "Bank_Type_SFB": 1 if btype == "Small Finance Bank" else 0,
    }

    return {
        "eligible": True,
        "bank_name": str(latest["Bank_Name"]),
        "bank_type": btype,
        "base_financial_year": latest_fy,
        "target_financial_year": next_financial_year(latest_fy),
        "current_score": current_score,
        "previous_score": prev_score,
        "features": features,
        "limited_category_warning": (
            "Small Finance Banks have only 10 historical training samples (2020-21 -> 2021-22) "
            "in the ML dataset; treat SFB ML projections with elevated caution."
            if btype == "Small Finance Bank"
            else None
        ),
    }

