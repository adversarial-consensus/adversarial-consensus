# Dossier de synthèse — Contribution de Salma au projet Adversarial Consensus

**Date :** 2026-12-11
**Branche :** `salma-baseline-grader`
**Rôle :** Interface, Baseline & Benchmarking — sous-système d'évaluation (auto-grader, pipeline d'évaluation, validation statistique)

Ce document récapitule l'intégralité de ma contribution : fichiers développés, architecture, fonctionnement du grader, méthodologie, résultats, limites et points à préparer pour la soutenance.

---

## 1. Liste exacte des fichiers développés

### 1.1 Cœur du sous-système d'évaluation (`eval/`)

| Fichier | Statut | Rôle |
|---|---|---|
| `eval/numeric_checker_v2.py` | Développé | **Auto-grader V2** — évaluateur déterministe (le livrable central) |
| `eval/numeric_checker.py` | Développé | Auto-grader V1 (prédécesseur, rough checker) |
| `eval/numeric_checker_old.py`, `eval/numeric_checker_backup.py`, `eval/numeric_checker_before_correction.py` | Développés | Versions historiques conservées pour traçabilité d'audit |
| `eval/mcnemar_test.py` | Développé | Test de McNemar exact binomial + correction de Holm-Bonferroni (step-down, max cumulatif) |
| `eval/run_evaluation.py` | Développé | **Point d'entrée du pipeline offline en 6 étapes** (`python -m eval.run_evaluation`) — zéro appel modèle |
| `eval/extract_technical_metrics.py` | Développé | Extraction des métriques globales/par catégorie + intervalles de Wilson 95% |
| `eval/create_figures.py` | Développé | Génération des 6 figures (`reports/figures/*.png`) |
| `eval/run_technical_benchmark.py` | Développé | Capture du timing FSM (`total_elapsed_s`, `judge_tokens`, `round`, `termination_reason`) — prêt, non exécuté (bloqué sur Ollama + clé Groq) |
| `eval/baseline_single_pass.py` | Développé (commit `884961c`) | Script du baseline single-pass RAG (retrieval ChromaDB + Mistral 7B) |
| `eval/analyze_baseline.py` | Développé | Analyse d'erreurs du baseline (17 erreurs, 7 causes racines) |
| `eval/answer_cleaner.py` | Développé | Nettoyage conservateur des réponses générées (l'original n'est jamais modifié) |
| `eval/integrate_baseline_results.py`, `eval/integrate_baseline_v2.py` | Développés | Intégration/scoring des sorties baseline avec le checker |
| `eval/reevaluate_adversarial_v2.py` | Développé | Ré-évaluation des réponses adversariales avec le checker V2 |
| `eval/run_benchmark.py` | Développé | Placeholder vide (non utilisé) |

### 1.2 Tests

| Fichier | Contenu |
|---|---|
| `tests/test_numeric_checker_v2.py` | **69 tests** (50 checker + 19 Holm-Bonferroni) — tous passants |

### 1.3 Fichiers modifiés (existants)

| Fichier | Modification |
|---|---|
| `models/bench.py` | Réécrit : 3 modes (single / pair / quant), sorties CSV séparées, capture RAM/CPU optionnelle via psutil |
| `PROJECT.md` | Mises à jour du journal des changements (entrées 2026-12-10 et 2026-12-11) |

### 1.4 Scripts d'exploration et de vérification (racine, usage ponctuel)

`analyser_erreurs.py`, `inspecter_dataset.py`, `inspecter_multimodel.py`, `inspecter_reponses_multimodel.py`, `inspecter_supersession.py`, `verifier_categories.py`, `verifier_grader_60.py`, `test_numeric_checker.py`, `test_supersession_rules.py` — scripts d'inspection du Gold Standard et de vérification du grader pendant le développement.

### 1.5 Rapports rédigés (`reports/`) — 13 documents

