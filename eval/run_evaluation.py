#!/usr/bin/env python3
"""
eval/run_evaluation.py — Point d'entrée principal pour l'évaluation offline.

Ce script orchestre toutes les étapes d'évaluation SANS lancer de modèles :
1. Vérifier les fichiers d'entrée requis
2. Calculer les métriques globales et par catégorie
3. Calculer les intervalles de confiance Wilson 95%
4. Exécuter les tests de McNemar appariés
5. Appliquer la correction de Holm-Bonferroni
6. Générer les fichiers de comparaison CSV
7. Générer les figures
8. Mettre à jour le rapport final

Usage:
    python -m eval.run_evaluation
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def check_required_files():
    """Vérifie que tous les fichiers d'entrée requis existent."""
    required = [
        "results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv",
        "results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv",
    ]

    missing = []
    for f in required:
        path = ROOT / f
        if not path.exists():
            missing.append(str(path))

    if missing:
        print("ERREUR: Fichiers d'entree manquants:")
        for m in missing:
            print(f"  - {m}")
        print("\nCes fichiers doivent etre generes avant d'executer l'evaluation.")
        return False

    print("[OK] Tous les fichiers d'entree requis sont presents")
    return True


def run_metrics_calculation():
    """Calcule les métriques globales et par catégorie."""
    print("\n" + "=" * 60)
    print("1. CALCUL DES MÉTRIQUES GLOBALES ET PAR CATÉGORIE")
    print("=" * 60)

    # Importer et exécuter extract_technical_metrics
    try:
        from eval.extract_technical_metrics import main as extract_main
        extract_main()
        print("[OK] Metriques extraites et comparaisons CSV generees")
    except Exception as e:
        print(f"[ERREUR] Echec du calcul des metriques: {e}")
        return False
    return True


def run_mcnemar_tests():
    """Exécute les tests de McNemar avec correction de Holm-Bonferroni."""
    print("\n" + "=" * 60)
    print("2. TESTS DE MCNEMAR + HOLM-BONFERRONI")
    print("=" * 60)

    try:
        from eval.mcnemar_test import main as mcnemar_main
        mcnemar_main()
        print("[OK] Tests McNemar et Holm-Bonferroni effectues")
    except Exception as e:
        print(f"[ERREUR] Echec des tests de McNemar: {e}")
        return False
    return True


def run_figures():
    """Génère les figures d'évaluation."""
    print("\n" + "=" * 60)
    print("3. GÉNÉRATION DES FIGURES")
    print("=" * 60)

    try:
        from eval.create_figures import main as figures_main
        figures_main()
        print("[OK] Figures generees")
    except Exception as e:
        print(f"[WARN] Erreur lors de la generation des figures: {e}")
        return False
    return True


def load_dev(path):
    """Lit les lignes DEV du Gold Standard sans dépendances FSM.

    Copie locale de run_technical_benchmark.load_dev pour éviter d'importer
    langgraph/pydantic/FSM dans le pipeline offline.
    """
    import openpyxl
    import io

    raw = open(path, "rb").read()
    if raw[:2] == b"PK":  # .xlsx is a zip file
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

        rows = [{header[i]: cell(v) for i, v in enumerate(row) if i < len(header)} for row in it]
        return [r for r in rows if r.get("Split", "").strip().lower() == "dev"
                and r.get("Question") and r.get("Source_Excerpt") and r.get("Ground_Truth_Answer")]

    # Fallback CSV (should not happen for Gold Standard)
    import csv
    import csv as csv_module
    text = raw.decode("utf-8-sig")
    delim = csv_module.Sniffer().sniff(text[:3000], delimiters=",;\t").delimiter
    return [r for r in csv.DictReader(io.StringIO(text, newline=""), delimiter=delim)
            if r.get("Split", "").strip().lower() == "dev"
            and r.get("Question") and r.get("Source_Excerpt") and r.get("Ground_Truth_Answer")]


