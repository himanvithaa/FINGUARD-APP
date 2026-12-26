"""Tests for FinGuard Phase 3-4 ML preprocessing, training, baseline comparison, and explainability."""

import pytest

from backend.ml.explainability import compute_global_feature_importance
from backend.ml.predict import load_evaluation_report, load_model_artifact, predict_bank_next_year
from backend.ml.preprocessing import FEATURE_COLUMNS, FORBIDDEN_COLUMNS, assert_no_leakage, load_chronological_splits
from backend.ml.train_model import train_and_evaluate


def test_leakage_guard_rejects_forbidden_columns():
    for col in FORBIDDEN_COLUMNS:
        with pytest.raises(ValueError):
            assert_no_leakage([col] + FEATURE_COLUMNS[:-1])


def test_chronological_split_integrity():
    splits = load_chronological_splits()
    assert len(splits["X_train"]) == 560
    assert len(splits["X_test"]) == 131
    assert list(splits["X_train"].columns) == FEATURE_COLUMNS


def test_training_beats_persistence_baseline():
    report = train_and_evaluate()
    assert report["model_beats_baseline"] is True
    sel = report["selected_model_evaluation"]
    assert sel["test_metrics"]["mae"] < sel["baseline_metrics"]["mae"]
    assert sel["test_metrics"]["rmse"] < sel["baseline_metrics"]["rmse"]
    assert sel["test_metrics"]["r2"] > sel["baseline_metrics"]["r2"]


def test_prediction_and_shap_explainability():
    # Ensure model artifacts exist and clear lru_cache
    load_model_artifact.cache_clear()
    load_evaluation_report.cache_clear()

    res = predict_bank_next_year("HDFC BANK LIMITED")
    assert res["eligible"] is True
    assert res["quarterly_data_available"] is False
    assert 0.0 <= res["predicted_next_year_score"] <= 100.0
    assert res["predicted_band"] in {"Safe", "Caution", "At-Risk", "Critical"}
    assert res["trajectory_status"] in {"Improving", "Stable", "Deteriorating"}
    assert len(res["top_factors"]) == 5

    # Check an SFB carries limitation notice
    sfb = predict_bank_next_year("AU SMALL FINANCE BANK LIMITED")
    assert sfb["eligible"] is True
    assert any("Small Finance Banks" in lim for lim in sfb["limitations"])

    # Global importance sanity
    splits = load_chronological_splits()
    art = load_model_artifact()
    imp = compute_global_feature_importance(art, splits["X_test"], splits["y_test"])
    assert len(imp) == len(FEATURE_COLUMNS)

