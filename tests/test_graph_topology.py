"""tests/test_graph_topology.py — Stage 6 stub topology test.

Verifies the 4 routing paths of the debate FSM (fsm/graph.py):

1. R1 Consensus        -> END
2. R1 Disagreement     -> Prosecutor (Round 2)
3. R2 Complete         -> END
4. Judge Failed        -> END  (any round / any termination reason)

Plus expanded invariant checks:
- 1a: Round 2 Prosecutor audits Judge R1 `final_answer` (NOT Generator's answer),
      with `target_cited_text is None`.
- 1b: Round 2 Judge receives the exact unmodified `context` AND a non-empty
      `round_1_summary` (<= 450 chars) as separate arguments.
- 1c: R2_HARD_STOP full-graph path (Prosecutor objects again in R2 with a
      verified citation and Judge still disagrees) -> `unresolved_disagreement=True`,
      stop at Round 2, cumulative `judge_tokens`, no Round 3.
- 1d: `aggregate_debate_results` excludes `judge_failed=True` rows from resolved
      match rates and reports them separately.

Uses injected agent callables (mocks) so no LLM is invoked, plus direct
unit checks of the pure `route_after_judge` router.
"""

from __future__ import annotations

from langgraph.graph import END

from fsm.aggregate import aggregate_debate_results
from fsm.graph import DebateState, build_debate_graph, route_after_judge
from schemas.outputs import GeneratorOutput, JudgeOutput, ProsecutorOutput


# --------------------------------------------------------------------------- #
# Fixture builders
# --------------------------------------------------------------------------- #
def _generator(answer: str = "400 hours") -> GeneratorOutput:
    return GeneratorOutput(
        cited_text="inspection every 400 hours",
        reasoning="The AD states 400 hours.",
        answer=answer,
    )


def _prosecutor(objection: bool = False, reason: str = "agrees") -> ProsecutorOutput:
    return ProsecutorOutput(
        fact_needed="compliance interval",
        is_range_type=False,
        range_low_found=None,
        range_high_found=None,
        cited_text="inspection every 400 hours" if objection else None,
        objection=objection,
        reason=reason,
    )


def _judge(
    final_answer: str = "400 hours",
    matches_generator: bool = True,
    matches_prosecutor_claim: bool = True,
    independent_derivation: str = "The AD states 400 hours.",
) -> JudgeOutput:
    return JudgeOutput(
        independent_derivation=independent_derivation,
        final_answer=final_answer,
        matches_generator=matches_generator,
        matches_prosecutor_claim=matches_prosecutor_claim,
        reason="independent derivation confirms 400 hours.",
    )


def _initial_state() -> DebateState:
    return {
        "row_id": "T1",
        "question": "What is the inspection interval?",
        "context": "The AD requires inspection every 400 hours.",
        "round": 1,
        "judge_failed": False,
        "citation_verified": True,
        "generator_out": None,
        "prosecutor_out": None,
        "judge_out": None,
        "round_1_summary": None,
        "unresolved_disagreement": False,
        "total_elapsed_s": 0.0,
        "judge_tokens": 0,
        "final_answer": "",
        "termination_reason": "",
    }


def _build_graph(
    generator_out: GeneratorOutput,
    prosecutor_out: ProsecutorOutput,
    judge_round1: JudgeOutput,
    judge_round2: JudgeOutput | None = None,
    judge_failed: bool = False,
    prosecutor_cit_verified: bool = False,
    r1_tokens: int = 50,
    r2_tokens: int = 75,
):
    """Build a graph with mocked agents; returns (graph, recorder).

    `recorder` exposes:
      - prosecutor_calls: list of (target_answer, target_cited_text)
      - judge_calls: list of (context, prior_round_summary, tokens)
    """
    calls = {"judge": 0}
    prosecutor_calls: list = []
    judge_calls: list = []

    def generator_fn(question, context, prior_round_summary=None):
        return generator_out, False, 0.0

    def prosecutor_fn(question, context, target_answer, target_cited_text=None):
        prosecutor_calls.append((target_answer, target_cited_text))
        return prosecutor_out, prosecutor_cit_verified, 0.0

    def judge_fn(question, context, generator_out, prosecutor_out, citation_verified, prior_round_summary=None):
        calls["judge"] += 1
        if calls["judge"] == 1:
            judge_calls.append((context, prior_round_summary, r1_tokens))
            return judge_round1, judge_failed, 0.0, r1_tokens
        judge_calls.append((context, prior_round_summary, r2_tokens))
        return judge_round2 or judge_round1, judge_failed, 0.0, r2_tokens

    return (
        build_debate_graph(
            generator_fn=generator_fn,
            prosecutor_fn=prosecutor_fn,
            judge_fn=judge_fn,
        ),
        {"prosecutor_calls": prosecutor_calls, "judge_calls": judge_calls, "judge": calls},
    )


