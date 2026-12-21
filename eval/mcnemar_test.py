"""eval/mcnemar_test.py — Test de McNemar pour comparaisons appariées.

Compare les prédictions binaires (correct/incorrect) sur les mêmes 39 questions DEV.
Utilise le test exact binomial (McNemar exact) lorsque b+c <= 25,
sinon la version avec correction de continuité (Edwards).
Inclut la correction de Holm-Bonferroni pour comparaisons multiples.
"""
import math
import sys
from pathlib import Path

import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def holm_bonferroni(p_values: list[float], alpha: float = 0.05) -> list[dict]:
    """
    Correction de Holm-Bonferroni pour comparaisons multiples (procédure step-down).

    Args:
        p_values: Liste des p-values brutes
        alpha: Seuil de significativité global (défaut 0.05)

    Returns:
        Liste de dictionnaires avec p-value brute, p-value ajustée, et décision.
        L'ordre de sortie correspond à l'ordre d'entrée original.
    """
    m = len(p_values)
    if m == 0:
        return []

    # Valider les p-values
    for p in p_values:
        if not isinstance(p, (int, float)) or p < 0 or p > 1 or math.isnan(p):
            raise ValueError(f"p-value invalide: {p}. Doit être un nombre dans [0, 1].")

    # Trier par p-value croissante, garder l'index original
    indexed = [(p, i) for i, p in enumerate(p_values)]
    indexed.sort(key=lambda x: x[0])

    # Calculer les p-values ajustées brutes (p * (m - rank))
    raw_adjusted = []
    for rank, (p, orig_idx) in enumerate(indexed):
        adj = p * (m - rank)
        raw_adjusted.append(min(1.0, adj))

    # Appliquer le maximum cumulatif (cumulative maximum)
    # adjusted_p[i] = max(raw_adjusted[0], ..., raw_adjusted[i])
    cumulative_max = []
    current_max = 0.0
    for adj in raw_adjusted:
        current_max = max(current_max, adj)
        cumulative_max.append(current_max)

    # Construire les résultats dans l'ordre original
    results = [None] * m
    for rank, (p, orig_idx) in enumerate(indexed):
        threshold = alpha / (m - rank)
        adjusted_p = cumulative_max[rank]
        # Décision step-down : significatif si p <= threshold ET tous les précédents sont significatifs
        # Équivalent : adjusted_p <= alpha
        significant = adjusted_p <= alpha
        results[orig_idx] = {
            "raw_p": p,
            "adjusted_p": adjusted_p,
            "threshold": threshold,
            "significant": significant,
            "rank": rank + 1,
        }
    return results


def wilson_interval(successes: int, total: int, z: float = 1.96):
    """Intervalle de confiance de Wilson à 95 %."""
    if total == 0:
        return None, None
    p = successes / total
    z2 = z ** 2
    denominator = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z2 / (4 * total ** 2)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def mcnemar_exact(b: int, c: int) -> float:
    """Test exact binomial de McNemar (bilateral).

    Sous H0 : b et c suivent une Binomiale(n=b+c, p=0.5).
    p-value = 2 * min(P(X <= min(b,c)), P(X >= max(b,c))) où X ~ Bin(b+c, 0.5)
    """
    n = b + c
    if n == 0:
        return 1.0

    k = min(b, c)
    # P(X <= k) pour X ~ Bin(n, 0.5)
    p_lower = stats.binom.cdf(k, n, 0.5)
    # P(X >= n-k) = 1 - P(X <= n-k-1)
    p_upper = 1 - stats.binom.cdf(n - k - 1, n, 0.5)

    p_value = 2 * min(p_lower, p_upper)
    return min(1.0, p_value)


def mcnemar_continuity_corrected(b: int, c: int) -> tuple[float, float]:
    """Test de McNemar avec correction de continuité d'Edwards.

    Chi2 = (|b - c| - 1)^2 / (b + c)
    p-value = 1 - chi2.cdf(chi2, df=1)
    """
    n = b + c
    if n == 0:
        return 0.0, 1.0

    chi2 = (abs(b - c) - 1) ** 2 / n
    p_value = 1 - stats.chi2.cdf(chi2, df=1)
    return chi2, p_value


