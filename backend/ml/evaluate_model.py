"""
FinGuard ML Model Evaluation Utilities.

Computes chronological test metrics (MAE, RMSE, R2), compares every model directly
against the persistence baseline (Predicted_Next_Year_Score = Current_FinGuard_Score),
and provides category-stratified breakdowns (Public, Private, Small Finance Bank).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def compute_regression_metrics(y_true: np.ndarray | pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    """Return MAE, RMSE, and R2 rounded cleanly."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_t, y_p))
    rmse = float(np.sqrt(mean_squared_error(y_t, y_p)))
    r2 = float(r2_score(y_t, y_p)) if len(y_t) >= 2 else 0.0
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
    }


def evaluate_with_baseline(
    model_name: str,
    y_true: np.ndarray | pd.Series,
    y_pred: np.ndarray,
    current_scores: np.ndarray | pd.Series,
    bank_types: pd.Series | None = None,
) -> dict[str, Any]:
    """
    Evaluate predictions against ground truth and compare directly to the persistence baseline.
    Clips predicted composite FinGuard scores strictly to valid [0, 100] bounds for reporting
    while also recording raw unclipped metrics if needed.
    """
    y_p_clipped = np.clip(np.asarray(y_pred, dtype=float), 0.0, 100.0)
    y_base = np.asarray(current_scores, dtype=float)

    model_metrics = compute_regression_metrics(y_true, y_p_clipped)
    baseline_metrics = compute_regression_metrics(y_true, y_base)

    beats_mae = model_metrics["mae"] < baseline_metrics["mae"]
    beats_rmse = model_metrics["rmse"] < baseline_metrics["rmse"]
    beats_r2 = model_metrics["r2"] > baseline_metrics["r2"]

    by_category: dict[str, Any] = {}
    if bank_types is not None:
        bt_arr = np.asarray(bank_types)
        y_t_arr = np.asarray(y_true, dtype=float)
        for cat in sorted(pd.unique(bt_arr)):
            mask = bt_arr == cat
            cat_model = compute_regression_metrics(y_t_arr[mask], y_p_clipped[mask])
            cat_base = compute_regression_metrics(y_t_arr[mask], y_base[mask])
            by_category[str(cat)] = {
                "count": int(mask.sum()),
                "model": cat_model,
                "persistence_baseline": cat_base,
                "beats_baseline_mae": cat_model["mae"] < cat_base["mae"],
                "beats_baseline_rmse": cat_model["rmse"] < cat_base["rmse"],
            }

    return {
        "model_name": model_name,
        "test_metrics": model_metrics,
        "baseline_metrics": baseline_metrics,
        "beats_baseline_mae": beats_mae,
        "beats_baseline_rmse": beats_rmse,
        "beats_baseline_r2": beats_r2,
        "passes_all_baseline_checks": bool(beats_mae and beats_rmse and beats_r2),
        "mae_improvement_vs_baseline": round(baseline_metrics["mae"] - model_metrics["mae"], 4),
        "rmse_improvement_vs_baseline": round(baseline_metrics["rmse"] - model_metrics["rmse"], 4),
        "by_bank_category": by_category,
    }