# --------------------------------------------------------------------------- #
# 1. Direct router unit checks (pure function)
# --------------------------------------------------------------------------- #
def test_r1_consensus_routes_to_end():
    state: DebateState = {
        "round": 1,
        "judge_failed": False,
        "termination_reason": "R1_CONSENSUS",
    }
    assert route_after_judge(state) is END


def test_r1_disagreement_routes_to_prosecutor():
    state: DebateState = {
        "round": 1,
        "judge_failed": False,
        "termination_reason": "R1_DISAGREEMENT_TO_R2",
    }
    assert route_after_judge(state) == "prosecutor"


def test_r2_complete_routes_to_end():
    state: DebateState = {
        "round": 2,
        "judge_failed": False,
        "termination_reason": "R2_CONSENSUS",
    }
    assert route_after_judge(state) is END


def test_judge_failed_routes_to_end_any_round_or_reason():
    for round_num in (1, 2):
        for reason in (
            "R1_CONSENSUS",
            "R1_DISAGREEMENT_TO_R2",
            "R2_CONSENSUS",
            "R2_GATE_BLOCKED_PROSECUTOR",
            "R2_HARD_STOP",
        ):
            state: DebateState = {
                "round": round_num,
                "judge_failed": True,
                "termination_reason": reason,
            }
            assert route_after_judge(state) is END, f"round={round_num} reason={reason}"


# --------------------------------------------------------------------------- #
# 2. Full-graph invocation checks (mocked agents, no LLM)
# --------------------------------------------------------------------------- #
def test_graph_r1_consensus_terminates_at_end():
    graph, rec = _build_graph(
        generator_out=_generator(),
        prosecutor_out=_prosecutor(objection=False),
        judge_round1=_judge(matches_generator=True),
    )
    result = graph.invoke(_initial_state())
    assert result["termination_reason"] == "R1_CONSENSUS"
    assert result["judge_out"].final_answer == "400 hours"
    assert rec["judge"]["judge"] == 1  # Judge called once, no Round 2


def test_graph_r1_disagreement_goes_to_round2_then_end():
    graph, rec = _build_graph(
        generator_out=_generator(answer="900 hours"),
        prosecutor_out=_prosecutor(objection=True, reason="interval mismatch"),
        judge_round1=_judge(
            final_answer="400 hours",
            matches_generator=False,  # triggers R1_DISAGREEMENT_TO_R2
        ),
        judge_round2=_judge(final_answer="400 hours", matches_generator=True),
        prosecutor_cit_verified=True,  # valid citation -> R2_CONSENSUS in Round 2 else-branch
    )
    result = graph.invoke(_initial_state())
    assert result["termination_reason"] == "R2_CONSENSUS"
    assert result["round"] == 2  # hard stop at Round 2, no Round 3
    assert rec["judge"]["judge"] == 2  # R1 + R2

    # --- 1a: Round 2 Prosecutor audits Judge R1 final_answer, not Generator's ---
    # Generator answered "900 hours"; Judge R1 answered "400 hours".
    # The Round 2 prosecutor call must receive target_answer == "400 hours"
    # (the Judge's answer) and target_cited_text is None.
    r2_prosecutor_calls = [
        (ta, tct)
        for (ta, tct) in rec["prosecutor_calls"]
        if ta == "400 hours"
    ]
    assert len(r2_prosecutor_calls) >= 1, f"expected at least one Round 2 prosecutor call auditing Judge R1 answer, got {rec['prosecutor_calls']}"
    assert all(tct is None for (_, tct) in r2_prosecutor_calls), "Round 2 prosecutor target_cited_text must be None"


