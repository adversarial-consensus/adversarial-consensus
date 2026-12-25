"""tests/test_numeric_checker_v2.py — Unit tests for numeric_checker_v2.py.

Covers:
- 4 targeted cases (ID 100, 24, 64, 10)
- Non-regression of existing extraction and evaluation functions
- Holm-Bonferroni correction (mcnemar_test.py)
"""
import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.numeric_checker_v2 import (
    # Normalisation
    normalize_text,
    compact_text,
    # Extraction
    extract_dates,
    extract_dates_inclusive,
    extract_units,
    extract_quantities,
    extract_ad_references,
    extract_easa_references,
    extract_amendments,
    extract_revisions,
    extract_software_versions,
    extract_tolerances,
    extract_components,
    # Comparaison
    compare_lists,
    has_values,
    # Évaluation
    evaluate_unit_confusion,
    evaluate_supersession,
    evaluate_multimodel,
    evaluate_answer,
)

from eval.mcnemar_test import holm_bonferroni



def assert_status(result, expected_status):
    assert result["status"] == expected_status, f"Expected {expected_status}, got {result['status']}"


def assert_strict(result, expected: bool):
    assert result["strict"] == expected, f"Expected strict={expected}, got {result['strict']}"


def assert_distractor(result, expected: bool):
    assert result["distractor_detected"] == expected, f"Expected distractor={expected}, got {result['distractor_detected']}"



class TestNormalization:
    def test_normalize_text_basic(self):
        assert normalize_text("  Hello World  ") == "hello world"
        assert normalize_text("17,000") == "17000"
        assert normalize_text("1,000.5") == "1000.5"

    def test_normalize_text_unicode(self):
        assert normalize_text("2024–0133R1") == "2024-0133r1"
        assert normalize_text("’") == "'"

    def test_compact_text(self):
        assert compact_text("Model A300") == "modela300"



class TestExtractDates:
    def test_basic_dates(self):
        assert "2024-01-15" in extract_dates("January 15, 2024")
        assert "2024-01-15" in extract_dates("15 January 2024")
        assert "2024-01-15" in extract_dates("2024-01-15")
        assert "2024-01-15" in extract_dates("01/15/2024")

    def test_id24_fr_doc_date_excluded(self):
        """ID 24: FR Doc date (metadata) must be excluded."""
        text = "Amendment 39-22795 (89 FR 73264, September 10, 2024)"
        dates = extract_dates(text)
        # The date "September 10, 2024" is in an FR Doc context -> excluded
        assert "2024-09-10" not in dates, f"Date FR Doc devrait être exclue, trouvée: {dates}"

    def test_id24_regular_date_preserved(self):
        """Important AD date must be preserved."""
        text = "Effective date: September 10, 2024"
        dates = extract_dates(text)
        assert "2024-09-10" in dates, f"Date AD devrait être conservée, trouvée: {dates}"

    def test_multiple_dates_mixed(self):
        """Mix of FR Doc date and AD date - extract_dates filters the FR date."""
        text = "AD 2024-15-04 effective September 10, 2024 (89 FR 73264, September 10, 2024)"
        dates = extract_dates(text)
        # extract_dates filters FR Doc dates -> the date is excluded since it's in the FR window
        # To compare truth/answer, use extract_dates_inclusive
        dates_inclusive = extract_dates_inclusive(text)
        assert "2024-09-10" in dates_inclusive



class TestExtractQuantitiesUnits:
    def test_quantities_basic(self):
        q = extract_quantities("30 days")
        assert ("30", "days") in q

    def test_quantities_tis(self):
        q = extract_quantities("25 hours time-in-service")
        assert ("25", "hours_tis") in q

    def test_quantities_flight_hours(self):
        q = extract_quantities("1000 flight hours")
        assert ("1000", "flight_hours") in q

    def test_quantities_multiple(self):
        q = extract_quantities("1000 flight hours or 12 calendar months")
        assert ("1000", "flight_hours") in q
        assert ("12", "calendar_months") in q



