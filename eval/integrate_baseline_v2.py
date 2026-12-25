"""eval/integrate_baseline_v2.py — Baseline Single-Pass + Auto-Grader V2 integration.

Uses numeric_checker_v2.py (targeted fixes for IDs 100, 24, 64, 10).
Compares V1 vs V2 on the 39 DEV questions.
Modifies no existing file. Uses only the 39 DEV questions.
The 21 TEST questions are explicitly excluded and protected.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import pandas as pd

# Add project root to Python path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.numeric_checker_v2 import evaluate_answer
from eval.answer_cleaner import clean_generated_answer



DATASET = ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
BASELINE_CSV = ROOT / "baseline_dev_39.csv"

OUTPUT_DIR = ROOT / "results" / "baseline_integration_v2"
DETAIL_OUTPUT = OUTPUT_DIR / "baseline_dev39_evaluated_v2.csv"
SUMMARY_OUTPUT = OUTPUT_DIR / "baseline_dev39_metrics_v2.csv"
COMPARISON_OUTPUT = OUTPUT_DIR / "v1_vs_v2_comparison.csv"


# 2. UTILITAIRES

def normalize_id(value) -> str:
    """Normalize IDs to compare Excel and CSV."""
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


def wilson_interval(successes: int, total: int, z: float = 1.96):
    """95% Wilson confidence interval."""
    if total == 0:
        return None, None

    p = successes / total
    z2 = z ** 2
    denominator = 1 + z2 / total

    center = (p + z2 / (2 * total)) / denominator
    margin = (
        z
        * math.sqrt(
            (p * (1 - p) / total)
            + (z2 / (4 * total ** 2))
        )
        / denominator
    )

    return max(0.0, center - margin), min(1.0, center + margin)



def load_and_validate() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load baseline CSV and Gold Standard, validating consistency."""
    # 1. Charger baseline CSV
    if not BASELINE_CSV.exists():
        raise FileNotFoundError(f"Baseline CSV introuvable : {BASELINE_CSV}")

    baseline = pd.read_csv(BASELINE_CSV)

    if baseline.empty:
        raise ValueError("Le CSV baseline ne contient aucune ligne.")

    if "ID" not in baseline.columns:
        raise ValueError("La colonne 'ID' est absente du CSV baseline.")

    # 2. Charger Gold Standard
    if not DATASET.exists():
        raise FileNotFoundError(f"Gold Standard introuvable : {DATASET}")

    gold_all = pd.read_excel(DATASET, sheet_name="Questions")

    if "Split" not in gold_all.columns:
        raise ValueError("La colonne 'Split' est absente du Gold Standard.")

    # 3. Séparer DEV et TEST
    gold_all["Split_norm"] = gold_all["Split"].astype(str).str.strip().str.lower()

    gold_dev = gold_all[gold_all["Split_norm"] == "dev"].copy()
    gold_test = gold_all[gold_all["Split_norm"] == "test"].copy()

    print(f"Gold Standard : {len(gold_all)} questions totales")
    print(f"  DEV : {len(gold_dev)} questions")
    print(f"  TEST : {len(gold_test)} questions (EXCLUES)")

    # Protection: verify no TEST question is in the baseline
    baseline_ids = set(baseline["ID"].apply(normalize_id))
    test_ids = set(gold_test["ID"].apply(normalize_id))

    test_in_baseline = baseline_ids & test_ids
    if test_in_baseline:
        raise ValueError(
            f"PROTECTION TEST VIOLÉE : {len(test_in_baseline)} question(s) TEST "
            f"détectée(s) dans le baseline : {sorted(test_in_baseline)}. "
            "Arrêt pour protéger l'intégrité du test set."
        )

    # Validate baseline IDs
    baseline["ID_norm"] = baseline["ID"].apply(normalize_id)

    if (baseline["ID_norm"] == "").any():
        raise ValueError("Le CSV baseline contient un ID vide.")

    if baseline["ID_norm"].duplicated().any():
        dup_ids = baseline.loc[
            baseline["ID_norm"].duplicated(keep=False), "ID_norm"
        ].tolist()
        raise ValueError(f"IDs en double dans le baseline : {dup_ids}")

    # Validate Gold Standard DEV IDs
    gold_dev["ID_norm"] = gold_dev["ID"].apply(normalize_id)

    if gold_dev["ID_norm"].duplicated().any():
        raise ValueError("Le Gold Standard DEV contient des IDs en double.")

    # Verify exact match of the 39 DEV IDs
    dev_ids = set(gold_dev["ID_norm"])
    baseline_ids = set(baseline["ID_norm"])

    if baseline_ids != dev_ids:
        missing = sorted(dev_ids - baseline_ids)
        extra = sorted(baseline_ids - dev_ids)
        raise ValueError(
            f"Incohérence IDs DEV : "
            f"manquants dans baseline = {missing}, "
            f"supplémentaires dans baseline = {extra}. "
            f"Attendu exactement 39 IDs DEV."
        )

    print(f"Baseline CSV : {len(baseline)} questions - IDs DEV valides OK")
    print(f"Répartition catégories : {baseline['Trap_Category'].value_counts().to_dict()}")

    return baseline, gold_dev



