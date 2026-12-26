"""
FinGuard Composite Scoring Engine & What-If Simulator.

Implements the verified expanding peer-percentile FinGuard scoring methodology:
- Four required primary indicators (missing indicators are NEVER imputed):
  1. Net_NPA_Ratio   : weight = 0.40       (40.00%), lower is better
  2. CAR             : weight = 4 / 15     (26.67%), higher is better
  3. ROA             : weight = 4 / 15     (26.67%), higher is better
  4. Cost_to_Income  : weight = 1 / 15     (6.67%),  lower is better
- Expanding category peer reference pool up to financial year t (no future leakage).
- Minimum peer sample size MIN_REF = 20 for each indicator.
- Payments Banks are excluded (no comparable lending book / Net NPA framework).
- Score bands (project-defined, NOT official RBI ratings):
  - 80-100 : Safe
  - 60-79  : Caution (specifically >= 60 and < 80 after rounding to 2 decimals)
  - 40-59  : At-Risk (specifically >= 40 and < 60)
  - 0-39   : Critical (< 40)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.data_validation import DEFAULT_HISTORICAL_XLSX, parse_fy_start

MIN_REF = 20

INDICATOR_SPECS: dict[str, dict[str, Any]] = {
    "Net_NPA_Ratio": {
        "weight": 0.4,
        "display_weight": "40.00%",
        "direction": "lower_is_better",
        "score_col": "Score_Net_NPA",
        "peern_col": "PeerN_Net_NPA",
        "label": "Net NPA Ratio (%)",
    },
    "CAR": {
        "weight": 4.0 / 15.0,
        "display_weight": "26.67%",
        "direction": "higher_is_better",
        "score_col": "Score_CAR",
        "peern_col": "PeerN_CAR",
        "label": "Capital Adequacy Ratio (%)",
    },
    "ROA": {
        "weight": 4.0 / 15.0,
        "display_weight": "26.67%",
        "direction": "higher_is_better",
        "score_col": "Score_ROA",
        "peern_col": "PeerN_ROA",
        "label": "Return on Assets (%)",
    },
    "Cost_to_Income": {
        "weight": 1.0 / 15.0,
        "display_weight": "6.67%",
        "direction": "lower_is_better",
        "score_col": "Score_Cost_to_Income",
        "peern_col": "PeerN_Cost_to_Income",
        "label": "Cost-to-Income Ratio (%)",
    },
}

EXCLUDED_BANK_TYPES = {"Payments Bank"}


def assign_score_band(score: float) -> str:
    """Assign FinGuard health band from a 2-decimal rounded composite score."""
    if score >= 80.0:
        return "Safe"
    if score >= 60.0:
        return "Caution"
    if score >= 40.0:
        return "At-Risk"
    return "Critical"


def compute_indicator_subscore(value: float, reference_values: np.ndarray, direction: str) -> float:
    """
    Compute midpoint percentile sub-score in [0, 100]:
      P = 100 * (count(R < x) + 0.5 * count(R == x)) / |R|
      - higher_is_better -> S = P
      - lower_is_better  -> S = 100 - P
    """
    if len(reference_values) == 0:
        raise ValueError("Reference pool is empty.")
    less_count = float(np.sum(reference_values < value))
    equal_count = float(np.sum(reference_values == value))
    percentile = 100.0 * (less_count + 0.5 * equal_count) / float(len(reference_values))
    if direction == "higher_is_better":
        return percentile
    if direction == "lower_is_better":
        return 100.0 - percentile
    raise ValueError(f"Unsupported direction: {direction}")


def score_single_observation(
    indicators: dict[str, float | None],
    peer_pools: dict[str, np.ndarray],
    bank_type: str,
) -> dict[str, Any]:
    """
    Compute composite FinGuard score and indicator sub-scores for one bank observation
    against pre-built category peer reference pools.
    Never substitutes missing indicators with zero.
    """
    if bank_type in EXCLUDED_BANK_TYPES:
        return {
            "eligible": False,
            "reason": f"{bank_type} is excluded from the scheduled commercial bank scoring framework.",
        }

    missing = [k for k in INDICATOR_SPECS if indicators.get(k) is None or pd.isna(indicators.get(k))]
    if missing:
        return {
            "eligible": False,
            "reason": f"Missing required indicator(s): {', '.join(missing)}. Missing ratios are never imputed.",
        }

    sub_scores: dict[str, float] = {}
    peer_counts: dict[str, int] = {}
    weighted_sum = 0.0

    for col, spec in INDICATOR_SPECS.items():
        pool = peer_pools.get(col, np.array([], dtype=float))
        peer_n = int(len(pool))
        if peer_n < MIN_REF:
            return {
                "eligible": False,
                "reason": f"Insufficient peer history for {col} ({peer_n} < {MIN_REF}).",
            }
        val = float(indicators[col])  # type: ignore[arg-type]
        sub = compute_indicator_subscore(val, pool, spec["direction"])
        sub_scores[spec["score_col"]] = round(sub, 4)
        peer_counts[spec["peern_col"]] = peer_n
        weighted_sum += spec["weight"] * sub

    composite = round(float(weighted_sum), 2)
    band = assign_score_band(composite)

    return {
        "eligible": True,
        "FinGuard_Score": composite,
        "Score_Band": band,
        "sub_scores": sub_scores,
        "peer_counts": peer_counts,
        "raw_weighted_sum": weighted_sum,
    }


def build_peer_pools(
    cleaned_df: pd.DataFrame,
    bank_type: str,
    fy_start_year: int,
) -> dict[str, np.ndarray]:
    """Build non-missing historical peer pools up to fy_start_year (inclusive) for a bank_type."""
    mask = (cleaned_df["Bank_Type"] == bank_type) & (cleaned_df["FY_Start_Year"] <= fy_start_year)
    subset = cleaned_df.loc[mask]
    pools: dict[str, np.ndarray] = {}
    for col in INDICATOR_SPECS:
        vals = subset[col].dropna().to_numpy(dtype=float)
        pools[col] = vals
    return pools


def recompute_all_scores(cleaned_df: pd.DataFrame) -> pd.DataFrame:
    """
    Recompute FinGuard scores across the full Cleaned_Data table chronologically
    (using only observations up to each row's FY_Start_Year).
    """
    df = cleaned_df.copy()
    if "FY_Start_Year" not in df.columns:
        df["FY_Start_Year"] = df["Financial_Year"].map(parse_fy_start)

    # Cache peer pools by (Bank_Type, FY_Start_Year)
    pool_cache: dict[tuple[str, int], dict[str, np.ndarray]] = {}
    rows: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        btype = str(row["Bank_Type"])
        fy_start = int(row["FY_Start_Year"])
        cache_key = (btype, fy_start)
        if cache_key not in pool_cache:
            pool_cache[cache_key] = build_peer_pools(df, btype, fy_start)

        indicators = {col: row[col] for col in INDICATOR_SPECS}
        res = score_single_observation(indicators, pool_cache[cache_key], btype)
        if res["eligible"]:
            rows.append(
                {
                    "Record_ID": int(row["Record_ID"]),
                    "Bank_Name": row["Bank_Name"],
                    "Financial_Year": row["Financial_Year"],
                    "Bank_Type": btype,
                    **{col: float(row[col]) for col in INDICATOR_SPECS},
                    **res["sub_scores"],
                    **res["peer_counts"],
                    "FinGuard_Score": res["FinGuard_Score"],
                    "Score_Band": res["Score_Band"],
                }
            )

    return pd.DataFrame(rows)


def verify_against_historical_scored(
    historical_xlsx_path: Path | str = DEFAULT_HISTORICAL_XLSX,
) -> dict[str, Any]:
    """
    Verify 100% exact reproduction of FinGuard_Scored_Data from Cleaned_Data.
    """
    xl = pd.ExcelFile(historical_xlsx_path)
    cleaned_df = xl.parse("Cleaned_Data")
    expected_scored = xl.parse("FinGuard_Scored_Data")

    recomputed = recompute_all_scores(cleaned_df)
    merged = expected_scored.merge(
        recomputed,
        on=["Record_ID", "Bank_Name", "Financial_Year", "Bank_Type"],
        suffixes=("_expected", "_recomputed"),
        how="outer",
    )

    row_count_match = len(recomputed) == len(expected_scored)
    max_score_diff = float((merged["FinGuard_Score_expected"] - merged["FinGuard_Score_recomputed"]).abs().max())
    band_mismatches = int((merged["Score_Band_expected"] != merged["Score_Band_recomputed"]).sum())

    subscore_diffs: dict[str, float] = {}
    peern_mismatches: dict[str, int] = {}
    for spec in INDICATOR_SPECS.values():
        sc = spec["score_col"]
        pc = spec["peern_col"]
        subscore_diffs[sc] = float((merged[f"{sc}_expected"] - merged[f"{sc}_recomputed"]).abs().max())
        peern_mismatches[pc] = int((merged[f"{pc}_expected"] != merged[f"{pc}_recomputed"]).sum())

    exact_match = (
        row_count_match
        and max_score_diff <= 1e-9
        and band_mismatches == 0
        and all(v <= 1e-3 for v in subscore_diffs.values())
        and all(v == 0 for v in peern_mismatches.values())
    )

    return {
        "exact_match": exact_match,
        "expected_rows": int(len(expected_scored)),
        "recomputed_rows": int(len(recomputed)),
        "max_composite_score_diff": max_score_diff,
        "band_mismatches": band_mismatches,
        "max_subscore_diffs": subscore_diffs,
        "peern_mismatches": peern_mismatches,
    }


def simulate_what_if_score(
    cleaned_df: pd.DataFrame,
    bank_type: str,
    financial_year: str,
    actual_indicators: dict[str, float | None],
    simulated_indicators: dict[str, float],
) -> dict[str, Any]:
    """
    Recalculate FinGuard score for hypothetical indicator inputs using the exact same
    category & historical peer pool as the bank's reference financial year.
    Never saves or mutates historical records.
    """
    fy_start = parse_fy_start(financial_year)
    pools = build_peer_pools(cleaned_df, bank_type, fy_start)

    original = score_single_observation(actual_indicators, pools, bank_type)
    simulated = score_single_observation(simulated_indicators, pools, bank_type)

    if not simulated["eligible"]:
        raise ValueError(simulated["reason"])

    orig_score = original["FinGuard_Score"] if original["eligible"] else None
    orig_band = original["Score_Band"] if original["eligible"] else None
    sim_score = simulated["FinGuard_Score"]
    sim_band = simulated["Score_Band"]
    delta = round(sim_score - orig_score, 2) if orig_score is not None else None

    return {
        "is_simulation": True,
        "bank_type": bank_type,
        "reference_financial_year": financial_year,
        "original_score": orig_score,
        "original_band": orig_band,
        "original_eligible": original["eligible"],
        "simulated_score": sim_score,
        "simulated_band": sim_band,
        "score_difference": delta,
        "band_changed": (orig_band != sim_band) if orig_band is not None else None,
        "simulated_sub_scores": simulated["sub_scores"],
        "peer_counts": simulated["peer_counts"],
        "disclaimer": (
            "Hypothetical simulation calculated against historical category peer distribution. "
            "Not stored as historical data and not an official RBI rating."
        ),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(verify_against_historical_scored(), indent=2))

