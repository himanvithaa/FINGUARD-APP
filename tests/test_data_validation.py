"""Tests for FinGuard Phase 1 dataset inspection & validation."""

from backend.ml.data_validation import next_financial_year, parse_fy_start, prev_financial_year, validate_datasets


def test_fy_helpers():
    assert parse_fy_start("2023-24") == 2023
    assert next_financial_year("2023-24") == "2024-25"
    assert prev_financial_year("2023-24") == "2022-23"


def test_validate_datasets_passes_strict_checks():
    report = validate_datasets()
    assert report["valid"] is True

    xl = report["excel"]
    assert xl["missing_sheets"] == []
    assert xl["original_shape"] == [1031, 8]
    assert xl["cleaned_shape"] == [1031, 16]
    assert xl["scored_shape"] == [817, 18]
    assert xl["unique_banks_cleaned"] == 75
    assert xl["unique_banks_scored"] == 63
    assert len(xl["financial_years"]) == 21
    assert xl["has_quarterly_records"] is False
    assert xl["duplicates_cleaned"] == 0
    assert xl["duplicates_scored"] == 0
    assert xl["scored_missing_values"] == {}
    assert "IDBI BANK LIMITED" in xl["category_transitions"]

    ml = report["ml_csv"]
    assert ml["shape"] == [691, 16]
    assert ml["missing_required_columns"] == []
    assert ml["missing_values"] == {}
    assert ml["duplicates"] == 0
    assert ml["unique_banks"] == 62
    assert ml["splits"]["Train"]["rows"] == 560
    assert ml["splits"]["Test"]["rows"] == 131

    align = ml["target_alignment"]
    assert align["fy_target_mismatches"] == 0
    assert align["unmatched_targets"] == 0
    assert align["max_diff_current_score"] == 0.0
    assert align["max_diff_previous_score"] == 0.0
    assert align["max_diff_next_score"] == 0.0
    assert align["chronological_target_non_overlapping"] is True
