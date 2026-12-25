"""eval/evaluate_real_retrieval.py — Reproducible Real Retrieval benchmark evaluation.

Uses Numeric Checker V2 (eval/numeric_checker_v2.py) to evaluate the 39 answers of the FSM
Real Retrieval benchmark (results/dev_benchmark_2026-12-10.csv) against the Gold Standard DEV.

Does not modify existing files. Generates a new results file.
"""

import json
import sys
from pathlib import Path

import pandas as pd

# Add project root to Python path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.numeric_checker_v2 import evaluate_answer


# Configuration

BENCHMARK_CSV = ROOT / "results" / "dev_benchmark_2026-12-10.csv"
GOLD_STANDARD_XLSX = ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
OUTPUT_DIR = ROOT / "results" / "adversarial_rag_v2"
OUTPUT_CSV = OUTPUT_DIR / "adversarial_dev39_evaluated_REPRODUCED.csv"


# --------------------------------------------------
# 2. UTILITAIRES
# --------------------------------------------------

def normalize_id(value) -> str:
    """Normalize IDs to compare benchmark with Gold Standard."""
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def safe_text(value) -> str:
    """Convert a cell to text without producing 'nan'."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def to_bool(value, default: bool = False) -> bool:
    """Convert a flag value to a reliable bool.

    CSV stores booleans as strings ('True'/'False'); plain bool('False') would be True, so this
    normalizes explicitly. Missing values (NaN/None/'') fall back to the default (not excluded).
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    try:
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


def load_benchmark() -> pd.DataFrame:
    """Load the Real Retrieval benchmark (39 rows)."""
    if not BENCHMARK_CSV.exists():
        raise FileNotFoundError(f"Benchmark introuvable : {BENCHMARK_CSV}")

    df = pd.read_csv(BENCHMARK_CSV)
    if df.empty:
        raise ValueError("Le benchmark ne contient aucune ligne.")

    if "row_id" not in df.columns:
        raise ValueError("La colonne 'row_id' est absente du benchmark.")

    if "final_answer" not in df.columns:
        raise ValueError("La colonne 'final_answer' est absente du benchmark.")

    df["row_id"] = df["row_id"].apply(normalize_id)

    if (df["row_id"] == "").any():
        raise ValueError("Le benchmark contient un row_id vide.")

    if df["row_id"].duplicated().any():
        dup = df.loc[df["row_id"].duplicated(keep=False), "row_id"].tolist()
        raise ValueError(f"row_id en double dans le benchmark : {dup}")

    print(f"Benchmark chargé : {len(df)} lignes")
    print(f"  IDs : {sorted(df['row_id'].tolist())}")
    return df


