"""fsm/graph.py — LangGraph StateGraph for the three-agent debate pipeline.

Orchestrates Generator -> Prosecutor -> Judge with up to 2 rounds.
Round increment happens INSIDE judge_node (after the call), not in the router.
"""
from __future__ import annotations
from typing import Callable, Optional, TypedDict, Literal

from langgraph.graph import StateGraph, END

from agents._parsing import truncate_context
from fsm.gate import verify_citation
from models.llm_clients import MAX_CONTEXT_CHARS
from schemas.outputs import GeneratorOutput, ProsecutorOutput, JudgeOutput

# Type aliases for injectable agent callables (for testing)
GeneratorFn = Callable[[str, str, Optional[str]], tuple[GeneratorOutput, bool, float]]
ProsecutorFn = Callable[[str, str, str, Optional[str]], tuple[ProsecutorOutput, bool, float]]
JudgeFn = Callable[[str, str, GeneratorOutput, ProsecutorOutput, bool, Optional[str]], tuple[JudgeOutput, bool, float, int]]


class DebateState(TypedDict, total=False):
    """Full debate state passed through the graph. All fields optional for LangGraph compatibility."""
    row_id: str
    question: str
    context: str
    generator_out: Optional[GeneratorOutput]
    generator_citation_verified: bool
    prosecutor_out: Optional[ProsecutorOutput]
    citation_verified: bool
    judge_out: Optional[JudgeOutput]
    judge_failed: bool
    round: int
    round_1_summary: Optional[str]
    unresolved_disagreement: bool
    total_elapsed_s: float
    judge_tokens: int
    final_answer: str
    termination_reason: str
    # Retrieval exclusion flag — set when retrieval failed and no context
    # was available to feed the Generator. These rows are excluded from
    # match-rate stats in aggregate.py (same pattern as judge_failed).
    retrieval_excluded: bool
    # Retrieval inputs / outputs (wired into generator_node in Step 2)
    ad_number: str
    raw_retrieved_context: str
    truncated_context: str
    retrieval_failed: bool
    retrieval_quality_flag: Optional[str]
    # Gold fields (eval-only; populated by the verification/eval harness, not by
    # the live pipeline). Used only to compute retrieval_quality_flag.
    source_excerpt: Optional[str]
    ground_truth_answer: Optional[str]


def _build_round_1_summary(
    judge_out: JudgeOutput,
    prosecutor_out: ProsecutorOutput,
) -> str:
    """Construct compressed Round 1 summary from Judge's derivation + Prosecutor's objection (if any).

    Capped at ~450 chars total. Does NOT slice context — composes from named pieces only.
    """
    parts = [
        f"Judge R1: {judge_out.independent_derivation.strip()}",
        f"Final: {judge_out.final_answer.strip()}",
    ]
    if prosecutor_out.objection:
        parts.append(f"Prosecutor objection: {prosecutor_out.reason.strip()}")

    summary = " | ".join(parts)
    if len(summary) > 450:
        summary = summary[:447] + "..."
    return summary


