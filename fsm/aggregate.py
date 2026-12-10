"""fsm/aggregate.py — Aggregation helpers for debate results (stub until Salma's auto-grader integrates).

This module provides a stub `aggregate_debate_results` function that computes
match-rate statistics and reports judge failures separately.
"""
from __future__ import annotations
from typing import TypedDict

from fsm.graph import DebateState


class AggregateReport(TypedDict):
    """Structure of the aggregation report."""
    judge_failed_count: int
    judge_failed_row_ids: list[str]
    resolved_count: int
    matches_generator_rate: float
    matches_prosecutor_claim_rate: float
    generator_citation_verified_rate: float
    unresolved_disagreement_count: int
    retrieval_excluded_count: int
    retrieval_excluded_row_ids: list[str]


def aggregate_debate_results(states: list[DebateState]) -> AggregateReport:
    """Aggregate final DebateState dicts into summary statistics.

    STUB: This is a placeholder until Salma's deterministic numeric-match
    auto-grader (eval/numeric_checker.py) is integrated. Currently computes
    match-rate statistics ONLY over rows where judge_failed=False.

    Args:
        states: List of final DebateState dicts from graph.invoke() runs.

    Returns:
        AggregateReport with:
        - judge_failed_count / judge_failed_row_ids (reported separately)
        - resolved_count and match rates over non-failed rows
    """
    if not states:
        return {
            "judge_failed_count": 0,
            "judge_failed_row_ids": [],
            "retrieval_excluded_count": 0,
            "retrieval_excluded_row_ids": [],
            "resolved_count": 0,
            "matches_generator_rate": 0.0,
            "matches_prosecutor_claim_rate": 0.0,
            "generator_citation_verified_rate": 0.0,
            "unresolved_disagreement_count": 0,
        }

    # Separate judge-failed rows
    judge_failed = [s for s in states if s.get("judge_failed", False)]
    # Separate retrieval-excluded rows (retrieval failed, no context, Generator never ran)
    retrieval_excluded = [s for s in states if s.get("retrieval_excluded", False)]
    # Resolved rows: went through the full pipeline, neither judge-failed nor retrieval-excluded
    judge_ok = [
        s
        for s in states
        if not s.get("judge_failed", False) and not s.get("retrieval_excluded", False)
    ]

    judge_failed_row_ids = [str(s.get("row_id", "unknown")) for s in judge_failed]
    retrieval_excluded_row_ids = [
        str(s.get("row_id", "unknown")) for s in retrieval_excluded
    ]

    if not judge_ok:
        return {
            "judge_failed_count": len(judge_failed),
            "judge_failed_row_ids": judge_failed_row_ids,
            "retrieval_excluded_count": len(retrieval_excluded),
            "retrieval_excluded_row_ids": retrieval_excluded_row_ids,
            "resolved_count": 0,
            "matches_generator_rate": 0.0,
            "matches_prosecutor_claim_rate": 0.0,
            "generator_citation_verified_rate": 0.0,
            "unresolved_disagreement_count": 0,
        }

    # Match-rate statistics over non-failed rows
    total_ok = len(judge_ok)
    matches_gen = sum(1 for s in judge_ok if s.get("judge_out") and s["judge_out"].matches_generator)
    matches_pros = sum(
        1
        for s in judge_ok
        if s.get("judge_out") and s["judge_out"].matches_prosecutor_claim
    )
    citations_verified = sum(1 for s in judge_ok if s.get("generator_citation_verified"))
    unresolved = sum(1 for s in judge_ok if s.get("unresolved_disagreement", False))

    return {
        "judge_failed_count": len(judge_failed),
        "judge_failed_row_ids": judge_failed_row_ids,
        "retrieval_excluded_count": len(retrieval_excluded),
        "retrieval_excluded_row_ids": retrieval_excluded_row_ids,
        "resolved_count": total_ok,
        "matches_generator_rate": matches_gen / total_ok if total_ok else 0.0,
        "matches_prosecutor_claim_rate": matches_pros / total_ok if total_ok else 0.0,
        "generator_citation_verified_rate": citations_verified / total_ok if total_ok else 0.0,
        "unresolved_disagreement_count": unresolved,
    }