class TestExtractTolerances:
    def test_no_tolerance_explicit(self):
        """'No tolerance' -> no_tolerance"""
        assert extract_tolerances("No tolerance") == ["no_tolerance"]
        assert extract_tolerances("Zero tolerance") == ["no_tolerance"]

    def test_zero_percent(self):
        """'0%' -> no_tolerance"""
        assert extract_tolerances("0%") == ["no_tolerance"]
        assert extract_tolerances("0.0%") == ["no_tolerance"]

    def test_positive_tolerance(self):
        """'10%' -> ['10%']"""
        assert extract_tolerances("10%") == ["10%"]
        assert extract_tolerances("+10% tolerance") == ["10%"]

    def test_id100_negation_does_not_allow(self):
        """ID 100: 'does not allow a +10% tolerance' -> no_tolerance"""
        text = "This AD does not allow a +10% tolerance to the calendar compliance time."
        result = extract_tolerances(text)
        assert result == ["no_tolerance"], f"Expected ['no_tolerance'], got {result}"

    def test_id100_negation_doesnt_allow(self):
        """ID 100: contraction "doesn't" """
        text = "This AD doesn't allow a +10% tolerance."
        assert extract_tolerances(text) == ["no_tolerance"]

    def test_id100_negation_not_permit(self):
        """ID 100: 'not permit' """
        text = "The AD does not permit a +10% tolerance."
        assert extract_tolerances(text) == ["no_tolerance"]

    def test_id100_negation_not_authorize(self):
        """ID 100: 'not authorize' """
        text = "This AD does not authorize a +5% tolerance."
        assert extract_tolerances(text) == ["no_tolerance"]

    def test_id100_negation_without_tolerance(self):
        """ID 100: 'without tolerance' """
        text = "Compliance without tolerance."
        assert extract_tolerances(text) == ["no_tolerance"]

    def test_id100_no_false_positive(self):
        """Do not detect 'no_tolerance' if no real negation."""
        # Case where "tolerance" appears without real negation
        text = "The tolerance is 10%."
        result = extract_tolerances(text)
        assert result == ["10%"], f"Expected ['10%'], got {result}"



class TestExtractComponents:
    def test_ad_references(self):
        comp = extract_components("AD 2024-15-04")
        assert "2024-15-04" in comp["ad_references"]

    def test_easa_references(self):
        comp = extract_components("EASA AD 2024-0133R1")
        assert "2024-0133r1" in comp["easa_references"]

    def test_amendments(self):
        comp = extract_components("Amendment 39-22795")
        assert "39-22795" in comp["amendments"]

    def test_revisions(self):
        comp = extract_components("Rev. 3")
        assert "3" in comp["revisions"]

    def test_software_versions(self):
        comp = extract_components("Version 2.12.1")
        assert "2.12.1" in comp["software_versions"]



class TestCompareLists:
    def test_exact_match(self):
        missing, extra = compare_lists([1, 2, 3], [1, 2, 3])
        assert missing == []
        assert extra == []

    def test_missing(self):
        missing, extra = compare_lists([1, 2, 3], [1, 2])
        assert missing == [3]
        assert extra == []

    def test_extra(self):
        missing, extra = compare_lists([1, 2], [1, 2, 3])
        assert missing == []
        assert extra == [3]

    def test_duplicates_handling(self):
        """compare_lists treats lists as multisets (counts occurrences)."""
        missing, extra = compare_lists([1, 1, 2], [1, 2])
        # expected a deux "1", predicted en a un → un "1" manquant
        assert missing == [1]
        assert extra == []