def test_graph_judge_failed_hard_stops_at_end():
    graph, rec = _build_graph(
        generator_out=_generator(),
        prosecutor_out=_prosecutor(objection=True),
        judge_round1=_judge(),
        judge_failed=True,
    )
    result = graph.invoke(_initial_state())
    assert result["judge_failed"] is True
    assert rec["judge"]["judge"] == 1  # no pointless Round 2 on a failed Judge


def test_graph_r2_gate_blocked_terminates_at_end():
    graph, rec = _build_graph(
        generator_out=_generator(),
        prosecutor_out=_prosecutor(objection=True),
        judge_round1=_judge(matches_generator=False),
        judge_round2=_judge(matches_generator=True),
    )
    # Force citation_verified=False so Round 2 lands in the else-branch.
    state = _initial_state()
    state["citation_verified"] = False
    result = graph.invoke(state)
    assert result["termination_reason"] == "R2_GATE_BLOCKED_PROSECUTOR"
    assert rec["judge"]["judge"] == 2


def test_graph_r2_hard_stop_and_cumulative_tokens():
    """1c: R2_HARD_STOP — Prosecutor objects again in R2 with verified citation,
    Judge still disagrees -> unresolved_disagreement=True, stop at Round 2,
    judge_tokens = R1 + R2, no Round 3."""
    r1_tokens = 50
    r2_tokens = 75
    graph, rec = _build_graph(
        generator_out=_generator(answer="900 hours"),
        prosecutor_out=_prosecutor(objection=True, reason="still wrong"),
        judge_round1=_judge(
            final_answer="400 hours",
            matches_generator=False,  # R1 disagreement -> route to Round 2
            matches_prosecutor_claim=False,
        ),
        judge_round2=_judge(
            final_answer="400 hours",
            matches_generator=True,
            matches_prosecutor_claim=False,  # R2 Judge still disagrees with Prosecutor
        ),
        prosecutor_cit_verified=True,  # verified citation in both rounds
        r1_tokens=r1_tokens,
        r2_tokens=r2_tokens,
    )
    result = graph.invoke(_initial_state())
    assert result["termination_reason"] == "R2_HARD_STOP"
    assert result["unresolved_disagreement"] is True
    assert result["round"] == 2  # stopped at Round 2, no Round 3
    assert rec["judge"]["judge"] == 2  # exactly R1 + R2, no Round 3
    assert result["judge_tokens"] == r1_tokens + r2_tokens  # cumulative across rounds

    # --- 1b: Round 2 Judge receives unmodified context + round_1_summary (<=450) ---
    r2_judge_calls = [
        (ctx, summary, tok)
        for (ctx, summary, tok) in rec["judge_calls"]
        if summary is not None and summary != ""
    ]
    assert len(r2_judge_calls) >= 1, f"expected at least one Round 2 judge call, got {rec['judge_calls']}"
    ctx, summary, tok = r2_judge_calls[0]
    assert ctx == "The AD requires inspection every 400 hours.", "Round 2 context must be unmodified"
    assert len(summary) <= 450, f"round_1_summary exceeds 450 chars: {len(summary)}"
    assert "Judge R1:" in summary
    assert "Final:" in summary


def test_generator_node_excludes_on_empty_ad_number_and_no_context():
    """Empty AD number with no manual context → retrieval_excluded, generator never called."""
    from fsm.graph import generator_node, build_initial_state

    generator_called = {"count": 0}

    def generator_fn(question, context, prior_round_summary=None):
        generator_called["count"] += 1
        raise AssertionError("Generator must not be called with empty context")

    state = build_initial_state(
        row_id="T-empty",
        question="What is the inspection interval?",
        ad_number="",
        context="",
        source_excerpt="",
        ground_truth_answer="",
    )
    result = generator_node(state, generator_fn=generator_fn)

    assert result["retrieval_excluded"] is True
    assert result["termination_reason"] == "RETRIEVAL_EXCLUDED"
    assert result["generator_out"] is None
    assert generator_called["count"] == 0


def test_generator_node_runs_with_manual_context_without_ad_number():
    """No AD number but manual context provided → generator runs, not excluded."""
    from fsm.graph import generator_node, build_initial_state

    generator_called = {"count": 0}

    def generator_fn(question, context, prior_round_summary=None):
        generator_called["count"] += 1
        from schemas.outputs import GeneratorOutput
        return GeneratorOutput(
            cited_text="inspection every 400 hours",
            reasoning="The AD states 400 hours.",
            answer="400 hours",
        ), False, 0.0

    state = build_initial_state(
        row_id="T-manual",
        question="What is the inspection interval?",
        ad_number="",
        context="The AD requires inspection every 400 hours.",
        source_excerpt="",
        ground_truth_answer="",
    )
    result = generator_node(state, generator_fn=generator_fn)

    assert result["retrieval_excluded"] is False
    assert result["generator_out"] is not None
    assert generator_called["count"] == 1


