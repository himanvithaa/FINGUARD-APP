"""
FinGuard Bank Analytics, Exploration, Profile, Comparison, and Ranking Service.

Reads immutable dataset/FinGuard_Cleaned_Historical_Dataset.xlsx in read-only mode.
Never fabricates ratios, never imputes missing values as zero, and enforces
category-separated peer comparisons and rankings.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from backend.app.core.config import get_settings
from backend.ml.data_validation import parse_fy_start, prev_financial_year, validate_datasets
from backend.ml.predict import load_evaluation_report, predict_bank_next_year
from backend.ml.scoring import INDICATOR_SPECS, simulate_what_if_score

logger = logging.getLogger(__name__)

INDICATOR_EXPLANATIONS: dict[str, dict[str, str]] = {
    "Net_NPA_Ratio": {
        "name": "Net NPA Ratio",
        "weight": "40.00%",
        "direction": "Lower is better",
        "plain_english": (
            "Share of net loans where borrowers have stopped paying on schedule after deducting provisions. "
            "A lower ratio indicates stronger loan book quality."
        ),
    },
    "CAR": {
        "name": "Capital Adequacy Ratio (CAR)",
        "weight": "26.67%",
        "direction": "Higher is better",
        "plain_english": (
            "Capital buffer a bank holds relative to risk-weighted assets. Higher CAR provides greater cushion "
            "to absorb unexpected credit losses."
        ),
    },
    "ROA": {
        "name": "Return on Assets (ROA)",
        "weight": "26.67%",
        "direction": "Higher is better",
        "plain_english": (
            "How profitably a bank uses its total assets to generate net earnings. Positive and steady ROA reflects "
            "core operational profitability."
        ),
    },
    "Cost_to_Income": {
        "name": "Cost-to-Income Ratio",
        "weight": "6.67%",
        "direction": "Lower is better",
        "plain_english": (
            "Operating expenses divided by total operating income. Lower values indicate tighter operational cost efficiency."
        ),
    },
}


def _clean_float(val: Any) -> float | None:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 4)


def _clean_str(val: Any) -> str | None:
    if val is None or pd.isna(val):
        return None
    return str(val)


class BankDataService:
    """Thread-safe read-only service backing FinGuard analytics endpoints."""

    def __init__(self) -> None:
        settings = get_settings()
        xl = pd.ExcelFile(settings.dataset_xlsx_path)
        self.cleaned_df: pd.DataFrame = xl.parse("Cleaned_Data").copy()
        self.scored_df: pd.DataFrame = xl.parse("FinGuard_Scored_Data").copy()

        self.cleaned_df["FY_Start"] = self.cleaned_df["FY_Start_Year"].astype(int)
        self.scored_df["FY_Start"] = self.scored_df["Financial_Year"].map(parse_fy_start)

        self.all_fys: list[str] = sorted(
            self.cleaned_df["Financial_Year"].unique().tolist(), key=parse_fy_start
        )
        self.scored_fys: list[str] = sorted(
            self.scored_df["Financial_Year"].unique().tolist(), key=parse_fy_start
        )
        self.latest_fy: str = self.all_fys[-1]
        self.latest_scored_fy: str = self.scored_fys[-1]

        self._scored_index: dict[tuple[str, str], pd.Series] = {
            (str(r["Bank_Name"]), str(r["Financial_Year"])): r for _, r in self.scored_df.iterrows()
        }

    def get_all_bank_names(self) -> list[str]:
        return sorted(self.cleaned_df["Bank_Name"].unique().tolist())

    def _bank_latest_summary(self, bank_name: str, target_fy: str | None = None) -> dict[str, Any]:
        c_rows = self.cleaned_df[self.cleaned_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        s_rows = self.scored_df[self.scored_df["Bank_Name"] == bank_name].sort_values("FY_Start")

        if target_fy:
            c_match = c_rows[c_rows["Financial_Year"] == target_fy]
            latest_cleaned = c_match.iloc[-1] if not c_match.empty else c_rows.iloc[-1]
        else:
            latest_cleaned = c_rows.iloc[-1]

        latest_fy_str = str(latest_cleaned["Financial_Year"])
        scored_latest = self._scored_index.get((bank_name, latest_fy_str))
        if scored_latest is None and not s_rows.empty and target_fy is None:
            scored_latest = s_rows.iloc[-1]

        score = _clean_float(scored_latest["FinGuard_Score"]) if scored_latest is not None else None
        band = str(scored_latest["Score_Band"]) if scored_latest is not None else None
        scored_fy = str(scored_latest["Financial_Year"]) if scored_latest is not None else None

        # Previous scored year movement
        prev_score = None
        score_change = None
        trend_direction = "Unavailable"
        if scored_latest is not None:
            scored_list = s_rows[s_rows["FY_Start"] <= int(scored_latest["FY_Start"])]
            if len(scored_list) >= 2:
                prev_row = scored_list.iloc[-2]
                prev_score = _clean_float(prev_row["FinGuard_Score"])
                if prev_score is not None and score is not None:
                    score_change = round(score - prev_score, 2)
                    if score_change >= 2.0:
                        trend_direction = "Improving"
                    elif score_change <= -2.0:
                        trend_direction = "Deteriorating"
                    else:
                        trend_direction = "Stable"

        return {
            "bank_name": bank_name,
            "bank_type": str(latest_cleaned["Bank_Type"]),
            "latest_financial_year": latest_fy_str,
            "latest_scored_financial_year": scored_fy,
            "fin_guard_score": score,
            "score_band": band,
            "previous_score": prev_score,
            "score_change": score_change,
            "trend_direction": trend_direction,
            "score_eligible": scored_latest is not None,
            "exclusion_reason": _clean_str(latest_cleaned["Exclusion_Reason"]),
            "net_npa_ratio": _clean_float(latest_cleaned["Net_NPA_Ratio"]),
            "car": _clean_float(latest_cleaned["CAR"]),
            "roa": _clean_float(latest_cleaned["ROA"]),
            "cost_to_income": _clean_float(latest_cleaned["Cost_to_Income"]),
            "available_years_count": int(len(c_rows)),
            "scored_years_count": int(len(s_rows)),
        }

    def get_overview_stats(self) -> dict[str, Any]:
        """Real dataset KPIs for FinGuard Home page (zero fabricated numbers)."""
        latest_fy_scored = self.scored_df[self.scored_df["Financial_Year"] == self.latest_scored_fy]
        summaries = [self._bank_latest_summary(b) for b in self.get_all_bank_names()]
        latest_scored_summaries = [
            s for s in summaries if s["latest_scored_financial_year"] == self.latest_scored_fy and s["fin_guard_score"] is not None
        ]

        improving = sum(1 for s in latest_scored_summaries if s["trend_direction"] == "Improving")
        deteriorating = sum(1 for s in latest_scored_summaries if s["trend_direction"] == "Deteriorating")
        stable = sum(1 for s in latest_scored_summaries if s["trend_direction"] == "Stable")

        band_counts = latest_fy_scored["Score_Band"].value_counts().to_dict()
        avg_latest_score = round(float(latest_fy_scored["FinGuard_Score"].mean()), 2)

        return {
            "total_banks_covered": int(self.cleaned_df["Bank_Name"].nunique()),
            "scorable_banks_latest_fy": int(len(latest_fy_scored)),
            "total_historical_records": int(len(self.cleaned_df)),
            "total_scored_records": int(len(self.scored_df)),
            "latest_financial_year": self.latest_fy,
            "average_finguard_score_latest_fy": avg_latest_score,
            "improving_banks_count": improving,
            "deteriorating_banks_count": deteriorating,
            "stable_banks_count": stable,
            "latest_fy_band_distribution": band_counts,
            "quarterly_data_available": False,
            "data_coverage_years": f"{self.all_fys[0]} to {self.all_fys[-1]}",
        }

    def list_banks(
        self,
        search: str | None = None,
        bank_type: str | None = None,
        health_category: str | None = None,
        financial_year: str | None = None,
        sort_by: str = "fin_guard_score",
        sort_order: str = "desc",
    ) -> dict[str, Any]:
        """Explore & filter banks cleanly without comparing unlike entities or faking missing scores."""
        if financial_year and financial_year in self.all_fys:
            # Show only banks present in that selected FY
            bank_names = sorted(
                self.cleaned_df[self.cleaned_df["Financial_Year"] == financial_year]["Bank_Name"].unique().tolist()
            )
            items = [self._bank_latest_summary(b, target_fy=financial_year) for b in bank_names]
        else:
            items = [self._bank_latest_summary(b) for b in self.get_all_bank_names()]

        if search:
            q = search.strip().lower()
            items = [x for x in items if q in x["bank_name"].lower()]
        if bank_type and bank_type != "All":
            items = [x for x in items if x["bank_type"] == bank_type]
        if health_category and health_category != "All":
            items = [x for x in items if x["score_band"] == health_category]

        reverse = sort_order.lower() != "asc"

        def sort_key(item: dict[str, Any]) -> tuple[int, Any]:
            val = item.get(sort_by)
            if val is None:
                # Always keep missing/unscored at the bottom regardless of asc/desc
                return (1, 0)
            if isinstance(val, str):
                return (0, val)
            return (0, -float(val) if reverse else float(val))

        if sort_by == "bank_name":
            items.sort(key=lambda x: str(x["bank_name"]), reverse=reverse)
        else:
            items.sort(key=sort_key)

        return {
            "total": len(items),
            "financial_years": self.all_fys,
            "latest_financial_year": self.latest_fy,
            "bank_types": ["Public Sector Bank", "Private Sector Bank", "Small Finance Bank", "Payments Bank"],
            "health_categories": ["Safe", "Caution", "At-Risk", "Critical"],
            "banks": items,
        }

    def get_bank_profile(self, bank_name: str) -> dict[str, Any]:
        """Return complete bank profile: overview, ratios, history, explainability, AI forecast."""
        c_rows = self.cleaned_df[self.cleaned_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        if c_rows.empty:
            raise KeyError(f"Bank '{bank_name}' not found in dataset.")

        s_rows = self.scored_df[self.scored_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        summary = self._bank_latest_summary(bank_name)

        scored_map = {str(r["Financial_Year"]): r for _, r in s_rows.iterrows()}
        history: list[dict[str, Any]] = []
        for _, row in c_rows.iterrows():
            fy = str(row["Financial_Year"])
            sr = scored_map.get(fy)
            history.append(
                {
                    "financial_year": fy,
                    "bank_type": str(row["Bank_Type"]),
                    "net_npa_ratio": _clean_float(row["Net_NPA_Ratio"]),
                    "car": _clean_float(row["CAR"]),
                    "roa": _clean_float(row["ROA"]),
                    "cost_to_income": _clean_float(row["Cost_to_Income"]),
                    "score_eligible": str(row["Score_Eligible"]) == "Yes",
                    "exclusion_reason": _clean_str(row["Exclusion_Reason"]),
                    "suspicious_flags": _clean_str(row["Suspicious_Flags"]),
                    "fin_guard_score": _clean_float(sr["FinGuard_Score"]) if sr is not None else None,
                    "score_band": str(sr["Score_Band"]) if sr is not None else None,
                    "sub_scores": {
                        "net_npa": _clean_float(sr["Score_Net_NPA"]) if sr is not None else None,
                        "car": _clean_float(sr["Score_CAR"]) if sr is not None else None,
                        "roa": _clean_float(sr["Score_ROA"]) if sr is not None else None,
                        "cost_to_income": _clean_float(sr["Score_Cost_to_Income"]) if sr is not None else None,
                    },
                }
            )

        # Category change disclosure (e.g. IDBI Bank)
        unique_types = c_rows["Bank_Type"].unique().tolist()
        category_note = None
        if len(unique_types) > 1:
            transitions = []
            prev_t = None
            for _, r in c_rows.iterrows():
                if r["Bank_Type"] != prev_t:
                    transitions.append(f"{r['Bank_Type']} from {r['Financial_Year']}")
                    prev_t = r["Bank_Type"]
            category_note = "Historical reclassification in RBI data: " + " -> ".join(transitions)

        health_explanation = self._build_health_explanation(s_rows, c_rows, summary)
        prediction = predict_bank_next_year(bank_name, scored_df=self.scored_df)

        return {
            "summary": summary,
            "category_reclassification_note": category_note,
            "indicator_glossary": INDICATOR_EXPLANATIONS,
            "history": history,
            "health_explanation": health_explanation,
            "prediction": prediction,
            "methodology_note": (
                "FinGuard score bands (Safe 80-100, Caution 60-79, At-Risk 40-59, Critical 0-39) are "
                "FinGuard project-defined relative peer benchmarks within the bank's category — NOT official RBI ratings."
            ),
        }

    def _build_health_explanation(
        self, s_rows: pd.DataFrame, c_rows: pd.DataFrame, summary: dict[str, Any]
    ) -> dict[str, Any]:
        """Generate transparent, non-causal explanation from actual historical changes and sub-scores."""
        improving: list[str] = []
        deteriorating: list[str] = []
        monitor_next: list[str] = []

        if s_rows.empty:
            return {
                "improving_factors": [],
                "deteriorating_factors": [],
                "highest_risk_indicator": None,
                "why_score_changed": summary.get("exclusion_reason") or "Bank has no eligible composite scores.",
                "what_to_monitor_next": ["Ensure all four primary indicators are reported before composite scoring."],
                "causation_disclaimer": "Descriptive movement only; statistical indicator changes do not prove causation.",
            }

        latest = s_rows.iloc[-1]
        prev = s_rows.iloc[-2] if len(s_rows) >= 2 else None

        # Sub-score risk identification (lowest peer percentile sub-score = highest risk drag)
        sub_map = {
            "Net NPA Ratio": float(latest["Score_Net_NPA"]),
            "Capital Adequacy Ratio (CAR)": float(latest["Score_CAR"]),
            "Return on Assets (ROA)": float(latest["Score_ROA"]),
            "Cost-to-Income Ratio": float(latest["Score_Cost_to_Income"]),
        }
        weakest_name = min(sub_map, key=lambda k: sub_map[k])
        weakest_sub = round(sub_map[weakest_name], 1)

        # Year-over-year directional change breakdown
        if prev is not None:
            npa_diff = float(latest["Net_NPA_Ratio"]) - float(prev["Net_NPA_Ratio"])
            car_diff = float(latest["CAR"]) - float(prev["CAR"])
            roa_diff = float(latest["ROA"]) - float(prev["ROA"])
            ci_diff = float(latest["Cost_to_Income"]) - float(prev["Cost_to_Income"])

            if npa_diff <= -0.05:
                improving.append(f"Net NPA Ratio decreased by {abs(npa_diff):.2f} percentage points ({prev['Net_NPA_Ratio']:.2f}% -> {latest['Net_NPA_Ratio']:.2f}%).")
            elif npa_diff >= 0.05:
                deteriorating.append(f"Net NPA Ratio increased by {npa_diff:.2f} percentage points ({prev['Net_NPA_Ratio']:.2f}% -> {latest['Net_NPA_Ratio']:.2f}%).")

            if car_diff >= 0.25:
                improving.append(f"CAR strengthened by {car_diff:.2f} percentage points ({prev['CAR']:.2f}% -> {latest['CAR']:.2f}%).")
            elif car_diff <= -0.25:
                deteriorating.append(f"CAR declined by {abs(car_diff):.2f} percentage points ({prev['CAR']:.2f}% -> {latest['CAR']:.2f}%).")

            if roa_diff >= 0.05:
                improving.append(f"ROA rose by {roa_diff:.2f} percentage points ({prev['ROA']:.2f}% -> {latest['ROA']:.2f}%).")
            elif roa_diff <= -0.05:
                deteriorating.append(f"ROA fell by {abs(roa_diff):.2f} percentage points ({prev['ROA']:.2f}% -> {latest['ROA']:.2f}%).")

            if ci_diff <= -0.5:
                improving.append(f"Cost-to-Income improved (fell by {abs(ci_diff):.2f} pp to {latest['Cost_to_Income']:.2f}%).")
            elif ci_diff >= 0.5:
                deteriorating.append(f"Cost-to-Income rose by {ci_diff:.2f} pp ({prev['Cost_to_Income']:.2f}% -> {latest['Cost_to_Income']:.2f}%).")

            sc_chg = float(latest["FinGuard_Score"]) - float(prev["FinGuard_Score"])
            why_changed = (
                f"From {prev['Financial_Year']} to {latest['Financial_Year']}, the FinGuard score moved by "
                f"{sc_chg:+.2f} points ({prev['FinGuard_Score']:.2f} -> {latest['FinGuard_Score']:.2f}), "
                f"associated with shifts in its weighted peer percentiles (Net NPA 40%, CAR 26.67%, ROA 26.67%, Cost-to-Income 6.67%)."
            )
        else:
            why_changed = (
                f"{latest['Financial_Year']} is the first scored year for this bank ({latest['FinGuard_Score']:.2f}), "
                "so year-over-year score comparison is not yet available."
            )

        if float(latest["Net_NPA_Ratio"]) >= 2.0:
            monitor_next.append("Monitor asset quality and provisioning coverage because Net NPA remains elevated.")
        if float(latest["CAR"]) < 13.0:
            monitor_next.append("Watch capital buffer trends and Tier-1 capital accretion.")
        if float(latest["ROA"]) <= 0.5:
            monitor_next.append("Track core net interest margin and profitability resilience (ROA).")
        if float(latest["Cost_to_Income"]) >= 55.0:
            monitor_next.append("Monitor operating expense growth relative to operating income.")
        if not monitor_next:
            monitor_next.append(f"Continue tracking {weakest_name} (currently the lowest category sub-score at {weakest_sub}/100).")

        return {
            "improving_factors": improving,
            "deteriorating_factors": deteriorating,
            "highest_risk_indicator": {
                "indicator": weakest_name,
                "peer_sub_score": weakest_sub,
                "note": f"Lowest category percentile sub-score in {latest['Financial_Year']} ({weakest_sub}/100).",
            },
            "why_score_changed": why_changed,
            "what_to_monitor_next": monitor_next,
            "causation_disclaimer": (
                "Observed associations reflect FinGuard weighted peer percentiles and do not establish causal proof."
            ),
        }

    def run_what_if_simulation(
        self,
        bank_name: str,
        net_npa_ratio: float,
        car: float,
        roa: float,
        cost_to_income: float,
        financial_year: str | None = None,
    ) -> dict[str, Any]:
        c_rows = self.cleaned_df[self.cleaned_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        if c_rows.empty:
            raise KeyError(f"Bank '{bank_name}' not found.")

        if financial_year:
            match = c_rows[c_rows["Financial_Year"] == financial_year]
            if match.empty:
                raise KeyError(f"No data for {bank_name} in {financial_year}.")
            ref_row = match.iloc[-1]
        else:
            ref_row = c_rows.iloc[-1]

        actual = {col: ref_row[col] for col in INDICATOR_SPECS}
        simulated = {
            "Net_NPA_Ratio": net_npa_ratio,
            "CAR": car,
            "ROA": roa,
            "Cost_to_Income": cost_to_income,
        }
        res = simulate_what_if_score(
            self.cleaned_df,
            bank_type=str(ref_row["Bank_Type"]),
            financial_year=str(ref_row["Financial_Year"]),
            actual_indicators=actual,
            simulated_indicators=simulated,
        )
        res["bank_name"] = bank_name
        res["actual_indicators"] = {k: _clean_float(v) for k, v in actual.items()}
        res["simulated_indicators"] = simulated
        return res

    def compare_banks(self, bank_names: list[str]) -> dict[str, Any]:
        """Compare 2+ banks while transparently warning if categories differ."""
        unique_names = list(dict.fromkeys(bank_names))
        if len(unique_names) < 2:
            raise ValueError("Select at least two distinct banks to compare.")

        profiles = []
        categories = set()
        for name in unique_names:
            c_rows = self.cleaned_df[self.cleaned_df["Bank_Name"] == name].sort_values("FY_Start")
            if c_rows.empty:
                raise KeyError(f"Bank '{name}' not found.")
            summary = self._bank_latest_summary(name)
            categories.add(summary["bank_type"])
            s_rows = self.scored_df[self.scored_df["Bank_Name"] == name].sort_values("FY_Start")
            pred = predict_bank_next_year(name, scored_df=self.scored_df)
            profiles.append(
                {
                    "summary": summary,
                    "prediction": pred if pred.get("eligible") else {"eligible": False, "reason": pred.get("reason")},
                    "history": [
                        {
                            "financial_year": str(r["Financial_Year"]),
                            "fin_guard_score": _clean_float(r["FinGuard_Score"]),
                            "net_npa_ratio": _clean_float(r["Net_NPA_Ratio"]),
                            "car": _clean_float(r["CAR"]),
                            "roa": _clean_float(r["ROA"]),
                            "cost_to_income": _clean_float(r["Cost_to_Income"]),
                        }
                        for _, r in s_rows.iterrows()
                    ],
                }
            )

        peer_compatible = len(categories) == 1
        compatibility_warning = None
        if not peer_compatible:
            compatibility_warning = (
                f"Selected banks span multiple RBI bank categories ({', '.join(sorted(categories))}). "
                "FinGuard scores are computed within separate category peer pools, so cross-category score "
                "comparisons should be interpreted alongside the raw financial ratios and structural business differences."
            )

        # Compute highlights only for banks having non-missing values
        highlights: dict[str, Any] = {}
        metrics = [
            ("fin_guard_score", "max", "Highest FinGuard Score"),
            ("net_npa_ratio", "min", "Lowest Net NPA Ratio"),
            ("car", "max", "Highest CAR"),
            ("roa", "max", "Highest ROA"),
            ("cost_to_income", "min", "Lowest Cost-to-Income"),
        ]
        for key, mode, label in metrics:
            candidates = [
                (p["summary"]["bank_name"], p["summary"][key])
                for p in profiles
                if p["summary"].get(key) is not None
            ]
            if candidates:
                best = max(candidates, key=lambda x: x[1]) if mode == "max" else min(candidates, key=lambda x: x[1])
                worst = min(candidates, key=lambda x: x[1]) if mode == "max" else max(candidates, key=lambda x: x[1])
                highlights[key] = {
                    "label": label,
                    "strongest_bank": best[0],
                    "strongest_value": best[1],
                    "weakest_bank": worst[0],
                    "weakest_value": worst[1],
                }

        return {
            "bank_count": len(profiles),
            "peer_compatible": peer_compatible,
            "categories_present": sorted(categories),
            "compatibility_warning": compatibility_warning,
            "banks": profiles,
            "highlights": highlights,
        }

    def get_rankings(
        self,
        financial_year: str | None = None,
        bank_type: str = "Private Sector Bank",
        sort_by: str = "FinGuard_Score",
    ) -> dict[str, Any]:
        """
        Rank banks on comparable scored data.
        Strictly separates Small Finance Banks from Public/Private banks unless explicit
        'Scheduled Commercial (Public + Private)' mode is chosen, which includes a warning.
        Never treats missing scores as zero.
        """
        fy = financial_year if (financial_year and financial_year in self.scored_fys) else self.latest_scored_fy
        prev_fy = prev_financial_year(fy)

        valid_categories = {
            "Public Sector Bank",
            "Private Sector Bank",
            "Small Finance Bank",
            "Public + Private (Comparable Core Lending)",
        }
        if bank_type not in valid_categories:
            bank_type = "Private Sector Bank"

        df_fy = self.scored_df[self.scored_df["Financial_Year"] == fy].copy()
        df_prev = self.scored_df[self.scored_df["Financial_Year"] == prev_fy].copy()

        limitation_note = None
        if bank_type == "Public + Private (Comparable Core Lending)":
            df_fy = df_fy[df_fy["Bank_Type"].isin(["Public Sector Bank", "Private Sector Bank"])]
            df_prev = df_prev[df_prev["Bank_Type"].isin(["Public Sector Bank", "Private Sector Bank"])]
            limitation_note = (
                "Small Finance Banks are excluded from this combined table due to structural differences. "
                "Note: Public Sector and Private Sector composite scores are normalized within their own peer pools."
            )
        else:
            df_fy = df_fy[df_fy["Bank_Type"] == bank_type]
            df_prev = df_prev[df_prev["Bank_Type"] == bank_type]

        sort_col_map = {
            "FinGuard_Score": ("FinGuard_Score", False),
            "Net_NPA_Ratio": ("Net_NPA_Ratio", True),
            "CAR": ("CAR", False),
            "ROA": ("ROA", False),
            "Cost_to_Income": ("Cost_to_Income", True),
        }
        col_name, ascending = sort_col_map.get(sort_by, ("FinGuard_Score", False))

        df_fy = df_fy.sort_values(col_name, ascending=ascending).reset_index(drop=True)
        prev_ranked = df_prev.sort_values(col_name, ascending=ascending).reset_index(drop=True)
        prev_rank_map = {str(r["Bank_Name"]): int(idx + 1) for idx, r in prev_ranked.iterrows()}

        rows: list[dict[str, Any]] = []
        for idx, r in df_fy.iterrows():
            rank = int(idx + 1)
            bname = str(r["Bank_Name"])
            prev_rank = prev_rank_map.get(bname)
            rank_movement = (prev_rank - rank) if prev_rank is not None else None
            rows.append(
                {
                    "rank": rank,
                    "bank_name": bname,
                    "bank_type": str(r["Bank_Type"]),
                    "financial_year": str(r["Financial_Year"]),
                    "fin_guard_score": round(float(r["FinGuard_Score"]), 2),
                    "score_band": str(r["Score_Band"]),
                    "net_npa_ratio": round(float(r["Net_NPA_Ratio"]), 2),
                    "car": round(float(r["CAR"]), 2),
                    "roa": round(float(r["ROA"]), 2),
                    "cost_to_income": round(float(r["Cost_to_Income"]), 2),
                    "previous_rank": prev_rank,
                    "rank_movement": rank_movement,
                }
            )

        # Also identify Top 10 overall within Public+Private (by FinGuard_Score) and monitoring list
        score_sorted = self.scored_df[
            (self.scored_df["Financial_Year"] == fy)
            & (self.scored_df["Bank_Type"].isin(["Public Sector Bank", "Private Sector Bank"]))
        ].sort_values("FinGuard_Score", ascending=False)

        top_10 = [
            {
                "bank_name": str(r["Bank_Name"]),
                "bank_type": str(r["Bank_Type"]),
                "fin_guard_score": round(float(r["FinGuard_Score"]), 2),
                "score_band": str(r["Score_Band"]),
            }
            for _, r in score_sorted.head(10).iterrows()
        ]
        monitoring_required = [
            {
                "bank_name": str(r["Bank_Name"]),
                "bank_type": str(r["Bank_Type"]),
                "fin_guard_score": round(float(r["FinGuard_Score"]), 2),
                "score_band": str(r["Score_Band"]),
            }
            for _, r in self.scored_df[
                (self.scored_df["Financial_Year"] == fy)
                & (self.scored_df["Score_Band"].isin(["At-Risk", "Critical"]))
            ]
            .sort_values("FinGuard_Score", ascending=True)
            .iterrows()
        ]

        # Excluded banks in this FY (transparently reported rather than given score 0)
        present_cleaned = self.cleaned_df[self.cleaned_df["Financial_Year"] == fy]
        excluded_in_fy = [
            {
                "bank_name": str(r["Bank_Name"]),
                "bank_type": str(r["Bank_Type"]),
                "reason": str(r["Exclusion_Reason"]),
            }
            for _, r in present_cleaned[present_cleaned["Score_Eligible"] == "No"].iterrows()
        ]

        return {
            "financial_year": fy,
            "previous_financial_year": prev_fy,
            "available_years": self.scored_fys,
            "bank_type_filter": bank_type,
            "sort_by": sort_by,
            "total_ranked": len(rows),
            "highest_in_view": rows[0] if rows else None,
            "lowest_in_view": rows[-1] if rows else None,
            "rankings": rows,
            "top_10_scheduled_commercial": top_10,
            "monitoring_required": monitoring_required,
            "excluded_banks_count": len(excluded_in_fy),
            "excluded_banks": excluded_in_fy,
            "limitation_note": limitation_note
            or "SFB rankings are intentionally separated from Public and Private Sector Banks for fair peer benchmarking.",
        }

    def get_validation_and_ml_overview(self) -> dict[str, Any]:
        settings = get_settings()
        val_report = validate_datasets(settings.dataset_xlsx_path, settings.dataset_csv_path)
        ml_report = load_evaluation_report()
        return {
            "validation": val_report,
            "ml_evaluation": ml_report,
        }


@lru_cache(maxsize=1)
def get_bank_data_service() -> BankDataService:
    return BankDataService()

