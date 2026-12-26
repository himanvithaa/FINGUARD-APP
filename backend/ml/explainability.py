"""
FinGuard ML Explainability Module (SHAP + Permutation Feature Importance).

Computes both:
- Global permutation importance / mean |SHAP| across the chronological Test set
- Local per-bank feature contributions (SHAP values) explaining what drives the
  predicted change/level for an individual bank prediction.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.inspection import permutation_importance

from backend.ml.preprocessing import FEATURE_COLUMNS

logger = logging.getLogger(__name__)

FEATURE_LABELS: dict[str, str] = {
    "Net_NPA_Ratio": "Net NPA Ratio (%)",
    "CAR": "Capital Adequacy Ratio (%)",
    "ROA": "Return on Assets (%)",
    "Cost_to_Income": "Cost-to-Income Ratio (%)",
    "Current_FinGuard_Score": "Current FinGuard Score",
    "Previous_Year_FinGuard_Score": "Previous Year FinGuard Score",
    "Previous_Year_Score_Change": "Previous Year Score Change",
    "Bank_Type_Public": "Category: Public Sector Bank",
    "Bank_Type_Private": "Category: Private Sector Bank",
    "Bank_Type_SFB": "Category: Small Finance Bank",
}


def compute_local_shap_drivers(
    artifact: dict[str, Any],
    feature_row: pd.DataFrame,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Compute per-feature SHAP contributions for a single bank prediction row.
    For ResidualScoreRegressor, uses TreeExplainer on the underlying fitted tree/boosting
    estimator (explaining predicted expected score change delta) when supported, with a
    fallback to KernelExplainer / Permutation sensitivity.
    """
    model = artifact["model"]
    target_est = getattr(model, "fitted_estimator_", model)
    is_residual = hasattr(model, "fitted_estimator_")

    try:
        explainer = shap.TreeExplainer(target_est)
        shap_vals = explainer.shap_values(feature_row[FEATURE_COLUMNS])
        arr = np.asarray(shap_vals, dtype=float).reshape(-1)
    except Exception as exc:
        logger.warning("TreeExplainer unavailable (%s); falling back to Permutation/Linear sensitivity.", exc)
        bg = artifact["X_train_background"][FEATURE_COLUMNS].sample(
            n=min(60, len(artifact["X_train_background"])), random_state=42
        )
        explainer = shap.Explainer(target_est.predict, bg)
        exp = explainer(feature_row[FEATURE_COLUMNS])
        arr = np.asarray(exp.values, dtype=float).reshape(-1)

    drivers: list[dict[str, Any]] = []
    row_dict = feature_row.iloc[0].to_dict()
    for idx, col in enumerate(FEATURE_COLUMNS):
        contrib = float(arr[idx])
        drivers.append(
            {
                "feature": col,
                "label": FEATURE_LABELS.get(col, col),
                "value": round(float(row_dict[col]), 4),
                "impact_points": round(contrib, 3),
                "direction": "positive" if contrib > 0.05 else ("negative" if contrib < -0.05 else "neutral"),
                "unit_note": "Impact on expected year-over-year score change" if is_residual else "Impact on predicted score",
            }
        )

    drivers.sort(key=lambda d: abs(d["impact_points"]), reverse=True)
    return drivers[:top_k]


def compute_global_feature_importance(
    artifact: dict[str, Any],
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> list[dict[str, Any]]:
    """Compute test-set permutation importance on the chronological Test split."""
    model = artifact["model"]
    perm = permutation_importance(
        model,
        X_test[FEATURE_COLUMNS],
        y_test,
        n_repeats=15,
        random_state=42,
        scoring="neg_mean_absolute_error",
    )
    items: list[dict[str, Any]] = []
    for idx, col in enumerate(FEATURE_COLUMNS):
        items.append(
            {
                "feature": col,
                "label": FEATURE_LABELS.get(col, col),
                "importance_mae_drop": round(float(perm.importances_mean[idx]), 4),
                "std": round(float(perm.importances_std[idx]), 4),
            }
        )
    items.sort(key=lambda x: x["importance_mae_drop"], reverse=True)
    return items

