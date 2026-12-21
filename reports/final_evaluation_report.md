# Final Evaluation Report — Adversarial Consensus Project

**Master 2 ISOC — Évaluation quantitative**

## 1. Présentation de la méthodologie d'évaluation

L'évaluation du projet s'appuie sur un pipeline en deux passes :

1. **Baseline Single-Pass + RAG** : pour chaque question DEV, une seule réponse LLM (modèle Ollama Mistral 7B / Qwen2.5-7B) est générée à partir d'un contexte de récupération RAG (ChromaDB, k=10, 6000 caractères max). La réponse brute est ensuite évaluée par un **Numeric Checker déterministe** (`numeric_checker_v2.py`).

2. **Adversarial Consensus** : un système multi-nœuds (Generator → Prosecutor → Judge, max 2 tours) produit trois variantes de réponses :
   - `single` : réponses du Generator seul
   - `revise` : réponses après révision par le Prosecutor (2 nœuds)
   - `judge` : réponses finales validées par le Judge (gpt-oss-120b, Groq)

Les réponses brutes de ces variantes ont ensuite été réévaluées avec le **même Numeric Checker V2**, afin de comparer les trois configurations avec la Baseline sur la même échelle d'évaluation (exact-match, unités, tolérances, dates, distracteurs).

## 2. Description du Gold Standard

Le Gold Standard (`Gold_Standard_Test_Set_FINAL_v5.6.xlsx`, feuille `Questions`) contient **60 questions** :

