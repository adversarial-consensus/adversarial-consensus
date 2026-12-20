"""Tests ciblés pour l'exclusion retrieval_excluded / judge_failed dans
eval/evaluate_real_retrieval.py (demande reviewer PR #11).

Logique de référence : fsm/aggregate.py — une ligne est évaluable uniquement
si retrieval_excluded == False ET judge_failed == False.
"""
import math

import pandas as pd
import pytest

from eval.evaluate_real_retrieval import (
    evaluate_merged,
    summarize_results,
    to_bool,
)


# --------------------------------------------------
# Helpers de construction de DataFrames de test
# --------------------------------------------------

def make_results_df(flags):
    """Construit un DataFrame de résultats simulé.

    flags : liste de tuples (retrieval_excluded, judge_failed) — booléens ou chaînes.
    Chaque ligne est correcte (strict=True, status='correct') sauf mention contraire,
    afin d'isoler l'effet des exclusions sur le dénominateur.
    """
    rows = []
    for i, (re_flag, judge_flag) in enumerate(flags):
        rows.append({
            "row_id": str(100 + i),
            "ad_number": "2026-12-09",
            "category": ["Unit_Confusion", "Multi_Model", "Supersession"][i % 3],
            "ground_truth": "30 days",
            "final_answer": "30 days",
            "distractor": "12 months",
            "question": "Within how many days?",
            "status": "correct",
            "strict": True,
            "lenient": True,
            "distractor_detected": False,
            "missing": {},
            "extra": {},
            "retrieval_excluded": re_flag,
            "judge_failed": judge_flag,
        })
    return pd.DataFrame(rows)


def make_merged_df(rows_spec):
    """Construit un DataFrame 'merged' (benchmark + gold) minimal pour evaluate_merged."""
    rows = []
    for spec in rows_spec:
        rows.append({
            "row_id": spec["row_id"],
            "ad_number": "2026-12-09",
            "retrieval_excluded": spec.get("retrieval_excluded", False),
            "judge_failed": spec.get("judge_failed", False),
            "ground_truth_answer": "30 days",
            "final_answer": spec.get("final_answer", "30 days"),
            "Ground_Truth_Answer": "30 days",
            "Distractor": "12 months",
            "Trap_Category": "Unit_Confusion",
            "Question": "Within how many days?",
        })
    return pd.DataFrame(rows)


# --------------------------------------------------
# to_bool — interprétation fiable des flags
# --------------------------------------------------

class TestToBool:
    def test_string_false_is_not_true(self):
        """Point clé reviewer : la chaîne 'False' ne doit PAS être True."""
        assert to_bool("False") is False

    def test_string_true(self):
        assert to_bool("True") is True

    def test_string_case_whitespace(self):
        assert to_bool("  TRUE ") is True
        assert to_bool("false") is False

    def test_real_bools(self):
        assert to_bool(True) is True
        assert to_bool(False) is False

    def test_missing_values_default_false(self):
        assert to_bool(None) is False
        assert to_bool(float("nan")) is False
        assert to_bool(pd.NA) is False
        assert to_bool("") is False

    def test_numeric(self):
        assert to_bool(1) is True
        assert to_bool(0) is False


# --------------------------------------------------
# evaluate_merged — conservation des flags
# --------------------------------------------------

class TestEvaluateMergedPreservesFlags:
    def test_flags_kept_as_real_bools(self):
        merged = make_merged_df([
            {"row_id": "10", "retrieval_excluded": False, "judge_failed": False},
            {"row_id": "11", "retrieval_excluded": True, "judge_failed": False},
            {"row_id": "12", "retrieval_excluded": "False", "judge_failed": "True"},
        ])
        evaluated = evaluate_merged(merged)

        assert "retrieval_excluded" in evaluated.columns
        assert "judge_failed" in evaluated.columns

        # Types booléens réels (pas de chaînes)
        assert evaluated["retrieval_excluded"].dtype == bool
        assert evaluated["judge_failed"].dtype == bool

        by_id = evaluated.set_index("row_id")
        assert by_id.loc["10", "retrieval_excluded"] is False or bool(by_id.loc["10", "retrieval_excluded"]) is False
        assert bool(by_id.loc["11", "retrieval_excluded"]) is True
        # Chaînes du benchmark correctement interprétées
        assert bool(by_id.loc["12", "retrieval_excluded"]) is False
        assert bool(by_id.loc["12", "judge_failed"]) is True

    def test_flags_preserved_alongside_real_evaluation(self):
        merged = make_merged_df([
            {"row_id": "10", "final_answer": "30 days", "retrieval_excluded": False, "judge_failed": False},
        ])
        evaluated = evaluate_merged(merged)
        assert len(evaluated) == 1
        assert bool(evaluated.loc[0, "retrieval_excluded"]) is False
        assert bool(evaluated.loc[0, "judge_failed"]) is False
        # L'évaluation a bien tourné et les flags coexistent avec le résultat
        assert evaluated.loc[0, "status"] == "correct"
        assert evaluated.loc[0, "strict"] is True or bool(evaluated.loc[0, "strict"]) is True