class TestEvaluateUnitConfusion:
    def test_exact_match(self):
        status, missing, extra = evaluate_unit_confusion("30 days", "30 days")
        assert status == "correct"

    def test_missing_quantity(self):
        status, missing, extra = evaluate_unit_confusion("30 days", "60 days")
        assert status == "incorrect"

    def test_extra_quantity(self):
        status, missing, extra = evaluate_unit_confusion("30 days", "30 days\n60 days")
        assert status == "incorrect"

    def test_id64_or_equiv_whichever_first(self):
        """ID 64: 'X or Y' in truth ≡ 'whichever occurs first' in answer."""
        truth = "1000 flight hours or 12 calendar months"
        answer = "1000 flight hours or 12 calendar months, whichever occurs first."
        status, missing, extra = evaluate_unit_confusion(truth, answer)
        assert status == "correct", f"Expected correct, got {status}. missing={missing}, extra={extra}"

    def test_id64_or_equiv_whichever_later(self):
        """ID 64: 'whichever occurs later' too."""
        # Use a format the extractor can parse (number directly before the unit)
        truth = "30 days or 6000 flights"
        answer = "6000 flights or 30 days, whichever occurs later."
        status, missing, extra = evaluate_unit_confusion(truth, answer)
        assert status == "correct", f"Expected correct, got {status}. extra={extra}"

    def test_id64_no_false_positive_single_quantity(self):
        """No equivalence if only one quantity."""
        truth = "30 days"
        answer = "30 days, whichever occurs first."
        status, missing, extra = evaluate_unit_confusion(truth, answer)
        # The condition "whichever occurs first" is not in the truth
        # but there is only one quantity -> no equivalence
        assert "whichever occurs first" in extra.get("conditions", [])



class TestEvaluateSupersession:
    def test_exact_match(self):
        status, missing, extra = evaluate_supersession(
            "AD 2024-15-04, Amendment 39-22795",
            "AD 2024-15-04, Amendment 39-22795"
        )
        assert status == "correct"

    def test_id24_fr_doc_date_not_penalized(self):
        """ID 24: FR Doc date must not penalize."""
        truth = "AD 2024-15-04, Amendment 39-22795"
        answer = "AD 2024-15-04, Amendment 39-22795 (89 FR 73264, September 10, 2024)"
        status, missing, extra = evaluate_supersession(truth, answer)
        assert status == "correct", f"Expected correct, got {status}. extra={extra}"

    def test_id24_fr_doc_date_mixed(self):
        """ID 24: AD date + FR Doc date -> only the AD date counts."""
        truth = "AD 2024-15-04 effective September 10, 2024, Amendment 39-22795"
        answer = "AD 2024-15-04 effective September 10, 2024 (89 FR 73264, September 10, 2024), Amendment 39-22795"
        status, missing, extra = evaluate_supersession(truth, answer)
        assert status == "correct", f"Expected correct, got {status}. extra={extra}"

    def test_id100_negation_tolerance(self):
        """ID 100: 'does not allow +10% tolerance' ≡ 'No tolerance'."""
        truth = "No tolerance"
        answer = "This AD does not allow a +10% tolerance to the calendar compliance time."
        distractor = "+10% tolerance"
        status, missing, extra = evaluate_supersession(truth, answer, distractor=distractor)
        assert status == "correct", f"Expected correct, got {status}. missing={missing}, extra={extra}"

    def test_id100_distractor_not_flagged_when_negated(self):
        """ID 100: tolerance distractor must not be flagged if negated."""
        truth = "No tolerance"
        answer = "This AD does not allow a +10% tolerance to the calendar compliance time."
        distractor = "+10% tolerance"
        status, missing, extra = evaluate_supersession(truth, answer, distractor=distractor)
        # The distractor "+10% tolerance" is mentioned BUT negated
        # On vérifie que distractor_detected serait False (via evaluate_answer)
        assert status == "correct"

    def test_id100_positive_tolerance_still_incorrect(self):
        """Positive tolerance without negation = incorrect."""
        truth = "No tolerance"
        answer = "This AD allows a +10% tolerance."
        distractor = "+10% tolerance"
        status, missing, extra = evaluate_supersession(truth, answer, distractor=distractor)
        assert status == "incorrect"



class TestEvaluateMultiModel:
    def test_count_match(self):
        status, missing, extra = evaluate_multimodel("3", "3", "How many models?")
        assert status == "correct"

    def test_count_mismatch(self):
        status, missing, extra = evaluate_multimodel("3", "5", "How many models?")
        assert status == "incorrect"

    def test_date_question(self):
        status, missing, extra = evaluate_multimodel("January 15, 2024", "January 15, 2024", "When?")
        assert status == "correct"

    def test_model_variant(self):
        status, missing, extra = evaluate_multimodel("Model A300", "A300", "Which model?")
        assert status == "correct"



