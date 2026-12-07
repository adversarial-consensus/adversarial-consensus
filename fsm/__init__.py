"""fsm/ — Deterministic verification layer and debate graph for the pipeline (no LLM calls)."""
from fsm.gate import normalize_text, verify_prosecutor_citation, verify_citation
from fsm.graph import build_debate_graph, build_initial_state, DebateState
from fsm.aggregate import aggregate_debate_results, AggregateReport

__all__ = [
    "normalize_text",
    "verify_prosecutor_citation",
    "verify_citation",
    "build_debate_graph",
    "build_initial_state",
    "DebateState",
    "aggregate_debate_results",
    "AggregateReport",
]