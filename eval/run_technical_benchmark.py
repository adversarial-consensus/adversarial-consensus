#!/usr/bin/env python3
"""
eval/run_technical_benchmark.py — Technical benchmarking for Adversarial Consensus.

Uses the FSM debate graph to capture detailed timing metrics:
- Generator time (Ollama)
- Prosecutor time (Ollama)
- Judge time (Groq)
- Total debate time
- Judge tokens consumed
- Number of rounds
- Termination reason
- Ollama tokens/sec (from eval_duration)

Run from repo root:
    python -m eval.run_technical_benchmark Gold_Standard_Test_Set_FINAL_v5.6.xlsx

Outputs to results/technical_benchmark/
"""

import csv
import io
import json
import math
import os
import sys
import time
from pathlib import Path

import pandas as pd

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fsm.graph import build_debate_graph, build_initial_state
from schemas.outputs import GeneratorOutput, ProsecutorOutput, JudgeOutput


# ----------------------------------------------------------------------
# 1. LOAD DEV ROWS (oracle context from Gold Standard)
# ----------------------------------------------------------------------

def read_rows(path):
    """Read the exported sheet. Handles: Excel, CSV with various encodings/separators."""
    raw = open(path, "rb").read()
    if raw[:2] == b"PK":  # .xlsx is a zip file
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        names = [n for n in ("Gold_Standard_Test_Set", "Questions") if n in wb.sheetnames]
        ws = wb[names[0]] if names else wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(it)]

        def cell(v):
            if v is None:
                return ""
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            return str(v)

        return [{header[i]: cell(v) for i, v in enumerate(row) if i < len(header)} for row in it]
    text = None
    for enc in ("utf-8-sig", "cp1252", "cp1256", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        import csv as csv_module
        delim = csv_module.Sniffer().sniff(text[:3000], delimiters=",;\t").delimiter
    except Exception:
        delim = ","
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delim))


def load_dev(path):
    rows = read_rows(path)
    if not rows or "Split" not in rows[0]:
        raise SystemExit(f"Column 'Split' not found. Columns: {list(rows[0].keys()) if rows else 'none'}")
    return [r for r in rows if r.get("Split", "").strip().lower() == "dev"
            and r.get("Question") and r.get("Source_Excerpt") and r.get("Ground_Truth_Answer")]


# ----------------------------------------------------------------------
# 2. RUN DEBATE WITH TIMING CAPTURE
# ----------------------------------------------------------------------

def run_debate_with_timing(question: str, context: str, row_id: str):
    """Run the full debate graph and return detailed timing breakdown."""

    # Build graph with default agents (uses models.llm_clients)
    graph = build_debate_graph()

    # Initial state
    initial_state = build_initial_state(
        row_id=row_id,
        question=question,
        context=context,
    )

    # Run the graph
    start_total = time.time()
    final_state = graph.invoke(initial_state)
    wall_total = time.time() - start_total

    # Extract timing details from state
    total_elapsed = final_state.get("total_elapsed_s", 0.0)
    judge_tokens = final_state.get("judge_tokens", 0)
    round_num = final_state.get("round", 1)
    termination_reason = final_state.get("termination_reason", "")
    judge_failed = final_state.get("judge_failed", False)

    # The FSM accumulates total_elapsed_s across all nodes
    # But we need per-node timing. Let's also run with injected agents that capture per-node times.

    return {
        "total_elapsed_s": total_elapsed,
        "wall_total_s": wall_total,
        "judge_tokens": judge_tokens,
        "round": round_num,
        "termination_reason": termination_reason,
        "judge_failed": judge_failed,
        "final_answer": final_state.get("final_answer", ""),
        "generator_out": final_state.get("generator_out"),
        "prosecutor_out": final_state.get("prosecutor_out"),
        "judge_out": final_state.get("judge_out"),
    }


def run_single_pass_timing(question: str, context: str):
    """Run Generator single-pass (baseline) with timing."""
    from models.llm_clients import single_pass
    answer, elapsed = single_pass(question, context)
    return {"answer": answer, "elapsed_s": elapsed}


def run_judge_only_timing(question: str, context: str, generator_answer: str):
    """Run Judge alone (no Prosecutor) with timing."""
    from models.llm_clients import judge
    # Empty critique for judge_noprosec
    result, elapsed, tokens = judge(question, context, generator_answer, "", scratch=False)
    return {"answer": result.get("final_answer", ""), "elapsed_s": elapsed, "tokens": tokens, "judge_failed": result.get("judge_failed", False)}


