"""Standalone citation check — dev rows 22, 29, 68, 77.

Runs the live debate graph end-to-end for exactly four dev rows and prints,
per row, the Generator's cited_text/reasoning/answer, the generator
citation gate result, and the gold Source_Excerpt / Ground_Truth_Answer
for side-by-side comparison. No scoring logic — the human reading decides.

Usage:
    python scripts/step5b_citation_check.py

Prerequisites (checked before anything runs, reused from step4_single_row_demo.py):
  - Ollama reachable at http://localhost:11434/api/tags  (Generator via Ollama)
  - GROQ_API_KEY set in the environment                    (Judge via Groq)

Groq pacing is automatic: `_pace_groq_call()` in models/llm_clients.py is
enforced inside `_groq_chat()` on every invocation, so no ad hoc sleep is
needed here.

Reads source_excerpt/ground_truth_answer from the gold sheet at runtime
(no hand-copying). Prints everything to stdout. Exits with a clear message
if Ollama or GROQ_API_KEY is missing — never runs halfway into a
confusing state.
"""
from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# retrieve() addresses the index via the relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from there.
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

import openpyxl  # noqa: E402

# Reuse pre-flight checks from step4 demo (don't reimplement)
from scripts.step4_single_row_demo import _check_ollama, _check_groq  # noqa: E402

from fsm.graph import build_debate_graph, build_initial_state  # noqa: E402

SHEET = os.path.join(REPO_ROOT, "Gold_Standard_Test_Set_FINAL_v5.6.xlsx")
ROW_IDS = [22, 29, 68, 77]


def _load_rows() -> dict[int, dict]:
    """Read the target rows from the gold sheet at runtime (no hand-copying)."""
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    wanted = set(ROW_IDS)
    found: dict[int, dict] = {}
    for r in rows[1:]:
        rid = r[idx["ID"]]
        if rid is not None and int(rid) in wanted:
            found[int(rid)] = {
                "question": r[idx["Question"]],
                "ad_number": r[idx["AD_Number"]],
                "source_excerpt": r[idx["Source_Excerpt"]],
                "ground_truth_answer": r[idx["Ground_Truth_Answer"]],
            }
    missing = wanted - set(found.keys())
    if missing:
        raise SystemExit(
            f"Dev rows {sorted(missing)} not found in {SHEET} (Split=='dev')."
        )
    return found


def _labelled(obj: object, label: str) -> str:
    return f"===== {label} =====\n{obj!r}\n"


def main() -> None:
    _check_ollama()
    _check_groq()

    rows = _load_rows()

    graph = build_debate_graph()

    for row_id in ROW_IDS:
        row = rows[row_id]

        state = build_initial_state(
            row_id=str(row_id),
            question=row["question"],
            ad_number=row["ad_number"],
            source_excerpt=row["source_excerpt"],
            ground_truth_answer=row["ground_truth_answer"],
            context="",  # no manual context — retrieval is the source
        )

        result = graph.invoke(state)

        print(f"\n{'='*70}")
        print(f"ROW {row_id}  AD {row['ad_number']}")
        print(f"{'='*70}")
        print(_labelled(row["question"], "question"))
        print(
            _labelled(
                result.get("retrieval_quality_flag"),
                "retrieval_quality_flag",
            )
        )
        print(_labelled(result.get("retrieval_failed"), "retrieval_failed"))

        print(_labelled(row["source_excerpt"], "gold Source_Excerpt"))
        print(
            _labelled(row["ground_truth_answer"], "gold Ground_Truth_Answer")
        )

        gen_out = result.get("generator_out")
        print(
            _labelled(
                gen_out.cited_text if gen_out else None,
                "Generator.cited_text",
            )
        )
        print(
            _labelled(
                gen_out.reasoning if gen_out else None,
                "Generator.reasoning",
            )
        )
        print(_labelled(gen_out.answer if gen_out else None, "Generator.answer"))
        print(
            _labelled(
                result.get("generator_citation_verified"),
                "generator_citation_verified",
            )
        )


if __name__ == "__main__":
    main()
