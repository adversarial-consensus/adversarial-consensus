"""eval/create_figures.py — Génération des graphiques pour le rapport final.

Crée des graphiques professionnels depuis les CSV de résultats.
Sauvegarde dans reports/figures/
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIG_DIR = ROOT / "reports" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Style professionnel
plt.style.use('seaborn-v0_8-whitegrid')
COLORS = {
    'Baseline V1': '#e74c3c',
    'Baseline V2': '#f39c12',
    'Adversarial Single': '#3498db',
    'Adversarial Revise': '#9b59b6',
    'Adversarial Judge': '#27ae60',
}
CATEGORY_ORDER = ['Unit_Confusion', 'Multi_Model', 'Supersession', 'GLOBAL']

# Baseline V1 (grader historique V1) : 19/39 global, par catégorie 6/13, 3/9, 10/17.
# Source : run V1 historique (results/baseline_integration/baseline_dev39_evaluated.csv,
# non versionné) ; valeurs documentées dans reports/final_evaluation_report.md §5.1
# et reports/baseline_error_analysis.md (archivé). Aucun CSV V1 n'étant présent dans
# le dépôt, ces valeurs restent des constantes documentées — toutes les autres
# valeurs des figures sont lues depuis les CSV de résultats.
BASELINE_V1_CORRECT = 19
BASELINE_V1_TOTAL = 39
BASELINE_V1_BY_CATEGORY = {
    'Unit_Confusion': (6, 13),
    'Multi_Model': (3, 9),
    'Supersession': (10, 17),
}


def load_data():
    """Charge toutes les données nécessaires."""
    # Accuracy comparison
    acc_path = ROOT / "results" / "technical_benchmark" / "baseline_vs_adversarial_accuracy_comparison.csv"
    acc_df = pd.read_csv(acc_path)

    # Adversarial metrics
    adv_metrics_path = ROOT / "results" / "adversarial_numeric_v2" / "adversarial_dev39_metrics.csv"
    adv_metrics = pd.read_csv(adv_metrics_path)

    # Baseline metrics
    base_metrics_path = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_metrics_v2.csv"
    base_metrics = pd.read_csv(base_metrics_path)

    # McNemar results
    mcnemar_path = ROOT / "results" / "statistical_tests" / "mcnemar_results.csv"
    mcnemar = pd.read_csv(mcnemar_path) if mcnemar_path.exists() else None

    # Détail par question (timings par row) — utilisé par la figure 6
    baseline_eval_path = ROOT / "results" / "baseline_integration_v2" / "baseline_dev39_evaluated_v2.csv"
    baseline_eval = pd.read_csv(baseline_eval_path) if baseline_eval_path.exists() else None

    return acc_df, adv_metrics, base_metrics, mcnemar, baseline_eval


def wilson_interval(successes: int, total: int, z: float = 1.96):
    """Intervalle de Wilson pour affichage."""
    if total == 0:
        return 0, 0
    p = successes / total
    z2 = z ** 2
    denom = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denom
    margin = z * np.sqrt(p * (1 - p) / total + z2 / (4 * total ** 2)) / denom
    return max(0, center - margin), min(1, center + margin)


def fig1_global_accuracy(acc_df, adv_metrics, base_metrics):
    """Figure 1: Accuracy globale des 5 configurations avec intervalles de Wilson."""
    fig, ax = plt.subplots(figsize=(10, 6))

    # Valeurs lues depuis results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv
    global_row = acc_df[acc_df['Group'] == 'GLOBAL'].iloc[0]
    total = int(global_row['Total'])
    configs = [
        ('Baseline V1', BASELINE_V1_CORRECT, BASELINE_V1_TOTAL),
        ('Baseline V2', int(global_row['Baseline_V2_Correct']), total),
        ('Adversarial Single', int(global_row['Adv_Single_Correct']), total),
        ('Adversarial Revise', int(global_row['Adv_Revise_Correct']), total),
        ('Adversarial Judge', int(global_row['Adv_Judge_Correct']), total),
    ]

    x_pos = np.arange(len(configs))
    accuracies = [c / t for _, c, t in configs]
    lowers = []
    uppers = []
    for _, c, t in configs:
        l, u = wilson_interval(c, t)
        lowers.append(l)
        uppers.append(u)

    colors = [COLORS[name] for name, _, _ in configs]
    names = [name for name, _, _ in configs]

    bars = ax.bar(x_pos, accuracies, yerr=[np.array(accuracies) - np.array(lowers), np.array(uppers) - np.array(accuracies)],
                  capsize=5, color=colors, edgecolor='black', linewidth=0.8, alpha=0.85)

    # Annotations
    for i, (bar, acc, c, t) in enumerate(zip(bars, accuracies, [c for _, c, _ in configs], [t for _, _, t in configs])):
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.02,
                f'{acc:.1%}\n({c}/{t})', ha='center', va='bottom', fontsize=10, fontweight='bold')

    ax.set_xticks(x_pos)
    ax.set_xticklabels(names, rotation=15, ha='right', fontsize=11)
    ax.set_ylabel('Accuracy', fontsize=12)
    ax.set_ylim(0, 1.15)
    ax.set_title('Accuracy Globale — 5 Configurations (39 questions DEV)\nIntervalles de Wilson 95%', fontsize=13, fontweight='bold', pad=15)
    ax.axhline(y=0.5, color='gray', linestyle='--', alpha=0.5, linewidth=0.8)

    # Grille horizontale seulement
    ax.yaxis.grid(True, alpha=0.3)
    ax.xaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    plt.savefig(FIG_DIR / 'comparison_global.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 1 saved: comparison_global.png")


def fig2_accuracy_by_category(adv_metrics, base_metrics):
    """Figure 2: Accuracy par catégorie pour chaque configuration."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    categories = ['Unit_Confusion', 'Multi_Model', 'Supersession', 'GLOBAL']
    config_names = ['Single', 'Revise', 'Judge']

    for idx, cat in enumerate(categories):
        ax = axes[idx]

        # Baseline V2
        base_row = base_metrics[base_metrics['Group'] == cat].iloc[0]
        base_acc = base_row['Accuracy']
        base_correct = base_row['Correct']
        base_total = base_row['Total']
        base_l, base_u = wilson_interval(base_correct, base_total)

        # Adversarial
        adv_rows = adv_metrics[adv_metrics['Group'] == cat]

        x_pos = np.arange(4)  # Baseline V2 + 3 Adversarial
        accuracies = [base_acc]
        lowers = [base_l]
        uppers = [base_u]
        labels = ['Baseline V2']
        colors = [COLORS['Baseline V2']]

        for config in config_names:
            row = adv_rows[adv_rows['Configuration'] == config].iloc[0]
            accuracies.append(row['Accuracy'])
            lowers.append(row['Wilson_95_Lower'])
            uppers.append(row['Wilson_95_Upper'])
            labels.append(f'Adv. {config}')
            colors.append(COLORS[f'Adversarial {config}'])

        bars = ax.bar(x_pos, accuracies,
                      yerr=[np.array(accuracies) - np.array(lowers), np.array(uppers) - np.array(accuracies)],
                      capsize=4, color=colors, edgecolor='black', linewidth=0.6, alpha=0.85)

        for bar, acc, c, t in zip(bars, accuracies,
                                  [base_correct] + [row['Correct'] for _, row in adv_rows.iterrows()],
                                  [base_total] + [row['Total'] for _, row in adv_rows.iterrows()]):
            ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.02,
                    f'{acc:.0%}\n({c}/{t})', ha='center', va='bottom', fontsize=9, fontweight='bold')

        ax.set_xticks(x_pos)
        ax.set_xticklabels(labels, rotation=20, ha='right', fontsize=9)
        ax.set_ylim(0, 1.15)
        ax.set_title(f'{cat} (n={base_total})', fontsize=11, fontweight='bold')
        ax.axhline(y=0.5, color='gray', linestyle='--', alpha=0.5, linewidth=0.6)
        ax.yaxis.grid(True, alpha=0.3)
        ax.xaxis.grid(False)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)

    fig.suptitle('Accuracy par Catégorie — Baseline V2 vs Adversarial (3 configurations)\nIntervalles de Wilson 95%', fontsize=13, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(FIG_DIR / 'comparison_by_category.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 2 saved: comparison_by_category.png")


def fig3_baseline_v1_vs_v2(base_metrics):
    """Figure 3: Évolution Baseline V1 → V2."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Gauche: Globale
    ax = axes[0]

    # Valeurs lues depuis baseline_dev39_metrics_v2.csv (V2) ;
    # V1 : constantes documentées (aucun CSV V1 versionné — voir en-tête du module).
    global_row = base_metrics[base_metrics['Group'] == 'GLOBAL'].iloc[0]
    total = int(global_row['Total'])
    v1_c, v2_c = BASELINE_V1_CORRECT, int(global_row['Correct'])
    v1_acc, v2_acc = v1_c / BASELINE_V1_TOTAL, float(global_row['Accuracy'])
    v1_l, v1_u = wilson_interval(v1_c, BASELINE_V1_TOTAL)
    v2_l, v2_u = wilson_interval(v2_c, total)

    x_pos = [0, 1]
    accs = [v1_acc, v2_acc]
    lowers = [v1_l, v2_l]
    uppers = [v1_u, v2_u]
    labels = ['Baseline V1', 'Baseline V2']
    colors = [COLORS['Baseline V1'], COLORS['Baseline V2']]

    bars = ax.bar(x_pos, accs, yerr=[np.array(accs)-np.array(lowers), np.array(uppers)-np.array(accs)],
                  capsize=5, color=colors, edgecolor='black', linewidth=0.8, alpha=0.85)

    for bar, acc, c in zip(bars, accs, [v1_c, v2_c]):
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.02,
                f'{acc:.1%}\n({c}/{total})', ha='center', va='bottom', fontsize=11, fontweight='bold')

    # Annotation du gain
    gain = v2_acc - v1_acc
    ax.annotate(f'+{gain:.1%}', xy=(0.5, max(accs) + 0.05), xytext=(0.5, max(accs) + 0.1),
                ha='center', fontsize=12, fontweight='bold', color=COLORS['Baseline V2'],
                arrowprops=dict(arrowstyle='->', color=COLORS['Baseline V2'], lw=2))

    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=11)
    ax.set_ylim(0, 0.85)
    ax.set_ylabel('Accuracy', fontsize=11)
    ax.set_title('Globale (39 questions)', fontsize=11, fontweight='bold')
    ax.yaxis.grid(True, alpha=0.3)
    ax.xaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    # Droite: Par catégorie
    ax = axes[1]
    cats = ['Unit_Confusion', 'Multi_Model', 'Supersession']
    v1_vals = []
    v2_vals = []
    totals = []
    for cat in cats:
        v1_c_cat, v1_t_cat = BASELINE_V1_BY_CATEGORY[cat]
        v1_vals.append(v1_c_cat / v1_t_cat)
        cat_row = base_metrics[base_metrics['Group'] == cat].iloc[0]
        v2_vals.append(float(cat_row['Accuracy']))
        totals.append(int(cat_row['Total']))

    x = np.arange(len(cats))
    width = 0.35

    bars1 = ax.bar(x - width/2, v1_vals, width, label='Baseline V1', color=COLORS['Baseline V1'], alpha=0.85, edgecolor='black', linewidth=0.6)
    bars2 = ax.bar(x + width/2, v2_vals, width, label='Baseline V2', color=COLORS['Baseline V2'], alpha=0.85, edgecolor='black', linewidth=0.6)

    for bars, vals, ts in [(bars1, v1_vals, totals), (bars2, v2_vals, totals)]:
        for bar, val, t in zip(bars, vals, ts):
            ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.015,
                    f'{val:.0%}\n(/ {t})', ha='center', va='bottom', fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=10)
    ax.set_ylim(0, 0.95)
    ax.set_ylabel('Accuracy', fontsize=11)
    ax.set_title('Par Catégorie', fontsize=11, fontweight='bold')
    ax.legend(fontsize=10)
    ax.yaxis.grid(True, alpha=0.3)
    ax.xaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    fig.suptitle('Évolution Baseline V1 → V2\n(Corrections ciblées IDs 24, 64, 100)', fontsize=13, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(FIG_DIR / 'baseline_v1_vs_v2.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 3 saved: baseline_v1_vs_v2.png")


def fig4_confidence_intervals(acc_df):
    """Figure 4: Intervalles de confiance détaillés."""
    fig, ax = plt.subplots(figsize=(10, 6))

    # Préparer les données
    configs = ['Baseline V2', 'Adversarial Single', 'Adversarial Revise', 'Adversarial Judge']
    colors = [COLORS[c] for c in configs]

    y_pos = np.arange(len(configs))

    for i, config in enumerate(configs):
        row = acc_df[acc_df['Group'] == 'GLOBAL'].iloc[0]
        if config == 'Baseline V2':
            acc = row['Baseline_V2_Accuracy']
            l = row['Baseline_V2_Wilson_Lower']
            u = row['Baseline_V2_Wilson_Upper']
        elif config == 'Adversarial Single':
            acc = row['Adv_Single_Accuracy']
            l = row['Adv_Single_Wilson_95_Lower']
            u = row['Adv_Single_Wilson_95_Upper']
        elif config == 'Adversarial Revise':
            acc = row['Adv_Revise_Accuracy']
            l = row['Adv_Revise_Wilson_95_Lower']
            u = row['Adv_Revise_Wilson_95_Upper']
        else:  # Judge
            acc = row['Adv_Judge_Accuracy']
            l = row['Adv_Judge_Wilson_95_Lower']
            u = row['Adv_Judge_Wilson_95_Upper']

        # Barre d'erreur
        ax.plot([l, u], [i, i], color=colors[i], linewidth=3, alpha=0.7)
        # Point central
        ax.plot(acc, i, 'o', color=colors[i], markersize=10, markeredgecolor='black', markeredgewidth=1)
        # Annotation
        ax.text(u + 0.01, i, f'{acc:.1%} [{l:.1%}, {u:.1%}]', va='center', fontsize=10, color=colors[i], fontweight='bold')

    ax.set_yticks(y_pos)
    ax.set_yticklabels(configs, fontsize=11)
    ax.set_xlabel('Accuracy', fontsize=12)
    ax.set_xlim(0.3, 1.02)
    ax.set_title('Intervalles de Confiance Wilson 95% — Niveau Global (39 DEV)', fontsize=13, fontweight='bold', pad=15)
    ax.axvline(x=0.5, color='gray', linestyle='--', alpha=0.5)
    ax.xaxis.grid(True, alpha=0.3)
    ax.yaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    plt.savefig(FIG_DIR / 'confidence_intervals.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 4 saved: confidence_intervals.png")


def fig5_mcnemar_results(mcnemar_df):
    """Figure 5: Résultats du test de McNemar (autant de camemberts que de comparaisons)."""
    if mcnemar_df is None:
        return

    n = len(mcnemar_df)
    if n == 0:
        return

    fig, axes = plt.subplots(1, n, figsize=(5 * n, 5))
    if n == 1:
        axes = [axes]

    for idx, (_, row) in enumerate(mcnemar_df.iterrows()):
        ax = axes[idx]

        # Données
        b = row['discordant_b']
        c = row['discordant_c']
        total = row['total_questions']
        p_val = row['recommended_p_value']
        significant = row['significant_at_5pct']

        # Diagramme de discordances
        labels = [f'Baseline wrong\nAdversarial correct\n(b={b})', f'Baseline correct\nAdversarial wrong\n(c={c})',
                  f'Concordant\n({total - b - c})']
        sizes = [b, c, total - b - c]
        colors_pie = ['#e74c3c', '#3498db', '#95a5a6']
        explode = (0.05, 0.05, 0)

        wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors_pie, explode=explode,
                                           autopct='%1.0f%%', startangle=90, textprops={'fontsize': 9})

        for autotext in autotexts:
            autotext.set_fontweight('bold')
            autotext.set_color('white')

        title = row['comparison'].replace('Baseline V2 vs ', '')
        sig_text = "SIGNIFICATIF" if significant else "Non significatif"
        ax.set_title(f'{title}\nMcNemar exact p = {p_val:.4f}  ({sig_text})', fontsize=10, fontweight='bold')

    fig.suptitle('Test de McNemar — Discordances Appariées (39 DEV)\nMéthode: Exact binomial (b+c ≤ 25)', fontsize=12, fontweight='bold', y=1.05)
    plt.tight_layout()
    plt.savefig(FIG_DIR / 'mcnemar_results.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 5 saved: mcnemar_results.png")


def fig6_timing_breakdown(base_metrics, baseline_eval):
    """Figure 6: Décomposition des temps (Baseline V2 mesurée)."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Gauche: Temps moyens par composant — lus depuis baseline_dev39_metrics_v2.csv ;
    # écarts-types et médianes calculés depuis baseline_dev39_evaluated_v2.csv (par question).
    ax = axes[0]
    global_row = base_metrics[base_metrics['Group'] == 'GLOBAL'].iloc[0]
    components = ['Retrieval\nRAG', 'Génération\nLLM', 'Total']
    mean_cols = ['Mean_Retrieval_Time_s', 'Mean_Generation_Time_s', 'Mean_Total_Time_s']
    means = [float(global_row[c]) for c in mean_cols]

    time_cols = ['Retrieval_Time_s', 'Generation_Time_s', 'Total_Time_s']
    if baseline_eval is None:
        raise ValueError(
            "Figure 6 impossible : baseline_dev39_evaluated_v2.csv est absent. "
            "Les ecarts-types et medianes ne peuvent etre substitués par zero ou par les moyennes."
        )
    missing_cols = [c for c in time_cols if c not in baseline_eval.columns]
    if missing_cols:
        raise ValueError(
            f"Figure 6 : colonnes manquantes dans baseline_dev39_evaluated_v2.csv : {missing_cols}"
        )
    stds = []
    medians = []
    for c in time_cols:
        series = pd.to_numeric(baseline_eval[c], errors='coerce').dropna()
        if len(series) < 2:
            raise ValueError(
                f"Figure 6 : donnees insuffisantes pour la colonne '{c}' "
                f"({len(series)} valeur(s) non nulle ; au moins 2 requises pour l'ecart-type)."
            )
        stds.append(float(series.std()))
        medians.append(float(series.median()))
    colors_bar = ['#3498db', '#e74c3c', '#27ae60']

    x_pos = np.arange(len(components))
    bars = ax.bar(x_pos, means, yerr=stds, capsize=5, color=colors_bar, alpha=0.85, edgecolor='black', linewidth=0.6)

    for bar, mean, median in zip(bars, means, medians):
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.05,
                f'μ={mean:.3f}s\nMdn={median:.3f}s', ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax.set_xticks(x_pos)
    ax.set_xticklabels(components, fontsize=10)
    ax.set_ylabel('Temps (secondes)', fontsize=11)
    ax.set_title('Baseline V2 — Temps par Composant (39 DEV)\nMistral 7B Q4_K_M + RAG ChromaDB', fontsize=11, fontweight='bold')
    ax.yaxis.grid(True, alpha=0.3)
    ax.xaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    # Droite: Temps par catégorie — lus depuis baseline_dev39_metrics_v2.csv
    ax = axes[1]
    cat_groups = ['Unit_Confusion', 'Multi_Model', 'Supersession']
    cats = []
    retrieval = []
    generation = []
    total_t = []
    for cat in cat_groups:
        cat_row = base_metrics[base_metrics['Group'] == cat].iloc[0]
        cats.append(f"{cat}\n(n={int(cat_row['Total'])})")
        retrieval.append(float(cat_row['Mean_Retrieval_Time_s']))
        generation.append(float(cat_row['Mean_Generation_Time_s']))
        total_t.append(float(cat_row['Mean_Total_Time_s']))

    x = np.arange(len(cats))
    width = 0.25

    ax.bar(x - width, retrieval, width, label='Retrieval', color='#3498db', alpha=0.85, edgecolor='black', linewidth=0.5)
    ax.bar(x, generation, width, label='Génération', color='#e74c3c', alpha=0.85, edgecolor='black', linewidth=0.5)
    ax.bar(x + width, total_t, width, label='Total', color='#27ae60', alpha=0.85, edgecolor='black', linewidth=0.5)

    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=9)
    ax.set_ylabel('Temps moyen (s)', fontsize=11)
    ax.set_title('Baseline V2 — Temps par Catégorie', fontsize=11, fontweight='bold')
    ax.legend(fontsize=9)
    ax.yaxis.grid(True, alpha=0.3)
    ax.xaxis.grid(False)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    fig.suptitle('Benchmarking Technique — Baseline V2 (Mesures Réelles)', fontsize=13, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(FIG_DIR / 'timing_breakdown.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Figure 6 saved: timing_breakdown.png")


def main():
    print("=" * 60)
    print("GÉNÉRATION DES FIGURES POUR LE RAPPORT FINAL")
    print("=" * 60)

    acc_df, adv_metrics, base_metrics, mcnemar, baseline_eval = load_data()

    print("\nFigure 1: Accuracy globale...")
    fig1_global_accuracy(acc_df, adv_metrics, base_metrics)

    print("Figure 2: Accuracy par catégorie...")
    fig2_accuracy_by_category(adv_metrics, base_metrics)

    print("Figure 3: Baseline V1 vs V2...")
    fig3_baseline_v1_vs_v2(base_metrics)

    print("Figure 4: Intervalles de confiance...")
    fig4_confidence_intervals(acc_df)

    print("Figure 5: Test de McNemar...")
    fig5_mcnemar_results(mcnemar)

    print("Figure 6: Décomposition des temps...")
    fig6_timing_breakdown(base_metrics, baseline_eval)

    print(f"\nToutes les figures sauvegardées dans: {FIG_DIR}")
    print("Terminé!")


if __name__ == "__main__":
    main()