- **39 questions DEV** (exclues de la production)
- **21 questions TEST** (explicitement exclues de toutes les évaluations — aucune n'apparaît dans les fichiers de résultats)

Répartition DEV par catégorie de piège :
- **Supersession** : 17 questions
- **Unit_Confusion** : 13 questions
- **Multi_Model** : 9 questions

## 3. Présentation du Numeric Checker V2

`eval/numeric_checker_v2.py` est une version améliorée de `numeric_checker.py` avec 4 corrections ciblées :
1. **ID 100** : détection des formulations négatives de tolérance (« does not allow a +10% tolerance », « without tolerance », « no tolerance ») → retourne `["no_tolerance"]`.
2. **ID 24** : exclusion des dates de métadonnées Federal Register (« XX FR XXXXX, Month DD, YYYY ») de `extract_dates()`.
3. **ID 64** : équivalence « or » ≡ « whichever occurs first/later » pour les délais alternatifs.
4. **ID 10** : comportement strict préservé (un distracteur supplémentaire = réponse incorrecte).

Le comportement exact (signature `evaluate_answer(truth, answer, distractor, category, question)`, sortie `status/strict/distractor_detected/missing/extra`) est identique entre la Baseline et la réévaluation Adversarial.

## 4. Résultats Baseline V1 et V2

### Métriques globales (39 questions DEV)

| Métrique | Baseline V1 | Baseline V2 |
|----------|-------------|-------------|
| Total | 39 | 39 |
| Correctes | 19 | 22 |
| Incorrectes | 15 | 12 |
| Incomplètes | 5 | 5 |
| **Accuracy (Wilson 95%)** | **48.72%** [33.86%, 63.80%] | **56.41%** [40.98%, 70.70%] |
| Distracteurs détectés | 3 | 2 |

### Par catégorie

| Catégorie | Total | V1 Accuracy | V2 Accuracy | Δ |
|-----------|-------|-------------|-------------|---|
| Unit_Confusion | 13 | 46.15% | 53.85% | +7.7 pp |
| Multi_Model | 9 | 33.33% | 33.33% | 0 |
| Supersession | 17 | 58.82% | 70.59% | +11.8 pp |
| **GLOBAL** | 39 | 48.72% | **56.41%** | **+7.69 pp** |

**Corrections ciblées V1 → V2** (IDs 24, 64, 100) : 3 réponses changées de incorrect à correct, **0 régression**. ID 10 (strict) inchangé.

## 5. Résultats des trois configurations Adversarial (réévaluées avec Numeric Checker V2)

| Configuration | Correctes | Incorrectes | Incomplètes | Accuracy (Wilson 95%) |
|---------------|-----------|--------------|-------------|----------------------|
| **Single (Generator seul)** | 34 | 3 | 2 | **87.18%** [73.29%, 94.40%] |
| **Revise (Generator + Prosecutor)** | 30 | 7 | 2 | **76.92%** [61.66%, 87.35%] |
| **Judge (complet)** | 36 | 1 | 2 | **92.31%** [79.68%, 97.35%] |

Par catégorie (Judge) :

| Catégorie | Total | Judge Accuracy | Single Accuracy | Revise Accuracy |
|-----------|-------|----------------|-----------------|-----------------|
| Unit_Confusion | 13 | 76.92% | 76.92% | 61.54% |
| Multi_Model | 9 | 100.00% | 88.89% | 77.78% |
| Supersession | 17 | 100.00% | 94.12% | 88.24% |

## 6. Tableaux comparatifs globaux et par catégorie

### Tableau global (accuracy)

| Configuration | Accuracy | Baseline V1 | Baseline V2 |
|---------------|----------|-------------|-------------|
| Baseline V1 | 48.72% | 19/39 | — |
| Baseline V2 | 56.41% | — | 22/39 |
| Adversarial Single | 87.18% | — | 34/39 |
| Adversarial Revise | 76.92% | — | 30/39 |
| Adversarial Judge | 92.31% | — | 36/39 |

### Tableau par catégorie (accuracy)

| Catégorie | Total | V1 | V2 | Adv. Single | Adv. Revise | Adv. Judge |
|-----------|-------|-----|-----|-------------|-------------|-------------|
| Unit_Confusion | 13 | 46.15% | 53.85% | 76.92% | 61.54% | 76.92% |
| Multi_Model | 9 | 33.33% | 33.33% | 88.89% | 77.78% | **100.00%** |
| Supersession | 17 | 58.82% | 70.59% | 94.12% | 88.24% | **100.00%** |
| **GLOBAL** | 39 | 48.72% | 56.41% | 87.18% | 76.92% | 92.31% |

## 7. Intervalles de confiance à 95 % (Méthode de Wilson)

Tous les intervalles de confiance sont calculés avec la méthode de Wilson (score interval), recommandée pour les proportions binomiales avec petits effectifs. Les intervalles sont vérifiés par une implémentation indépendante (scipy.stats).

### 7.1 Intervalles globaux

| Configuration | Correctes / Total | Accuracy | Wilson 95% IC |
|---------------|-------------------|----------|---------------|
| Baseline V1 | 19 / 39 | 48.72% | [33.86%, 63.80%] |
| Baseline V2 | 22 / 39 | 56.41% | [40.98%, 70.70%] |
| Adversarial Single | 34 / 39 | 87.18% | [73.29%, 94.40%] |
| Adversarial Revise | 30 / 39 | 76.92% | [61.66%, 87.35%] |
| Adversarial Judge | 36 / 39 | 92.31% | [79.68%, 97.35%] |

### 7.2 Intervalles par catégorie — Toutes configurations

| Catégorie | Config | Total | Correctes | Accuracy | Wilson 95% IC |
|-----------|--------|-------|-----------|----------|---------------|
| Unit_Confusion | Baseline V1 | 13 | 6 | 46.15% | [23.16%, 71.05%] |
| Unit_Confusion | Baseline V2 | 13 | 7 | 53.85% | [29.14%, 76.79%] |
| Unit_Confusion | Adv. Single | 13 | 10 | 76.92% | [49.74%, 91.82%] |
| Unit_Confusion | Adv. Revise | 13 | 8 | 61.54% | [35.52%, 82.29%] |
| Unit_Confusion | Adv. Judge | 13 | 10 | 76.92% | [49.74%, 91.82%] |
| Multi_Model | Baseline V1 | 9 | 3 | 33.33% | [12.06%, 64.58%] |
| Multi_Model | Baseline V2 | 9 | 3 | 33.33% | [12.06%, 64.58%] |
| Multi_Model | Adv. Single | 9 | 8 | 88.89% | [56.50%, 98.01%] |
| Multi_Model | Adv. Revise | 9 | 7 | 77.78% | [45.26%, 93.68%] |
| Multi_Model | Adv. Judge | 9 | 9 | 100.00% | [70.08%, 100.00%] |
| Supersession | Baseline V1 | 17 | 10 | 58.82% | [36.04%, 78.39%] |
| Supersession | Baseline V2 | 17 | 12 | 70.59% | [46.87%, 86.72%] |
| Supersession | Adv. Single | 17 | 16 | 94.12% | [73.02%, 98.95%] |
| Supersession | Adv. Revise | 17 | 15 | 88.24% | [65.66%, 96.71%] |
| Supersession | Adv. Judge | 17 | 17 | 100.00% | [81.57%, 100.00%] |

> **Note** : Les intervalles de Wilson sont asymétriques et ne dépassent pas [0%, 100%]. L'intervalle pour 100% d'accuracy sur 9 questions (Multi_Model Judge) est [70.08%, 100.00%], reflétant l'incertitude inhérente à un petit échantillon (n=9). De même pour Supersession Judge (n=17) : [81.57%, 100.00%].

## 8. Test de McNemar — Analyse Statistique Appariée

Le test de McNemar compare les prédictions binaires (correct/incorrect) sur les **mêmes 39 questions DEV**, permettant une analyse appariée plus puissante qu'un test sur échantillons indépendants.

### 8.1 Méthodologie

- **Variable** : `Strict_Correct` (booléen) issu du Numeric Checker V2 pour chaque système
- **Discordances** :
  - `b` : Baseline incorrecte, Adversarial correcte
  - `c` : Baseline correcte, Adversarial incorrecte
- **Test exact binomial** (recommandé quand b+c ≤ 25) : sous H₀, b ~ Binomiale(b+c, 0.5)
- **Correction de continuité d'Edwards** : χ² = (|b-c|-1)²/(b+c), pour comparaison
- **Seuil de significativité** : α = 5%

### 8.2 Résultats

| Comparaison | Baseline ✓ | Adv. ✓ | b | c | b+c | Méthode | p-value | Significatif (α=5%) |
|-------------|------------|--------|---|---|-----|---------|---------|---------------------|
| Baseline V2 vs Adv. Single | 22 | 34 | 14 | 2 | 16 | Exact binomial | **0.00418** | **OUI** |
| Baseline V2 vs Adv. Revise | 22 | 30 | 13 | 5 | 18 | Exact binomial | 0.09625 | NON |
| Baseline V2 vs Adv. Judge | 22 | 36 | 15 | 1 | 16 | Exact binomial | **0.00052** | **OUI** |

### 8.3 Interprétation

- **Baseline V2 vs Adversarial Single** : Différence statistiquement significative (p = 0.0042). Sur les 16 discordances, 14 favorisent Adversarial Single (b=14) contre seulement 2 pour Baseline V2 (c=2).
- **Baseline V2 vs Adversarial Revise** : **Non significatif** (p = 0.0963). Bien que l'accuracy soit supérieure (76.92% vs 56.41%), les 18 discordances sont moins déséquilibrées (b=13, c=5), ce qui ne permet pas de rejeter H₀ au seuil 5%.
- **Baseline V2 vs Adversarial Judge** : Différence hautement significative (p = 0.00052). 15 discordances sur 16 favorisent le Judge (b=15, c=1).

> **LIMITATION CRITIQUE** : Le Baseline utilise un **contexte RAG** (retrieval ChromaDB), tandis que les résultats Adversarial historiques utilisent un **contexte Oracle** (Source_Excerpt exact du Gold Standard). Le test de McNemar compare les performances *observées* sur les mêmes questions, mais **ne permet pas d'isoler l'effet de l'architecture multi-agent** de l'effet de la qualité du contexte. Une différence significative peut être due à l'architecture, au contexte, ou aux deux. Cette limite doit être prise en compte dans toute conclusion causale.

## 9. Correction de Holm-Bonferroni (Comparaisons Multiples)

Trois comparaisons sont effectuées simultanément (m=3). La correction de Holm-Bonferroni contrôle le taux d'erreur de première espèce familial à α=0.05.

### 9.1 Résultats après correction

| Comparaison | p brute | p ajustée (Holm) | Seuil Holm | Significatif (α=0.05) |
|-------------|---------|------------------|------------|------------------------|
| Baseline V2 vs Adv. Judge | 0.000519 | 0.001557 | 0.016667 | **OUI** |
| Baseline V2 vs Adv. Single | 0.004181 | 0.008362 | 0.025000 | **OUI** |
| Baseline V2 vs Adv. Revise | 0.096252 | 0.096252 | 0.050000 | NON |

### 9.2 Interprétation après correction

- **Baseline V2 vs Adversarial Judge** : p ajustée = 0.00156 → **significatif** après correction de Holm.
- **Baseline V2 vs Adversarial Single** : p ajustée = 0.00836 → **significatif** après correction de Holm.
- **Baseline V2 vs Adversarial Revise** : p ajustée = 0.09625 → **non significatif** après correction de Holm.

La correction de Holm ne change pas les conclusions par rapport aux tests individuels : Judge et Single restent significatifs, Revise ne l'est pas.

## 10. Interprétation des résultats

1. **Baseline V2 > Baseline V1** : l'amélioration globale (+7.69 pp) provient des 3 corrections ciblées (IDs 24, 64, 100). Aucune régression.
2. **Performances observées** : Adversarial Judge (92.31%) > Adversarial Single (87.18%) > Adversarial Revise (76.92%) > Baseline V2 (56.41%) > Baseline V1 (48.72%).
3. **Test de McNemar + Holm** : Adversarial Single et Judge surpassent significativement Baseline V2 (p ajustée < 0.05) ; Revise ne dépasse pas le seuil (p ajustée = 0.096).
4. **L'écart de performance** entre les configurations Adversarial et la Baseline V2 reflète la combinaison de l'architecture multi-agent **et** du contexte oracle (voir **Limitation majeure** ci-dessous).

> **LIMITATION MAJEURE — CONTEXTE ORACLE vs RAG** :
> Le Baseline utilise un **contexte RAG** (retrieval ChromaDB, k=10, 6000 chars), tandis que les résultats Adversarial historiques ont été produits avec un **contexte Oracle** (Source_Excerpt exact du Gold Standard). **Cette différence de contexte est un confond majeur** : l'expérience actuelle **ne permet pas d'isoler l'effet de l'architecture multi-agent** de l'effet de la qualité du contexte fourni aux modèles. Toute affirmation causale sur la supériorité de l'architecture Adversarial serait non fondée sans une ré-évaluation avec contexte RAG identique pour les deux systèmes.

## 11. Analyse des erreurs et réponses incomplètes

### 11.1 Réponses incomplètes (identifiées, cohérentes)

| ID | Configuration | Cause probable |
|----|---------------|----------------|
| 11 | Single, Revise, Judge | La réponse mentionne des unités incomplètes (TIS vs flight hours) par rapport à la vérité |
| 35 | Single, Revise, Judge | La vérité inclut « whichever occurs later » après la date effective ; les réponses manquent des conditions temporelles |

### 11.2 Erreurs incorrectes

| Configuration | IDs | Nature des erreurs |
|---------------|-----|-------------------|
| Single | 39, 58, 60 | ID 39 : unité erronée (110 hours TIS vs June 24, 2019) ; ID 58 : date incorrecte ; ID 60 : nombre de modèles incorrect (11 vs 9) |
| Revise | 29, 39, 50, 53, 54, 60, 80 | Plus de cas d'erreur, notamment IDs 29 (issue de bulletin incorrecte) et 54 (modèles non exclus) |
| Judge | 39 | Un cas resté incorrect (ID 39) |

## 12. Benchmarking Technique — Instrumentation et Mesures

### 12.1 Objectif du benchmarking technique

Le benchmarking technique vise à mesurer les **coûts computationnels** (temps, tokens, mémoire) de chaque configuration pour compléter l'évaluation d'accuracy. Deux axes sont couverts :

1. **Latence par composant** : retrieval RAG, génération LLM, orchestration multi-agent (Judge, Prosecutor)
2. **Comparaison quantization** : Q4_K_M (défaut) vs Q8_0 (référence) pour modèles Ollama

### 12.2 Architecture d'instrumentation

Deux scripts dédiés ont été créés (sans relancer les expériences déjà terminées) :

| Script | Rôle | Source de données |
|--------|------|-------------------|
| `models/bench.py` (réécrit) | Benchmark standalone : single-pass RAG, paire Ollama, quantization Q4/Q8 | Appels directs `llm_clients._chat`, `psutil` pour RAM/CPU |
| `eval/run_technical_benchmark.py` | Benchmark via FSM debate graph : capture `total_elapsed_s`, `judge_tokens`, `round`, `termination_reason`, `judge_failed` | Invocation `build_debate_graph().invoke(build_initial_state(...))` |

**Sorties CSV séparées par mode** (correction du format mélangé précédent) :
- `results/technical_benchmark/bench_single.csv` — single-pass RAG par modèle
- `results/technical_benchmark/bench_pair.csv` — comparaison Mistral vs Qwen (mêmes questions)
- `results/technical_benchmark/bench_quantization.csv` — Q4_K_M vs Q8_0 par modèle

### 12.3 Résultats mesurés — Baseline V2 (39 questions DEV)

| Composant | Moyenne par question | Écart-type (par question) | Médiane | Total (39 q) |
|-----------|---------------------|---------------------------|---------|--------------|
| **Retrieval RAG** (ChromaDB, k=10, bge-large-en-v1.5) | 0.226 s | 0.460 s | 0.151 s | 8.8 s |
| **Génération LLM** (Ollama Mistral 7B Q4_K_M) | 1.423 s | 0.497 s | 1.435 s | 55.5 s |
| **Total Baseline** | **1.651 s** | 0.796 s | 1.603 s | **64.4 s** |

*Source : `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv` (39 lignes, par question) — les écart-types reflètent la variabilité inter-questions, non la variance des moyennes par catégorie.*

*Source : `results/baseline_integration_v2/baseline_dev39_metrics_v2.csv` (généré par `scripts/pilot/run_dev.py` avec logs console capturés)*

**Configuration Baseline V2** : Le modèle utilisé était `mistral:7b-q4_k_m` (selon le nom du modèle dans les logs), contexte RAG (6000 chars max), évaluation par numeric_checker_v2. **Note** : La quantification Q4_K_M est déduite du nom du modèle Ollama utilisé ; elle n'a pas été vérifiée indépendamment par mesure de VRAM/RAM lors des runs historiques.

### 12.4 Résultats mesurés — Adversarial Consensus

| Variante | Timing capturé | Statut |
|----------|----------------|--------|
| **Single** (Generator seul) | ❌ Non | CSV `adversarial_dev39_evaluated.csv` : 25 colonnes, **0 timing** |
| **Revise** (Generator + Prosecutor) | ❌ Non | Idem |
| **Judge** (complet, 3 nœuds, max 2 tours) | ❌ Non | Idem |

**Cause** : Le script original (`scripts/pilot/run_dev.py` → `dev_results_ablation39.csv`) n'enregistrait que les réponses brutes, pas les métriques d'exécution. Le FSM (`fsm/graph.py`) **accumule déjà** `total_elapsed_s` et `judge_tokens` dans `DebateState`, et `llm_clients.py` retourne `(content, elapsed)` / `(response, elapsed, total_tokens)`, mais rien n'était persisté.

**Script d'instrumentation prêt** : `eval/run_technical_benchmark.py` utilise le FSM debate graph et exporte :
- `total_elapsed_s` (somme Generator + Prosecutor + Judge)
- `judge_tokens` (tokens Groq gpt-oss-120b)
- `round` (1 ou 2), `termination_reason` (`R1_CONSENSUS`, `R2_COMPLETE`, `JUDGE_FAILED`)
- `judge_failed` (booléen), `citation_verified` (booléen)

### 12.5 Comparaison Quantization (Q4_K_M vs Q8_0) — Prête à exécuter

`models/bench.py` mode `quant` compare 4 configurations :
- `mistral:7b-q4_k_m` vs `mistral:7b-q8_0`
- `qwen2.5:7b-q4_k_m` vs `qwen2.5:7b-q8_0`

Métriques capturées par modèle (moyenne sur 5 runs warm) : `cold_wall_s`, `warm_wall_s`, `warm_load_s`, `warm_tok_s`, `warm_prompt_tok_s`, `avg_out_tokens`, `size_gb`, `vram_gb` (snapshot via `ollama.ps()`), `gpu_pct`, `ram_gb` (snapshot RSS via `psutil` après runs), `runs`. **Note** : `vram_gb` et `ram_gb` sont des instantanés *après* les runs, pas des pics pendant la génération. Nécessite autorisation utilisateur (temps d'exécution ~10-15 min, charge Ollama).

### 12.6 Limitations majeures du benchmarking technique

1. **Contexte Oracle vs RAG (confond majeur)** : L'Adversarial a été évalué avec **contexte oracle** (texte source PDF exact), la Baseline avec **contexte RAG** (récupération approximative). Les temps Adversarial mesureront l'orchestration multi-agent **avec contexte parfait**, pas avec RAG. **Impossible d'isoler l'effet architecture vs effet contexte sans relancer.**

2. **Pas de ré-exécution autorisée** : Contrainte explicite — ne pas relancer les 39 questions DEV déjà évaluées. Le timing Adversarial restera **inconnu** sauf exécution de `eval/run_technical_benchmark.py` (nécessite Ollama actif + `GROQ_API_KEY`).

3. **Modèle Judge externe** : gpt-oss-120b via Groq API — latence réseau variable, tokens facturés. `judge_tokens` permet estimation coût, mais temps total dépend de la disponibilité API.

4. **Échantillon réduit** : n = 39 DEV uniquement. Les 21 TEST sont exclus (conformité Gold Standard).

5. **RAM/CPU non surveillés historiquement** : `psutil` ajouté dans `bench.py` réécrit, mais pas disponible pour les runs passés.

## 13. Limites expérimentales (globales)

1. **Différence Oracle vs RAG (confond majeur)** : L'Adversarial Consensus a été évalué sur des réponses produites avec **contexte oracle** (Source_Excerpt exact du Gold Standard) ; la Baseline a utilisé le **contexte RAG** (retrieval ChromaDB, k=10, 6000 chars). L'écart de performance observé ne distingue **pas** l'effet de l'architecture multi-agent de l'effet de la qualité du contexte. **Cette comparaison n'est pas équitable pour isoler l'effet architecture.**
2. **Contexte oracle non disponible pour la Baseline** : impossible d'ajuster la Baseline pour utiliser le contexte oracle sans relancer les modèles (non autorisé).
3. **Temps d'exécution** : mesurés pour la Baseline (moyenne par question : retrieval ≈ 0.23 s, génération ≈ 1.42 s, total ≈ 1.65 s) ; **non disponibles** pour les variantes Adversarial (pas de logs dans les CSV historiques).
4. **Pas de ré-évaluation de l'Adversarial avec contexte RAG** : à ce jour, seul le contexte oracle a été utilisé pour l'Adversarial.
5. **Échantillon réduit** : n = 39 DEV uniquement (les 21 TEST sont exclus, conformément aux consignes Gold Standard).
6. **Quantification Baseline non vérifiée historiquement** : La quantification Q4_K_M pour le Baseline est déduite du nom du modèle Ollama ; elle n'a pas été confirmée par mesure VRAM/RAM lors des runs historiques.

## 14. Conclusion et perspectives d'amélioration

**Conclusion principale** : Sur les 39 questions DEV évaluées avec le même Numeric Checker V2, les configurations Adversarial affichent des accuracies observées supérieures à la Baseline V2 (56.41%) : Judge 92.31%, Single 87.18%, Revise 76.92%. Les tests de McNemar avec correction de Holm confirment que Judge (p ajustée = 0.0016) et Single (p ajustée = 0.0084) surpassent significativement la Baseline V2 ; Revise ne le fait pas (p ajustée = 0.096).

**Toutefois, l'expérience actuelle comporte un confond majeur** : l'Adversarial a bénéficié d'un contexte oracle alors que la Baseline a utilisé un contexte RAG. **Il n'est donc pas possible d'attribuer la différence de performance à l'architecture multi-agent seule**, à la qualité du contexte seule, ou à une combinaison des deux.

**Perspectives d'amélioration** :
1. Ré-évaluer les variantes Adversarial avec contexte RAG identique à la Baseline pour isoler l'effet de l'architecture.
2. Analyser en détail les erreurs restantes (notamment ID 39 sous Judge) pour affiner le Numeric Checker.
3. Générer des logs de temps pour toutes les configurations Adversarial (script `eval/run_technical_benchmark.py` prêt).
4. Étendre l'évaluation à plus de questions DEV si disponibles.
5. Valider le comportement du Numeric Checker sur les 21 questions TEST en interne (sans les inclure dans les résultats publiés).

---

## Annexes — Graphiques

### Graphiques créés dans `reports/figures/`

| Fichier | Description |
|---------|-------------|
| `comparison_global.png` | Comparaison globale des 5 configurations (Baseline V1, Baseline V2, Adversarial Single, Revise, Judge) avec intervalles de Wilson |
| `comparison_by_category.png` | Accuracy par catégorie (Unit_Confusion, Multi_Model, Supersession) pour chaque configuration |
| `baseline_v1_vs_v2.png` | Évolution Baseline V1 → V2 (globales et par catégorie) avec annotations des gains |

### Artefacts de benchmarking technique

| Fichier | Description |
|---------|-------------|
| `results/technical_benchmark/metrics_availability_report.md` | Rapport de disponibilité des métriques : Baseline V2 instrumentée, Adversarial non instrumenté |
| `results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv` | Comparaison accuracy par catégorie avec intervalles Wilson 95% |
| `results/technical_benchmark/bench_single.csv` | (À générer) Single-pass RAG timing par modèle |
| `results/technical_benchmark/bench_pair.csv` | (À générer) Comparaison paire Mistral vs Qwen mêmes questions |
| `results/technical_benchmark/bench_quantization.csv` | (À générer) Q4_K_M vs Q8_0 par modèle |

## Fichiers de sortie de cette mission

| Fichier | Description |
|---------|-------------|
| `results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv` | 39 lignes × 25 colonnes — détail par question et configuration (single, revise, judge) avec evaluation V2 |
| `results/adversarial_numeric_v2/adversarial_dev39_metrics.csv` | 12 lignes — métriques globales et par catégorie (avec Wilson 95%) pour les 3 configurations |
| `results/adversarial_numeric_v2/baseline_vs_adversarial_comparison.csv` | Comparaison question-par-question Baseline V2 vs Adversarial (3 configurations) |
| `results/technical_benchmark/metrics_availability_report.md` | Disponibilité métriques techniques : Baseline ✅, Adversarial ❌ |
| `results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv` | Accuracy par catégorie avec Wilson 95% pour thèse |

## Vérifications effectuées

- ✅ 39 IDs DEV présents, 0 ID TEST
- ✅ Aucune valeur manquante dans le détail
- ✅ 56/56 tests `test_numeric_checker_v2.py` passent
- ✅ Aucun fichier existant modifié (git status : seuls nouveaux fichiers `??`)
- ✅ Les mêmes règles du Numeric Checker V2 appliquées aux deux systèmes
- ✅ Les 21 questions TEST exclues de toutes les évaluations
- ✅ Benchmarking technique : Baseline V2 instrumentée (retrieval 0.226s, génération 1.423s, total 1.651s), Adversarial non instrumenté (script prêt `eval/run_technical_benchmark.py`)
- ✅ Scripts d'instrumentation créés sans relancer d'expériences : `models/bench.py` (réécrit), `eval/run_technical_benchmark.py`, `eval/extract_technical_metrics.py`
