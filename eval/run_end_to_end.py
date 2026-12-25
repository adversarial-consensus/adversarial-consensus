"""eval/run_end_to_end.py — End-to-end RAG -> FSM debate -> Numeric Checker V2 pipeline.

Chains the three subsystems into a single reproducible run on the 39 DEV rows:

1. RAG + FSM debate (scripts/step5_dev_benchmark.py pattern)
   - Retrieval via retrieval.retrieve.retrieve(question, ad_number, k=10, max_chars=6000)
   - Debate via fsm.graph.build_debate_graph() (Generator -> Prosecutor -> Judge, max 2 rounds)
   - Requires: Ollama running (mistral:7b, qwen2.5:7b) + GROQ_API_KEY exported (gpt-oss-120b Judge)

2. Scoring (eval/numeric_checker_v2.py)
   - Scores each Judge final_answer against Gold Standard Ground_Truth_Answer
   - Output: results/adversarial_rag_v2/adversarial_dev39_evaluated_REPRODUCED.csv

3. Offline evaluation (eval/run_evaluation.py steps)
   - Metrics + Wilson CIs, McNemar + Holm-Bonferroni, figures
   - Requires a baseline CSV to compare against (results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv)

Usage (run by whoever has Ollama + Groq key — Ismail):
    # 1. Export Groq key in PowerShell:
    #    $env:GROQ_API_KEY = "gsk_..."
    # 2. Ensure Ollama is running with models pulled:
    #    ollama serve   (separate terminal)
    #    ollama pull mistral:7b
    #    ollama pull qwen2.5:7b
    # 3. Run from repo root:
    #    uv run --with openpyxl --with pypdf python eval/run_end_to_end.py [--limit N] [--skip-scoring] [--skip-offline]

Test-split protection: the 21-row TEST split is never touched (Split == "dev" only).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# ---------------------------------------------------------------------------
# Imports (project modules)
# ---------------------------------------------------------------------------
from fsm.graph import build_debate_graph, build_initial_state
from eval.numeric_checker_v2 import evaluate_answer

# Reuse pre-flight checks from the existing step4 demo (Ollama + Groq key).
from scripts.step4_single_row_demo import _check_ollama, _check_groq  # noqa: E402


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SHEET = REPO_ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
RESULTS_DIR = REPO_ROOT / "results"
DEBATE_CSV = RESULTS_DIR / f"dev_benchmark_e2e_{date.today().isoformat()}.csv"
RAG_V2_DIR = REPO_ROOT / "results" / "adversarial_rag_v2"
EVALUATED_CSV = RAG_V2_DIR / "adversarial_dev39_evaluated_REPRODUCED.csv"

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

# retrieve() addresses the index via relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from rag_data/.
RAG_DATA_DIR = REPO_ROOT / "rag_data"


# ---------------------------------------------------------------------------
# Gold Standard loading (DEV rows only — TEST split never touched)
# ---------------------------------------------------------------------------
def _load_dev_rows():
    """Load all dev rows from the gold sheet."""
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
                "trap_category": r[idx["Trap_Category"]],
                "distractor": r[idx["Distractor"]],
            }
        )
    dev.sort(key=lambda d: d["row_id"])
    return dev


# ---------------------------------------------------------------------------
# Stage 1: RAG + FSM debate (live models)
# ---------------------------------------------------------------------------
def _run_debate_rows(dev_rows, limit=None, resume=True):
    """Run the full debate graph end-to-end for every pending dev row.

    Appends one CSV row per completed row immediately (flush after each write)
    so the run is resumable after a crash or interruption.
    """
    if limit:
        dev_rows = dev_rows[:limit]

    already_done = set()
    if resume and DEBATE_CSV.exists():
        with open(DEBATE_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    if str(row.get("pipeline_crashed", "False")).strip().lower() == "true":
                        continue
                    already_done.add(int(row["row_id"]))
                except (ValueError, KeyError):
                    continue
        if already_done:
            print(f"Resuming: {len(already_done)} rows already in {DEBATE_CSV.name}, skipping.")

    pending = [r for r in dev_rows if r["row_id"] not in already_done]
    print(f"Dev rows loaded: {len(dev_rows)} | Pending: {len(pending)} | Output: {DEBATE_CSV}")

    os.chdir(RAG_DATA_DIR)
    graph = build_debate_graph()
    processed = len(already_done)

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
            row_dict = {
                "row_id": row["row_id"],
                "ad_number": row["ad_number"],
                "retrieval_quality_flag": result.get("retrieval_quality_flag"),
                "retrieval_failed": result.get("retrieval_failed"),
                "retrieval_excluded": result.get("retrieval_excluded"),
                "judge_failed": result.get("judge_failed"),
                "generator_citation_verified": result.get("generator_citation_verified"),
                "round": result.get("round"),
                "termination_reason": result.get("termination_reason"),
                "ground_truth_answer": row["ground_truth_answer"],
                "final_answer": (
                    result["judge_out"].final_answer if result.get("judge_out") else None
                ),
                "matches_generator": (
                    result["judge_out"].matches_generator if result.get("judge_out") else None
                ),
                "matches_prosecutor_claim": (
                    result["judge_out"].matches_prosecutor_claim
                    if result.get("judge_out")
                    else None
                ),
                "pipeline_crashed": False,
                "error": "",
            }
        except Exception as exc:  # one row's failure must not kill the batch
            row_dict = {
                "row_id": row["row_id"],
                "ad_number": row["ad_number"],
                "retrieval_quality_flag": None,
                "retrieval_failed": None,
                "retrieval_excluded": None,
                "judge_failed": None,
                "generator_citation_verified": None,
                "round": None,
                "termination_reason": "CRASHED",
                "ground_truth_answer": row["ground_truth_answer"],
                "final_answer": None,
                "matches_generator": None,
                "matches_prosecutor_claim": None,
                "pipeline_crashed": True,
                "error": str(exc),
            }

        _append_row(DEBATE_CSV, row_dict)
        processed += 1
        print(
            f"[{processed}/{len(dev_rows)}] row {row['row_id']} -> "
            f"{row_dict['termination_reason']}, final_answer={row_dict['final_answer']!r}"
        )

    print(f"Done. {processed}/{len(dev_rows)} rows written to {DEBATE_CSV}")
    return DEBATE_CSV


def _append_row(csv_path, row_dict):
    """Append one row to the CSV, writing the header only if the file is new."""
    file_exists_and_nonempty = csv_path.exists() and csv_path.stat().st_size > 0
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists_and_nonempty:
            writer.writeheader()
        writer.writerow(row_dict)
        f.flush()


# ---------------------------------------------------------------------------
# Stage 2: Scoring with Numeric Checker V2
# ---------------------------------------------------------------------------
def _normalize_id(value):
    if value is None:
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _safe_text(value):
    if value is None:
        return ""
    return str(value).strip()


def _to_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    try:
        import pandas as pd

        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "y"):
        return True
    if text in ("false", "0", "no", "n", ""):
        return False
    return default


def _score_debate_csv(debate_csv: Path):
    """Score each debate row with Numeric Checker V2 against Gold Standard DEV.

    Output: results/adversarial_rag_v2/adversarial_dev39_evaluated_REPRODUCED.csv
    """
    import pandas as pd

    # Load debate results
    debate = pd.read_csv(debate_csv)
    debate["row_id"] = debate["row_id"].apply(_normalize_id)

    # Skip crashed rows for scoring (they have no final_answer)
    debate = debate[debate["pipeline_crashed"].map(lambda v: str(v).strip().lower()) != "true"]

    # Load Gold Standard DEV
    wb = openpyxl.load_workbook(SHEET, read_only=True, data_only=True)
    sheet_name = "Questions" if "Questions" in wb.sheetnames else wb.sheetnames[0]
    ws = wb[sheet_name]
    all_rows = list(ws.iter_rows(values_only=True))
    header = [str(h).strip() if h is not None else "" for h in all_rows[0]]
    gold = []
    for r in all_rows[1:]:
        rec = {header[i]: v for i, v in enumerate(r) if i < len(header)}
        if str(rec.get("Split", "")).strip().lower() == "dev":
            gold.append(rec)
    gold_df = pd.DataFrame(gold)
    gold_df["ID"] = gold_df["ID"].apply(_normalize_id)
    gold_df = gold_df.set_index("ID")

    # Merge on row_id == ID
    merged = debate.merge(
        gold_df[
            [
                "AD_Number",
                "Trap_Category",
                "Question",
                "Ground_Truth_Answer",
                "Distractor",
            ]
        ],
        left_on="row_id",
        right_index=True,
        how="inner",
        validate="one_to_one",
    )

    print(f"Merged {len(merged)} debate rows with Gold Standard DEV for scoring.")

    results = []
    for _, row in merged.iterrows():
        row_id = row["row_id"]
        final_answer = _safe_text(row["final_answer"])
        ground_truth = _safe_text(row["Ground_Truth_Answer"])
        distractor = _safe_text(row["Distractor"]) or None
        category = _safe_text(row["Trap_Category"])
        question = _safe_text(row["Question"])
        retrieval_excluded = _to_bool(row.get("retrieval_excluded", False))
        judge_failed = _to_bool(row.get("judge_failed", False))

        if not final_answer or final_answer.lower() == "nan":
            evaluation = {
                "status": "incomplete",
                "strict": False,
                "lenient": False,
                "distractor_detected": False,
                "missing": {"answer": ["Réponse absente"]},
                "extra": {},
            }
        else:
            evaluation = evaluate_answer(
                truth=ground_truth,
                answer=final_answer,
                distractor=distractor,
                category=category,
                question=question,
            )

        results.append(
            {
                "row_id": row_id,
                "ad_number": row["ad_number"],
                "category": category,
                "ground_truth": ground_truth,
                "final_answer": final_answer,
                "distractor": _safe_text(row["Distractor"]),
                "question": question,
                "status": evaluation.get("status", "incomplete"),
                "strict": bool(evaluation.get("strict", False)),
                "lenient": bool(evaluation.get("lenient", False)),
                "distractor_detected": bool(evaluation.get("distractor_detected", False)),
                "missing": json.dumps(evaluation.get("missing", {}), ensure_ascii=False),
                "extra": json.dumps(evaluation.get("extra", {}), ensure_ascii=False),
                "retrieval_excluded": retrieval_excluded,
                "judge_failed": judge_failed,
            }
        )

    evaluated = pd.DataFrame(results)

    # Summary (evaluable rows only: not retrieval_excluded and not judge_failed)
    total = len(evaluated)
    excl_ret = evaluated["retrieval_excluded"].map(_to_bool).astype(bool)
    excl_jud = evaluated["judge_failed"].map(_to_bool).astype(bool)
    excl_mask = excl_ret | excl_jud
    evaluable = evaluated[~excl_mask]
    correct = int(evaluable["strict"].astype(bool).sum()) if len(evaluable) else 0

    print("\n===== END-TO-END SCORING SUMMARY =====")
    print(f"Total rows: {total}")
    print(f"Excluded (retrieval_excluded={int(excl_ret.sum())}, "
          f"judge_failed={int(excl_jud.sum())}, union={int(excl_mask.sum())})")
    print(f"Evaluable: {len(evaluable)}")
    print(f"Correct (strict): {correct}/{len(evaluable)} = {correct / len(evaluable):.2%}"
          if len(evaluable) else "Correct (strict): 0/0")
    print("=======================================\n")

    RAG_V2_DIR.mkdir(parents=True, exist_ok=True)
    evaluated.to_csv(EVALUATED_CSV, index=False, encoding="utf-8-sig")
    print(f"Evaluated CSV written: {EVALUATED_CSV}")
    return EVALUATED_CSV


# ---------------------------------------------------------------------------
# Stage 3: Offline evaluation (metrics + McNemar + figures)
# ---------------------------------------------------------------------------
def _run_offline_evaluation(evaluated_csv: Path):
    """Run the offline evaluation pipeline on the scored CSV.

    Requires a baseline CSV for comparison:
      results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv
    (produced by eval/integrate_baseline_v2.py)
    """
    baseline_csv = REPO_ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_evaluated_v2.csv"
    if not baseline_csv.exists():
        print(
            f"\n[SKIP] Offline evaluation skipped: baseline CSV not found at {baseline_csv}.\n"
            "       Produce it first with: uv run --with openpyxl --with pypdf python eval/integrate_baseline_v2.py\n"
        )
        return

    import runpy

    # Run eval/run_evaluation.py as a module so it reads its own required files.
    # It expects the two result CSVs it validates: baseline + adversarial.
    # Our evaluated CSV lives at a different path than run_evaluation's default,
    # so we run its metric/McNemar/figure stages manually on the two CSVs.
    print("\n===== OFFLINE EVALUATION (metrics + McNemar + figures) =====")

    import pandas as pd

    baseline = pd.read_csv(baseline_csv)
    adversarial = pd.read_csv(evaluated_csv)
    baseline["row_id"] = baseline["ID"].apply(_normalize_id) if "ID" in baseline.columns else baseline["row_id"].apply(_normalize_id)
    adversarial["row_id"] = adversarial["row_id"].apply(_normalize_id)

    # ID alignment check
    b_ids = set(baseline["row_id"])
    a_ids = set(adversarial["row_id"])
    if b_ids != a_ids:
        print(
            f"[WARN] ID mismatch between baseline ({len(b_ids)}) and adversarial ({len(a_ids)}): "
            f"missing={sorted(b_ids - a_ids)[:5]}, extra={sorted(a_ids - b_ids)[:5]}"
        )
    else:
        print(f"[OK] IDs aligned: {len(b_ids)} DEV rows common to baseline and adversarial.")

    # Metrics via extract_technical_metrics
    try:
        from eval.extract_technical_metrics import main as extract_main
        extract_main()
        print("[OK] Metrics + Wilson CIs computed.")
    except Exception as e:
        print(f"[WARN] Metrics stage failed: {e}")

    # McNemar + Holm
    try:
        from eval.mcnemar_test import main as mcnemar_main
        mcnemar_main()
        print("[OK] McNemar + Holm-Bonferroni computed.")
    except Exception as e:
        print(f"[WARN] McNemar stage failed: {e}")

    # Figures
    try:
        from eval.create_figures import main as figures_main
        figures_main()
        print("[OK] Figures generated in reports/figures/.")
    except Exception as e:
        print(f"[WARN] Figures stage failed: {e}")

    print("=============================================\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="End-to-end RAG -> FSM debate -> Numeric Checker V2 pipeline (39 DEV rows)."
    )
    parser.add_argument("--limit", type=int, default=None, help="Process only first N dev rows (smoke test).")
    parser.add_argument("--skip-debate", action="store_true", help="Skip Stage 1 (live debate); use existing dev_benchmark CSV.")
    parser.add_argument("--skip-scoring", action="store_true", help="Skip Stage 2 (Numeric Checker V2 scoring).")
    parser.add_argument("--skip-offline", action="store_true", help="Skip Stage 3 (offline metrics/McNemar/figures).")
    parser.add_argument("--debate-csv", type=Path, default=None, help="Path to existing debate CSV (for --skip-debate).")
    args = parser.parse_args()

    dev_rows = _load_dev_rows()
    print(f"Gold Standard DEV rows: {len(dev_rows)} (TEST split excluded — never touched)")

    # Pre-flight: Ollama + Groq key needed only for Stage 1.
    if not args.skip_debate:
        _check_ollama()
        _check_groq()

    # Stage 1: RAG + FSM debate (live models — needs Ollama + GROQ_API_KEY)
    debate_csv = args.debate_csv or DEBATE_CSV
    if not args.skip_debate:
        debate_csv = _run_debate_rows(dev_rows, limit=args.limit)
    else:
        print(f"[SKIP] Stage 1 (debate). Using existing CSV: {debate_csv}")

    # Stage 2: Scoring with Numeric Checker V2 (no model calls)
    evaluated_csv = EVALUATED_CSV
    if not args.skip_scoring:
        if not debate_csv.exists():
            raise FileNotFoundError(f"Debate CSV not found: {debate_csv}. Run Stage 1 first.")
        evaluated_csv = _score_debate_csv(debate_csv)
    else:
        print(f"[SKIP] Stage 2 (scoring). Using existing CSV: {evaluated_csv}")

    # Stage 3: Offline evaluation (no model calls)
    if not args.skip_offline:
        _run_offline_evaluation(evaluated_csv)
    else:
        print("[SKIP] Stage 3 (offline evaluation).")

    print("\n===== END-TO-END PIPELINE COMPLETE =====")
    print(f"  Debate CSV : {debate_csv}")
    print(f"  Evaluated  : {evaluated_csv}")
    print("========================================")


if __name__ == "__main__":
    main()
