"""eval/reevaluate_adversarial_v2.py — Réévaluation Adversarial Consensus avec Numeric Checker V2.

Applique exactement le même évaluateur (numeric_checker_v2.py) aux réponses brutes
d'Adversarial Consensus (single, revise, judge) que pour la Baseline V2.

Ne modifie aucun fichier existant. Exclut les 21 questions TEST.
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

# Ajouter la racine du projet au chemin Python
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.numeric_checker_v2 import evaluate_answer


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

DATASET = ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
ADVERSARIAL_CSV = ROOT / "results" / "dev_results_ablation39.csv"

OUTPUT_DIR = ROOT / "results" / "adversarial_numeric_v2"
DETAIL_OUTPUT = OUTPUT_DIR / "adversarial_dev39_evaluated.csv"
METRICS_OUTPUT = OUTPUT_DIR / "adversarial_dev39_metrics.csv"
COMPARISON_OUTPUT = OUTPUT_DIR / "baseline_vs_adversarial_comparison.csv"


# --------------------------------------------------
# 2. UTILITAIRES
# --------------------------------------------------

def normalize_id(value) -> str:
    """Normalise les IDs pour comparer Excel et CSV."""
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def safe_text(value) -> str:
    """Convertit une cellule en texte sans produire 'nan'."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def wilson_interval(successes: int, total: int, z: float = 1.96):
    """Intervalle de confiance de Wilson à 95 %."""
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


# --------------------------------------------------
# 3. CHARGEMENT ET VALIDATION
# --------------------------------------------------