def load_gold_standard_dev() -> pd.DataFrame:
    """Load the Gold Standard DEV (39 rows)."""
    if not GOLD_STANDARD_XLSX.exists():
        raise FileNotFoundError(f"Gold Standard introuvable : {GOLD_STANDARD_XLSX}")

    # Read the Excel file
    import openpyxl
    wb = openpyxl.load_workbook(GOLD_STANDARD_XLSX, read_only=True, data_only=True)

    # Find the right sheet
    sheet_name = None
    for name in ("Questions", "Gold_Standard_Test_Set"):
        if name in wb.sheetnames:
            sheet_name = name
            break
    if sheet_name is None:
        sheet_name = wb.sheetnames[0]

    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))

    if not rows:
        raise ValueError("Feuille Excel vide.")

    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    data = [{header[i]: v for i, v in enumerate(row) if i < len(header)} for row in rows[1:]]

    df = pd.DataFrame(data)

    if "Split" not in df.columns:
        raise ValueError("La colonne 'Split' est absente du Gold Standard.")

    # Filter DEV
    df["Split_norm"] = df["Split"].astype(str).str.strip().str.lower()
    gold_dev = df[df["Split_norm"] == "dev"].copy()

    if gold_dev.empty:
        raise ValueError("Aucune question DEV trouvée dans le Gold Standard.")

    # Normalize ID
    gold_dev["ID"] = gold_dev["ID"].apply(normalize_id)

    if (gold_dev["ID"] == "").any():
        raise ValueError("Le Gold Standard DEV contient un ID vide.")

    if gold_dev["ID"].duplicated().any():
        dup = gold_dev.loc[gold_dev["ID"].duplicated(keep=False), "ID"].tolist()
        raise ValueError(f"IDs en double dans Gold Standard DEV : {dup}")

    # Required columns
    required = ["ID", "AD_Number", "Trap_Category", "Question", "Ground_Truth_Answer", "Distractor"]
    missing = [c for c in required if c not in gold_dev.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans Gold Standard DEV : {missing}")

    print(f"Gold Standard DEV chargé : {len(gold_dev)} lignes")
    print(f"  IDs : {sorted(gold_dev['ID'].tolist())}")
    print(f"  Catégories : {gold_dev['Trap_Category'].value_counts().to_dict()}")

    return gold_dev[required]


def verify_alignment(benchmark: pd.DataFrame, gold_dev: pd.DataFrame) -> pd.DataFrame:
    """Verify and merge benchmark with Gold Standard on ID."""
    bench_ids = set(benchmark["row_id"])
    gold_ids = set(gold_dev["ID"])

    if bench_ids != gold_ids:
        missing_in_bench = sorted(gold_ids - bench_ids)
        extra_in_bench = sorted(bench_ids - gold_ids)
        raise ValueError(
            f"Incohérence IDs : "
            f"manquants dans benchmark = {missing_in_bench}, "
            f"supplémentaires dans benchmark = {extra_in_bench}. "
            f"Attendu exactement 39 IDs DEV communs."
        )

    # Merge
    merged = benchmark.merge(gold_dev, left_on="row_id", right_on="ID", how="inner", validate="one_to_one")

    # Check ground_truth_answer vs Ground_Truth_Answer
    gt_bench = merged["ground_truth_answer"].astype(str).str.strip()
    gt_gold = merged["Ground_Truth_Answer"].astype(str).str.strip()
    mismatches = merged[gt_bench != gt_gold]

    if not mismatches.empty:
        print(f"WARNING: {len(mismatches)} mismatch(es) ground_truth_answer vs Ground_Truth_Answer :")
        for _, r in mismatches.iterrows():
            print(f"  ID {r['row_id']}: benchmark='{r['ground_truth_answer']}' vs gold='{r['Ground_Truth_Answer']}'")
    else:
        print("OK: ground_truth_answer correspond à Ground_Truth_Answer pour les 39 questions")

    print(f"OK: Fusion validée : {len(merged)} lignes alignées")
    return merged


def evaluate_merged(merged: pd.DataFrame) -> pd.DataFrame:
    """Evaluate each row with Numeric Checker V2.

    Keep the benchmark exclusion flags (retrieval_excluded, judge_failed) as reliable booleans
    (cf. to_bool). They feed the denominator exclusion in print_summary, same logic as
    fsm/aggregate.py: a row is evaluable only if retrieval_excluded == False and judge_failed == False.
    """
    results = []

    for _, row in merged.iterrows():
        row_id = row["row_id"]
        ad_number = row.get("ad_number", "")
        final_answer = safe_text(row["final_answer"])
        ground_truth = safe_text(row["Ground_Truth_Answer"])
        distractor = safe_text(row["Distractor"]) if safe_text(row["Distractor"]) else None
        category = safe_text(row["Trap_Category"])
        question = safe_text(row["Question"])
        retrieval_excluded = to_bool(row.get("retrieval_excluded", False))
        judge_failed = to_bool(row.get("judge_failed", False))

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

        results.append({
            "row_id": row_id,
            "ad_number": ad_number,
            "category": category,
            "ground_truth": ground_truth,
            "final_answer": final_answer,
            "distractor": safe_text(row["Distractor"]),
            "question": question,
            "status": evaluation.get("status", "incomplete"),
            "strict": bool(evaluation.get("strict", False)),
            "lenient": bool(evaluation.get("lenient", False)),
            "distractor_detected": bool(evaluation.get("distractor_detected", False)),
            "missing": evaluation.get("missing", {}),
            "extra": evaluation.get("extra", {}),
            "retrieval_excluded": retrieval_excluded,
            "judge_failed": judge_failed,
        })

    return pd.DataFrame(results)


def summarize_results(df: pd.DataFrame) -> dict:
    """Compute stats on evaluable rows only.

    A row is evaluable if retrieval_excluded == False and judge_failed == False
    (same logic as fsm/aggregate.py). Excluded rows leave the denominator; exclusions are
    counted separately per reason (a row with both flags True is excluded from the
    denominator only once).
    """
    total = len(df)

    excluded_retrieval = (
        df["retrieval_excluded"].map(to_bool).astype(bool)
        if "retrieval_excluded" in df.columns
        else pd.Series(False, index=df.index)
    )
    excluded_judge = (
        df["judge_failed"].map(to_bool).astype(bool)
        if "judge_failed" in df.columns
        else pd.Series(False, index=df.index)
    )
    excluded_mask = excluded_retrieval | excluded_judge
    evaluable_df = df[~excluded_mask]

    evaluable = len(evaluable_df)
    correct = int(evaluable_df["strict"].astype(bool).sum()) if evaluable else 0
    incomplete = int((evaluable_df["status"] == "incomplete").sum())
    incorrect = int((evaluable_df["status"] == "incorrect").sum())

    by_category = {}
    for cat in ["Unit_Confusion", "Multi_Model", "Supersession"]:
        sub = evaluable_df[evaluable_df["category"] == cat]
        if not sub.empty:
            c = int(sub["strict"].astype(bool).sum())
            t = len(sub)
            by_category[cat] = {"correct": c, "total": t, "accuracy": (c / t) if t else 0.0}

    return {
        "total": total,
        "evaluable": evaluable,
        "excluded_retrieval": int(excluded_retrieval.sum()),
        "excluded_judge": int(excluded_judge.sum()),
        "excluded_total": int(excluded_mask.sum()),
        "correct": correct,
        "incomplete": incomplete,
        "incorrect": incorrect,
        "accuracy": (correct / evaluable) if evaluable else 0.0,
        "by_category": by_category,
    }


def print_summary(df: pd.DataFrame):
    """Display the results summary (evaluable rows only)."""
    s = summarize_results(df)

    print("\n" + "=" * 60)
    print("RESULTATS EVALUATION REAL RETRIEVAL (Numeric Checker V2)")
    print("=" * 60)
    print(f"Total questions : {s['total']}")
    print(f"Questions évaluables : {s['evaluable']} "
          f"(exclues : retrieval_excluded={s['excluded_retrieval']}, "
          f"judge_failed={s['excluded_judge']}, "
          f"au moins un motif={s['excluded_total']})")
    print(f"Correctes (strict) : {s['correct']}/{s['evaluable']} ({s['accuracy']:.2%})")
    print(f"Incomplètes : {s['incomplete']}")
    print(f"Incorrectes : {s['incorrect']}")

    print("\nPar catégorie :")
    for cat, stats in s["by_category"].items():
        print(f"  {cat}: {stats['correct']}/{stats['total']} = {stats['accuracy']:.2%}")


def compare_with_existing(new_df: pd.DataFrame, existing_path: Path):
    """Compare the new result with the previous file."""
    if not existing_path.exists():
        print(f"\nAncien fichier introuvable : {existing_path}")
        return

    old_df = pd.read_csv(existing_path)
    old_df["row_id"] = old_df["row_id"].apply(normalize_id)
    new_df["row_id"] = new_df["row_id"].apply(normalize_id)

    # Aligner sur row_id
    merged = old_df.merge(new_df, on="row_id", how="outer", suffixes=("_old", "_new"), indicator=True)

    print(f"\nComparaison avec {existing_path.name} :")
    print(f"  Ancien : {len(old_df)} lignes")
    print(f"  Nouveau : {len(new_df)} lignes")
    print(f"  Communs (both) : {int((merged['_merge'] == 'both').sum())}")
    print(f"  Seulement ancien : {int((merged['_merge'] == 'left_only').sum())}")
    print(f"  Seulement nouveau : {int((merged['_merge'] == 'right_only').sum())}")

    # Comparer colonnes clés sur les lignes communes
    both = merged[merged["_merge"] == "both"]
    if not both.empty:
        cols_to_compare = ["final_answer", "ground_truth", "category", "status", "strict", "lenient", "distractor_detected"]
        for col in cols_to_compare:
            col_old = f"{col}_old"
            col_new = f"{col}_new"
            if col_old in both.columns and col_new in both.columns:
                if col in ["missing", "extra"]:
                    # Comparaison JSON
                    mismatches = 0
                    for _, r in both.iterrows():
                        try:
                            v_old = json.loads(r[col_old]) if isinstance(r[col_old], str) else r[col_old]
                            v_new = json.loads(r[col_new]) if isinstance(r[col_new], str) else r[col_new]
                            if v_old != v_new:
                                mismatches += 1
                        except Exception:
                            if str(r[col_old]) != str(r[col_new]):
                                mismatches += 1
                else:
                    mismatches = int((both[col_old] != both[col_new]).sum())

                if mismatches > 0:
                    print(f"  WARNING: {col}: {mismatches} difference(s)")
                    diff_rows = both[both[col_old] != both[col_new]]
                    for _, r in diff_rows.head(5).iterrows():
                        print(f"    ID {r['row_id']}: old='{r[col_old]}' vs new='{r[col_new]}'")
                else:
                    print(f"  OK: {col}: identiques")


# Main pipeline

def main():
    print("=" * 60)
    print("ÉVALUATION REPRODUCTIBLE REAL RETRIEVAL — ADVERSARIAL RAG V2")
    print("=" * 60)

    # 1. Load benchmark
    benchmark = load_benchmark()

    # 2. Load Gold Standard DEV
    gold_dev = load_gold_standard_dev()

    # 3. Verify alignment and merge
    merged = verify_alignment(benchmark, gold_dev)

    # 4. Evaluate with Numeric Checker V2
    print("\nÉvaluation des 39 réponses avec Numeric Checker V2...")
    evaluated = evaluate_merged(merged)

    # 5. Display summary
    print_summary(evaluated)

    # 6. Save new file (do not overwrite existing)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    evaluated.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\nOK: Nouveau fichier généré : {OUTPUT_CSV}")

    # 7. Compare with existing
    existing_file = ROOT / "results" / "adversarial_rag_v2" / "adversarial_dev39_evaluated.csv"
    compare_with_existing(evaluated, existing_file)

    print("\n" + "=" * 60)
    print("ÉVALUATION TERMINÉE")
    print("=" * 60)

    return evaluated


if __name__ == "__main__":
    main()