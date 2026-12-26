"""Tests for FinGuard Phase 2 scoring engine verification."""

import pandas as pd
import pytest

from backend.ml.data_validation import DEFAULT_HISTORICAL_XLSX
from backend.ml.scoring import (
    INDICATOR_SPECS,
    assign_score_band,
    score_single_observation,
    simulate_what_if_score,
    verify_against_historical_scored,
)


def test_weights_sum_to_one():
    total_weight = sum(spec["weight"] for spec in INDICATOR_SPECS.values())
    assert abs(total_weight - 1.0) < 1e-12


def test_score_bands():
    assert assign_score_band(80.0) == "Safe"
    assert assign_score_band(79.99) == "Caution"
    assert assign_score_band(60.0) == "Caution"
    assert assign_score_band(59.99) == "At-Risk"
    assert assign_score_band(40.0) == "At-Risk"
    assert assign_score_band(39.99) == "Critical"


def test_missing_indicator_never_imputed():
    pools = {col: pd.Series(range(25), dtype=float).to_numpy() for col in INDICATOR_SPECS}
    res = score_single_observation(
        {"Net_NPA_Ratio": 1.0, "CAR": None, "ROA": 1.2, "Cost_to_Income": 45.0},
        pools,
        "Private Sector Bank",
    )
    assert res["eligible"] is False
    assert "Missing required indicator" in res["reason"]


def test_payments_bank_excluded():
    pools = {col: pd.Series(range(25), dtype=float).to_numpy() for col in INDICATOR_SPECS}
    res = score_single_observation(
        {"Net_NPA_Ratio": 0.5, "CAR": 20.0, "ROA": 1.0, "Cost_to_Income": 60.0},
        pools,
        "Payments Bank",
    )
    assert res["eligible"] is False


def test_exact_historical_score_reproduction():
    verification = verify_against_historical_scored()
    assert verification["exact_match"] is True
    assert verification["expected_rows"] == 817
    assert verification["recomputed_rows"] == 817
    assert verification["max_composite_score_diff"] == 0.0
    assert verification["band_mismatches"] == 0
    assert all(v == 0 for v in verification["peern_mismatches"].values())


def test_what_if_simulation_monotonicity():
    cleaned = pd.read_excel(DEFAULT_HISTORICAL_XLSX, sheet_name="Cleaned_Data")
    actual = {"Net_NPA_Ratio": 2.0, "CAR": 14.0, "ROA": 0.8, "Cost_to_Income": 52.0}
    better = {"Net_NPA_Ratio": 0.5, "CAR": 17.0, "ROA": 1.5, "Cost_to_Income": 40.0}
    res = simulate_what_if_score(cleaned, "Private Sector Bank", "2024-25", actual, better)
    assert res["is_simulation"] is True
    assert res["simulated_score"] > res["original_score"]
    assert res["score_difference"] > 0