def load_and_validate() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Charge Adversarial CSV et Gold Standard DEV, valide la cohérence."""
    # 1. Charger Adversarial CSV
    if not ADVERSARIAL_CSV.exists():
        raise FileNotFoundError(f"Adversarial CSV introuvable : {ADVERSARIAL_CSV}")

    adversarial = pd.read_csv(ADVERSARIAL_CSV)

    if adversarial.empty:
        raise ValueError("Le CSV Adversarial ne contient aucune ligne.")

    if "ID" not in adversarial.columns:
        raise ValueError("La colonne 'ID' est absente du CSV Adversarial.")

    # Vérifier les colonnes de réponses attendues
    required_answer_cols = ["single", "revise", "judge", "truth"]
    missing_cols = [c for c in required_answer_cols if c not in adversarial.columns]
    if missing_cols:
        raise ValueError(f"Colonnes manquantes dans Adversarial CSV : {missing_cols}")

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

    # 4. PROTECTION : Vérifier qu'aucune question TEST n'est dans l'adversarial
    adversarial_ids = set(adversarial["ID"].apply(normalize_id))
    test_ids = set(gold_test["ID"].apply(normalize_id))

    test_in_adversarial = adversarial_ids & test_ids
    if test_in_adversarial:
        raise ValueError(
            f"PROTECTION TEST VIOLÉE : {len(test_in_adversarial)} question(s) TEST "
            f"détectée(s) dans l'adversarial : {sorted(test_in_adversarial)}. "
            "Arrêt pour protéger l'intégrité du test set."
        )

    # 5. Valider IDs Adversarial
    adversarial["ID_norm"] = adversarial["ID"].apply(normalize_id)

    if (adversarial["ID_norm"] == "").any():
        raise ValueError("Le CSV Adversarial contient un ID vide.")

    if adversarial["ID_norm"].duplicated().any():
        dup_ids = adversarial.loc[
            adversarial["ID_norm"].duplicated(keep=False), "ID_norm"
        ].tolist()
        raise ValueError(f"IDs en double dans l'adversarial : {dup_ids}")

    # 6. Valider IDs Gold Standard DEV
    gold_dev["ID_norm"] = gold_dev["ID"].apply(normalize_id)

    if gold_dev["ID_norm"].duplicated().any():
        raise ValueError("Le Gold Standard DEV contient des IDs en double.")

    # 7. Vérifier correspondance exacte des 39 IDs DEV
    dev_ids = set(gold_dev["ID_norm"])
    adversarial_ids = set(adversarial["ID_norm"])

    if adversarial_ids != dev_ids:
        missing = sorted(dev_ids - adversarial_ids)
        extra = sorted(adversarial_ids - dev_ids)
        raise ValueError(
            f"Incohérence IDs DEV : "
            f"manquants dans adversarial = {missing}, "
            f"supplémentaires dans adversarial = {extra}. "
            f"Attendu exactement 39 IDs DEV."
        )

    print(f"Adversarial CSV : {len(adversarial)} questions - IDs DEV valides OK")

    return adversarial, gold_dev


# --------------------------------------------------
# 4. ÉVALUATION
# --------------------------------------------------

def evaluate_configuration(
    adversarial: pd.DataFrame,
    gold_dev: pd.DataFrame,
    answer_col: str,
    config_name: str,
) -> pd.DataFrame:
    """Évalue une configuration (single, revise, judge) avec le Numeric Checker V2.

    Args:
        adversarial: DataFrame avec les résultats Adversarial (39 lignes) + colonnes Gold Standard
        gold_dev: DataFrame Gold Standard filtré DEV (39 lignes) - non utilisé, gardé pour compatibilité
        answer_col: Nom de la colonne contenant la réponse brute (ex: 'single')
        config_name: Nom de la configuration pour les colonnes de sortie

    Returns:
        DataFrame enrichi avec colonnes d'évaluation pour cette configuration.
    """
    # Les colonnes de référence sont déjà présentes dans adversarial
    merged = adversarial.copy()

    # Colonnes de sortie pour l'évaluation
    statuses = []
    strict_values = []
    distractor_values = []
    missing_values = []
    extra_values = []

    for _, row in merged.iterrows():
        # Réponse brute pour cette configuration
        raw_answer = safe_text(row[answer_col])

        # Ground Truth depuis Gold Standard (pas depuis le CSV adversarial)
        truth = safe_text(row["Ground_Truth_Answer"])

        # Distractor, Category, Question
        distractor = safe_text(row["Distractor"]) if safe_text(row["Distractor"]) else None
        category = safe_text(row["Trap_Category"])
        question = safe_text(row["Question"])

        if not raw_answer:
            # Réponse vide -> incomplete
            evaluation = {
                "status": "incomplete",
                "strict": False,
                "distractor_detected": False,
                "missing": {"answer": ["Réponse absente"]},
                "extra": {},
            }
        else:
            # Évaluation avec le Numeric Checker V2
            evaluation = evaluate_answer(
                truth=truth,
                answer=raw_answer,
                distractor=distractor,
                category=category,
                question=question,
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

    # Ajouter les colonnes avec suffixe de configuration
    merged[f"Evaluation_Status_{config_name}"] = statuses
    merged[f"Strict_Correct_{config_name}"] = strict_values
    merged[f"Distractor_Detected_{config_name}"] = distractor_values
    merged[f"Missing_{config_name}"] = missing_values
    merged[f"Extra_{config_name}"] = extra_values

    return merged


def evaluate_all_configurations(adversarial: pd.DataFrame, gold_dev: pd.DataFrame) -> pd.DataFrame:
    """Évalue les 3 configurations : single, revise, judge."""
    # D'abord merger avec Gold Standard pour avoir les colonnes de référence
    reference_columns = [
        "AD_Number",
        "Trap_Category",
        "Question",
        "Ground_Truth_Answer",
        "Distractor",
    ]
    gold_dev_norm = gold_dev.copy()
    gold_dev_norm["ID_norm"] = gold_dev_norm["ID"].apply(normalize_id)
    adversarial_norm = adversarial.copy()
    adversarial_norm["ID_norm"] = adversarial_norm["ID"].apply(normalize_id)

    merged = adversarial_norm.merge(
        gold_dev_norm[["ID_norm"] + reference_columns],
        on="ID_norm",
        how="left",
        validate="one_to_one",
    )

    # Commencer avec les colonnes de base + truth (pour référence)
    base_cols = [
        "ID", "AD_Number", "Trap_Category", "Question",
        "Ground_Truth_Answer", "Distractor",
        "single", "revise", "judge", "truth"
    ]
    result = merged[base_cols].copy()

    for answer_col, config_name in [("single", "Single"), ("revise", "Revise"), ("judge", "Judge")]:
        print(f"  Évaluation configuration {config_name}...")
        result = evaluate_configuration(result, gold_dev, answer_col, config_name)

    return result


# --------------------------------------------------
# 5. CALCUL DES MÉTRIQUES
# --------------------------------------------------

def calculate_metrics(df: pd.DataFrame, group_name: str, config_name: str) -> dict:
    """Calcule les métriques pour un groupe et une configuration."""
    total = len(df)

    correct = int(df[f"Strict_Correct_{config_name}"].fillna(False).astype(bool).sum())
    incorrect = int((df[f"Evaluation_Status_{config_name}"] == "incorrect").sum())
    incomplete = int((df[f"Evaluation_Status_{config_name}"] == "incomplete").sum())
    distractors = int(
        df[f"Distractor_Detected_{config_name}"].fillna(False).astype(bool).sum()
    )

    accuracy = correct / total if total else 0.0
    lower, upper = wilson_interval(correct, total)

    return {
        "Configuration": config_name,
        "Group": group_name,
        "Total": total,
        "Correct": correct,
        "Incorrect": incorrect,
        "Incomplete": incomplete,
        "Accuracy": round(accuracy, 4),
        "Wilson_95_Lower": round(lower, 4) if lower is not None else None,
        "Wilson_95_Upper": round(upper, 4) if upper is not None else None,
        "Distractor_Detected": distractors,
    }


def compute_all_metrics(evaluated: pd.DataFrame) -> pd.DataFrame:
    """Calcule métriques globales + par catégorie pour les 3 configurations."""
    summary = []

    for config_name in ["Single", "Revise", "Judge"]:
        # Global
        summary.append(calculate_metrics(evaluated, "GLOBAL", config_name))

        # Par catégorie
        for category in ("Unit_Confusion", "Multi_Model", "Supersession"):
            subset = evaluated[evaluated["Trap_Category"] == category]
            if not subset.empty:
                summary.append(calculate_metrics(subset, category, config_name))

    return pd.DataFrame(summary)


# --------------------------------------------------
# 6. COMPARAISON AVEC BASELINE V2
# --------------------------------------------------

def load_baseline_v2_results() -> pd.DataFrame:
    """Charge les résultats Baseline V2 pour comparaison."""
    baseline_file = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_evaluated_v2.csv"
    if baseline_file.exists():
        return pd.read_csv(baseline_file)
    return None


def compare_baseline_vs_adversarial(
    adversarial_evaluated: pd.DataFrame,
    baseline_df: pd.DataFrame | None,
) -> pd.DataFrame:
    """Compare Baseline V2 et Adversarial (3 configurations) question par question."""
    if baseline_df is None:
        print("Aucun résultat Baseline V2 trouvé pour comparaison.")
        return pd.DataFrame()

    # Baseline V2 columns
    baseline_cols = ["ID", "Evaluation_Status_V2", "Strict_Correct_V2", "Distractor_Detected_V2"]
    baseline_subset = baseline_df[baseline_cols].rename(columns={
        "Evaluation_Status_V2": "Status_Baseline_V2",
        "Strict_Correct_V2": "Strict_Baseline_V2",
        "Distractor_Detected_V2": "Distractor_Baseline_V2",
    })

    # Adversarial columns
    adv_cols = ["ID"]
    for config in ["Single", "Revise", "Judge"]:
        adv_cols.extend([
            f"Evaluation_Status_{config}",
            f"Strict_Correct_{config}",
            f"Distractor_Detected_{config}",
        ])
    adv_subset = adversarial_evaluated[adv_cols].copy()

    # Renommer pour clarté
    rename_map = {}
    for config in ["Single", "Revise", "Judge"]:
        rename_map[f"Evaluation_Status_{config}"] = f"Status_{config}"
        rename_map[f"Strict_Correct_{config}"] = f"Strict_{config}"
        rename_map[f"Distractor_Detected_{config}"] = f"Distractor_{config}"
    adv_subset = adv_subset.rename(columns=rename_map)

    # Fusionner
    merged = adv_subset.merge(baseline_subset, on="ID", how="left")

    # Ajouter catégorie
    cat_map = adversarial_evaluated.set_index("ID")["Trap_Category"]
    merged["Trap_Category"] = merged["ID"].map(cat_map)

    return merged


# --------------------------------------------------
# 7. EXPORT
# --------------------------------------------------

def export_results(
    evaluated: pd.DataFrame,
    metrics: pd.DataFrame,
    comparison: pd.DataFrame,
):
    """Exporte les résultats détaillés, le résumé métriques et la comparaison."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Détail : toutes les colonnes d'évaluation
    detail_columns = [
        "ID", "AD_Number", "Trap_Category", "Question",
        "Ground_Truth_Answer", "Distractor",
        "single", "revise", "judge", "truth",
    ]
    for config in ["Single", "Revise", "Judge"]:
        detail_columns.extend([
            f"Evaluation_Status_{config}",
            f"Strict_Correct_{config}",
            f"Distractor_Detected_{config}",
            f"Missing_{config}",
            f"Extra_{config}",
        ])

    existing_detail = [c for c in detail_columns if c in evaluated.columns]
    evaluated[existing_detail].to_csv(DETAIL_OUTPUT, index=False, encoding="utf-8-sig")

    metrics.to_csv(METRICS_OUTPUT, index=False, encoding="utf-8-sig")

    if not comparison.empty:
        comparison.to_csv(COMPARISON_OUTPUT, index=False, encoding="utf-8-sig")

    print(f"\nFichiers générés :")
    print(f"  Détail : {DETAIL_OUTPUT}")
    print(f"  Métriques : {METRICS_OUTPUT}")
    if not comparison.empty:
        print(f"  Comparaison : {COMPARISON_OUTPUT}")