# --------------------------------------------------
# summarize_results — exclusion du dénominateur
# --------------------------------------------------

class TestSummarizeExclusion:
    def test_both_flags_false_row_counted(self):
        df = make_results_df([(False, False)])
        s = summarize_results(df)
        assert s["total"] == 1
        assert s["evaluable"] == 1
        assert s["excluded_total"] == 0
        assert s["correct"] == 1
        assert s["accuracy"] == pytest.approx(1.0)

    def test_retrieval_excluded_row_excluded(self):
        df = make_results_df([(False, False), (True, False), (False, False)])
        s = summarize_results(df)
        assert s["total"] == 3
        assert s["evaluable"] == 2
        assert s["excluded_retrieval"] == 1
        assert s["excluded_judge"] == 0
        assert s["excluded_total"] == 1
        assert s["correct"] == 2
        assert s["accuracy"] == pytest.approx(1.0)

    def test_judge_failed_row_excluded(self):
        df = make_results_df([(False, True), (False, False), (False, False)])
        s = summarize_results(df)
        assert s["total"] == 3
        assert s["evaluable"] == 2
        assert s["excluded_retrieval"] == 0
        assert s["excluded_judge"] == 1
        assert s["excluded_total"] == 1

    def test_both_true_excluded_once(self):
        df = make_results_df([(True, True), (False, False), (False, False)])
        s = summarize_results(df)
        assert s["total"] == 3
        assert s["evaluable"] == 2
        assert s["excluded_retrieval"] == 1
        assert s["excluded_judge"] == 1
        # Une ligne avec les deux flags n'est exclue qu'UNE seule fois
        assert s["excluded_total"] == 1
        assert s["correct"] == 2

    def test_string_false_interpreted_as_counted(self):
        df = make_results_df([("False", "False"), ("True", "False"), ("False", "True")])
        s = summarize_results(df)
        assert s["total"] == 3
        assert s["evaluable"] == 1
        assert s["excluded_retrieval"] == 1
        assert s["excluded_judge"] == 1
        assert s["excluded_total"] == 2

    def test_per_category_only_evaluable_rows(self):
        # Fixture : catégories cycliques sur i → [UC, MM, SS, UC] pour i=0..3.
        # Lignes évaluables : i=0 (UC) et i=2 (SS) ;
        # exclues : i=1 (MM, retrieval_excluded) et i=3 (UC, judge_failed).
        df = make_results_df([(False, False), (True, False), (False, False), (False, True)])
        s = summarize_results(df)
        assert s["by_category"]["Unit_Confusion"] == {
            "correct": 1, "total": 1, "accuracy": pytest.approx(1.0),
        }
        assert s["by_category"]["Supersession"] == {
            "correct": 1, "total": 1, "accuracy": pytest.approx(1.0),
        }
        # Multi_Model : sa seule ligne (i=1) est exclue → catégorie absente du
        # résumé (seules les catégories avec des lignes évaluables y figurent,
        # comme dans le print_summary historique).
        assert "Multi_Model" not in s["by_category"]

    def test_mixed_accuracy_computed_on_evaluable_denominator(self):
        """L'accuracy se calcule sur les évaluables, pas sur le total brut."""
        df = make_results_df([(False, False), (True, False)])
        # La ligne exclue est retirée du dénominateur : 1 correct / 1 évaluable = 100 %
        s = summarize_results(df)
        assert s["evaluable"] == 1
        assert s["correct"] == 1
        assert s["accuracy"] == pytest.approx(1.0)
        assert not math.isnan(s["accuracy"])

    def test_all_excluded_gives_zero_denominator_without_crash(self):
        df = make_results_df([(True, False), (False, True)])
        s = summarize_results(df)
        assert s["evaluable"] == 0
        assert s["accuracy"] == 0.0

    def test_missing_flag_columns_treated_as_not_excluded(self):
        df = make_results_df([(False, False)])
        df_no_flags = df.drop(columns=["retrieval_excluded", "judge_failed"])
        s = summarize_results(df_no_flags)
        assert s["evaluable"] == 1
        assert s["excluded_total"] == 0

    def test_reference_scenario_39_rows_all_false(self):
        """Scénario de référence : 39 lignes toutes évaluables → dénominateur 39."""
        df = make_results_df([(False, False)] * 39)
        # Rendre 29 lignes correctes, 10 autres (5 incorrect, 5 incomplete)
        for i in range(29):
            df.loc[i, "strict"] = True
            df.loc[i, "status"] = "correct"
        for i in range(29, 34):
            df.loc[i, "strict"] = False
            df.loc[i, "status"] = "incorrect"
        for i in range(34, 39):
            df.loc[i, "strict"] = False
            df.loc[i, "status"] = "incomplete"
        s = summarize_results(df)
        assert s["total"] == 39
        assert s["evaluable"] == 39
        assert s["correct"] == 29
        assert s["accuracy"] == pytest.approx(29 / 39, abs=1e-6)
