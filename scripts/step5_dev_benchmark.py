"""Standalone dev benchmark — all 39 dev rows, resumable.

Runs the live debate graph end-to-end for every dev row in the gold sheet,
appending one CSV row per completed row immediately (flush after each write)
so the run is resumable after a crash or interruption.

Usage:
    python scripts/step5_dev_benchmark.py

Output:
    results/dev_benchmark_<YYYY-MM-DD>.csv  (created if missing, appended if present)

Prerequisites (checked before anything runs, reused from step4_single_row_demo.py):
  - Ollama reachable at http://localhost:11434/api/tags  (Generator + Prosecutor via Ollama)
  - GROQ_API_KEY set in the environment                    (Judge via Groq)

Groq pacing:
  The shared pacing utility is `_pace_groq_call()` in models/llm_clients.py.
  It is enforced automatically inside `_groq_chat()` on every invocation, so
  agents/judge.py (which calls _groq_chat) and this benchmark (which calls
  graph.invoke() -> run_judge -> _groq_chat) are paced against the 30 req/min
  Groq free-tier cap without any ad hoc sleep/rate-limiter in this script.

No scoring logic — final_answer and ground_truth_answer are both logged raw;
scoring is a separate future pass (Salma's checker).
"""
from __future__ import annotations

import csv
import os
import sys
from datetime import date

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# retrieve() addresses the index via the relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from there.
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

import openpyxl  # noqa: E402

# Reuse pre-flight checks from step4 demo (don't reimplement)
from scripts.step4_single_row_demo import _check_ollama, _check_groq  # noqa: E402

from fsm.graph import build_debate_graph, build_initial_state  # noqa: E402
from fsm.aggregate import aggregate_debate_results  # noqa: E402
from types import SimpleNamespace  # noqa: E402

SHEET = os.path.join(REPO_ROOT, "Gold_Standard_Test_Set_FINAL_v5.6.xlsx")
RESULTS_DIR = os.path.join(REPO_ROOT, "results")

FIELDNAMES = [
    "row_id",
    "ad_number",
    "retrieval_quality_flag",
    "retrieval_failed",
    "retrieval_excluded",
    "judge_failed",
    "generator_citation_verified",
    "round",
    "termination_reason",
    "ground_truth_answer",
    "final_answer",
    "matches_generator",
    "matches_prosecutor_claim",
    "pipeline_crashed",
    "error",
]


def _load_dev_rows():
    """Load all dev rows from the gold sheet (same pattern as verify_retrieval.py)."""
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    dev = []
    for r in rows[1:]:
        if r[idx["ID"]] is None:
            continue
        if str(r[idx["Split"]]) != "dev":
            continue
        dev.append(
            {
                "row_id": int(r[idx["ID"]]),
                "ad_number": r[idx["AD_Number"]],
                "question": r[idx["Question"]],
                "source_excerpt": r[idx["Source_Excerpt"]],
                "ground_truth_answer": r[idx["Ground_Truth_Answer"]],
            }
        )
    dev.sort(key=lambda d: d["row_id"])
    return dev


def _existing_row_ids(csv_path):
    """Read row_ids already present in the output CSV for resumability.

    Only rows that completed successfully (pipeline_crashed != True) count
    as done; crashed rows are excluded so they're retried on the next run,
    instead of being permanently frozen as crashed after a transient failure.
    """
    if not os.path.exists(csv_path):
        return set()
    ids = set()
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                if str(row.get("pipeline_crashed", "False")).strip().lower() == "true":
                    continue  # crashed rows must be retried, not skipped
                ids.add(int(row["row_id"]))
            except (ValueError, KeyError):
                continue
    return ids


def _append_row(csv_path, row_dict):
    """Append one row to the CSV, writing the header only if the file is new."""
    file_exists_and_nonempty = os.path.exists(csv_path) and os.path.getsize(csv_path) > 0
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists_and_nonempty:
            writer.writeheader()
        writer.writerow(row_dict)
        f.flush()


def _row_from_result(row_id, ad_number, ground_truth_answer, result):
    """Extract the result row dict from a successful graph.invoke()."""
    judge_out = result.get("judge_out")
    return {
        "row_id": row_id,
        "ad_number": ad_number,
        "retrieval_quality_flag": result.get("retrieval_quality_flag"),
        "retrieval_failed": result.get("retrieval_failed"),
        "retrieval_excluded": result.get("retrieval_excluded"),
        "judge_failed": result.get("judge_failed"),
        "generator_citation_verified": result.get("generator_citation_verified"),
        "round": result.get("round"),
        "termination_reason": result.get("termination_reason"),
        "ground_truth_answer": ground_truth_answer,
        "final_answer": judge_out.final_answer if judge_out else None,
        "matches_generator": judge_out.matches_generator if judge_out else None,
        "matches_prosecutor_claim": (
            judge_out.matches_prosecutor_claim if judge_out else None
        ),
        "pipeline_crashed": False,
        "error": "",
    }


