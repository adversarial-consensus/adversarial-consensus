#!/usr/bin/env python3
"""
eval/extract_technical_metrics.py — Extract and consolidate available technical metrics
from existing result files. Does NOT re-run any experiments.
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# ----------------------------------------------------------------------
# File paths
# ----------------------------------------------------------------------
BASELINE_V2_DETAIL = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_evaluated_v2.csv"
BASELINE_V2_METRICS = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_metrics_v2.csv"
BASELINE_V1_METRICS = ROOT / "results" / "baseline_integration" / "baseline_dev39_metrics.csv"
ADVERSARIAL_V2_DETAIL = ROOT / "results" / "adversarial_numeric_v2" / "adversarial_dev39_evaluated.csv"
ADVERSARIAL_V2_METRICS = ROOT / "results" / "adversarial_numeric_v2" / "adversarial_dev39_metrics.csv"
ADVERSARIAL_ORIGINAL = ROOT / "results" / "dev_results_ablation39.csv"
BENCH_RESULTS_SINGLE = ROOT / "models" / "bench_results" / "bench_single.csv"
BENCH_RESULTS_PAIR = ROOT / "models" / "bench_results" / "bench_pair.csv"
BENCH_RESULTS_QUANT = ROOT / "models" / "bench_results" / "bench_quantization.csv"
OLD_BENCH_RESULTS = ROOT / "models" / "bench_results.csv"

OUTPUT_DIR = ROOT / "results" / "technical_benchmark"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_csv(path):
    """Safely load CSV, return empty DataFrame if not found."""
    if path.exists():
        try:
            return pd.read_csv(path, on_bad_lines='skip')
        except Exception as e:
            print(f"Warning: Could not load {path}: {e}")
            return pd.DataFrame()
    return pd.DataFrame()


def extract_baseline_metrics():
    """Extract timing metrics from Baseline V2 (RAG + Mistral 7B)."""
    df = load_csv(BASELINE_V2_DETAIL)
    if df.empty:
        return None

    # Check for timing columns
    timing_cols = ["Retrieval_Time_s", "Generation_Time_s", "Total_Time_s"]
    available = [c for c in timing_cols if c in df.columns]

    if not available:
        return None

    metrics = {
        "Configuration": "Baseline V2 (Mistral 7B + RAG)",
        "N_Questions": len(df),
        "Retrieval_Time_s_Mean": round(df["Retrieval_Time_s"].mean(), 3) if "Retrieval_Time_s" in df.columns else None,
        "Retrieval_Time_s_Median": round(df["Retrieval_Time_s"].median(), 3) if "Retrieval_Time_s" in df.columns else None,
        "Generation_Time_s_Mean": round(df["Generation_Time_s"].mean(), 3) if "Generation_Time_s" in df.columns else None,
        "Generation_Time_s_Median": round(df["Generation_Time_s"].median(), 3) if "Generation_Time_s" in df.columns else None,
        "Total_Time_s_Mean": round(df["Total_Time_s"].mean(), 3) if "Total_Time_s" in df.columns else None,
        "Total_Time_s_Median": round(df["Total_Time_s"].median(), 3) if "Total_Time_s" in df.columns else None,
        "Context_Chars_Mean": round(df["Context_Characters"].mean(), 0) if "Context_Characters" in df.columns else None,
        "Retrieved_Passages_Mean": round(df["Retrieved_Passages"].mean(), 1) if "Retrieved_Passages" in df.columns else None,
    }

    # By category
    cat_metrics = []
    for cat in ["Unit_Confusion", "Multi_Model", "Supersession"]:
        cat_df = df[df["Trap_Category"] == cat]
        if not cat_df.empty:
            cat_metrics.append({
                "Configuration": "Baseline V2",
                "Category": cat,
                "N": len(cat_df),
                "Retrieval_Time_s_Mean": round(cat_df["Retrieval_Time_s"].mean(), 3),
                "Generation_Time_s_Mean": round(cat_df["Generation_Time_s"].mean(), 3),
                "Total_Time_s_Mean": round(cat_df["Total_Time_s"].mean(), 3),
            })

    return metrics, cat_metrics


def extract_adversarial_metrics():
    """Extract timing metrics from Adversarial results (if available)."""
    df = load_csv(ADVERSARIAL_V2_DETAIL)
    if df.empty:
        return None

    # Check if timing columns exist in adversarial results
    timing_cols = [c for c in df.columns if "time" in c.lower() or "token" in c.lower() or "round" in c.lower()]

    # The current adversarial results don't have timing - they only have answers and evaluation
    # But we can note what IS available
    available_cols = list(df.columns)

    return {
        "Configuration": "Adversarial (Oracle Context)",
        "N_Questions": len(df),
        "Available_Columns": available_cols,
        "Has_Timing": any("time" in c.lower() for c in available_cols),
        "Has_Tokens": any("token" in c.lower() for c in available_cols),
        "Has_Rounds": any("round" in c.lower() for c in available_cols),
    }


def extract_bench_metrics():
    """Extract metrics from local model benchmarks."""
    results = {}

    # New format (separate files)
    for name, path in [("single", BENCH_RESULTS_SINGLE), ("pair", BENCH_RESULTS_PAIR), ("quant", BENCH_RESULTS_QUANT)]:
        df = load_csv(path)
        if not df.empty:
            results[name] = {
                "rows": len(df),
                "columns": list(df.columns),
                "models": df["model"].unique().tolist() if "model" in df.columns else [],
            }

    # Old format
    df_old = load_csv(OLD_BENCH_RESULTS)
    if not df_old.empty:
        results["old_format"] = {
            "rows": len(df_old),
            "columns": list(df_old.columns),
        }

    return results


def create_availability_report():
    """Create a comprehensive report of available vs missing metrics."""
    baseline = extract_baseline_metrics()
    adversarial = extract_adversarial_metrics()
    bench = extract_bench_metrics()

    report_lines = [
        "# Technical Benchmarking — Metrics Availability Report",
        "",
        "Generated from existing result files (no experiments re-run).",
        "",
        "## 1. Baseline V2 (Single-Pass RAG + Mistral 7B)",
        "",
    ]

    if baseline:
        metrics, cat_metrics = baseline
        report_lines.append("| Metric | Value |")
        report_lines.append("|--------|-------|")
        for k, v in metrics.items():
            if k not in ["Configuration"]:
                report_lines.append(f"| {k} | {v} |")
        report_lines.append("")

        if cat_metrics:
            report_lines.append("### By Category")
            report_lines.append("")
            cat_df = pd.DataFrame(cat_metrics)
            report_lines.append(cat_df.to_string(index=False))
            report_lines.append("")

        report_lines.append("**STATUS: FULLY INSTRUMENTED** — Retrieval, Generation, and Total times available for all 39 DEV questions.")
    else:
        report_lines.append("**No timing data found.**")
    report_lines.append("")

    report_lines.append("## 2. Adversarial Consensus (Oracle Context)")
    report_lines.append("")

    if adversarial:
        report_lines.append(f"- Questions: {adversarial['N_Questions']}")
        report_lines.append(f"- Has Timing: {adversarial['Has_Timing']}")
        report_lines.append(f"- Has Tokens: {adversarial['Has_Tokens']}")
        report_lines.append(f"- Has Rounds: {adversarial['Has_Rounds']}")
        report_lines.append(f"- Available Columns: {', '.join(adversarial['Available_Columns'])}")
        report_lines.append("")
        report_lines.append("**STATUS: NOT INSTRUMENTED** — The original pilot runs (`scripts/pilot/run_dev.py`) returned timing")
        report_lines.append("from `models.llm_clients` functions but did NOT save them to CSV.")
        report_lines.append("The FSM graph (`fsm/graph.py`) tracks `total_elapsed_s` and `judge_tokens` in state")
        report_lines.append("but no script exports these to results.")
    report_lines.append("")

    report_lines.append("## 3. Local Model Benchmarks (Ollama)")
    report_lines.append("")

    for name, info in bench.items():
        report_lines.append(f"### {name.upper()} format")
        report_lines.append(f"- Rows: {info['rows']}")
        report_lines.append(f"- Columns: {', '.join(info['columns'])}")
        if "models" in info:
            report_lines.append(f"- Models: {', '.join(info['models'])}")
        report_lines.append("")

    report_lines.append("## 4. Comparison: What We Can vs Cannot Compare")
    report_lines.append("")
    report_lines.append("| Aspect | Baseline V2 | Adversarial (Current) | Adversarial (Future with FSM) |")
    report_lines.append("|--------|-------------|----------------------|-------------------------------|")
    report_lines.append("| Retrieval Time | [YES] Yes | [NO] N/A (oracle context) | [NO] N/A (oracle context) |")
    report_lines.append("| Generation Time (Generator) | [YES] Yes | [NO] Lost | [YES] Via FSM `total_elapsed_s` breakdown |")
    report_lines.append("| Prosecutor Time | [NO] N/A | [NO] Lost | [YES] Via FSM |")
    report_lines.append("| Judge Time (Groq) | [NO] N/A | [NO] Lost | [YES] Via FSM |")
    report_lines.append("| Total Debate Time | [NO] N/A | [NO] Lost | [YES] `total_elapsed_s` |")
    report_lines.append("| Judge Tokens (Groq) | [NO] N/A | [NO] Lost | [YES] `judge_tokens` |")
    report_lines.append("| Rounds | [NO] N/A | [NO] Lost | [YES] `round` (1 or 2) |")
    report_lines.append("| Termination Reason | [NO] N/A | [NO] Lost | [YES] `termination_reason` |")
    report_lines.append("| Ollama Tokens/sec | [NO] No | [NO] No | [NO] Need to capture `eval_duration` |")
    report_lines.append("| VRAM Usage | [NO] No | [NO] No | [NO] Need `models/bench.py` |")
    report_lines.append("| System RAM/CPU | [NO] No | [NO] No | [NO] Optional via `psutil` |")
    report_lines.append("")

    report_lines.append("## 5. Key Experimental Limitation")
    report_lines.append("")
    report_lines.append("> **IMPORTANT**: The Baseline uses RAG retrieval (ChromaDB, ~0.23s retrieval + ~1.4s generation)")
    report_lines.append("> while the Adversarial results use **oracle context** (Source_Excerpt from Gold Standard, no retrieval).")
    report_lines.append("> This means timing and accuracy comparisons between Baseline and Adversarial")
    report_lines.append("> **do not isolate the architecture effect** — they confound architecture + context quality.")
    report_lines.append("")

    report_lines.append("## 6. Recommended Next Steps")
    report_lines.append("")
    report_lines.append("1. **Run Adversarial with FSM graph** — Use `eval/run_technical_benchmark.py` to capture full timing")
    report_lines.append("2. **Run Baseline with real retrieval** — Already done, metrics in `baseline_integration_v2/`")
    report_lines.append("3. **Run Adversarial with RAG context** — Required for fair architecture comparison")
    report_lines.append("4. **Run local model benchmarks** — Use improved `models/bench.py` with `quant` mode for Q4_K_M vs Q8_0")
    report_lines.append("5. **Add system monitoring** — Install `psutil` for RAM/CPU tracking during benchmarks")

    return "\n".join(report_lines)


def create_comparison_csv():
    """Create a comparison CSV with available metrics."""
    baseline_metrics = load_csv(BASELINE_V2_METRICS)
    adversarial_metrics = load_csv(ADVERSARIAL_V2_METRICS)

    # Create comparison at category level (accuracy only, since timing not comparable)
    if not baseline_metrics.empty and not adversarial_metrics.empty:
        # Merge on Group (category)
        comparison = baseline_metrics[["Group", "Total", "Correct", "Accuracy", "Wilson_95_Lower", "Wilson_95_Upper"]].copy()
        comparison = comparison.rename(columns={
            "Correct": "Baseline_V2_Correct",
            "Accuracy": "Baseline_V2_Accuracy",
            "Wilson_95_Lower": "Baseline_V2_Wilson_Lower",
            "Wilson_95_Upper": "Baseline_V2_Wilson_Upper",
        })

        # Add adversarial metrics
        adv_pivot = adversarial_metrics.pivot_table(
            index="Group",
            columns="Configuration",
            values=["Correct", "Accuracy", "Wilson_95_Lower", "Wilson_95_Upper"]
        )
        adv_pivot.columns = [f"Adv_{col[1]}_{col[0]}" for col in adv_pivot.columns]
        adv_pivot = adv_pivot.reset_index()

        comparison = comparison.merge(adv_pivot, on="Group", how="outer")

        output_path = OUTPUT_DIR / "baseline_vs_adversarial_accuracy_comparison.csv"
        comparison.to_csv(output_path, index=False, encoding="utf-8-sig")
        print(f"Accuracy comparison saved: {output_path}")
        return comparison

    return None


def main():
    print("=" * 60)
    print("EXTRACTING TECHNICAL METRICS FROM EXISTING RESULTS")
    print("=" * 60)

    # Create availability report
    report = create_availability_report()
    report_path = OUTPUT_DIR / "metrics_availability_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nAvailability report saved: {report_path}")

    # Create accuracy comparison
    comparison = create_comparison_csv()
    if comparison is not None:
        print("\nAccuracy Comparison:")
        print(comparison.to_string(index=False))

    # Print summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(report)


if __name__ == "__main__":
    main()