def generator_node(
    state: DebateState,
    *,
    generator_fn: GeneratorFn = None,
) -> DebateState:
    """Run Generator (Round 1 only).

    Wires the Generator to real retrieval when the state carries an ``ad_number``:
    calls ``retrieval.retrieve.retrieve(question, ad_number, k=10, max_chars=6000)``,
    keeps the raw retrieved context and its truncated (model-input) form as
    separate state fields, and records retrieval failure / quality-flag
    diagnostics.  When no ``ad_number`` is present (e.g. pure-FSM topology tests
    that inject context directly), the manually supplied ``context`` is passed
    through unchanged.
    """
    if generator_fn is None:
        from agents.generator import run_generator as generator_fn

    question = state["question"]
    ad_number = state.get("ad_number") or ""
    manual_context = state.get("context") or ""

    raw_retrieved_context = ""
    retrieval_failed = False

    if ad_number:
        try:
            from retrieval.retrieve import retrieve

            hits = retrieve(question, ad_number, k=10, max_chars=MAX_CONTEXT_CHARS)
        except Exception:  # retrieval infrastructure unavailable -> graceful failure
            hits = []
            retrieval_failed = True

        if hits:
            raw_retrieved_context = "\n".join(h["text"] for h in hits)
        else:
            retrieval_failed = True

    # Context actually fed to the model: truncated retrieved context when
    # retrieval succeeded, otherwise the manually supplied context passthrough.
    # Raw vs truncated are kept in separate state fields.
    if raw_retrieved_context:
        context_for_model = truncate_context(raw_retrieved_context, MAX_CONTEXT_CHARS)
    else:
        context_for_model = manual_context

    # Short-circuit: retrieval failed and nothing to feed the Generator.
    # Do NOT call generator_fn — mark as explicitly excluded so the eval /
    # aggregation layer reports these rows separately and never mixes them
    # into match-rate stats as a generation outcome.
    if retrieval_failed and not context_for_model:
        return {
            **state,
            "ad_number": ad_number,
            "raw_retrieved_context": raw_retrieved_context,
            "truncated_context": context_for_model,
            "context": context_for_model,
            "retrieval_failed": retrieval_failed,
            "retrieval_excluded": True,
            "retrieval_quality_flag": None,
            "generator_out": None,
            "generator_citation_verified": False,
            "termination_reason": "RETRIEVAL_EXCLUDED",
        }

    # Retrieval quality flag, computed against the RAW retrieved context (mirrors
    # the Step 1 verification harness) and only meaningful when gold fields exist.
    quality_flag: Optional[str] = None
    source_excerpt = state.get("source_excerpt")
    ground_truth_answer = state.get("ground_truth_answer")
    if ad_number and source_excerpt and not retrieval_failed:
        if verify_citation(source_excerpt, raw_retrieved_context):
            quality_flag = "excerpt_verbatim"
        elif ground_truth_answer and verify_citation(
            ground_truth_answer, raw_retrieved_context
        ):
            quality_flag = "answer_value_present"
        else:
            quality_flag = "no_signal"

    gen_out, cit_verified, elapsed = generator_fn(
        question=question,
        context=context_for_model,
        prior_round_summary=None,  # Generator never sees prior summary
    )

    return {
        **state,
        "ad_number": ad_number,
        "raw_retrieved_context": raw_retrieved_context,
        "truncated_context": context_for_model,
        "context": context_for_model,
        "retrieval_failed": retrieval_failed,
        "retrieval_quality_flag": quality_flag,
        "generator_out": gen_out,
        "generator_citation_verified": cit_verified,
        "total_elapsed_s": state.get("total_elapsed_s", 0.0) + elapsed,
    }


def prosecutor_node(
    state: DebateState,
    *,
    prosecutor_fn: ProsecutorFn = None,
) -> DebateState:
    """Run Prosecutor (Round 1 audits Generator; Round 2 audits Judge)."""
    if state.get("retrieval_excluded"):
        return {**state}
    if prosecutor_fn is None:
        from agents.prosecutor import run_prosecutor as prosecutor_fn

    current_round = state.get("round", 1)

    if current_round == 1:
        target_answer = state["generator_out"].answer
        target_cited_text = state["generator_out"].cited_text
    else:  # Round 2
        target_answer = state["judge_out"].final_answer
        target_cited_text = None  # Will default to "N/A (auditing Judge R1 answer)" inside wrapper

    pros_out, cit_verified, elapsed = prosecutor_fn(
        question=state["question"],
        context=state["context"],
        target_answer=target_answer,
        target_cited_text=target_cited_text,
    )

    return {
        **state,
        "prosecutor_out": pros_out,
        "citation_verified": cit_verified,
        "total_elapsed_s": state.get("total_elapsed_s", 0.0) + elapsed,
    }