def test_graph_builds_with_default_real_agent_fallback_imports():
    """T2-6b: build_debate_graph() with no injected callables compiles, and the
    real agent modules used as fallback imports inside the nodes (graph.py
    generator_node/prosecutor_node/judge_node) resolve without error."""
    from agents.generator import run_generator
    from agents.prosecutor import run_prosecutor
    from agents.judge import run_judge

    assert callable(run_generator)
    assert callable(run_prosecutor)
    assert callable(run_judge)

    graph = build_debate_graph()
    assert graph is not None


# --------------------------------------------------------------------------- #
# 3. Aggregation (1d)
# --------------------------------------------------------------------------- #
def test_aggregate_excludes_judge_failed_rows():
    """1d: aggregate_debate_results must exclude judge_failed=True rows from
    resolved match rates and report them separately."""
    failed_judge_out = JudgeOutput(
        independent_derivation="",
        final_answer="",
        matches_generator=False,
        matches_prosecutor_claim=False,
        reason="JUDGE_API_FAILED",
    )

    states = [
        {
            "row_id": "R1",
            "judge_failed": False,
            "judge_out": JudgeOutput(
                independent_derivation="x", final_answer="400 hours",
                matches_generator=True, matches_prosecutor_claim=False, reason="ok",
            ),
            "unresolved_disagreement": False,
        },
        {
            "row_id": "R2",
            "judge_failed": False,
            "judge_out": JudgeOutput(
                independent_derivation="x", final_answer="400 hours",
                matches_generator=False, matches_prosecutor_claim=True, reason="ok",
            ),
            "unresolved_disagreement": True,
        },
        {
            "row_id": "R3",
            "judge_failed": True,
            "judge_out": failed_judge_out,
            "unresolved_disagreement": False,
        },
    ]

    report = aggregate_debate_results(states)

    assert report["judge_failed_count"] == 1
    assert report["judge_failed_row_ids"] == ["R3"]
    assert report["resolved_count"] == 2  # only judge_failed=False rows
    assert report["matches_generator_rate"] == 0.5  # 1 of 2 resolved
    assert report["matches_prosecutor_claim_rate"] == 0.5  # 1 of 2 resolved
    assert report["unresolved_disagreement_count"] == 1  # only among resolved


def test_aggregate_empty_input():
    """T2-7: aggregate_debate_results([]) returns zeroed report, no crash."""
    report = aggregate_debate_results([])

    assert report["judge_failed_count"] == 0
    assert report["judge_failed_row_ids"] == []
    assert report["resolved_count"] == 0
    assert report["matches_generator_rate"] == 0.0
    assert report["matches_prosecutor_claim_rate"] == 0.0
    assert report["unresolved_disagreement_count"] == 0


def test_aggregate_all_judge_failed():
    """T2-7: all-judge-failed input reports failures separately, resolved_count 0,
    rates 0.0, no division-by-zero."""
    failed_judge_out = JudgeOutput(
        independent_derivation="", final_answer="",
        matches_generator=False, matches_prosecutor_claim=False, reason="JUDGE_API_FAILED",
    )
    states = [
        {
            "row_id": 101,
            "judge_failed": True,
            "judge_out": failed_judge_out,
            "unresolved_disagreement": False,
        },
        {
            "row_id": 102,
            "judge_failed": True,
            "judge_out": failed_judge_out,
            "unresolved_disagreement": False,
        },
    ]

    report = aggregate_debate_results(states)

    assert report["judge_failed_count"] == 2
    assert report["judge_failed_row_ids"] == ["101", "102"]  # row_id coerced to str
    assert report["resolved_count"] == 0
    assert report["matches_generator_rate"] == 0.0
    assert report["matches_prosecutor_claim_rate"] == 0.0
    assert report["unresolved_disagreement_count"] == 0