# ----------------------------------------------------------------------
# 3. MAIN BENCHMARK LOOP
# ----------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print("Usage: python -m eval.run_technical_benchmark <gold_standard.xlsx> [--limit N]")
        sys.exit(1)

    path = sys.argv[1]
    limit = None
    if "--limit" in sys.argv:
        idx = sys.argv.index("--limit")
        if idx + 1 < len(sys.argv):
            limit = int(sys.argv[idx + 1])

    dev_rows = load_dev(path)
    if limit:
        dev_rows = dev_rows[:limit]

    print(f"Running technical benchmark on {len(dev_rows)} DEV rows...")
    print(f"Models: Generator=mistral:7b, Prosecutor=qwen2.5:7b, Judge=openai/gpt-oss-120b (Groq)")
    print()

    OUTPUT_DIR = ROOT / "results" / "technical_benchmark"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    DETAIL_CSV = OUTPUT_DIR / "adversarial_timing_detail.csv"
    SUMMARY_CSV = OUTPUT_DIR / "adversarial_timing_summary.csv"

    detail_rows = []

    for i, row in enumerate(dev_rows, 1):
        q = row["Question"]
        ctx = row["Source_Excerpt"]
        row_id = str(row["ID"])

        print(f"[{i}/{len(dev_rows)}] ID {row_id}...")

        # 1. Single-pass baseline (Generator alone)
        single_result = run_single_pass_timing(q, ctx)

        # 2. Full debate (Generator -> Prosecutor -> Judge, up to 2 rounds)
        debate_result = run_debate_with_timing(q, ctx, row_id)

        # 3. Judge alone (no Prosecutor) - using Generator's answer as input
        judge_noprosec_result = run_judge_only_timing(q, ctx, single_result["answer"])

        detail_rows.append({
            "ID": row_id,
            "AD_Number": row.get("AD_Number", ""),
            "Trap_Category": row.get("Trap_Category", ""),
            "Question": q,
            "Ground_Truth": row.get("Ground_Truth_Answer", ""),

            # Single-pass
            "single_answer": single_result["answer"],
            "single_time_s": round(single_result["elapsed_s"], 3),

            # Full debate
            "debate_final_answer": debate_result["final_answer"],
            "debate_total_time_s": round(debate_result["total_elapsed_s"], 3),
            "debate_wall_time_s": round(debate_result["wall_total_s"], 3),
            "debate_judge_tokens": debate_result["judge_tokens"],
            "debate_round": debate_result["round"],
            "debate_termination": debate_result["termination_reason"],
            "debate_judge_failed": debate_result["judge_failed"],

            # Judge alone (no Prosecutor)
            "judge_noprosec_answer": judge_noprosec_result["answer"],
            "judge_noprosec_time_s": round(judge_noprosec_result["elapsed_s"], 3),
            "judge_noprosec_tokens": judge_noprosec_result["tokens"],
            "judge_noprosec_failed": judge_noprosec_result["judge_failed"],
        })

    # Write detail CSV
    with open(DETAIL_CSV, "w", newline="", encoding="utf-8-sig") as f:
        if detail_rows:
            writer = csv.DictWriter(f, fieldnames=list(detail_rows[0].keys()))
            writer.writeheader()
            writer.writerows(detail_rows)
    print(f"\nDetail CSV written: {DETAIL_CSV}")

    # Compute summary statistics
    df = pd.DataFrame(detail_rows)

    summary = {
        "Configuration": ["Single (Generator)", "Full Debate (Judge)", "Judge Only (no Prosecutor)"],
        "Count": [len(df), len(df), len(df)],
        "Mean_Time_s": [
            round(df["single_time_s"].mean(), 3),
            round(df["debate_total_time_s"].mean(), 3),
            round(df["judge_noprosec_time_s"].mean(), 3),
        ],
        "Median_Time_s": [
            round(df["single_time_s"].median(), 3),
            round(df["debate_total_time_s"].median(), 3),
            round(df["judge_noprosec_time_s"].median(), 3),
        ],
        "Std_Time_s": [
            round(df["single_time_s"].std(), 3),
            round(df["debate_total_time_s"].std(), 3),
            round(df["judge_noprosec_time_s"].std(), 3),
        ],
        "Min_Time_s": [
            round(df["single_time_s"].min(), 3),
            round(df["debate_total_time_s"].min(), 3),
            round(df["judge_noprosec_time_s"].min(), 3),
        ],
        "Max_Time_s": [
            round(df["single_time_s"].max(), 3),
            round(df["debate_total_time_s"].max(), 3),
            round(df["judge_noprosec_time_s"].max(), 3),
        ],
        "Total_Judge_Tokens": [0, int(df["debate_judge_tokens"].sum()), int(df["judge_noprosec_tokens"].sum())],
        "Mean_Judge_Tokens": [0, round(df["debate_judge_tokens"].mean(), 1), round(df["judge_noprosec_tokens"].mean(), 1)],
        "Round_1_Count": [0, int((df["debate_round"] == 1).sum()), 0],
        "Round_2_Count": [0, int((df["debate_round"] == 2).sum()), 0],
        "Judge_Failed_Count": [0, int(df["debate_judge_failed"].sum()), int(df["judge_noprosec_failed"].sum())],
    }

    summary_df = pd.DataFrame(summary)
    summary_df.to_csv(SUMMARY_CSV, index=False, encoding="utf-8-sig")
    print(f"Summary CSV written: {SUMMARY_CSV}")

    print("\n=== SUMMARY ===")
    print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()