def _row_from_crash(row_id, ad_number, ground_truth_answer, exc):
    """Build a result row dict for a crashed row."""
    return {
        "row_id": row_id,
        "ad_number": ad_number,
        "retrieval_quality_flag": None,
        "retrieval_failed": None,
        "retrieval_excluded": None,
        "judge_failed": None,
        "generator_citation_verified": None,
        "round": None,
        "termination_reason": "CRASHED",
        "ground_truth_answer": ground_truth_answer,
        "final_answer": None,
        "matches_generator": None,
        "matches_prosecutor_claim": None,
        "pipeline_crashed": True,
        "error": str(exc),
    }


def _str_to_bool(val) -> bool:
    return str(val).strip().lower() == "true"


def _read_all_rows(csv_path):
    """Read all rows from the output CSV, deduplicating by row_id (keep last).

    Reconstructs minimal dicts with the fields aggregate_debate_results needs:
    judge_failed, retrieval_excluded, judge_out (with .matches_generator and
    .matches_prosecutor_claim). Crash retries override earlier crashes for the
    same row_id so each row is counted once.
    """
    if not os.path.exists(csv_path):
        return []
    by_row_id = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                rid = int(row["row_id"])
            except (ValueError, KeyError):
                continue
            judge_out = SimpleNamespace(
                matches_generator=_str_to_bool(row.get("matches_generator", "False")),
                matches_prosecutor_claim=_str_to_bool(
                    row.get("matches_prosecutor_claim", "False")
                ),
            )
            by_row_id[rid] = {
                "row_id": rid,
                "judge_failed": _str_to_bool(row.get("judge_failed", "False")),
                "retrieval_excluded": _str_to_bool(
                    row.get("retrieval_excluded", "False")
                ),
                "generator_citation_verified": _str_to_bool(
                    row.get("generator_citation_verified", "False")
                ),
                "judge_out": judge_out,
            }
    return list(by_row_id.values())


def main():
    _check_ollama()
    _check_groq()

    today = date.today().isoformat()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_path = os.path.join(RESULTS_DIR, f"dev_benchmark_{today}.csv")

    dev_rows = _load_dev_rows()
    total = len(dev_rows)
    print(f"Dev rows loaded: {total}")
    print(f"Output CSV: {csv_path}")

    already_done = _existing_row_ids(csv_path)
    if already_done:
        print(f"Resuming: {len(already_done)} rows already in output, skipping.")

    pending = [r for r in dev_rows if r["row_id"] not in already_done]
    print(f"Pending: {len(pending)} rows")

    graph = build_debate_graph()
    processed_so_far = len(already_done)

    for row in pending:
        state = build_initial_state(
            row_id=str(row["row_id"]),
            question=row["question"],
            ad_number=row["ad_number"],
            source_excerpt=row["source_excerpt"],
            ground_truth_answer=row["ground_truth_answer"],
            context="",  # no manual context — retrieval is the source
        )

        try:
            result = graph.invoke(state)
            row_dict = _row_from_result(
                row["row_id"], row["ad_number"], row["ground_truth_answer"], result
            )
        except Exception as exc:  # one row's failure must not kill the batch
            row_dict = _row_from_crash(
                row["row_id"], row["ad_number"], row["ground_truth_answer"], exc
            )

        _append_row(csv_path, row_dict)
        processed_so_far += 1

        term = row_dict["termination_reason"]
        final_ans = row_dict["final_answer"]
        print(
            f"[{processed_so_far}/{total}] row {row['row_id']} -> {term}, "
            f"final_answer={final_ans!r}"
        )

    print(f"Done. {processed_so_far}/{total} rows written to {csv_path}")

    # ------------------------------------------------------------------ #
    # Aggregation over the full output (this run + prior runs)
    # ------------------------------------------------------------------ #
    all_rows = _read_all_rows(csv_path)
    report = aggregate_debate_results(all_rows)
    print("===== aggregate_debate_results report =====")
    for key, value in report.items():
        print(f"  {key}: {value}")
    print("=============================================")


if __name__ == "__main__":
    main()
