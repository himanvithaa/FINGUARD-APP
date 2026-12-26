"""
FinGuard ML Inference & Prediction Service.

Loads the persisted chronological ML model + evaluation metadata and predicts
next-financial-year FinGuard scores for eligible banks, returning:
- Current score, predicted next-year score, expected change, predicted band
- Improving / Stable / Deteriorating status
- Local SHAP feature explanations
- Clear limitations & annual forecast labeling (never fabricating quarterly data)
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.ml.data_validation import DEFAULT_HISTORICAL_XLSX
from backend.ml.explainability import compute_local_shap_drivers
from backend.ml.preprocessing import FEATURE_COLUMNS, build_inference_row
from backend.ml.scoring import assign_score_band
from backend.ml.train_model import DEFAULT_METADATA_PATH, DEFAULT_MODEL_PATH


@lru_cache(maxsize=1)
def load_model_artifact(model_path: str = str(DEFAULT_MODEL_PATH)) -> dict[str, Any]:
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Trained model artifact not found at {path}. Run 'python -m backend.ml.train_model' first."
        )
    return joblib.load(path)


@lru_cache(maxsize=1)
def load_evaluation_report(metadata_path: str = str(DEFAULT_METADATA_PATH)) -> dict[str, Any]:
    path = Path(metadata_path)
    if not path.exists():
        raise FileNotFoundError(f"Evaluation report not found at {path}.")
    return json.loads(path.read_text(encoding="utf-8"))


def classify_trajectory(delta: float, threshold: float = 2.0) -> str:
    """Classify expected movement as Improving, Stable, or Deteriorating."""
    if delta >= threshold:
        return "Improving"
    if delta <= -threshold:
        return "Deteriorating"
    return "Stable"


def predict_bank_next_year(
    bank_name: str,
    scored_df: pd.DataFrame | None = None,
    model_path: str = str(DEFAULT_MODEL_PATH),
    metadata_path: str = str(DEFAULT_METADATA_PATH),
) -> dict[str, Any]:
    """Predict next-financial-year FinGuard score for a specific bank from its scored history."""
    if scored_df is None:
        scored_df = pd.read_excel(DEFAULT_HISTORICAL_XLSX, sheet_name="FinGuard_Scored_Data")

    bank_rows = scored_df[scored_df["Bank_Name"] == bank_name].copy()
    prep = build_inference_row(bank_rows)
    eval_report = load_evaluation_report(metadata_path)

    if not prep["eligible"]:
        return {
            "bank_name": bank_name,
            "eligible": False,
            "reason": prep["reason"],
            "latest_financial_year": prep.get("latest_financial_year"),
            "forecast_horizon": "Annual (1 financial year ahead)",
            "quarterly_data_available": False,
            "disclaimer": (
                "This module forecasts FinGuard's composite health score on an annual basis. "
                "It does not predict bank failure or regulatory default."
            ),
            "model_summary": {
                "model_name": eval_report["selected_model"],
                "test_metrics": eval_report["selected_model_evaluation"]["test_metrics"],
                "baseline_metrics": eval_report["selected_model_evaluation"]["baseline_metrics"],
                "model_beats_baseline": eval_report["model_beats_baseline"],
            },
        }

    artifact = load_model_artifact(model_path)
    model = artifact["model"]
    X_row = pd.DataFrame([prep["features"]])[FEATURE_COLUMNS]

    pred_score = round(float(np.clip(model.predict(X_row)[0], 0.0, 100.0)), 2)
    current_score = round(float(prep["current_score"]), 2)
    expected_change = round(pred_score - current_score, 2)
    pred_band = assign_score_band(pred_score)
    current_band = assign_score_band(current_score)
    status = classify_trajectory(expected_change)

    drivers = compute_local_shap_drivers(artifact, X_row, top_k=5)

    category_eval = eval_report["selected_model_evaluation"]["by_bank_category"].get(prep["bank_type"])
    limitations: list[str] = [
        "Predicts FinGuard's composite financial health score — NOT a prediction of bank failure or insolvency.",
        "Annual forecast only: supplied dataset contains annual FY observations, not quarterly financials.",
    ]
    if prep.get("limited_category_warning"):
        limitations.append(prep["limited_category_warning"])
    if category_eval and not category_eval.get("beats_baseline_mae", True):
        limitations.append(
            f"For {prep['bank_type']}, persistence baseline MAE ({category_eval['persistence_baseline']['mae']:.2f}) "
            f"is lower than model MAE ({category_eval['model']['mae']:.2f}) on the chronological test window."
        )

    return {
        "bank_name": prep["bank_name"],
        "bank_type": prep["bank_type"],
        "eligible": True,
        "base_financial_year": prep["base_financial_year"],
        "target_financial_year": prep["target_financial_year"],
        "forecast_horizon": "Annual (Next Financial Year)",
        "quarterly_data_available": False,
        "current_score": current_score,
        "current_band": current_band,
        "predicted_next_year_score": pred_score,
        "predicted_band": pred_band,
        "expected_score_change": expected_change,
        "trajectory_status": status,
        "top_factors": drivers,
        "limitations": limitations,
        "model_summary": {
            "model_name": eval_report["selected_model"],
            "formulation": artifact.get("formulation", "residual"),
            "test_metrics": eval_report["selected_model_evaluation"]["test_metrics"],
            "baseline_metrics": eval_report["selected_model_evaluation"]["baseline_metrics"],
            "model_beats_baseline": eval_report["model_beats_baseline"],
            "category_evaluation": category_eval,
        },
        "disclaimer": (
            "FinGuard AI Prediction estimates the next-financial-year FinGuard project score based on historical "
            "annual patterns. It is not an RBI rating and does not predict bank failure."
        ),
    }