def mcnemar_asymptotic(b: int, c: int) -> tuple[float, float]:
    """Test de McNemar asymptotique (sans correction).

    Chi2 = (b - c)^2 / (b + c)
    """
    n = b + c
    if n == 0:
        return 0.0, 1.0

    chi2 = (b - c) ** 2 / n
    p_value = 1 - stats.chi2.cdf(chi2, df=1)
    return chi2, p_value


def run_mcnemar_comparison(
    baseline_df: pd.DataFrame,
    adversarial_df: pd.DataFrame,
    baseline_col: str = "Strict_Correct_V2",
    adversarial_col: str = "Strict_Correct_Judge",
    comparison_name: str = "Baseline V2 vs Adversarial Judge"
) -> dict:
    """Exécute le test de McNemar entre deux configurations.

    Args:
        baseline_df: DataFrame avec évaluation Baseline V2
        adversarial_df: DataFrame avec évaluation Adversarial
        baseline_col: Colonne booléenne correct/incorrect pour Baseline
        adversarial_col: Colonne booléenne correct/incorrect pour Adversarial
        comparison_name: Nom pour l'affichage

    Returns:
        Dictionnaire avec résultats du test
    """
    # Fusionner sur ID
    baseline_subset = baseline_df[["ID", baseline_col]].rename(columns={baseline_col: "baseline_correct"})
    adversarial_subset = adversarial_df[["ID", adversarial_col]].rename(columns={adversarial_col: "adversarial_correct"})

    merged = baseline_subset.merge(adversarial_subset, on="ID", how="inner")

    if len(merged) == 0:
        raise ValueError("Aucun ID commun entre les deux DataFrames")

    # Convertir en booléen
    merged["baseline_correct"] = merged["baseline_correct"].fillna(False).astype(bool)
    merged["adversarial_correct"] = merged["adversarial_correct"].fillna(False).astype(bool)

    # Compter les discordances
    # b : Baseline incorrecte, Adversarial correcte
    # c : Baseline correcte, Adversarial incorrecte
    b = int((~merged["baseline_correct"] & merged["adversarial_correct"]).sum())
    c = int((merged["baseline_correct"] & ~merged["adversarial_correct"]).sum())

    baseline_correct = int(merged["baseline_correct"].sum())
    adversarial_correct = int(merged["adversarial_correct"].sum())
    total = len(merged)

    # Tests
    exact_p = mcnemar_exact(b, c)
    chi2_cont, p_cont = mcnemar_continuity_corrected(b, c)
    chi2_asym, p_asym = mcnemar_asymptotic(b, c)

    # Méthode recommandée
    if b + c <= 25:
        recommended_method = "Exact binomial (McNemar exact)"
        recommended_p = exact_p
    else:
        recommended_method = "Continuity-corrected (Edwards)"
        recommended_p = p_cont

    significant = recommended_p < 0.05

    return {
        "comparison": comparison_name,
        "total_questions": total,
        "baseline_correct": baseline_correct,
        "adversarial_correct": adversarial_correct,
        "baseline_accuracy": round(baseline_correct / total, 4),
        "adversarial_accuracy": round(adversarial_correct / total, 4),
        "baseline_wilson": wilson_interval(baseline_correct, total),
        "adversarial_wilson": wilson_interval(adversarial_correct, total),
        "discordant_b": b,
        "discordant_c": c,
        "total_discordant": b + c,
        "exact_p_value": round(exact_p, 6),
        "continuity_corrected_chi2": round(chi2_cont, 4),
        "continuity_corrected_p_value": round(p_cont, 6),
        "asymptotic_chi2": round(chi2_asym, 4),
        "asymptotic_p_value": round(p_asym, 6),
        "recommended_method": recommended_method,
        "recommended_p_exact": recommended_p,
        "recommended_p_value": round(recommended_p, 6),
        "significant_at_5pct": significant,
        "conclusion": (
            f"Différence statistiquement significative (p={recommended_p:.4f})"
            if significant else
            f"Pas de différence statistiquement significative (p={recommended_p:.4f})"
        ),
    }