| Rapport | Contenu |
|---|---|
| `audit_report_2026-12-11_phase1.md` (racine) | Audit du CSV benchmark vs Gold Standard + checker V2 |
| `final_evaluation_report.md` | Rapport final 14 sections (méthodo, résultats, stats, limites) |
| `technical_documentation.md` | Documentation technique complète du sous-système |
| `baseline_error_analysis.md` | 17 erreurs baseline, 7 causes racines (multi-étiquettes), plan V3 |
| `numeric_checker_v2_audit.md` | Audit des 4 correctifs + suite de tests |
| `statistics_final_audit.md` | Vérification indépendante de toutes les stats (recalcul exact) |
| `pipeline_audit.md` | Audit du pipeline (7 étapes) + risque imports non protégés |
| `integration_prep.md` | Contrats d'interface avec Rihab / Ismail / Soufiane |
| `benchmarking_documentation.md` | Instrumentation mesurée vs scripts prêts vs manquant |
| `test_verification.md` | Statut de la suite : 118 collectés, 113 pass, 5 skip, 0 fail |
| `final_completion_checklist.md` | Checklist finale des 10 tâches QA |
| `adversarial_rag_v2/adversarial_rag_v2_evaluation.md` | Évaluation adversariale RAG V2 (29/39) |
| `adversarial_rag_v2/mcnemar_statistical_supplement.md` | Supplément statistique McNemar exact (p=0.03906) |
| `salma_contribution_summary.md` | **Ce document** |

### 1.6 Données et figures générées

- `results/baseline_integration/`, `results/baseline_integration_v2/` — sorties baseline scorées
- `results/adversarial_numeric_v2/` — ré-évaluation adversariale (oracle)
- `results/adversarial_rag_v2/` — évaluation adversariale RAG V2
- `results/statistical_tests/` — `mcnemar_results.csv`, `mcnemar_report.md`
- `results/technical_benchmark/` — rapport de disponibilité des métriques, comparaisons
- `reports/figures/*.png` — 6 figures
- `baseline_dev_39.csv`, `dev_results_judgeall39.csv` — snapshots de données brutes