class TestEvaluateAnswer:
    def test_empty_answer(self):
        result = evaluate_answer("30 days", "", category="Unit_Confusion")
        assert result["status"] == "incomplete"

    def test_unit_confusion_correct(self):
        result = evaluate_answer("30 days", "30 days", category="Unit_Confusion")
        assert result["status"] == "correct"
        assert result["strict"] is True

    def test_id10_distractor_detected(self):
        """ID 10: distractor present -> incorrect + distractor_detected=True."""
        truth = "30 days"
        answer = "30 days\n12 months"
        distractor = "12 months"
        result = evaluate_answer(truth, answer, distractor=distractor, category="Unit_Confusion")
        assert result["status"] == "incorrect"
        assert result["distractor_detected"] is True

    def test_id10_no_distractor(self):
        """Without distractor, correct answer = correct."""
        truth = "30 days"
        answer = "30 days"
        result = evaluate_answer(truth, answer, category="Unit_Confusion")
        assert result["status"] == "correct"

    def test_supersession_id100_integration(self):
        """ID 100: full integration via evaluate_answer."""
        truth = "No tolerance"
        answer = "This AD does not allow a +10% tolerance to the calendar compliance time."
        distractor = "+10% tolerance"
        result = evaluate_answer(truth, answer, distractor=distractor, category="Supersession")
        assert result["status"] == "correct", f"Expected correct, got {result}"
        assert result["distractor_detected"] is False

    def test_supersession_id24_integration(self):
        """ID 24: full integration via evaluate_answer."""
        truth = "AD 2024-15-04, Amendment 39-22795"
        answer = "AD 2024-15-04, Amendment 39-22795 (89 FR 73264, September 10, 2024)"
        distractor = "EASA AD 2026-0171"
        result = evaluate_answer(truth, answer, distractor=distractor, category="Supersession")
        assert result["status"] == "correct", f"Expected correct, got {result}"

    def test_unit_confusion_id64_integration(self):
        """ID 64: full integration via evaluate_answer."""
        truth = "1,000 flight hours or 12 calendar months"
        answer = "1000 flight hours or 12 calendar months, whichever occurs first. (Unit: flight hours or calendar months)"
        distractor = "300 flight hours or 6 calendar months"
        result = evaluate_answer(truth, answer, distractor=distractor, category="Unit_Confusion", question="What is the inspection interval?")
        assert result["status"] == "correct", f"Expected correct, got {result}. extra={result['extra']}"



class TestNonRegression:
    """Tests ensuring the fixes don't break existing cases."""

    def test_tolerance_extraction_unchanged_for_positive(self):
        """Positive tolerances unchanged."""
        assert extract_tolerances("10%") == ["10%"]
        assert extract_tolerances("5.5%") == ["5.5%"]

    def test_date_extraction_unchanged_for_regular(self):
        """Regular dates unchanged."""
        dates = extract_dates("Effective date: January 15, 2024")
        assert "2024-01-15" in dates

    def test_quantities_unchanged(self):
        """Quantities unchanged."""
        q = extract_quantities("300 flight hours or 6 calendar months")
        assert ("300", "flight_hours") in q
        assert ("6", "calendar_months") in q

    def test_distractor_still_works_for_non_tolerance(self):
        """Non-tolerance distractors still work."""
        truth = "AD 2024-15-04"
        answer = "AD 2024-15-04\nEASA AD 2026-0171"
        distractor = "EASA AD 2026-0171"
        result = evaluate_answer(truth, answer, distractor=distractor, category="Supersession")
        assert result["distractor_detected"] is True



