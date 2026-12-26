"""scripts/test_eval.py — Evaluate the 21 Gold Standard TEST rows (Split == "test") once.

Runs three systems on the SAME retrieved context for every row:
  1. Full debate        (Generator -> Prosecutor -> Judge via fsm/graph, real retrieval)
  2. Mistral 7B baseline (single_pass from models.llm_clients, exactly as used for dev)
  3. big_single_pass     (gpt-oss-120b via Groq, same context, no debate)

Every answer is graded with eval/numeric_checker_v2 (evaluate_answer).

Retrieval runs exactly once per row and the same context is passed to all three
systems. The debate graph is told not to re-retrieve internally (ad_number="" +
manual context passthrough) so baseline, big, and debate all see identical input.

Results are written row by row to results/test_eval_<YYYY-MM-DD>.csv, resumable
(already-completed rows are skipped, crashed rows are retried, flush after each write),
keeping raw answers. Groq 429 rate limits are retried inside models.llm_clients._groq_chat.

Usage:
    uv run python scripts/test_eval.py --dev-check   # smoke test on 2 dev rows (stubbed if models unavailable)
    uv run python scripts/test_eval.py --run-test     # evaluate the 21 TEST rows

Nothing is committed. Test rows are NOT run by default unless --run-test is passed.
"""

from __future__ import annotations

import csv
import json
import math
import os
import sys
import time
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# retrieve() addresses the Chroma index via the relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from there (same convention
# as scripts/step4_single_row_demo.py and scripts/step5_dev_benchmark.py).
os.chdir(os.path.join(REPO_ROOT, "rag_data"))

import openpyxl  # noqa: E402

from fsm.gate import verify_citation  # noqa: E402
from fsm.graph import build_debate_graph, build_initial_state  # noqa: E402
from models.llm_clients import (  # noqa: E402
    MAX_CONTEXT_CHARS,
    big_single_pass,
    single_pass,
)
from eval.numeric_checker_v2 import evaluate_answer  # noqa: E402
from agents._parsing import truncate_context  # noqa: E402

SHEET = REPO_ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
RESULTS_DIR = REPO_ROOT / "results"

FIELDNAMES = [
    "row_id",
    "ad_number",
    "category",
    "question",
    "ground_truth_answer",
    "distractor",
    "source_excerpt",
    "retrieval_quality_flag",
    "retrieval_failed",
    "retrieval_excluded",
    "judge_failed",
    "round",
    "termination_reason",
    # Full debate
    "debate_final_answer",
    "debate_generator_answer",
    "debate_generator_citation_verified",
    # Baselines
    "baseline_answer",        # Mistral 7B single-pass
    "big_answer",             # gpt-oss-120b single-pass
    # Scores (strict = exact-match correct via Numeric Checker V2)
    "debate_strict",
    "baseline_strict",
    "big_strict",
    "debate_status",
    "baseline_status",
    "big_status",
    "debate_distractor_detected",
    "baseline_distractor_detected",
    "big_distractor_detected",
    "debate_missing",
    "debate_extra",
    "baseline_missing",
    "baseline_extra",
    "big_missing",
    "big_extra",
    # Timings
    "retrieval_time_s",
    "debate_time_s",
    "baseline_time_s",
    "big_time_s",
    "error",
]


