"""Standalone single-row pipeline demo — dev row 60 (AD 2026-21-13).

Runs the live debate graph end-to-end for ONE row and prints every
intermediate value in full, unscored. Intended to be run by a teammate
with no Claude Code access:

    python scripts/step4_single_row_demo.py

Prerequisites (checked before anything runs):
  - Ollama reachable at http://localhost:11434/api/tags  (Generator)
  - GROQ_API_KEY set in the environment                    (Judge)

Reads only from the repo and rag_data/. Prints everything to stdout.
No scoring logic — final_answer and ground_truth_answer are both printed,
the human reading decides.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# retrieve() addresses the index via the relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from there.
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

import openpyxl  # noqa: E402

from fsm.graph import build_debate_graph, build_initial_state  # noqa: E402

SHEET = os.path.join(REPO_ROOT, "Gold_Standard_Test_Set_FINAL_v5.6.xlsx")
ROW_ID = 60
OLLAMA_URL = "http://localhost:11434/api/tags"
REQUEST_TIMEOUT_S = 5


def _check_ollama() -> None:
    """Exit with a clear message if Ollama is not reachable."""
    try:
        with urllib.request.urlopen(OLLAMA_URL, timeout=REQUEST_TIMEOUT_S) as resp:
            resp.read()  # body not needed; a 2xx is enough
    except (urllib.error.URLError, OSError) as exc:
        sys.stderr.write(
            f"PRE-FLIGHT FAILED: Ollama not reachable at {OLLAMA_URL} "
            f"({exc}). Start Ollama (e.g. `ollama serve`) and ensure the "
            f"Generator model is pulled, then re-run.\n"
        )
        sys.exit(1)


def _check_groq() -> None:
    """Exit with a clear message if GROQ_API_KEY is not set."""
    if not os.environ.get("GROQ_API_KEY"):
        sys.stderr.write(
            "PRE-FLIGHT FAILED: GROQ_API_KEY is not set in the environment. "
            "The Judge agent calls Groq (gpt-oss-120b). Export GROQ_API_KEY "
            "and re-run.\n"
        )
        sys.exit(1)


def _load_row_60() -> dict:
    """Read dev row 60 from the gold sheet at runtime (no hand-copying)."""
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    for r in rows[1:]:
        if r[idx["ID"]] is not None and int(r[idx["ID"]]) == ROW_ID:
            if str(r[idx["Split"]]) != "dev":
                raise SystemExit(f"Row {ROW_ID} is not a dev row.")
            return {
                "question": r[idx["Question"]],
                "ad_number": r[idx["AD_Number"]],
                "source_excerpt": r[idx["Source_Excerpt"]],
                "ground_truth_answer": r[idx["Ground_Truth_Answer"]],
            }
    raise SystemExit(f"Dev row {ROW_ID} not found in {SHEET}")


def _labelled(obj: object, label: str) -> str:
    return f"===== {label} =====\n{obj!r}\n"


def main() -> None:
    _check_ollama()
    _check_groq()

    row = _load_row_60()

    state = build_initial_state(
        row_id=str(ROW_ID),
        question=row["question"],
        ad_number=row["ad_number"],
        source_excerpt=row["source_excerpt"],
        ground_truth_answer=row["ground_truth_answer"],
        context="",  # no manual context — retrieval is the source
    )

    graph = build_debate_graph()
    result = graph.invoke(state)

    # ------------------------------------------------------------------ #
    # Retrieval diagnostics (from generator_node)
    # ------------------------------------------------------------------ #
    print(_labelled(result.get("retrieval_quality_flag"), "retrieval_quality_flag"))
    print(_labelled(result.get("retrieval_failed"), "retrieval_failed"))
    print(_labelled(result.get("retrieval_excluded"), "retrieval_excluded"))
    print(
        _labelled(
            result.get("raw_retrieved_context"),
            "raw_retrieved_context (FULL, as produced by generator_node)",
        )
    )
    print(
        _labelled(
            result.get("truncated_context"),
            "truncated_context (FULL, model-input form)",
        )
    )

    # ------------------------------------------------------------------ #
    # Generator
    # ------------------------------------------------------------------ #
    gen_out = result.get("generator_out")
    print(_labelled(gen_out.cited_text if gen_out else None, "Generator.cited_text"))
    print(
        _labelled(
            gen_out.reasoning if gen_out else None,
            "Generator.reasoning",
        )
    )
    print(_labelled(gen_out.answer if gen_out else None, "Generator.answer"))
    print(_labelled(result.get("generator_citation_verified"), "generator_citation_verified"))

    # ------------------------------------------------------------------ #
    # Prosecutor / Judge (final state retains the latest round's outputs)
    # ------------------------------------------------------------------ #
    round_no = result.get("round")
    pros_out = result.get("prosecutor_out")
    judge_out = result.get("judge_out")

    pros_label = (
        "Prosecutor.Round1" if round_no == 1 else "Prosecutor.Round2 (final state)"
    )
    judge_label = (
        "Judge.Round1" if round_no == 1 else "Judge.Round2 (final state)"
    )

    print(_labelled(pros_out.fact_needed if pros_out else None, f"{pros_label}.fact_needed"))
    print(_labelled(pros_out.is_range_type if pros_out else None, f"{pros_label}.is_range_type"))
    print(_labelled(pros_out.range_low_found if pros_out else None, f"{pros_label}.range_low_found"))
    print(_labelled(pros_out.range_high_found if pros_out else None, f"{pros_label}.range_high_found"))
    print(_labelled(pros_out.cited_text if pros_out else None, f"{pros_label}.cited_text"))
    print(_labelled(pros_out.objection if pros_out else None, f"{pros_label}.objection"))
    print(_labelled(pros_out.reason if pros_out else None, f"{pros_label}.reason"))

    print(_labelled(judge_out.independent_derivation if judge_out else None, f"{judge_label}.independent_derivation"))
    print(_labelled(judge_out.final_answer if judge_out else None, f"{judge_label}.final_answer"))
    print(_labelled(judge_out.matches_generator if judge_out else None, f"{judge_label}.matches_generator"))
    print(_labelled(judge_out.matches_prosecutor_claim if judge_out else None, f"{judge_label}.matches_prosecutor_claim"))
    print(_labelled(judge_out.reason if judge_out else None, f"{judge_label}.reason"))

    print(
        _labelled(
            result.get("round_1_summary"),
            "round_1_summary (composed, ~450 chars, passed to Round 2)",
        )
    )

    # ------------------------------------------------------------------ #
    # Terminal state (unscored)
    # ------------------------------------------------------------------ #
    print(_labelled(row["ground_truth_answer"], "ground_truth_answer (from sheet, unscored)"))
    print(_labelled(judge_out.final_answer if judge_out else None, "final_answer (from Judge, unscored)"))
    print(_labelled(termination_reason := result.get("termination_reason"), "termination_reason"))
    print(_labelled(round_no, "round"))


if __name__ == "__main__":
    main()