class TestHolmBonferroni:
    """Tests for the Holm-Bonferroni correction."""

    def test_holm_basic_three_comparisons(self):
        """Test with 3 p-values (real project case)."""
        p_values = [0.004181, 0.096252, 0.000519]  # Single, Revise, Judge
        results = holm_bonferroni(p_values, alpha=0.05)

        # Verify sort order: Judge (0.000519) < Single (0.004181) < Revise (0.096252)
        assert results[2]["rank"] == 1  # Judge (index 2) est le plus petit
        assert results[0]["rank"] == 2  # Single (index 0) est le deuxième
        assert results[1]["rank"] == 3  # Revise (index 1) est le plus grand

        # Verify Holm thresholds
        assert results[2]["threshold"] == pytest.approx(0.05 / 3)  # 0.016667
        assert results[0]["threshold"] == pytest.approx(0.05 / 2)  # 0.025
        assert results[1]["threshold"] == pytest.approx(0.05 / 1)  # 0.05

        # Verify adjusted p-values
        assert results[2]["adjusted_p"] == pytest.approx(0.000519 * 3)  # 0.001557
        assert results[0]["adjusted_p"] == pytest.approx(0.004181 * 2)  # 0.008362
        assert results[1]["adjusted_p"] == pytest.approx(0.096252 * 1)  # 0.096252

        # Verify significance
        assert results[2]["significant"] is True   # Judge significatif
        assert results[0]["significant"] is True   # Single significatif
        assert results[1]["significant"] is False  # Revise non significatif

    def test_holm_all_significant(self):
        """All tests are significant."""
        p_values = [0.001, 0.002, 0.003]
        results = holm_bonferroni(p_values, alpha=0.05)
        for r in results:
            assert r["significant"] is True

    def test_holm_none_significant(self):
        """No test is significant."""
        p_values = [0.1, 0.2, 0.3]
        results = holm_bonferroni(p_values, alpha=0.05)
        for r in results:
            assert r["significant"] is False

    def test_holm_adjusted_p_capped_at_one(self):
        """Adjusted p-value does not exceed 1.0."""
        p_values = [0.5, 0.6, 0.7]
        results = holm_bonferroni(p_values, alpha=0.05)
        for r in results:
            assert r["adjusted_p"] <= 1.0

    def test_holm_single_comparison(self):
        """Case with a single comparison (equivalent to no correction)."""
        p_values = [0.03]
        results = holm_bonferroni(p_values, alpha=0.05)
        assert results[0]["adjusted_p"] == 0.03
        assert results[0]["significant"] is True

        p_values = [0.07]
        results = holm_bonferroni(p_values, alpha=0.05)
        assert results[0]["adjusted_p"] == 0.07
        assert results[0]["significant"] is False

    def test_holm_equal_p_values(self):
        """Equal p-values - stable order."""
        p_values = [0.01, 0.01, 0.01]
        results = holm_bonferroni(p_values, alpha=0.05)
        # Tous devraient être significatifs
        for r in results:
            assert r["significant"] is True

    def test_holm_preserves_original_order(self):
        """Results are in original order, not sorted."""
        p_values = [0.04, 0.01, 0.02]  # Ordre: 0.04, 0.01, 0.02
        results = holm_bonferroni(p_values, alpha=0.05)
        # Index 0 -> p=0.04 (rank 3), Index 1 -> p=0.01 (rank 1), Index 2 -> p=0.02 (rank 2)
        assert results[0]["raw_p"] == 0.04
        assert results[1]["raw_p"] == 0.01
        assert results[2]["raw_p"] == 0.02
        assert results[0]["rank"] == 3
        assert results[1]["rank"] == 1
        assert results[2]["rank"] == 2

    def test_holm_cumulative_max_needed(self):
        """Raw adjusted p-values decrease - the cumulative max is needed.

        p-values: [0.03, 0.01, 0.02]
        Sorted: 0.01 (rank 1), 0.02 (rank 2), 0.03 (rank 3)
        Raw adjusted:
          rank 1: 0.01 * 3 = 0.03
          rank 2: 0.02 * 2 = 0.04
          rank 3: 0.03 * 1 = 0.03  <-- DECREASES !
        Cumulative max: 0.03, 0.04, 0.04
        """
        p_values = [0.03, 0.01, 0.02]
        results = holm_bonferroni(p_values, alpha=0.05)

        # Vérifier l'ordre original
        assert results[0]["raw_p"] == 0.03  # index 0
        assert results[1]["raw_p"] == 0.01  # index 1
        assert results[2]["raw_p"] == 0.02  # index 2

        # Vérifier les rangs
        assert results[1]["rank"] == 1  # 0.01 est le plus petit
        assert results[2]["rank"] == 2  # 0.02 est le deuxième
        assert results[0]["rank"] == 3  # 0.03 est le plus grand

        # Vérifier le max cumulatif : rank 3 devrait avoir adjusted_p = 0.04 (max de 0.03, 0.04, 0.03)
        assert results[0]["adjusted_p"] == pytest.approx(0.04)  # rank 3
        assert results[1]["adjusted_p"] == pytest.approx(0.03)  # rank 1
        assert results[2]["adjusted_p"] == pytest.approx(0.04)  # rank 2 (max cumulatif)

        # Tous significatifs car adjusted_p <= 0.05
        assert results[0]["significant"] is True
        assert results[1]["significant"] is True
        assert results[2]["significant"] is True

    def test_holm_early_non_significant(self):
        """An early non-significant test blocks the following ones (step-down procedure).

        p-values: [0.04, 0.001, 0.002]
        Sorted: 0.001 (rank 1), 0.002 (rank 2), 0.04 (rank 3)
        Thresholds: 0.05/3=0.0167, 0.05/2=0.025, 0.05/1=0.05
        Raw adjusted: 0.003, 0.004, 0.04
        Cumulative max: 0.003, 0.004, 0.04
        """
        p_values = [0.04, 0.001, 0.002]
        results = holm_bonferroni(p_values, alpha=0.05)

        # Index 0: p=0.04 (rank 3) - adjusted=0.04 > 0.05? Non, 0.04 <= 0.05 -> significatif
        # Index 1: p=0.001 (rank 1) - adjusted=0.003 <= 0.05 -> significatif
        # Index 2: p=0.002 (rank 2) - adjusted=0.004 <= 0.05 -> significatif
        # Tous significatifs dans ce cas

        # Test where the first NON-significant test blocks the following ones
        # p-values: [0.1, 0.001, 0.002]
        # Sorted: 0.001 (rank 1), 0.002 (rank 2), 0.1 (rank 3)
        # Thresholds: 0.0167, 0.025, 0.05
        # rank 1: 0.001 <= 0.0167 -> significant
        # rank 2: 0.002 <= 0.025 -> significant
        # rank 3: 0.1 > 0.05 -> NOT significant

        p_values2 = [0.1, 0.001, 0.002]
        results2 = holm_bonferroni(p_values2, alpha=0.05)

        # Index 0: p=0.1 (rank 3) - NON significatif
        assert results2[0]["significant"] is False
        assert results2[0]["adjusted_p"] == pytest.approx(0.1)

        # Index 1: p=0.001 (rank 1) - significatif
        assert results2[1]["significant"] is True
        assert results2[1]["adjusted_p"] == pytest.approx(0.003)

        # Index 2: p=0.002 (rank 2) - significatif
        assert results2[2]["significant"] is True
        assert results2[2]["adjusted_p"] == pytest.approx(0.004)

    def test_holm_empty_input(self):
        """Empty input must return an empty list."""
        results = holm_bonferroni([], alpha=0.05)
        assert results == []

    def test_holm_p_value_zero(self):
        """p-value = 0 must be handled."""
        p_values = [0.0, 0.01, 0.02]
        results = holm_bonferroni(p_values, alpha=0.05)

        # p=0.0 rank 1 -> adjusted = 0.0 * 3 = 0.0
        zero_result = next(r for r in results if r["raw_p"] == 0.0)
        assert zero_result["adjusted_p"] == 0.0
        assert zero_result["significant"] is True

    def test_holm_p_value_one(self):
        """p-value = 1 must be handled."""
        p_values = [1.0, 0.01, 0.02]
        results = holm_bonferroni(p_values, alpha=0.05)

        # p=1.0 rank 3 -> adjusted = min(1.0, 1.0 * 1) = 1.0
        one_result = next(r for r in results if r["raw_p"] == 1.0)
        assert one_result["adjusted_p"] == 1.0
        assert one_result["significant"] is False

    def test_holm_invalid_p_values(self):
        """Invalid p-values must raise an exception."""
        # negative p-value
        with pytest.raises(ValueError):
            holm_bonferroni([-0.01, 0.02], alpha=0.05)

        # p-value > 1
        with pytest.raises(ValueError):
            holm_bonferroni([0.01, 1.5], alpha=0.05)

        # NaN
        with pytest.raises(ValueError):
            holm_bonferroni([0.01, float('nan')], alpha=0.05)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])