def test_aggregate_retrieval_excluded_with_judge_failed():
    """Batch where some rows are judge_failed and others retrieval_excluded,
    none judge_ok: both counts report correctly instead of one being
    silently zeroed (covers the `if not judge_ok:` early-return branch)."""
    failed_judge_out = JudgeOutput(
        independent_derivation="",
        final_answer="",
        matches_generator=False,
        matches_prosecutor_claim=False,
        reason="JUDGE_API_FAILED",
    )
    states = [
        {
            "row_id": "R1",
            "judge_failed": True,
            "judge_out": failed_judge_out,
            "retrieval_excluded": False,
        },
        {
            "row_id": "R2",
            "judge_failed": False,
            "judge_out": None,
            "retrieval_excluded": True,
        },
        {
            "row_id": "R3",
            "judge_failed": True,
            "judge_out": failed_judge_out,
            "retrieval_excluded": False,
        },
        {
            "row_id": "R4",
            "judge_failed": False,
            "judge_out": None,
            "retrieval_excluded": True,
        },
    ]

    report = aggregate_debate_results(states)

    assert report["judge_failed_count"] == 2
    assert report["judge_failed_row_ids"] == ["R1", "R3"]
    assert report["retrieval_excluded_count"] == 2
    assert report["retrieval_excluded_row_ids"] == ["R2", "R4"]
    assert report["resolved_count"] == 0
    assert report["matches_generator_rate"] == 0.0
    assert report["matches_prosecutor_claim_rate"] == 0.0
    assert report["unresolved_disagreement_count"] == 0


# --------------------------------------------------------------------------- #
# 4. Round 1 summary truncation branch (T2-6a)
# --------------------------------------------------------------------------- #
def test_graph_r1_summary_truncated_when_over_450_chars():
    """T2-6a: _build_round_1_summary hard-caps at ~450 chars; a long independent
    derivation is truncated (ends with "...") and never exceeds 450 chars."""
    # 400-char derivation: composed summary (~473 chars) exceeds 450 so the
    # truncation branch fires, but "Final:" still fits within the budget.
    long_derivation = "The AD states " + ("x" * 386)  # 14 + 386 = 400 chars

    graph, rec = _build_graph(
        generator_out=_generator(answer="900 hours"),
        prosecutor_out=_prosecutor(objection=True, reason="interval mismatch"),
        judge_round1=_judge(
            final_answer="400 hours",
            matches_generator=False,  # triggers R1_DISAGREEMENT_TO_R2
            independent_derivation=long_derivation,
        ),
        judge_round2=_judge(final_answer="400 hours", matches_generator=True),
        prosecutor_cit_verified=True,
    )
    result = graph.invoke(_initial_state())
    assert result["termination_reason"] == "R2_CONSENSUS"

    # The Round 2 judge call received a round_1_summary that is <= 450 chars.
    r2_judge_calls = [
        (ctx, summary, tok)
        for (ctx, summary, tok) in rec["judge_calls"]
        if summary is not None and summary != ""
    ]
    assert len(r2_judge_calls) == 1
    ctx, summary, tok = r2_judge_calls[0]
    assert len(summary) <= 450, f"round_1_summary exceeds 450 chars: {len(summary)}"
    assert summary.endswith("..."), "truncated summary must end with ellipsis"
    assert "Judge R1:" in summary
    assert "Final:" in summary

def test_aggregate_excludes_retrieval_excluded_rows():
    """Retrieval-excluded rows must not contribute to resolved match rates."""
    states = [
        {
            "row_id": "R1",
            "judge_failed": False,
            "retrieval_excluded": False,
            "judge_out": JudgeOutput(
                independent_derivation="x",
                final_answer="400 hours",
                matches_generator=True,
                matches_prosecutor_claim=True,
                reason="ok",
            ),
        },
        {
            "row_id": "R2",
            "judge_failed": False,
            "retrieval_excluded": True,
        },
        {
            "row_id": "R3",
            "judge_failed": True,
            "retrieval_excluded": False,
        },
    ]

    report = aggregate_debate_results(states)

    assert report["retrieval_excluded_count"] == 1
    assert report["retrieval_excluded_row_ids"] == ["R2"]
    assert report["judge_failed_count"] == 1
    assert report["judge_failed_row_ids"] == ["R3"]
    assert report["resolved_count"] == 1
    assert report["matches_generator_rate"] == 1.0
    assert report["matches_prosecutor_claim_rate"] == 1.0