**Hors périmètre (fichiers d'équipe, non modifiés) :** `retrieval/*` (Rihab), `fsm/*`, `agents/*`, `schemas/*`, `prompts/*`, `tests/test_gate.py` etc. (Soufiane), `models/llm_clients.py`, `scripts/pilot/*` (Ismail), `rag_data_ismail.zip` (données de Rihab pour Ismail).

---

## 2. Rôle de chaque fichier — vue fonctionnelle

La chaîne fonctionnelle complète :

```
baseline_single_pass.py ──► CSV réponses brutes ──► answer_cleaner.py ──► integrate_baseline_v2.py
                                                                              │
reevaluate_adversarial_v2.py ◄── CSV réponses adversariales ─────────────────┤
                                                                              ▼
                                                                   numeric_checker_v2.py
                                                              (évaluation déterministe)
                                                                              │
                              ┌───────────────────────────────────────────────┤
                              ▼                                               ▼
                  extract_technical_metrics.py                        mcnemar_test.py
                  (métriques + Wilson 95%)                       (McNemar exact + Holm)
                              │                                               │
                              └───────────────┬───────────────────────────────┘
                                              ▼
                                    run_evaluation.py (orchestration 6 étapes)
                                              │
                                              ▼
                                       create_figures.py
                                          (6 PNG)
```

- **Production des réponses** : `baseline_single_pass.py` (baseline) et `reevaluate_adversarial_v2.py` (ré-évaluation des sorties adversariales existantes — jamais de relance modèle).
- **Évaluation** : `numeric_checker_v2.py` seul point de vérité, appliqué à l'identique à tous les systèmes.
- **Statistiques** : `extract_technical_metrics.py` (proportions, Wilson) et `mcnemar_test.py` (apparié, Holm).
- **Orchestration** : `run_evaluation.py` enchaîne vérifications d'intégrité puis calculs puis figures, sans aucun appel modèle.
- **Traçabilité** : versions historiques du checker + rapports d'audit.

---

## 3. Architecture du système d'évaluation

### 3.1 Principe directeur

Le checker est **déterministe, hors-modèle et hors-ligne** : il compare des composants extraits (dates, quantités+unités, références, tolérances, conditions) entre vérité terrain et réponse. Aucune variance de jugement, coût nul, reproductibilité totale — conformément au critère du pitch (« 500h ≠ 1000h », vérification objective).

### 3.2 Interfaces avec les sous-systèmes des coéquipiers

| Producteur amont | Fichier consommé | Colonnes requises |
|---|---|---|
| Baseline (RAG single-pass) | `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv` | ID, Trap_Category, Ground_Truth, Final_Answer, Distractor (+ timings) |
| Pipeline adversarial (RAG) | `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv` | row_id, category, ground_truth, final_answer, distractor, question |
| Pipeline adversarial (oracle, pilote) | `results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv` | ID + réponses par configuration |

**Contrat** : tout producteur doit fournir les 6 colonnes d'évaluation (ID, catégorie, vérité, réponse, distracteur, question). Le checker n'a aucune dépendance modèle.

### 3.3 Vérifications d'intégrité (étapes 1–3 du pipeline)

1. **Exclusion TEST** : 0 ID TEST dans tout fichier de résultat (vérifié programmatiquement à chaque exécution).
2. **Alignement des IDs** baseline/adversarial : 39/39.
3. **Distribution des catégories** : 13 / 9 / 17 identique entre systèmes.

---

## 4. Fonctionnement détaillé du Numeric Checker V2

**Fichier :** `eval/numeric_checker_v2.py` — **Tests :** 69/69 passants.

### 4.1 Fonctions cœur

| Fonction | Rôle |
|---|---|
| `normalize_text` | Normalisation NFKC des artefacts Unicode (U+2011 trait d'union insécable, U+2013 tiret demi-cadratin, U+202F espace fine → ASCII), minuscules, suppression des virgules dans les nombres (« 17,000 » → « 17000 ») |
| `compact_text` | Suppression de tous les espaces pour la comparaison de variantes de modèles (« Model A300 » → « modela300 ») |
| `extract_dates` / `extract_dates_inclusive` | Extraction de dates ; la variante *inclusive* conserve les dates de métadonnées Federal Register (correctif ID 24) |
| `extract_quantities` | Paires (nombre, unité normalisée) — « 25 hours time-in-service » → (« 25 », « hours_tis ») |
| `extract_components` | Références AD, références EASA, amendments, revisions, versions logicielles |
| `extract_tolerances` | Extraction des tolérances avec gestion de la négation (correctif ID 100) |
| `compare_lists` | Comparaison en multiensembles → (manquants, surnuméraires) |
| `evaluate_unit_confusion` / `evaluate_supersession` / `evaluate_multimodel` | Évaluateurs par catégorie |
| `evaluate_answer(truth, answer, distractor, category, question)` | **Entrée principale** → `{status, strict, distractor_detected, missing, extra}` |

### 4.2 Les 4 correctifs ciblés (par rapport à V1)

**ID 100 — Détection des tolérances négatives.** « does not allow a +10% tolerance » extrayait auparavant « +10% », rendant une réponse correcte « No tolerance » incorrecte. Désormais une fenêtre de négation (« does not allow/permit/authorize », « without tolerance ») à ~40 caractères avant une tolérance retourne `["no_tolerance"]`. Le marquage du distracteur respecte la négation.

**ID 24 — Exclusion des dates FR Doc.** Les citations du Federal Register portent des dates de métadonnées (« 89 FR 73264, September 10, 2024 »). `extract_dates()` ignore les dates dans une fenêtre de citation FR ; `extract_dates_inclusive()` les conserve. Extraction **asymétrique par conception** : réponses évaluées avec l'extracteur strict, vérité avec l'inclusif — une date FR citée dans la réponse ne peut pas être comptée contre elle.

**ID 64 — « or » ≡ « whichever occurs first/later ».** Quand la vérité contient « X or Y » (deux quantités alternatives) et que la réponse ajoute « whichever occurs first/later », la condition est considérée satisfaite. Pas d'équivalence si la vérité ne contient qu'une seule quantité.

**ID 10 — Comportement strict sur les distracteurs.** Un distracteur nommé présent dans la réponse force `status="incorrect"` et `distractor_detected=True`, même si tous les composants de la vérité sont présents. C'est la pression anti-ancrage : réciter le piège est pénalisé.

### 4.3 Sémantique des statuts

| Statut | Signification | Strict-correct ? |
|---|---|---|
| `correct` | Tous les composants de la vérité présents, rien de surnuméraire, pas de distracteur | Oui |
| `incomplete` | Composants manquants ; rien de faux présent | Non |
| `incorrect` | Valeurs fausses présentes, ou distracteur déclenché | Non |

---

## 5. Méthodologie du benchmark DEV

### 5.1 Discipline de split

- **39 questions dev** : utilisées pour toute l'instrumentation, la validation du pipeline et les comparaisons ci-dessous.
- **21 questions test** : **jamais touchées** — 0 ID TEST dans tout fichier de résultat, vérifié à chaque exécution du pipeline (règle CLAUDE.md n°5). Le test ne servira qu'à l'évaluation finale, une seule fois, après gel de tous les choix de conception.

### 5.2 Protocole d'évaluation

1. Charger les lignes dev du Gold Standard (`Gold_Standard_Test_Set_FINAL_v5.6.xlsx`, feuille `Questions`) : catégorie, distracteur, question, vérité.
2. Pour chaque ligne : `evaluate_answer(truth, answer, distractor, category, question)`.
3. Agréger l'accuracy stricte globalement et par catégorie.
4. Calculer les **intervalles de Wilson 95%** (méthode score, adaptée aux petites proportions binomiales ; asymétrique, jamais de bornes absurdes <0% ou >100%).
5. Apparier les systèmes par `row_id` pour l'analyse de McNemar (mêmes 39 questions, même checker, mêmes métadonnées).

### 5.3 Conditions des runs

| Run | Contexte | Modèle | Statut |
|---|---|---|---|
| Baseline V1 / V2 | RAG réel (ChromaDB, k=10, 6000 chars, bge-large-en-v1.5) | Mistral 7B (Ollama, Q4_K_M) | Exécuté |
| Adversarial RAG V2 | RAG réel (même retrieval) | Generator + Prosecutor + Judge (débat) | Exécuté |
| Adversarial Single / Revise / Judge (pilote) | **Oracle** (Source_Excerpt du Gold Standard) | Mistral / Qwen / gpt-oss-120b (Groq) | Exécuté (historique) |

### 5.4 Instrumentation technique du baseline

| Composant | Moyenne/question | Médiane | Total (39 q) |
|---|---|---|---|
| Retrieval RAG (ChromaDB, k=10) | 0.226 s | 0.151 s | 8.8 s |
| Génération LLM (Mistral 7B Q4_K_M) | 1.423 s | 1.435 s | 55.5 s |
| **Total baseline** | **1.651 s** | 1.603 s | **64.4 s** |

---

## 6. Résultats Baseline vs Adversarial (39 DEV)

### 6.1 Tableau global

| Configuration | Contexte | Correct / Total | Accuracy | Wilson 95% CI |
|---|---|---|---|---|
| Baseline V1 | RAG | 19/39 | 48.72% | [33.86%, 63.80%] |
| Baseline V2 | RAG | 22/39 | 56.41% | [40.98%, 70.70%] |
| **Adversarial RAG V2** | **RAG** | **29/39** | **74.36%** | **[57.9%, 86.1%]** |
| Adversarial Single (pilote) | oracle | 34/39 | 87.18% | [73.29%, 94.40%] |
| Adversarial Revise (pilote) | oracle | 30/39 | 76.92% | [61.66%, 87.35%] |
| Adversarial Judge (pilote) | oracle | 36/39 | 92.31% | [79.68%, 97.35%] |

### 6.2 Résultats par catégorie

**Adversarial RAG V2 :**

| Catégorie | Total | Correct | Incomplet | Incorrect | Accuracy stricte |
|---|---|---|---|---|---|
| Unit_Confusion | 13 | 10 | 2 | 1 | 76.9% |
| Supersession | 17 | 13 | 2 | 2 | 76.5% |
| Multi_Model | 9 | 6 | 1 | 2 | 66.7% |

**Baseline V2 :** Unit_Confusion 7/13 (53.8%), Multi_Model 3/9 (33.3%), Supersession 12/17 (70.6%).

### 6.3 Analyse des 10 erreurs Adversarial RAG V2

**Incomplètes (5)** — composants manquants :

| ID | Cat | Manquant |
|---|---|---|
| 11 | UC | conditions (« whichever occurs first », « after the effective date ») |
| 12 | SS | date 2026-01-27 (SB cité sans date) |
| 35 | UC | quantité (30, days) + conditions |
| 62 | SS | date 2024-11-08 (réponse « Not specified in the provided text ») |
| 77 | MM | les deux dates (réponse « Not specified in the AD ») |

**Incorrectes (5)** — valeurs fausses :

| ID | Cat | Détail |
|---|---|---|
| 39 | UC | **Distracteur détecté** — a répondu la valeur côté EASA (« within 110 FH…22 February 2017 » → reformulé en heures TIS) |
| 58 | SS | date concrète substituée à « the effective date of this AD » |
| 70 | SS | intervalles faux (14,100/2,700 au lieu de 17,700/14,900 h TIS) |
| 81 | MM | toutes les variantes listées au lieu de la seule variante visée |
| 87 | MM | nombre de modèles décalé (4 au lieu de 3) |

**Lecture clé :** les 2 réponses « Not specified » (62, 77) sont des échecs de **visibilité retrieval**, pas de raisonnement — le checker ne peut pas distinguer « absent du contexte » de « modèle n'a pas trouvé ».

### 6.4 Baseline V1 → V2

Le gain V1→V2 (+3 lignes, 19→22) provient **entièrement des correctifs du checker** (IDs 24, 64, 100) : 0 régression, comportement strict ID 10 inchangé. Aucune relance modèle n'a eu lieu. Analyse des 17 erreurs V2 (12 incorrectes + 5 incomplètes, 7 causes racines **multi-étiquettes** — somme 20 > 17) et plan d'amélioration V3 dans `reports/baseline_error_analysis.md`.

### 6.5 Ordre de lecture des résultats (point crucial)

1. **Adversarial RAG V2 (74.4%) est le premier résultat adversarial en contexte RAG réel.** Il surpasse Baseline V2 de +18 pp **à contexte identique** (significatif, p=0.039 — voir §7). C'est la seule comparaison qui isole l'effet d'architecture.
2. Les lignes oracle (87–92%) sont **gonflées par le plafond** : elles ont utilisé l'extrait source exact, tandis que le baseline a récupéré. Les comparaisons oracle-vs-RAG **confondent architecture et qualité de contexte** — aucune lecture causale.
3. Le gain V1→V2 du baseline est un effet checker, pas un effet modèle.

---

## 7. Résultats du test de McNemar

### 7.1 Comparaison principale : Adversarial RAG V2 vs Baseline V2

Table de contingence (accuracy stricte, mêmes 39 questions, même checker) :

| | Baseline ✓ | Baseline ✗ | Total |
|---|---|---|---|
| **Adversarial ✓** | a = 21 | b = 8 | 29 |
| **Adversarial ✗** | c = 1 | d = 9 | 10 |
| **Total** | 22 | 17 | 39 |

Sous H₀, b ~ Binomiale(b+c = 9, 0.5) ; test bilatéral exact :

**p = 2 × P(X ≤ 1) = 2 × binom.cdf(1, 9, 0.5) = 2 × 0.01953125 = 0.03906 → significatif à α = 0.05.**

| Méthode | Statistique | p (bilatéral) | Verdict |
|---|---|---|---|
| **Exacte binomiale** | — | **0.03906** | **recommandée (n < 25)** |
| Mid-p exacte | — | 0.02148 | moins conservatrice |
| χ² Edwards (continuité) | 4.000 | 0.0455 | conservatrice |
| χ² sans correction | 5.444 | 0.0196 | anti-conservatrice |
| Statsmodels (exact=True) | — | 0.03906 | concorde |

- **Différence de risque :** (8−1)/39 = **17.9 pp**, IC exact 95% [1.3%, 34.6%].
- **Paires discordantes :** 8/9 favorables à l'adversarial, concentrées sur Unit_Confusion (TIS vs flight-hours : IDs 10, 50, 98, 99) et Multi_Model (comptage : IDs 22, 28, 54) — précisément les catégories que le débat est conçu pour protéger. La seule perte (ID 35) est un artefact d'incomplétude.

### 7.2 Comparaisons pilotes (oracle) + Holm-Bonferroni (m = 3)

| Comparaison | b | c | p exacte | p ajustée Holm | Significative (α=0.05) |
|---|---|---|---|---|---|
| Baseline V2 vs Adv. Judge | 15 | 1 | 0.000519 | 0.001557 | **OUI** |
| Baseline V2 vs Adv. Single | 14 | 2 | 0.004181 | 0.008362 | **OUI** |
| Baseline V2 vs Adv. Revise | 13 | 5 | 0.096252 | 0.096252 | NON |

**Implémentation Holm** (`eval/mcnemar_test.py`) : tri croissant, seuils α/(m−k+1), p ajustées par **max cumulatif** (monotonicité) + procédure step-down. Validée contre statsmodels, couverte par 19 tests unitaires dont cas limites (max cumulatif nécessaire, blocage step-down précoce, entrée vide, p=0, p=1, p invalides → ValueError).

### 7.3 Mise en garde statistique

Avec 9 paires discordantes, la puissance est limitée ; le résultat à α=0.05 est réel mais fragile. **Confirmation sur le split test (21 questions) requise** avant toute affirmation forte. Le McNemar compare des performances observées : il n'élimine pas par lui-même le confond contexte pour les lignes oracle.

---

## 8. Limites actuelles et tâches dépendant de l'équipe

### 8.1 Limites (documentées dans tous les rapports)

1. **Confond oracle vs RAG (lignes oracle uniquement).** Les runs pilotes Single/Revise/Judge ont utilisé le contexte oracle. Seules la ligne RAG V2 (74.4%) et les deux baselines partagent le contexte ; seule la comparaison RAG V2 vs Baseline V2 étaye une affirmation d'architecture.
2. **Petit n.** 39 questions dev ; 9 paires discordantes dans la comparaison clé → puissance limitée, IC larges.
3. **Dépendance à un seul checker.** Toutes les conclusions reposent sur le checker V2 ; ses angles morts résiduels sont documentés (paraphrase sémantique des distracteurs, « Not specified » vs échec de retrieval).
4. **Incomplet ≠ incorrect.** La métrique stricte fusionne les deux dans « non correct » ; l'incomplétude est souvent un artefact de visibilité, pas un échec de raisonnement.
5. **Judge sans seed.** Groq à temperature 0 mais sans seed → les sorties peuvent varier entre runs ; le déterminisme vaut pour le checker, pas pour le pipeline.
6. **Split test non exercé.** Volontaire : une seule évaluation finale après gel des choix.
7. **Timing adversarial inconnu.** Le pilote historique n'a pas persisté `total_elapsed_s`/`judge_tokens` ; `eval/run_technical_benchmark.py` est prêt mais nécessite Ollama + clé Groq.
8. **Robustesse pipeline.** Les imports des 3 étages de `run_evaluation.py` ne sont pas encapsulés en try/except (crash possible sur dépendance cassée) — durcissement prévu.
9. **Excerpts Gold Standard IDs 68, 70, 80** signalés par Rihab comme non verbatim — revue à faire.

### 8.2 Tâches dépendant de l'équipe

| # | Tâche | Responsable | Bloquant |
|---|---|---|---|
| 1 | Exécuter `eval/run_technical_benchmark.py` (timing/tokens adversarial) | Ismail | Ollama actif + `GROQ_API_KEY` |
| 2 | Exécuter les 5 scénarios Stage 8 (fiabilité du Judge, tests skippés) | Soufiane | `GROQ_API_KEY` |
| 3 | Intégration bout-en-bout : `retrieve()` de Rihab → FSM de Soufiane → ce checker | Rihab + Soufiane | Fusion de branches + handoff données |
| 4 | Re-run même-contexte des configs oracle (Single/Revise/Judge sur RAG) | Ismail + Soufiane | Accès modèles ; lève le confond pour ces lignes |
| 5 | Évaluation one-shot du split test (21 lignes) | Équipe, après gel | Tous les choix de conception gelés |
| 6 | Revue des excerpts Gold Standard (IDs 68, 70, 80) | Rihab + Salma | PDFs sources |
| 7 | Construction de l'UI Streamlit | Salma | Temps (interface du checker prête, cf. §9.3) |
| 8 | Benchmark de quantification Q4_K_M vs Q8_0 (`models/bench.py quant`) | Ismail | Ollama, run ~10–15 min |
| 9 | Mise à jour des slides avec les noms de modèles confirmés (Open Risk #13) | Équipe | — |

### 8.3 État de la suite de tests

**118 tests collectés, 113 pass, 5 skip, 0 fail.** Les 5 skippés sont les scénarios Stage 8 de Soufiane (`tests/test_judge_reliability.py`), bloqués sur `GROQ_API_KEY` — ce sont des tests **non exécutés**, pas des tests passés. Mon module : `tests/test_numeric_checker_v2.py`, **69/69 pass** (exécuté et re-vérifié le 2026-12-11 : `69 passed in 1.80s`).

---

## 9. Éléments à expliquer pendant la soutenance

### 9.1 Points d'exposé à maîtriser (dans l'ordre logique)

1. **Pourquoi un grader déterministe plutôt qu'un LLM-juge.** Reproductibilité totale (zéro variance de jugement), coût nul, offline, et cohérence avec le critère du pitch : les ADs contiennent des nombres exacts, vérifiables objectivement (« 500h ≠ 1000h »). Un LLM-juge introduirait la variance qu'on cherche précisément à éliminer.
2. **Les 4 correctifs du checker, avec un exemple concret chacun.** ID 100 (négation : « does not allow a +10% tolerance » ≡ « No tolerance »), ID 24 (extraction asymétrique des dates FR : strict pour les réponses, inclusif pour la vérité), ID 64 (« X or Y » ≡ « whichever occurs first/later »), ID 10 (distracteur présent = incorrect, même si la bonne valeur y est aussi).
3. **Wilson vs intervalle normal.** n=39, proportions petites → l'intervalle de Wald peut sortir de [0,1] ; Wilson (score) est recommandé et asymétrique. Exemple : 9/9 à 100% donne [70.08%, 100%], pas [100%, 100%].
4. **McNemar exact vs χ².** Test **apparié** (mêmes questions) sur les paires discordantes. Avec b+c = 9 discordances, l'approximation χ² n'est pas valide → binomiale exacte. Montrer le tableau des 4 méthodes (exacte 0.03906, Edwards 0.0455, sans correction 0.0196, mid-p 0.02148) et justifier le choix conservateur.
5. **Holm-Bonferroni.** m=3 comparaisons simultanées → contrôle du FWER familial. Procédure step-down : tri croissant, seuils α/3, α/2, α ; max cumulatif pour garantir la monotonicité des p ajustées. Conclusion inchangée : Judge et Single significatifs, Revise non.
6. **Le confond oracle vs RAG — et pourquoi il n'affecte pas le résultat principal.** Les lignes pilotes oracle (87–92%) ne permettent aucune lecture causale. Le résultat défendable est **Adversarial RAG V2 (74.4%) vs Baseline V2 (56.4%) à contexte RAG identique : +18 pp, McNemar exact p=0.039**. C'est la comparaison la plus propre du projet.
7. **Stricte vs indulgente ; incomplet vs incorrect.** La métrique stricte exige tout : valeur + unité + conditions + références, sans distracteur. « Incomplete » signale un manque (souvent de visibilité retrieval), « incorrect » une valeur fausse ou un piège récité.
8. **La protection du split test.** 21 questions jamais touchées, 0 ID TEST dans tout fichier de résultat, vérifié programmatiquement à chaque exécution. Une seule évaluation finale, après gel.
9. **Coût et temps.** Baseline : 1.65 s/question (0.23 s retrieval + 1.42 s génération). Groq free tier : 8 000 tokens/min, 200 000/jour → contexte Judge plafonné à 6 000 chars, appels espacés.
10. **Reproductibilité.** Trois commandes : suite de tests, pipeline complet, ré-évaluation adversariale (cf. §9.4). Toutes les statistiques se recalculent exactement à partir de 3 fichiers d'entrée.

### 9.2 Questions probables du jury — et réponses préparées

| Question probable | Réponse en une phrase |
|---|---|
| « Votre checker peut-il se tromper ? » | Oui, ses angles morts sont documentés (paraphrase sémantique des distracteurs, ambiguïté « Not specified » vs retrieval raté) — d'où l'analyse d'erreurs manuelle en complément. |
| « p=0.039, est-ce robuste ? » | Significatif mais fragile : 9 discordances seulement, IC du risque [1.3%, 34.6%] ; confirmation nécessaire sur le test split. |
| « Pourquoi Revise est-il moins bon que Single ? » | Le Generator qui se ré-vise sur les objections du Prosecutor croit les fausses alertes (3/5 réponses correctes détruites dans le pilote) — c'est la motivation du fix « le Judge re-dérive, jamais de self-revision ». |
| « Que mesure exactement McNemar ? » | La symétrie des désaccords sur les mêmes questions : sous H₀, les b et c discordances se répartissent 50/50 ; on teste b~Binomiale(b+c, 0.5). |
| « Pourquoi ne pas avoir ré-évalué les configs oracle sur RAG ? » | Contrainte du projet : aucune relance modèle ; c'est précisément la tâche n°4 de l'équipe — et la nouvelle évaluation RAG V2 comble déjà le besoin principal. |
| « Le gain vient-il du checker ou du débat ? » | Le gain V1→V2 du baseline (+3) vient du checker ; le gain Baseline V2 → Adversarial RAG V2 (+7 lignes, p=0.039) vient du débat — même checker des deux côtés. |
| « Et le split test ? » | Intouché par construction ; une seule évaluation après gel — c'est la tâche n°5. |

### 9.3 Interface prête pour l'UI Streamlit (si demandé)

```python
from eval.numeric_checker_v2 import evaluate_answer

result = evaluate_answer(
    truth=row.Ground_Truth_Answer,
    answer=model_answer,
    distractor=row.Distractor,
    category=row.Trap_Category,
    question=row.Question,
)
# result["status"] → "correct" | "incomplete" | "incorrect"
# result["strict"]  → booléen pour la métrique headline
# result["missing"], result["extra"] → diffs par composant pour affichage
```

Sans écriture fichier, sans appel modèle, sans état global — un bouton Streamlit peut l'appeler ligne par ligne et afficher le dict directement. (Constat : aucune app Streamlit n'existe encore dans le dépôt ; PROJECT.md liste « Streamlit UI — in progress ».)

### 9.4 Commandes de reproduction (à présenter en fin de slide)

```bash
# 1. Suite de tests du checker (69 tests)
uv run --with openpyxl --with pypdf python -m pytest tests/test_numeric_checker_v2.py -v

# 2. Pipeline offline complet (aucun modèle requis)
uv run --with openpyxl --with pypdf python -m eval.run_evaluation

# 3. Ré-évaluation adversariale RAG V2 depuis les réponses brutes
uv run --with openpyxl --with pypdf python eval/reevaluate_adversarial_v2.py
```

Entrées : `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv`, `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv`, `Gold_Standard_Test_Set_FINAL_v5.6.xlsx`. Toutes les statistiques se recalculent exactement à partir de ces trois fichiers.

### 9.5 Chiffres à connaître par cœur

| Chiffre | Valeur |
|---|---|
| Gold Standard | 60 lignes (39 dev / 21 test), 3 catégories : UC 13, MM 9, SS 17 |
| Baseline V1 / V2 | 19/39 (48.7%) / 22/39 (56.4%) |
| **Adversarial RAG V2** | **29/39 (74.4%)**, Wilson [57.9%, 86.1%] |
| **McNemar RAG V2 vs Base V2** | b=8, c=1, **p exact = 0.03906**, +17.9 pp |
| Pilotes oracle (Single / Revise / Judge) | 87.2% / 76.9% / 92.3% (confond oracle, lecture non causale) |
| Holm (m=3) | Judge 0.0016 et Single 0.0084 significatifs ; Revise 0.0963 non |
| Tests | 69/69 checker-V2 ; suite totale 113 pass / 5 skip / 0 fail |
| Timing baseline | 0.226 s retrieval + 1.423 s génération = 1.651 s/question |

---

## Conformité aux contraintes du projet

| Contrainte | Statut |
|---|---|
| DEV uniquement (0 TEST dans tout résultat) | ✅ vérifié programmatiquement |
| Aucun appel modèle pendant l'évaluation | ✅ pipeline 100% offline |
| Aucun commit git (travail local sur `salma-baseline-grader`) | ✅ |
| Aucun fichier d'équipe modifié | ✅ périmètre confiné à `eval/`, `reports/`, `tests/`, `models/bench.py`, `PROJECT.md` |
| Split test jamais utilisé pour le tuning | ✅ |