def judge_node(
    state: DebateState,
    *,
    judge_fn: JudgeFn = None,
) -> DebateState:
    """Run Judge. Increments round INSIDE this node after the call (not in router)."""
    if state.get("retrieval_excluded"):
        return {**state}
    if judge_fn is None:
        from agents.judge import run_judge as judge_fn

    current_round = state.get("round", 1)
    prior_summary = state.get("round_1_summary") if current_round == 2 else None

    judge_out, judge_failed, elapsed, tokens = judge_fn(
        question=state["question"],
        context=state["context"],  # full unmodified context
        generator_out=state["generator_out"],
        prosecutor_out=state["prosecutor_out"],
        citation_verified=state["citation_verified"],
        prior_round_summary=prior_summary,
    )

    new_total_elapsed = state.get("total_elapsed_s", 0.0) + elapsed

    if current_round == 1:
        # Build round_1_summary AFTER judge completes
        round_1_summary = _build_round_1_summary(judge_out, state["prosecutor_out"])

        # Determine termination reason for Round 1
        pros_out = state["prosecutor_out"]
        if pros_out.objection is True or judge_out.matches_generator is False:
            termination_reason = "R1_DISAGREEMENT_TO_R2"
        else:
            termination_reason = "R1_CONSENSUS"

        # Only advance to Round 2 when there is genuine disagreement to audit.
        # On R1_CONSENSUS the graph ends after Round 1, so round stays 1
        # (only Round 1 ran). Setting round=2 here would misreport rounds
        # executed to any downstream consumer reading state["round"].
        next_round = 2 if termination_reason == "R1_DISAGREEMENT_TO_R2" else 1

        return {
            **state,
            "judge_out": judge_out,
            "judge_failed": judge_failed,
            "round": next_round,
            "round_1_summary": round_1_summary,
            "unresolved_disagreement": False,
            "total_elapsed_s": new_total_elapsed,
            "judge_tokens": tokens,
            "final_answer": judge_out.final_answer,
            "termination_reason": termination_reason,
        }

    else:  # current_round == 2
        # Round 2: accumulate judge tokens across both rounds (R1 + R2).
        accumulated_tokens = state.get("judge_tokens", 0) + tokens
        # Round 2: check for unresolved disagreement
        pros_out = state["prosecutor_out"]
        if (
            pros_out.objection is True
            and state["citation_verified"] is True
            and judge_out.matches_prosecutor_claim is False
        ):
            unresolved = True
            termination_reason = "R2_HARD_STOP"
        else:
            unresolved = False
            termination_reason = "R2_GATE_BLOCKED_PROSECUTOR" if not state["citation_verified"] else "R2_CONSENSUS"

        return {
            **state,
            "judge_out": judge_out,
            "judge_failed": judge_failed,
            "round": 2,  # Round 2 hard stop — no Round 3 node exists in this implementation
            "unresolved_disagreement": unresolved,
            "total_elapsed_s": new_total_elapsed,
            "judge_tokens": accumulated_tokens,
            "final_answer": judge_out.final_answer,
            "termination_reason": termination_reason,
        }


def route_after_judge(state: DebateState) -> Literal["prosecutor", "__end__"]:
    """Pure routing function — reads state, returns next node name. NO state mutation."""
    # Retrieval exclusion hard-stop: Generator never ran, nothing to debate.
    if state.get("retrieval_excluded"):
        return "__end__"
    # Judge failure hard-stop: never continue to any further node after a failed Judge call.
    if state.get("judge_failed") is True:
        return "__end__"

    reason = state.get("termination_reason", "")

    # If Round 1 just finished with disagreement, route to Prosecutor for Round 2
    if reason == "R1_DISAGREEMENT_TO_R2":
        return "prosecutor"

    # Round 1 consensus OR Round 2 complete (any termination reason)
    return "__end__"