def main():
    print("=" * 70)
    print("TEST DE MCNEMAR — COMPARAISONS APPARIÉES BASELINE V2 vs ADVERSARIAL")
    print("=" * 70)

    # Charger les résultats
    baseline_path = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_evaluated_v2.csv"
    adversarial_path = ROOT / "results" / "adversarial_numeric_v2" / "adversarial_dev39_evaluated.csv"

    if not baseline_path.exists():
        print(f"ERREUR: Baseline V2 introuvable: {baseline_path}")
        sys.exit(1)
    if not adversarial_path.exists():
        print(f"ERREUR: Adversarial introuvable: {adversarial_path}")
        sys.exit(1)

    baseline_df = pd.read_csv(baseline_path)
    adversarial_df = pd.read_csv(adversarial_path)

    print(f"Baseline V2: {len(baseline_df)} questions")
    print(f"Adversarial: {len(adversarial_df)} questions")

    # Comparaisons Oracle (contexte Source_Excerpt côté adversarial)
    comparisons = [
        ("Strict_Correct_V2", "Strict_Correct_Single", "Baseline V2 vs Adversarial Single"),
        ("Strict_Correct_V2", "Strict_Correct_Revise", "Baseline V2 vs Adversarial Revise"),
        ("Strict_Correct_V2", "Strict_Correct_Judge", "Baseline V2 vs Adversarial Judge"),
    ]

    oracle_results = []

    for base_col, adv_col, name in comparisons:
        print(f"\n{'='*70}")
        print(f"{name}")
        print(f"{'='*70}")

        result = run_mcnemar_comparison(baseline_df, adversarial_df, base_col, adv_col, name)
        oracle_results.append(result)

        print(f"  Total questions: {result['total_questions']}")
        print(f"  Baseline correct: {result['baseline_correct']}/{result['total_questions']} = {result['baseline_accuracy']:.2%}")
        print(f"  Adversarial correct: {result['adversarial_correct']}/{result['total_questions']} = {result['adversarial_accuracy']:.2%}")
        print(f"  Discordances:")
        print(f"    b (Baseline wrong, Adv correct): {result['discordant_b']}")
        print(f"    c (Baseline correct, Adv wrong): {result['discordant_c']}")
        print(f"    Total discordant (b+c): {result['total_discordant']}")
        print(f"  Tests McNemar:")
        print(f"    Exact binomial: p = {result['exact_p_value']:.6f}")
        print(f"    Continuity-corrected: chi2 = {result['continuity_corrected_chi2']:.4f}, p = {result['continuity_corrected_p_value']:.6f}")
        print(f"    Asymptotic: chi2 = {result['asymptotic_chi2']:.4f}, p = {result['asymptotic_p_value']:.6f}")
        print(f"  Méthode recommandée: {result['recommended_method']}")
        print(f"  p-value recommandée: {result['recommended_p_value']:.6f}")
        print(f"  Significatif à 5%: {'OUI' if result['significant_at_5pct'] else 'NON'}")
        print(f"  Conclusion: {result['conclusion']}")

    # Comparaison homogène : Baseline V2 (RAG réel) vs Adversarial RAG V2 (RAG réel).
    # Les deux systèmes ont reçu le même contexte ChromaDB, ce qui rend la
    # comparaison plus homogène en contexte que les trois comparaisons Oracle.
    # Cette homogénéité de contexte ne prouve pas la causalité : elle élimine
    # seulement le confond « qualité du contexte » pour cette comparaison.
    rag_path = ROOT / "results" / "adversarial_rag_v2" / "adversarial_dev39_evaluated.csv"
    rag_result = None
    if rag_path.exists():
        rag_df = pd.read_csv(rag_path).rename(columns={"row_id": "ID", "strict": "Strict_Correct_RAG"})
        print(f"\n{'='*70}")
        print("Baseline V2 vs Adversarial RAG V2 (RAG réel — contexte homogène)")
        print(f"{'='*70}")

        rag_result = run_mcnemar_comparison(
            baseline_df, rag_df,
            baseline_col="Strict_Correct_V2",
            adversarial_col="Strict_Correct_RAG",
            comparison_name="Baseline V2 vs Adversarial RAG V2 (RAG réel)",
        )
        print(f"  Total questions: {rag_result['total_questions']}")
        print(f"  Baseline correct: {rag_result['baseline_correct']}/{rag_result['total_questions']} = {rag_result['baseline_accuracy']:.2%}")
        print(f"  Adversarial RAG correct: {rag_result['adversarial_correct']}/{rag_result['total_questions']} = {rag_result['adversarial_accuracy']:.2%}")
        print(f"  Discordances:")
        print(f"    b (Baseline wrong, Adv RAG correct): {rag_result['discordant_b']}")
        print(f"    c (Baseline correct, Adv RAG wrong): {rag_result['discordant_c']}")
        print(f"    Total discordant (b+c): {rag_result['total_discordant']}")
        print(f"  Tests McNemar:")
        print(f"    Exact binomial: p = {rag_result['exact_p_value']:.6f}")
        print(f"    Continuity-corrected: chi2 = {rag_result['continuity_corrected_chi2']:.4f}, p = {rag_result['continuity_corrected_p_value']:.6f}")
        print(f"    Asymptotic: chi2 = {rag_result['asymptotic_chi2']:.4f}, p = {rag_result['asymptotic_p_value']:.6f}")
        print(f"  Méthode recommandée: {rag_result['recommended_method']}")
        print(f"  p-value recommandée: {rag_result['recommended_p_value']:.6f}")
        print(f"  Significatif à 5%: {'OUI' if rag_result['significant_at_5pct'] else 'NON'}")
        print(f"  Conclusion: {rag_result['conclusion']}")
    else:
        print(f"\n[WARN] Adversarial RAG V2 introuvable, comparaison homogène ignorée: {rag_path}")

    results = oracle_results + ([rag_result] if rag_result is not None else [])

    # Correction de Holm-Bonferroni — famille unique de 4 tests.
    # FIX : Holm est alimenté avec les p-values exactes
    # non arrondies (recommended_p_exact), pas les valeurs arrondies à 6 décimales.
    print(f"\n{'='*70}")
    print("CORRECTION DE HOLM-BONFERRONI (alpha=0.05, famille de 4 tests)")
    print(f"{'='*70}")

    raw_p_values = [r["recommended_p_exact"] for r in results]
    holm_results = holm_bonferroni(raw_p_values, alpha=0.05)

    for i, (r, h) in enumerate(zip(results, holm_results)):
        print(f"  {i+1}. {r['comparison']}:")
        print(f"     p brute = {h['raw_p']:.6f}, p ajustée = {h['adjusted_p']:.6f}")
        print(f"     Seuil Holm = {h['threshold']:.6f}, Significatif = {'OUI' if h['significant'] else 'NON'}")

    # Exporter résultats
    output_dir = ROOT / "results" / "statistical_tests"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Enrichir les résultats avec Holm (famille unique de 4 tests)
    for r, h in zip(results, holm_results):
        r["holm_raw_p"] = h["raw_p"]
        r["holm_adjusted_p"] = h["adjusted_p"]
        r["holm_threshold"] = h["threshold"]
        r["holm_significant"] = h["significant"]

    results_df = pd.DataFrame(results)
    output_csv = output_dir / "mcnemar_results.csv"
    results_df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    print(f"\nRésultats exportés: {output_csv}")

    # Rapport markdown
    report_lines = [
        "# Test de McNemar — Comparaisons Appariées",
        "",
        "Comparaison des prédictions binaires (correct/incorrect) sur les 39 questions DEV.",
        "Même évaluateur déterministe (Numeric Checker V2) pour les deux systèmes.",
        "",
        "## Limite importante (comparaisons Oracle)",
        "",
        "> **ATTENTION** : Pour les 3 comparaisons « Adversarial Single/Revise/Judge », le Baseline",
        "> utilise un contexte RAG (retrieval ChromaDB), tandis que les résultats Adversarial utilisent",
        "> un contexte Oracle (Source_Excerpt du Gold Standard). Le test compare les performances",
        "> *observées* sur les mêmes questions, mais **ne permet pas d'isoler l'effet de l'architecture",
        "> multi-agent** de l'effet de la qualité du contexte.",
        "> La 4e comparaison, « Adversarial RAG V2 (RAG réel) », est **homogène en contexte**",
        "> (ChromaDB des deux côtés) : les deux systèmes utilisent le même contexte de",
        "> retrieval, ce qui élimine le confond « qualité du contexte » pour cette",
        "> comparaison. Cette homogénéité ne prouve pas la causalité.",
        "",
        "## Résultats par comparaison",
        "",
    ]

    for r in results:
        report_lines.extend([
            f"### {r['comparison']}",
            "",
            f"- Questions totales : {r['total_questions']}",
            f"- Baseline V2 correctes : {r['baseline_correct']} ({r['baseline_accuracy']:.2%}) "
            f"[Wilson 95%: {r['baseline_wilson'][0]:.2%} - {r['baseline_wilson'][1]:.2%}]",
            f"- Adversarial correctes : {r['adversarial_correct']} ({r['adversarial_accuracy']:.2%}) "
            f"[Wilson 95%: {r['adversarial_wilson'][0]:.2%} - {r['adversarial_wilson'][1]:.2%}]",
            f"- Discordances : b={r['discordant_b']} (Baseline wrong, Adv correct), c={r['discordant_c']} (Baseline correct, Adv wrong), b+c={r['total_discordant']}",
            "",
            "| Test | Statistique | p-value |",
            "|------|-------------|---------|",
            f"| Exact binomial (McNemar) | - | {r['exact_p_value']:.6f} |",
            f"| Continuity-corrected (Edwards) | chi2 = {r['continuity_corrected_chi2']:.4f} | {r['continuity_corrected_p_value']:.6f} |",
            f"| Asymptotic (sans correction) | chi2 = {r['asymptotic_chi2']:.4f} | {r['asymptotic_p_value']:.6f} |",
            "",
            f"**Méthode recommandée** : {r['recommended_method']}",
            f"**p-value finale (brute)** : {r['recommended_p_value']:.6f}",
            f"**Conclusion (α=5%, sans correction multiple)** : {r['conclusion']}",
            "",
            "---",
            "",
        ])

    # Section Holm-Bonferroni — famille unique de 4 tests (3 Oracle + 1 RAG).
    report_lines.extend([
        "## Correction de Holm-Bonferroni (famille de 4 tests)",
        "",
        "Les 4 comparaisons (3 Oracle + 1 RAG) sont traitées comme une seule famille (m=4). ",
        "La correction de Holm-Bonferroni contrôle le taux d'erreur de première espèce familial à α=0.05.",
        "",
        "| Comparaison | Famille | p brute | p ajustée (Holm) | Seuil Holm | Significatif |",
        "|-------------|---------|---------|------------------|------------|--------------|",
    ])

    for r, h in zip(results, holm_results):
        famille = "RAG réel" if "RAG" in r["comparison"] else "Oracle"
        report_lines.append(
            f"| {r['comparison']} | {famille} | {h['raw_p']:.6f} | {h['adjusted_p']:.6f} | "
            f"{h['threshold']:.6f} | {'OUI' if h['significant'] else 'NON'} |"
        )

    report_lines.extend([
        "",
        "### Interprétation après correction de Holm",
        "",
    ])

    for r, h in zip(results, holm_results):
        status = "**SIGNIFICATIF**" if h['significant'] else "non significatif"
        report_lines.append(f"- **{r['comparison']}** : p ajustée = {h['adjusted_p']:.6f} → {status} (α=0.05)")

    report_lines.extend([
        "",
        "### Distinction : significativité brute vs après correction de plusieurs comparaisons",
        "",
        "La conclusion « significative » de la colonne *Conclusion (α=5%, sans correction multiple)*",
        "se réfère à la p-value brute de chaque comparaison prise isolément. Après correction de",
        "Holm-Bonferroni (famille de 4 tests, α familial = 0.05), seules les comparaisons dont la",
        "p-value ajustée est ≤ 0.05 restent significatives.",
        "",
        "> Le résultat de la comparaison RAG est brute significative (p exact = 0.039062) mais **non**",
        "> significative après correction de Holm : p ajustée = 0.078125 > 0.05.",
        "",
    ])

    report_lines.extend([
        "",
        "---",
        "",
    ])

    report_path = output_dir / "mcnemar_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    print(f"Rapport exporté: {report_path}")


if __name__ == "__main__":
    main()