def verify_no_test_ids():
    """Vérifie qu'aucun ID TEST n'est inclus dans les résultats."""
    print("\n" + "=" * 60)
    print("4. VÉRIFICATION EXCLUSION QUESTIONS TEST")
    print("=" * 60)

    import pandas as pd

    baseline = pd.read_csv(ROOT / "results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv")
    adversarial = pd.read_csv(ROOT / "results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv")

    all_ids = set(baseline["ID"].tolist()) | set(adversarial["ID"].tolist())

    # Charger le Gold Standard pour identifier les IDs TEST (implémentation locale)
    gold_path = ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
    if gold_path.exists():
        dev_rows = load_dev(str(gold_path))
        dev_ids = {int(r["ID"]) for r in dev_rows}
        test_ids_in_results = all_ids - dev_ids
        if test_ids_in_results:
            print(f"[WARN] ATTENTION: {len(test_ids_in_results)} IDs TEST trouves dans les resultats: {test_ids_in_results}")
            return False
        else:
            print(f"[OK] Aucun ID TEST dans les resultats (39 IDs DEV verifies)")
    else:
        print("[WARN] Gold Standard non trouve, verification IDs TEST ignoree")

    return True


def verify_id_alignment():
    """Vérifie l'alignement des IDs entre baseline et adversarial."""
    print("\n" + "=" * 60)
    print("5. VÉRIFICATION ALIGNEMENT IDs BASELINE/ADVERSARIAL")
    print("=" * 60)

    import pandas as pd

    baseline = pd.read_csv(ROOT / "results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv")
    adversarial = pd.read_csv(ROOT / "results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv")

    baseline_ids = set(baseline["ID"])
    adversarial_ids = set(adversarial["ID"])

    if baseline_ids == adversarial_ids:
        print(f"[OK] IDs parfaitement alignes: {len(baseline_ids)} questions communes")
        return True
    else:
        print(f"[WARN] IDs non alignes:")
        print(f"  Baseline seulement: {baseline_ids - adversarial_ids}")
        print(f"  Adversarial seulement: {adversarial_ids - baseline_ids}")
        return False


def verify_category_distribution():
    """Vérifie la distribution des catégories."""
    print("\n" + "=" * 60)
    print("6. VÉRIFICATION DISTRIBUTION CATÉGORIES")
    print("=" * 60)

    import pandas as pd

    baseline = pd.read_csv(ROOT / "results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv")
    adversarial = pd.read_csv(ROOT / "results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv")

    for name, df in [("Baseline", baseline), ("Adversarial", adversarial)]:
        print(f"\n{name}:")
        for cat in ["Unit_Confusion", "Multi_Model", "Supersession"]:
            count = len(df[df["Trap_Category"] == cat])
            print(f"  {cat}: {count}")

    # Vérifier cohérence
    baseline_cats = baseline.groupby("Trap_Category").size()
    adversarial_cats = adversarial.groupby("Trap_Category").size()

    if baseline_cats.equals(adversarial_cats):
        print("\n[OK] Distribution des categories identique")
        return True
    else:
        print("\n[WARN] Distribution des categories differente")
        return False


def main():
    print("=" * 60)
    print("PIPELINE D'ÉVALUATION OFFLINE — ADVERSARIAL CONSENSUS")
    print("=" * 60)

    # Étape 0: Vérifications préliminaires
    if not check_required_files():
        sys.exit(1)

    # Étape 1: Vérifications de cohérence des données
    all_ok = True
    all_ok &= verify_no_test_ids()
    all_ok &= verify_id_alignment()
    all_ok &= verify_category_distribution()

    if not all_ok:
        print("\n⚠ Certaines vérifications ont échoué — RÉSULTATS NON FIABLES, arrêt du pipeline.")
        sys.exit(1)

    # Étape 2: Calculs métriques
    if not run_metrics_calculation():
        print("\n⚠ Le calcul des métriques a échoué — arrêt du pipeline.")
        sys.exit(1)

    # Étape 3: Tests statistiques
    if not run_mcnemar_tests():
        print("\n⚠ Les tests statistiques ont échoué — arrêt du pipeline.")
        sys.exit(1)

    # Étape 4: Figures
    figures_ok = run_figures()
    if not figures_ok:
        print("\n⚠ La génération des figures a échoué (matplotlib manquant ?). "
              "Les métriques et tests statistiques restent valides.")

    print("\n" + "=" * 60)
    print("PIPELINE D'ÉVALUATION TERMINÉ")
    print("=" * 60)
    print("\nFichiers générés/mis à jour:")
    print("  - results/technical_benchmark/metrics_availability_report.md")
    print("  - results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv")
    print("  - results/statistical_tests/mcnemar_results.csv")
    print("  - results/statistical_tests/mcnemar_report.md")
    print("  - reports/figures/*.png (6 figures)")
    print("\nRapport final: reports/final_evaluation_report.md")


if __name__ == "__main__":
    main()