def evaluate_baseline_v2(baseline: pd.DataFrame, gold_dev: pd.DataFrame) -> pd.DataFrame:
    """Evaluate each baseline response with Numeric Checker V2."""
    # Prepare reference columns from Gold Standard
    reference_columns = [
        "AD_Number",
        "Trap_Category",
        "Question",
        "Ground_Truth_Answer",
        "Distractor",
    ]

    # Remove reference columns from baseline (they come from Gold Standard)
    baseline_clean = baseline.drop(columns=reference_columns, errors="ignore")

    # Join on normalized ID
    merged = baseline_clean.merge(
        gold_dev[["ID_norm"] + reference_columns],
        on="ID_norm",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    unmatched = merged["_merge"] != "both"
    if unmatched.any():
        ids = merged.loc[unmatched, "ID_norm"].tolist()
        raise ValueError(f"Références Gold Standard introuvables pour : {ids}")

    merged = merged.drop(columns=["_merge", "ID_norm"])

    # Output columns for evaluation
    statuses = []
    strict_values = []
    distractor_values = []
    missing_values = []
    extra_values = []
    cleaned_answers = []

    for _, row in merged.iterrows():
        # Original (raw) response
        raw_answer = safe_text(row["Generated_Answer"])
        error = safe_text(row["Error"]) if "Error" in merged.columns else ""

        # Cleaned version (for comparative analysis)
        cleaned = clean_generated_answer(raw_answer)
        cleaned_answers.append(cleaned)

        if error or not raw_answer:
            # Empty response or technical error -> incomplete
            evaluation = {
                "status": "incomplete",
                "strict": False,
                "distractor_detected": False,
                "missing": {"answer": ["Réponse absente ou erreur technique"]},
                "extra": {},
            }
        else:
            # Evaluate with Numeric Checker V2 on the ORIGINAL response
            evaluation = evaluate_answer(
                truth=safe_text(row["Ground_Truth_Answer"]),
                answer=raw_answer,
                distractor=(
                    safe_text(row["Distractor"])
                    if safe_text(row["Distractor"])
                    else None
                ),
                category=safe_text(row["Trap_Category"]),
                question=safe_text(row["Question"]),
            )

        statuses.append(evaluation.get("status", "incomplete"))
        strict_values.append(bool(evaluation.get("strict", False)))
        distractor_values.append(bool(evaluation.get("distractor_detected", False)))
        missing_values.append(
            json.dumps(evaluation.get("missing", {}), ensure_ascii=False)
        )
        extra_values.append(
            json.dumps(evaluation.get("extra", {}), ensure_ascii=False)
        )

    merged["Evaluation_Status_V2"] = statuses
    merged["Strict_Correct_V2"] = strict_values
    merged["Distractor_Detected_V2"] = distractor_values
    merged["Missing_V2"] = missing_values
    merged["Extra_V2"] = extra_values
    merged["Generated_Answer_Cleaned"] = cleaned_answers

    # Rename original response for clarity
    merged = merged.rename(columns={"Generated_Answer": "Generated_Answer_Raw"})

    return merged



def calculate_metrics(df: pd.DataFrame, group_name: str, suffix: str = "V2") -> dict:
    """Calculate metrics for a group (global or per category)."""
    total = len(df)

    correct = int(df[f"Strict_Correct_{suffix}"].fillna(False).astype(bool).sum())
    incorrect = int((df[f"Evaluation_Status_{suffix}"] == "incorrect").sum())
    incomplete = int((df[f"Evaluation_Status_{suffix}"] == "incomplete").sum())
    distractors = int(
        df[f"Distractor_Detected_{suffix}"].fillna(False).astype(bool).sum()
    )

    # Accuracy : correct / total (incomplete compte comme incorrect)
    accuracy = correct / total if total else 0.0
    lower, upper = wilson_interval(correct, total)

    # Average times on valid responses (non-empty, no error)
    answers = (
        df["Generated_Answer_Raw"].astype("string").fillna("").str.strip()
        if "Generated_Answer_Raw" in df.columns
        else pd.Series("", index=df.index, dtype="string")
    )
    errors = (
        df["Error"].astype("string").fillna("").str.strip()
        if "Error" in df.columns
        else pd.Series("", index=df.index, dtype="string")
    )
    valid = df[(answers != "") & (errors == "")]

    if "Generation_Time_s" in valid.columns and not valid.empty:
        generation_time = pd.to_numeric(
            valid["Generation_Time_s"], errors="coerce"
        ).mean()
    else:
        generation_time = float("nan")

    if "Retrieval_Time_s" in valid.columns and not valid.empty:
        retrieval_time = pd.to_numeric(
            valid["Retrieval_Time_s"], errors="coerce"
        ).mean()
    else:
        retrieval_time = float("nan")

    if "Total_Time_s" in valid.columns and not valid.empty:
        total_time = pd.to_numeric(
            valid["Total_Time_s"], errors="coerce"
        ).mean()
    else:
        total_time = float("nan")

    return {
        "Group": group_name,
        "Total": total,
        "Correct": correct,
        "Incorrect": incorrect,
        "Incomplete": incomplete,
        "Accuracy": round(accuracy, 4),
        "Wilson_95_Lower": round(lower, 4) if lower is not None else None,
        "Wilson_95_Upper": round(upper, 4) if upper is not None else None,
        "Distractor_Detected": distractors,
        "Mean_Retrieval_Time_s": (
            round(float(retrieval_time), 3) if pd.notna(retrieval_time) else None
        ),
        "Mean_Generation_Time_s": (
            round(float(generation_time), 3) if pd.notna(generation_time) else None
        ),
        "Mean_Total_Time_s": (
            round(float(total_time), 3) if pd.notna(total_time) else None
        ),
    }


def compute_all_metrics(evaluated: pd.DataFrame, suffix: str = "V2") -> pd.DataFrame:
    """Compute global and per-category metrics."""
    summary = [calculate_metrics(evaluated, "GLOBAL", suffix)]

    for category in ("Unit_Confusion", "Multi_Model", "Supersession"):
        subset = evaluated[evaluated["Trap_Category"] == category]
        if not subset.empty:
            summary.append(calculate_metrics(subset, category, suffix))

    return pd.DataFrame(summary)



def load_v1_results() -> pd.DataFrame:
    """Load existing V1 results for comparison."""
    v1_detail = ROOT / "results" / "baseline_integration" / "baseline_dev39_evaluated.csv"
    if v1_detail.exists():
        return pd.read_csv(v1_detail)
    return None


def compare_v1_v2(v2_evaluated: pd.DataFrame, v1_df: pd.DataFrame | None) -> pd.DataFrame:
    """Compare V1 and V2 results question by question."""
    if v1_df is None:
        print("Aucun résultat V1 trouvé pour comparaison.")
        return pd.DataFrame()

    # Fusionner sur ID
    v1_cols = ["ID", "Evaluation_Status", "Strict_Correct", "Distractor_Detected"]
    v1_subset = v1_df[v1_cols].rename(columns={
        "Evaluation_Status": "Status_V1",
        "Strict_Correct": "Strict_V1",
        "Distractor_Detected": "Distractor_V1",
    })

    v2_cols = ["ID", "Evaluation_Status_V2", "Strict_Correct_V2", "Distractor_Detected_V2"]
    v2_subset = v2_evaluated[v2_cols].rename(columns={
        "Evaluation_Status_V2": "Status_V2",
        "Strict_Correct_V2": "Strict_V2",
        "Distractor_Detected_V2": "Distractor_V2",
    })

    merged = v2_subset.merge(v1_subset, on="ID", how="left")

    # Déterminer le changement
    def classify_change(row):
        v1 = row["Status_V1"]
        v2 = row["Status_V2"]
        if pd.isna(v1):
            return "V1_missing"
        if v1 == v2:
            return "unchanged"
        if v1 == "incorrect" and v2 == "correct":
            return "fixed"
        if v1 == "incomplete" and v2 == "correct":
            return "fixed"
        if v1 == "correct" and v2 == "incorrect":
            return "regression"
        if v1 == "correct" and v2 == "incomplete":
            return "regression"
        if v1 == "incorrect" and v2 == "incomplete":
            return "partial_improvement"
        if v1 == "incomplete" and v2 == "incorrect":
            return "worsened"
        return "other"

    merged["Change"] = merged.apply(classify_change, axis=1)

    # Ajouter catégorie pour analyse
    cat_map = v2_evaluated.set_index("ID")["Trap_Category"]
    merged["Trap_Category"] = merged["ID"].map(cat_map)

    return merged



def export_results(evaluated: pd.DataFrame, metrics: pd.DataFrame, comparison: pd.DataFrame):
    """Export detailed results, metrics summary, and V1/V2 comparison."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Column order for detail
    detail_columns = [
        "ID",
        "AD_Number",
        "Trap_Category",
        "Question",
        "Ground_Truth_Answer",
        "Distractor",
        "Generated_Answer_Raw",
        "Generated_Answer_Cleaned",
        "Retrieved_Passages",
        "Context_Characters",
        "Retrieval_Time_s",
        "Generation_Time_s",
        "Total_Time_s",
        "Error",
        "Evaluation_Status_V2",
        "Strict_Correct_V2",
        "Distractor_Detected_V2",
        "Missing_V2",
        "Extra_V2",
    ]

    # Keep only existing columns
    existing_detail = [c for c in detail_columns if c in evaluated.columns]
    evaluated[existing_detail].to_csv(DETAIL_OUTPUT, index=False, encoding="utf-8-sig")

    metrics.to_csv(SUMMARY_OUTPUT, index=False, encoding="utf-8-sig")

    if not comparison.empty:
        comparison.to_csv(COMPARISON_OUTPUT, index=False, encoding="utf-8-sig")

    print(f"\nFichiers générés :")
    print(f"  Détail V2 : {DETAIL_OUTPUT}")
    print(f"  Résumé V2 : {SUMMARY_OUTPUT}")
    if not comparison.empty:
        print(f"  Comparaison V1 vs V2 : {COMPARISON_OUTPUT}")



def run_integration(allow_partial: bool = False):
    """Run the full V2 integration and evaluation pipeline."""
    print("=" * 60)
    print("INTÉGRATION BASELINE SINGLE-PASS + AUTO-GRADER V2")
    print("=" * 60)

    # 1. Charger et valider
    baseline, gold_dev = load_and_validate()

    # Optional check: row count
    if not allow_partial and len(baseline) != 39:
        raise ValueError(
            f"Le baseline contient {len(baseline)} lignes au lieu de 39. "
            "Utilisez --allow-partial pour ignorer."
        )

    # Evaluate with V2
    print("\nÉvaluation des réponses avec Numeric Checker V2...")
    evaluated_v2 = evaluate_baseline_v2(baseline, gold_dev)

    # Calculate V2 metrics
    print("Calcul des métriques V2...")
    metrics_v2 = compute_all_metrics(evaluated_v2, "V2")

    # Load V1 and compare
    print("Chargement des résultats V1 pour comparaison...")
    v1_results = load_v1_results()
    comparison = compare_v1_v2(evaluated_v2, v1_results)

    # Display V2 summary
    print("\n" + "=" * 60)
    print("RÉSULTATS DE L'ÉVALUATION V2")
    print("=" * 60)
    print(metrics_v2.to_string(index=False))

    # Display comparison
    if not comparison.empty:
        print("\n" + "=" * 60)
        print("COMPARAISON V1 vs V2")
        print("=" * 60)
        change_counts = comparison["Change"].value_counts()
        print(change_counts.to_string())

        # Detail by category
        for cat in ("Unit_Confusion", "Multi_Model", "Supersession"):
            cat_comp = comparison[comparison["Trap_Category"] == cat]
            if not cat_comp.empty:
                print(f"\n  {cat}:")
                print(cat_comp["Change"].value_counts().to_string())

        # List fixes and regressions
        fixed = comparison[comparison["Change"] == "fixed"]
        regressions = comparison[comparison["Change"] == "regression"]
        if not fixed.empty:
            print(f"\n  FIXÉS ({len(fixed)}): {fixed['ID'].tolist()}")
        if not regressions.empty:
            print(f"\n  RÉGRESSIONS ({len(regressions)}): {regressions['ID'].tolist()}")

    # 7. Exporter
    export_results(evaluated_v2, metrics_v2, comparison)

    print("\nIntegration V2 terminee avec succes OK")
    return evaluated_v2, metrics_v2, comparison



if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Intégration Baseline Single-Pass + Auto-Grader V2 (DEV uniquement)"
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Autoriser un CSV partiel (moins de 39 lignes) pour tests uniquement.",
    )
    args = parser.parse_args()

    run_integration(allow_partial=args.allow_partial)