# --------------------------------------------------
# 8. PIPELINE PRINCIPAL
# --------------------------------------------------

def run_reevaluation():
    """Exécute le pipeline complet de réévaluation."""
    print("=" * 60)
    print("RÉÉVALUATION ADVERSARIAL CONSENSUS AVEC NUMERIC CHECKER V2")
    print("=" * 60)

    # 1. Charger et valider
    adversarial, gold_dev = load_and_validate()

    # 2. Évaluer les 3 configurations
    print("\nÉvaluation des 3 configurations avec Numeric Checker V2...")
    evaluated = evaluate_all_configurations(adversarial, gold_dev)

    # 3. Calculer métriques
    print("Calcul des métriques...")
    metrics = compute_all_metrics(evaluated)

    # 4. Charger Baseline V2 et comparer
    print("Chargement des résultats Baseline V2 pour comparaison...")
    baseline_results = load_baseline_v2_results()
    comparison = compare_baseline_vs_adversarial(evaluated, baseline_results)

    # 5. Afficher résumé
    print("\n" + "=" * 60)
    print("RÉSULTATS ADVERSARIAL (Numeric Checker V2)")
    print("=" * 60)
    print(metrics.to_string(index=False))

    # 6. Afficher comparaison globale
    if not comparison.empty:
        print("\n" + "=" * 60)
        print("COMPARAISON BASELINE V2 vs ADVERSARIAL")
        print("=" * 60)

        for config in ["Single", "Revise", "Judge"]:
            # Comparer Strict
            baseline_correct = comparison["Strict_Baseline_V2"].fillna(False).astype(bool).sum()
            adv_correct = comparison[f"Strict_{config}"].fillna(False).astype(bool).sum()
            total = len(comparison)
            print(f"\n  {config} vs Baseline V2 :")
            print(f"    Baseline V2 : {baseline_correct}/{total} = {baseline_correct/total:.4f}")
            print(f"    Adversarial : {adv_correct}/{total} = {adv_correct/total:.4f}")

            # Par catégorie
            for cat in ("Unit_Confusion", "Multi_Model", "Supersession"):
                cat_comp = comparison[comparison["Trap_Category"] == cat]
                if not cat_comp.empty:
                    b = cat_comp["Strict_Baseline_V2"].fillna(False).astype(bool).sum()
                    a = cat_comp[f"Strict_{config}"].fillna(False).astype(bool).sum()
                    t = len(cat_comp)
                    print(f"    {cat}: Baseline={b}/{t}={b/t:.4f}, Adv={a}/{t}={a/t:.4f}")

    # 7. Exporter
    export_results(evaluated, metrics, comparison)

    print("\nRéévaluation terminée avec succès OK")
    return evaluated, metrics, comparison


# --------------------------------------------------
# 9. ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    run_reevaluation()