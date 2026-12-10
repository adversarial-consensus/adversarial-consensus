"""Standalone recompute: read a dev_benchmark CSV, call aggregate_debate_results,
print the corrected report plus a retrieval_quality_flag value-count breakdown.

Usage:
    python scripts/recompute_aggregate.py [results/dev_benchmark_YYYY-MM-DD.csv]

Defaults to results/dev_benchmark_2026-12-10.csv if no argument is given.

Does NOT run the live debate graph — it only reads an existing output CSV and
re-aggregates it. Useful after a step5_dev_benchmark.py run completes (or after
fixing an aggregation bug) without re-running the 39-row pipeline.
"""
import csv
import os
import sys
from collections import Counter

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from fsm.aggregate import aggregate_debate_results  # noqa: E402
from scripts.step5_dev_benchmark import _read_all_rows  # noqa: E402


def main():
    csv_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.path.join(REPO_ROOT, "results", "dev_benchmark_2026-12-10.csv")
    )

    if not os.path.exists(csv_path):
        print(f"CSV not found: {csv_path}")
        print("Run scripts/step5_dev_benchmark.py first to generate it.")
        sys.exit(1)

    all_rows = _read_all_rows(csv_path)
    report = aggregate_debate_results(all_rows)

    print("===== aggregate_debate_results report =====")
    for key, value in report.items():
        print(f"  {key}: {value}")
    print("=============================================")

    # Quality flag breakdown from raw CSV rows (all columns preserved).
    flag_counts = Counter()
    total_rows = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_rows += 1
            flag = row.get("retrieval_quality_flag") or "None"
            flag_counts[flag] += 1

    print(f"\nretrieval_quality_flag breakdown ({total_rows} rows in CSV):")
    for flag, count in flag_counts.most_common():
        print(f"  {flag}: {count}")

    # ------------------------------------------------------------------ #
    # no_signal rows: how many still passed generator citation verification?
    # ------------------------------------------------------------------ #
    no_signal = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("retrieval_quality_flag") == "no_signal":
                no_signal.append(row)

    true_rows = [
        int(r["row_id"])
        for r in no_signal
        if str(r.get("generator_citation_verified", "False")).strip().lower() == "true"
    ]
    false_count = len(no_signal) - len(true_rows)

    print(f"\nno_signal x generator_citation_verified ({len(no_signal)} rows):")
    print(f"  generator_citation_verified=True  : {len(true_rows)}  row_ids={sorted(true_rows)}")
    print(f"  generator_citation_verified=False : {false_count}")


if __name__ == "__main__":
    main()