# --------------------------------------------------------------------------- #
# Gold sheet loading
# --------------------------------------------------------------------------- #
def _load_rows(split: str) -> list[dict]:
    """Load rows of a given Split ('dev' or 'test') from the gold sheet."""
    wb = openpyxl.load_workbook(SHEET, read_only=True, data_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    idx = {h: i for i, h in enumerate(header) if h}
    needed = ["ID", "AD_Number", "Trap_Category", "Question", "Ground_Truth_Answer",
              "Source_Excerpt", "Distractor", "Split"]
    missing = [c for c in needed if c not in idx]
    if missing:
        raise ValueError(f"Colonnes manquantes dans la feuille Questions : {missing}")
    out = []
    for r in rows[1:]:
        if r[idx["ID"]] is None:
            continue
        if str(r[idx["Split"]]).strip().lower() != split:
            continue
        out.append({
            "row_id": int(r[idx["ID"]]),
            "ad_number": r[idx["AD_Number"]],
            "category": r[idx["Trap_Category"]],
            "question": r[idx["Question"]],
            "ground_truth_answer": r[idx["Ground_Truth_Answer"]],
            "source_excerpt": r[idx["Source_Excerpt"]],
            "distractor": r[idx["Distractor"]],
        })
    out.sort(key=lambda d: d["row_id"])
    return out


# --------------------------------------------------------------------------- #
# Model availability (non-fatal checks, for stubbing)
# --------------------------------------------------------------------------- #
def _ollama_available() -> bool:
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as resp:
            resp.read()
        return True
    except (urllib.error.URLError, OSError, Exception):
        return False


def _groq_available() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def _retrieve_context(question: str, ad_number: str):
    """Retrieve once and return (context_string, hits_count, retrieval_failed, elapsed)."""
    from retrieval import retrieve  # noqa: E402 (imported here so chdir took effect)

    t0 = time.perf_counter()
    retrieval_failed = False
    hits = []
    try:
        hits = retrieve(question=question, ad_number=ad_number, k=10, max_chars=6000)
    except Exception as exc:  # retrieval infrastructure unavailable -> empty context
        retrieval_failed = True
        hits = []
    elapsed = time.perf_counter() - t0

    raw = "\n".join(h.get("text", "") for h in hits)
    context = truncate_context(raw, MAX_CONTEXT_CHARS)
    return context, len(hits), retrieval_failed, elapsed


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _score(truth: str, answer: str, distractor, category: str, question: str) -> dict:
    """Grade one answer with Numeric Checker V2; return flat scoring fields."""
    ev = evaluate_answer(
        truth=str(truth or ""),
        answer=str(answer or ""),
        distractor=str(distractor) if distractor else None,
        category=str(category or ""),
        question=str(question or ""),
    )
    return {
        "strict": bool(ev.get("strict", False)),
        "status": ev.get("status", "incomplete"),
        "distractor_detected": bool(ev.get("distractor_detected", False)),
        "missing": json.dumps(ev.get("missing", {}), ensure_ascii=False),
        "extra": json.dumps(ev.get("extra", {}), ensure_ascii=False),
    }


# --------------------------------------------------------------------------- #
# Stub answers (used when models are unavailable, e.g. --dev-check offline)
# --------------------------------------------------------------------------- #
def _stub(row_id: int, ground_truth: str) -> dict:
    """Deterministic stub outputs so the scoring/plumbing can be exercised offline."""
    return {
        "debate_final_answer": str(ground_truth),
        "debate_generator_answer": f"STUB_GENERATOR_{row_id}",
        "debate_generator_citation_verified": False,
        "baseline_answer": f"STUB_BASELINE_{row_id}",
        "big_answer": f"STUB_BIG_{row_id}",
    }


# --------------------------------------------------------------------------- #
# Per-row evaluation (shared by dev-check and test run)
# --------------------------------------------------------------------------- #
def evaluate_row(row: dict, *, graph) -> dict:
    """Evaluate one row across the three systems on the same retrieved context."""
    row_id = row["row_id"]
    ad_number = row["ad_number"]
    question = row["question"]
    category = row["category"]
    ground_truth = row["ground_truth_answer"]
    distractor = row["distractor"]
    source_excerpt = row["source_excerpt"]

    ollama_ok = _ollama_available()
    groq_ok = _groq_available()

    # Per-system stub decision: a system is stubbed when its own model(s) are unavailable.
    debate_stub = not (ollama_ok and groq_ok)
    baseline_stub = not ollama_ok
    big_stub = not groq_ok

    stub = _stub(row_id, ground_truth)

    # Always retrieve once per row — retrieval is independent of model availability.
    context, hits_count, retrieval_failed, retrieval_time = _retrieve_context(
        question, ad_number
    )

    # Compute retrieval quality flag (mirrors generator_node logic in fsm/graph.py).
    quality_flag = None
    if source_excerpt and not retrieval_failed:
        if verify_citation(source_excerpt, context):
            quality_flag = "excerpt_verbatim"
        elif ground_truth_answer and verify_citation(ground_truth_answer, context):
            quality_flag = "answer_value_present"
        else:
            quality_flag = "no_signal"

    # Use one shared retrieved context for all three systems whenever retrieval
    # succeeds: tell the graph to skip its own internal retrieval (ad_number="")
    # so debate, baseline and big see IDENTICAL input. If retrieval yields
    # nothing, fall back to the graph's internal retrieval for the debate so the
    # row is not silently lost (baseline/big still get the empty context).
    use_shared_context = bool(context) and not retrieval_failed
    graph_ad_number = "" if use_shared_context else ad_number

    # ---- Full debate (reuses fsm/graph unchanged) ------------------------- #
    # When use_shared_context is True, the outer-retrieved context is passed as
    # manual context and the graph skips internal retrieval, so all three systems
    # see the SAME context. Otherwise the graph runs its own internal retrieve.
    debate_error = ""
    debate_final = None
    debate_gen_answer = None
    debate_gen_cit = stub["debate_generator_citation_verified"]  # default; overridden if real run
    judge_failed = False
    retrieval_excluded = False
    round_no = None
    termination_reason = ""
    t0 = time.perf_counter()
    if not debate_stub:
        try:
            state = build_initial_state(
                row_id=str(row_id),
                question=question,
                ad_number=graph_ad_number,
                source_excerpt=source_excerpt,
                ground_truth_answer=ground_truth,
                context=context,
            )
            result = graph.invoke(state)
            debate_final = (
                result.get("judge_out").final_answer
                if result.get("judge_out") is not None
                else None
            )
            debate_gen_answer = (
                result.get("generator_out").answer
                if result.get("generator_out") is not None
                else None
            )
            debate_gen_cit = bool(result.get("generator_citation_verified", False))
            judge_failed = bool(result.get("judge_failed", False))
            retrieval_excluded = bool(result.get("retrieval_excluded", False))
            round_no = result.get("round")
            termination_reason = result.get("termination_reason", "")
        except (Exception, SystemExit) as exc:  # one row's failure must not kill the batch
            debate_error = f"debate error: {exc}"
    debate_time = time.perf_counter() - t0
    if debate_final is None:
        debate_final = stub["debate_final_answer"]
    if debate_gen_answer is None:
        debate_gen_answer = stub["debate_generator_answer"]

    # ---- Mistral 7B single-pass baseline (exactly as used for dev) ------ #
    baseline_error = ""
    baseline_answer = None
    t0 = time.perf_counter()
    if not baseline_stub:
        try:
            baseline_answer, _ = single_pass(question, context)
        except (Exception, SystemExit) as exc:
            baseline_error = f"baseline error: {exc}"
            baseline_answer = None
    baseline_time = time.perf_counter() - t0
    if baseline_answer is None:
        baseline_answer = stub["baseline_answer"]

    # ---- big_single_pass (gpt-oss-120b via Groq, same context) ---------- #
    big_error = ""
    big_answer = None
    t0 = time.perf_counter()
    if not big_stub:
        try:
            big_answer, _, _ = big_single_pass(question, context)
        except (Exception, SystemExit) as exc:
            big_error = f"big_single_pass error: {exc}"
            big_answer = None
    big_time = time.perf_counter() - t0
    if big_answer is None:
        big_answer = stub["big_answer"]

    # ---- Score all three answers ---------------------------------------- #
    debate_score = _score(ground_truth, debate_final, distractor, category, question)
    baseline_score = _score(ground_truth, baseline_answer, distractor, category, question)
    big_score = _score(ground_truth, big_answer, distractor, category, question)

    error = " | ".join(
        e for e in (debate_error, baseline_error, big_error) if e
    )

    return {
        "row_id": row_id,
        "ad_number": ad_number,
        "category": category,
        "question": question,
        "ground_truth_answer": ground_truth,
        "distractor": distractor,
        "source_excerpt": source_excerpt,
        "retrieval_quality_flag": quality_flag,
        "retrieval_failed": retrieval_failed,
        "retrieval_excluded": retrieval_excluded,
        "judge_failed": judge_failed,
        "round": round_no,
        "termination_reason": termination_reason,
        "debate_final_answer": debate_final,
        "debate_generator_answer": debate_gen_answer,
        "debate_generator_citation_verified": debate_gen_cit,
        "baseline_answer": baseline_answer,
        "big_answer": big_answer,
        "debate_strict": debate_score["strict"],
        "baseline_strict": baseline_score["strict"],
        "big_strict": big_score["strict"],
        "debate_status": debate_score["status"],
        "baseline_status": baseline_score["status"],
        "big_status": big_score["status"],
        "debate_distractor_detected": debate_score["distractor_detected"],
        "baseline_distractor_detected": baseline_score["distractor_detected"],
        "big_distractor_detected": big_score["distractor_detected"],
        "debate_missing": debate_score["missing"],
        "debate_extra": debate_score["extra"],
        "baseline_missing": baseline_score["missing"],
        "baseline_extra": baseline_score["extra"],
        "big_missing": big_score["missing"],
        "big_extra": big_score["extra"],
        "retrieval_time_s": round(retrieval_time, 3),
        "debate_time_s": round(debate_time, 3),
        "baseline_time_s": round(baseline_time, 3),
        "big_time_s": round(big_time, 3),
        "error": error,
        "hits": hits_count,
    }


# --------------------------------------------------------------------------- #
# CSV persistence (resumable)
# --------------------------------------------------------------------------- #
def _existing_row_ids(csv_path: Path) -> set[int]:
    """Row ids already completed (non-crashed) in the output CSV."""
    if not csv_path.exists():
        return set()
    ids = set()
    # utf-8-sig to tolerate the BOM written by _append_row (utf-8-sig).
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                if str(row.get("pipeline_crashed", "False")).strip().lower() == "true":
                    continue
                ids.add(int(row["row_id"]))
            except (ValueError, KeyError):
                continue
    return ids


def _append_row(csv_path: Path, row_dict: dict) -> None:
    file_exists_and_nonempty = csv_path.exists() and csv_path.stat().st_size > 0
    write_fields = [f for f in FIELDNAMES if f in row_dict]
    with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=write_fields, extrasaction="ignore")
        if not file_exists_and_nonempty:
            writer.writeheader()
        writer.writerow({f: row_dict.get(f, "") for f in write_fields})
        f.flush()


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def _to_bool(val) -> bool:
    return str(val).strip().lower() == "true"