def build_initial_state(
    *,
    row_id: str = "row-1",
    question: str = "",
    context: str = "",
    round: int = 1,
    judge_failed: bool = False,
    citation_verified: bool = True,
    total_elapsed_s: float = 0.0,
    judge_tokens: int = 0,
    unresolved_disagreement: bool = False,
    final_answer: str = "",
    termination_reason: str = "",
    # Retrieval inputs / outputs (wired into generator_node in Step 2)
    ad_number: str = "",
    raw_retrieved_context: str = "",
    truncated_context: str = "",
    retrieval_failed: bool = False,
    retrieval_quality_flag: Optional[str] = None,
    # Gold fields (eval-only)
    source_excerpt: Optional[str] = None,
    ground_truth_answer: Optional[str] = None,
    retrieval_excluded: bool = False,
) -> DebateState:
    """Build a complete, defaults-filled ``DebateState`` for :func:`graph.invoke`.

    Centralizes the required-field defaults (``round=1``, ``total_elapsed_s=0.0``,
    ``judge_tokens=0``) so callers of :func:`build_debate_graph` do not have to
    construct a full state dict by hand and risk ``KeyError`` from the nodes'
    direct ``state[...]`` indexing.

    All ``DebateState`` fields are optional here; omitted ones take safe defaults.
    """
    return {
        "row_id": row_id,
        "question": question,
        "context": context,
        "round": round,
        "judge_failed": judge_failed,
        "citation_verified": citation_verified,
        "generator_out": None,
        "prosecutor_out": None,
        "judge_out": None,
        "round_1_summary": None,
        "unresolved_disagreement": unresolved_disagreement,
        "total_elapsed_s": total_elapsed_s,
        "judge_tokens": judge_tokens,
        "final_answer": final_answer,
        "termination_reason": termination_reason,
        "retrieval_excluded": retrieval_excluded,
        "ad_number": ad_number,
        "raw_retrieved_context": raw_retrieved_context,
        "truncated_context": truncated_context,
        "retrieval_failed": retrieval_failed,
        "retrieval_quality_flag": retrieval_quality_flag,
        "source_excerpt": source_excerpt,
        "ground_truth_answer": ground_truth_answer,
    }


def build_debate_graph(
    *,
    generator_fn: GeneratorFn = None,
    prosecutor_fn: ProsecutorFn = None,
    judge_fn: JudgeFn = None,
) -> StateGraph:
    """Build and compile the debate StateGraph.

    Args:
        generator_fn: Optional injected callable for testing (defaults to agents.generator.run_generator)
        prosecutor_fn: Optional injected callable for testing (defaults to agents.prosecutor.run_prosecutor)
        judge_fn: Optional injected callable for testing (defaults to agents.judge.run_judge)

    Returns:
        Compiled LangGraph StateGraph ready for .invoke()
    """
    graph = StateGraph(DebateState)

    # Nodes with injected callables captured via closure
    def _generator_node(state: DebateState) -> DebateState:
        return generator_node(state, generator_fn=generator_fn)

    def _prosecutor_node(state: DebateState) -> DebateState:
        return prosecutor_node(state, prosecutor_fn=prosecutor_fn)

    def _judge_node(state: DebateState) -> DebateState:
        return judge_node(state, judge_fn=judge_fn)

    # Add nodes
    graph.add_node("generator", _generator_node)
    graph.add_node("prosecutor", _prosecutor_node)
    graph.add_node("judge", _judge_node)

    # Edges: START -> generator -> prosecutor -> judge (unconditional)
    graph.set_entry_point("generator")
    graph.add_edge("generator", "prosecutor")
    graph.add_edge("prosecutor", "judge")

    # Conditional edge from judge: either back to prosecutor (Round 2) or END
    graph.add_conditional_edges(
        "judge",
        route_after_judge,
        {
            "prosecutor": "prosecutor",
            "__end__": END,
        },
    )

    return graph.compile()