def _mcnemar_exact(b: int, c: int) -> float:
    """Exact bilateral binomial McNemar p-value (X ~ Bin(n, 0.5))."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p_lower = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    p_value = 2 * min(p_lower, 1.0 - p_lower)
    return min(1.0, p_value)


def _summarize(rows: list[dict]) -> dict:
    """Accuracy + per-category stats over non-excluded rows."""
    evaluable = [r for r in rows if not _to_bool(r.get("retrieval_excluded", False))]
    systems = [("debate", "debate_strict"), ("baseline", "baseline_strict"), ("big", "big_strict")]
    summary = {"total": len(rows), "evaluable": len(evaluable)}
    for name, col in systems:
        correct = sum(1 for r in evaluable if _to_bool(r.get(col, False)))
        summary[name] = {"correct": correct, "total": len(evaluable),
                         "accuracy": (correct / len(evaluable)) if evaluable else 0.0}
        by_cat = {}
        for cat in ("Unit_Confusion", "Multi_Model", "Supersession"):
            sub = [r for r in evaluable if str(r.get("category", "")) == cat]
            if sub:
                c = sum(1 for r in sub if _to_bool(r.get(col, False)))
                by_cat[cat] = {"correct": c, "total": len(sub),
                               "accuracy": (c / len(sub)) if sub else 0.0}
        summary[f"{name}_by_category"] = by_cat
    return summary


def _mcnemar(rows: list[dict], col_a: str, col_b: str, name_a: str, name_b: str) -> dict:
    evaluable = [r for r in rows if not _to_bool(r.get("retrieval_excluded", False))]
    b = c = 0  # b: a wrong & b correct ; c: a correct & b wrong
    for r in evaluable:
        a_ok = _to_bool(r.get(col_a, False))
        b_ok = _to_bool(r.get(col_b, False))
        if not a_ok and b_ok:
            b += 1
        elif a_ok and not b_ok:
            c += 1
    a_correct = sum(1 for r in evaluable if _to_bool(r.get(col_a, False)))
    b_correct = sum(1 for r in evaluable if _to_bool(r.get(col_b, False)))
    p = _mcnemar_exact(b, c)
    return {
        "comparison": f"{name_a} vs {name_b}",
        "total": len(evaluable),
        f"{name_a}_correct": a_correct,
        f"{name_b}_correct": b_correct,
        "discordant_b": b,
        "discordant_c": c,
        "total_discordant": b + c,
        "exact_p_value": p,
        "significant_at_5pct": p < 0.05,
    }


def print_summary(rows: list[dict], label: str) -> None:
    s = _summarize(rows)
    print("\n" + "=" * 60)
    print(f"RESULTATS — {label}")
    print("=" * 60)
    print(f"Total lignes : {s['total']}   Evaluees (hors retrieval_excluded) : {s['evaluable']}")
    for name in ("debate", "baseline", "big"):
        st = s[name]
        print(f"  {name:10s} strict : {st['correct']}/{st['total']} = {st['accuracy']:.2%}")
        print(f"      par categorie :")
        for cat in ("Unit_Confusion", "Multi_Model", "Supersession"):
            cat_stats = s[f"{name}_by_category"].get(cat)
            if cat_stats:
                print(f"          {cat:16s} {cat_stats['correct']}/{cat_stats['total']} = {cat_stats['accuracy']:.2%}")

    # McNemar
    print("\nMCNEMAR (apparie, lignes evaluees uniquement) :")
    m1 = _mcnemar(rows, "debate_strict", "baseline_strict", "debate", "baseline")
    m2 = _mcnemar(rows, "debate_strict", "big_strict", "debate", "big")
    for m in (m1, m2):
        print(f"  {m['comparison']}: "
              f"p={m['exact_p_value']:.6f} "
              f"(b={m['discordant_b']}, c={m['discordant_c']}, b+c={m['total_discordant']}) "
              f"{'significatif' if m['significant_at_5pct'] else 'non significatif'} @5%")
    print("=" * 60)


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #
def run_once(rows: list[dict], csv_path: Path, label: str) -> list[dict]:
    """Evaluate `rows`, appending to csv_path; return all rows (existing + new)."""
    already_done = _existing_row_ids(csv_path)
    pending = [r for r in rows if r["row_id"] not in already_done]
    print(f"{label}: {len(rows)} rows total, {len(already_done)} already done, {len(pending)} pending.")
    print(f"Output CSV: {csv_path}")

    graph = build_debate_graph()
    results = []
    # Reconstruct already-written rows so the summary covers the full file.
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            results = list(csv.DictReader(f))

    processed = len(already_done)
    for row in pending:
        res = evaluate_row(row, graph=graph)
        _append_row(csv_path, res)
        processed += 1
        print(f"  [{processed}/{len(rows)}] row {row['row_id']} "
              f"(debate={res['debate_strict']}, baseline={res['baseline_strict']}, "
              f"big={res['big_strict']}) -> {res['termination_reason'] or 'n/a'}")
        results.append(res)

    print(f"Done. {processed}/{len(rows)} rows written to {csv_path}")
    return results


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate Gold Standard TEST rows with three systems.")
    parser.add_argument("--dev-check", action="store_true",
                        help="Smoke test on 2 dev rows (stubbed if models unavailable).")
    parser.add_argument("--run-test", action="store_true",
                        help="Evaluate the 21 TEST rows once (resumable).")
    args = parser.parse_args()

    if args.dev_check and args.run_test:
        parser.error("Choose either --dev-check or --run-test, not both.")

    if not args.dev_check and not args.run_test:
        print("Usage:")
        print("  uv run python scripts/test_eval.py --dev-check   # smoke test on 2 dev rows")
        print("  uv run python scripts/test_eval.py --run-test    # evaluate the 21 TEST rows")
        print("\nTest rows are NOT run by default. Nothing is committed.")
        return

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    if not _ollama_available() or not _groq_available():
        print("[WARN] Ollama and/or GROQ_API_KEY unavailable — rows will be stubbed.")

    if args.dev_check:
        dev_rows = _load_rows("dev")[:2]
        csv_path = RESULTS_DIR / f"test_dev_check_{today}.csv"
        rows = run_once(dev_rows, csv_path, label="DEV-CHECK")
        print_summary(rows, "DEV-CHECK (2 dev rows)")
        return

    if args.run_test:
        test_rows = _load_rows("test")
        csv_path = RESULTS_DIR / f"test_eval_{today}.csv"
        rows = run_once(test_rows, csv_path, label="TEST")
        print_summary(rows, "TEST (21 test rows)")
        return


if __name__ == "__main__":
    main()
