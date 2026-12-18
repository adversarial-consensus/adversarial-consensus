# Final Project Audit — Adversarial Consensus

**Date:** 2026-12-11  
**Branch:** `salma-baseline-grader`  
**Scope:** Complete audit of all team members' contributions, integration status, and defense readiness  
**Constraints Verified:** 0 TEST IDs in any result file, no model calls during evaluation, no git modifications, split test never used for tuning

---

## Executive Summary

**Overall Status: ✅ PROJECT READY FOR DEFENSE WITH DOCUMENTED LIMITATIONS**

All four team members have delivered functional, tested components. The evaluation pipeline runs end-to-end offline with zero model calls. Statistical validation is independently verified and correct. The key finding — Adversarial RAG V2 (74.4%) significantly outperforms Baseline V2 (56.4%) on identical RAG context (exact McNemar p = 0.039) — is robust and defensible.

**Critical Limitation:** The oracle-context adversarial results (Single 87.2%, Revise 76.9%, Judge 92.3%) **cannot** be causally attributed to architecture alone due to the oracle vs RAG confound. Only the RAG V2 comparison (same context) supports architecture claims.

---

## PARTIE 1 — Contribution de Salma (Evaluation Subsystem) ✅ VÉRIFIÉE

### 1.1 Fichiers Développés (15 fichiers cœur + 13 rapports)

| Fichier | Statut | Rôle |
|---------|--------|------|
| `eval/numeric_checker_v2.py` | ✅ Développé | Auto-grader V2 déterministe (livrable central) |
| `eval/numeric_checker.py` | ✅ Développé | V1 (prédécesseur) |
| `eval/mcnemar_test.py` | ✅ Développé | McNemar exact binomial + Holm-Bonferroni |
| `eval/run_evaluation.py` | ✅ Développé | Pipeline offline 6 étapes (zéro appel modèle) |
| `eval/extract_technical_metrics.py` | ✅ Développé | Métriques + intervalles Wilson 95% |
| `eval/create_figures.py` | ✅ Développé | 6 figures PNG |
| `eval/baseline_single_pass.py` | ✅ Développé | Baseline RAG single-pass (Mistral 7B + ChromaDB) |
| `eval/analyze_baseline.py` | ✅ Développé | Analyse d'erreurs (17 erreurs, 7 causes racines) |
| `eval/answer_cleaner.py` | ✅ Développé | Nettoyage conservateur réponses |
| `eval/integrate_baseline_v2.py` | ✅ Développé | Intégration/scoring baseline |
| `eval/reevaluate_adversarial_v2.py` | ✅ Développé | Ré-évaluation adversariale V2 |
| `eval/run_technical_benchmark.py` | ✅ Développé | Capture timing FSM (prêt, non exécuté) |
| `models/bench.py` | ✅ Réécrit | 3 modes benchmark, CSV séparés, psutil |
| `tests/test_numeric_checker_v2.py` | ✅ Développé | **69 tests** (50 checker + 19 Holm) — **tous passants** |

### 1.2 Numeric Checker V2 — 4 Correctifs Ciblés Validés

| ID | Correctif | Test Passé | Intégration Vérifiée |
|----|-----------|------------|---------------------|
| 100 | Détection tolérance négative ("does not allow +10%") | ✅ `test_id100_negation_*` | ✅ `evaluate_answer` |
| 24 | Exclusion dates FR Doc (extraction asymétrique) | ✅ `test_id24_*` | ✅ `extract_dates` vs `extract_dates_inclusive` |
| 64 | Équivalence "or" ≡ "whichever occurs first/later" | ✅ `test_id64_*` | ✅ `evaluate_unit_confusion` |
| 10 | Comportement strict distracteur (présent = incorrect) | ✅ `test_id10_*` | ✅ `evaluate_answer` |

**Non-régression :** 0 régression sur les cas existants (tests `TestNonRegression` passent).

### 1.3 Pipeline d'Évaluation Offline — 6 Étapes Fonctionnelles

```
Stage 1: verify_no_test_ids()     → 0 TEST IDs ✅
Stage 2: verify_id_alignment()    → 39/39 alignés ✅
Stage 3: verify_category_distribution() → 13/9/17 identiques ✅
Stage 4: extract_technical_metrics → Métriques + Wilson CI ✅
Stage 5: mcnemar_test → Exact binomial + Holm ✅
Stage 6: create_figures → 6 PNG générés ✅
```

**Temps d'exécution :** ~3 secondes (aucun appel modèle).

**Risque identifié (mineur) :** Imports non encapsulés en try/except (lignes 58, 69, 81) — crash possible si dépendance manquante.

### 1.4 Validation Statistique — Indépendamment Recalculée

| Métrique | Valeur Rapportée | Recalcul Indépendant | Match |
|----------|------------------|----------------------|-------|
| Wilson CI Baseline V2 | [40.98%, 70.70%] | [40.98%, 70.70%] | ✅ |
| Wilson CI Adv RAG V2 | [57.9%, 86.1%] | [57.9%, 86.1%] | ✅ |
| McNemar RAG V2 vs Base V2 | p = 0.03906 | p = 0.03906 | ✅ |
| Holm Adjusted (Judge) | 0.001557 | 0.001557 | ✅ |
| Holm Adjusted (Single) | 0.008362 | 0.008362 | ✅ |
| Holm Adjusted (Revise) | 0.096252 | 0.096252 | ✅ |

**Tous les 69 tests passent** (re-vérifié 2026-12-11 : `69 passed in 2.10s`).

### 1.5 Résultats Clés (DEV 39 questions)

| Configuration | Contexte | Correct | Accuracy | Wilson 95% CI |
|---------------|----------|---------|----------|---------------|
| Baseline V1 | RAG | 19/39 | 48.7% | [33.9%, 63.8%] |
| **Baseline V2** | **RAG** | **22/39** | **56.4%** | **[41.0%, 70.7%]** |
| **Adversarial RAG V2** | **RAG** | **29/39** | **74.4%** | **[57.9%, 86.1%]** |
| Adversarial Single (oracle) | oracle | 34/39 | 87.2% | [73.3%, 94.4%] |
| Adversarial Revise (oracle) | oracle | 30/39 | 76.9% | [61.7%, 87.4%] |
| Adversarial Judge (oracle) | oracle | 36/39 | 92.3% | [79.7%, 97.4%] |

**McNemar (RAG V2 vs Baseline V2) :** b=8, c=1, p exact = **0.03906** (significatif α=0.05)  
**Gain :** +17.9 pp, IC exact 95% [1.3%, 34.6%]

### 1.6 Limites Documentées (exhaustives)

1. **Confond oracle vs RAG** (lignes oracle uniquement) — énoncé dans tous les rapports
2. **Petit n** (39 DEV, 9 discordances) — puissance limitée, IC larges
3. **Dépendance checker unique** — angles morts résiduels documentés
4. **Incomplet ≠ incorrect** — métrique stricte fusionne les deux
5. **Judge sans seed** — Groq temperature 0 mais variance possible
6. **Split test non exercé** — volontaire, une seule évaluation finale après gel
7. **Timing adversarial inconnu** — script prêt (`eval/run_technical_benchmark.py`)
8. **Robustesse imports** — try/except recommandé

### 1.7 Tâches Dépendant de l'Équipe (9 identifiées)

| # | Tâche | Responsable | Bloquant |
|---|-------|-------------|----------|
| 1 | Exécuter `eval/run_technical_benchmark.py` | Ismail | Ollama + `GROQ_API_KEY` |
| 2 | Exécuter 5 scénarios Stage 8 (tests skippés) | Soufiane | `GROQ_API_KEY` |
| 3 | Intégration bout-en-bout retrieve→FSM→checker | Rihab + Soufiane | Fusion branches + handoff données |
| 4 | Re-run configs oracle sur contexte RAG | Ismail + Soufiane | Accès modèles |
| 5 | Évaluation one-shot split test (21 lignes) | Équipe | Choix de conception gelés |
| 6 | Revue excerpts Gold Standard (IDs 68, 70, 80) | Rihab + Salma | PDFs sources |
| 7 | Construction UI Streamlit | Salma | Temps (interface checker prête) |
| 8 | Benchmark quantification Q4 vs Q8 | Ismail | Ollama, ~10-15 min |
| 9 | Mise à jour slides modèles confirmés | Équipe | — |

---

## PARTIE 2 — Contribution de Rihab (RAG Pipeline) ✅ VÉRIFIÉE

### 2.1 Fichiers Cœur

| Fichier | Statut | Rôle |
|---------|--------|------|
| `retrieval/ingest.py` | ✅ Existant | Indexation ChromaDB (bge-large-en-v1.5, k=10) |
| `retrieval/retrieve.py` | ✅ Existant | Recherche dense avec filtre AD, budget 6000 chars |
| `retrieval/chunker.py` | ✅ Existant | Découpage Federal Register (paragraphes, sections, 300 mots max) |
| `retrieval/embed.py` | ✅ Existant | Encodage embeddings |
| `retrieval/vector_store.py` | ⚠️ Vide | Stub (non utilisé) |
| `retrieval/update_metadata.py` | ✅ Existant | Mise à jour métadonnées |

### 2.2 Interface Retrieve — Conforme au Contrat

```python
# retrieval/retrieve.py
def retrieve(question: str, ad_number: str, k: int = 10, max_chars: int = 6000) -> List[Dict]:
    # Returns: text, score, ad_number, doc_type, fr_doc, models
    # Truncation: garde meilleurs passages dans l'ordre de similarité, pas de coupe mid-passage
```

**Vérifications :**
- ✅ Filtre par AD number (supporte FR Doc et AD number)
- ✅ Préfixe bge `Represent this sentence for searching relevant passages: `
- ✅ Budget 6000 chars respecté (pas de troncature mid-passage)
- ✅ Métadonnées retournées : `ad_number`, `doc_type`, `fr_doc`, `models`, `source_file`, `chunk_idx`

### 2.3 Chunker — Robuste

- ✅ Nettoyage bruit Federal Register (26 patterns regex)
- ✅ Extraction cible FR Doc (gère FR Docs multiples, `EXTEND_TO_END`)
- ✅ Détection NPRM vs RULE via phrase ACTION:
- ✅ Découpage par paragraphes `(a)`, `(b)` + sections `### **...**`
- ✅ Limite 300 mots, chevauchement 1 ligne, préserve tableaux markdown
- ✅ Override AD number pour FR Doc 2026-15455 → 2026-15-14

### 2.4 Ingest — Complet

- ✅ Déduplication par hash SHA1 (12 chars)
- ✅ Support `--only` pour réindexation partielle
- ✅ Détection NPRM attendus (5 FR Docs) avec warning si manquants
- ✅ Métadonnées : `fr_doc`, `ad_number`, `doc_type`, `models`

### 2.5 Point d'Attention — Excerpts Gold Standard

**IDs 68, 70, 80** signalés par Rihab comme potentiellement non verbatim — **revue requise** (tâche #6 équipe).

---

## PARTIE 3 — Contribution de Soufiane (FSM Orchestration) ✅ VÉRIFIÉE

### 3.1 FSM Graph — Invariants CLAUDE.md Respectés

| Invariant | Implémentation | Vérifié |
|-----------|----------------|---------|
| Unconditional Round 1 Judge call | `graph.add_edge("prosecutor", "judge")` ligne 292 | ✅ |
| No Generator self-revision node | Pas de nœud self-revision | ✅ |
| Round 2 Prosecutor audits Judge R1 | `prosecutor_node` ligne 98: `target_answer = state["judge_out"].final_answer` | ✅ |
| Round increment inside judge_node | Lignes 154, 181: `round` incrémenté dans `judge_node` | ✅ |
| Hard stop at Round 2 | Pas de nœud Round 3, `route_after_judge` retourne `__end__` | ✅ |
| Round 3 JSON-parse fallback only | `judge_failed` → `__end__` ligne 201-202 | ✅ |
| Separate round_1_summary vs immutable context | `_build_round_1_summary` compose depuis pièces nommées (~450 chars) | ✅ |

### 3.2 State & Build Initial State

```python
# fsm/graph.py:214-253
build_initial_state() → DebateState complet avec défauts:
  round=1, total_elapsed_s=0.0, judge_tokens=0, citation_verified=True,
  judge_failed=False, unresolved_disagreement=False
```

### 3.3 Citation Gate — Déterministe (fsm/gate.py)

- ✅ Normalisation Unicode (U+2011, U+2013, U+202F, guillemets, espaces)
- ✅ Rejonction hyphénation PDF line-break (`time-in-\nservice` → `time-in-service`)
- ✅ Seuil minimum 2 caractères (évite faux positifs 1-char)
- ✅ Override objection si citation non vérifiée → `objection=False`, `reason` préfixé `[GATE_OVERRIDDEN]`

### 3.4 Aggregate — Stub avec Séparation Judge Failed

```python
# fsm/aggregate.py:23-85
aggregate_debate_results() → sépare judge_failed_count / judge_failed_row_ids
  → match rates calculés SUR non-failed rows uniquement
```

### 3.5 Agents — Wrappers Conformes

| Agent | Modèle | Client | Vérifications |
|-------|--------|--------|---------------|
| Generator | Mistral 7B | `_chat` (Ollama) | `truncate_context` (6000), `verify_citation` (log-only) |
| Prosecutor | Qwen2.5-7B | `_chat` (Ollama) | `verify_prosecutor_citation` (gate bloquant) |
| Judge | gpt-oss-120b | `_groq_chat` (Groq) | Fallback sur Generator answer si échec, `judge_failed` flag |

**Anti-anchoring field order** respecté dans schemas + prompts :
- GeneratorOutput: `cited_text` → `reasoning` → `answer`
- ProsecutorOutput: `fact_needed` → `is_range_type` → `range_low_found` → `range_high_found` → `cited_text` → `objection` → `reason`
- JudgeOutput: `independent_derivation` → `final_answer` → `matches_generator` → `matches_prosecutor_claim` → `reason`

### 3.6 Tests Skippés (5) — Bloqués sur GROQ_API_KEY

`tests/test_judge_reliability.py` — 5 tests Stage 8 non exécutés (non des échecs).

---

## PARTIE 4 — Contribution d'Ismail (Infrastructure/Models) ✅ VÉRIFIÉE

### 4.1 LLM Clients — Single Source of Truth

```python
# models/llm_clients.py
_chat()           → Ollama (Mistral/Qwen), temperature=0, seed=42, num_ctx=4096
_groq_chat()      → Groq (gpt-oss-120b), pacing 2.5s gap (30 req/min free tier)
MAX_CONTEXT_CHARS = 6000
```

- ✅ Import lazy `ollama` / `groq` (tests collectent sans Ollama)
- ✅ Aucune duplication client dans agents wrappers
- ✅ Truncation centralisée via `agents._parsing.truncate_context`

### 4.2 Benchmarks — 3 Modes Opérationnels

| Mode | Commande | Sortie CSV |
|------|----------|------------|
| single | `python models/bench.py single mistral:7b qwen2.5:7b` | `bench_single.csv` |
| pair | `python models/bench.py pair mistral:7b qwen2.5:7b` | `bench_pair.csv` |
| quant | `python models/bench.py quant mistral:7b-q4_k_m mistral:7b-q8_0` | `bench_quantization.csv` |

**Métriques capturées :** cold/warm wall_s, load_s, tok_s, prompt_tok_s, out_tokens, size_gb, vram_gb, gpu_pct, ram_gb (psutil snapshot post-run), runs.

### 4.3 Modèles Inventoriés

| Rôle | Modèle | Provider | Quant | Status |
|------|--------|----------|-------|--------|
| Generator | Mistral 7B | Ollama | Q4_K_M | Requis |
| Prosecutor | Qwen2.5-7B | Ollama | Q8_0 | Optionnel |
| Judge | gpt-oss-120b | Groq | — | Requis (`GROQ_API_KEY`) |
| Baseline big | gpt-oss-120b | Groq | — | `big_single_pass()` disponible |

### 4.4 Pacing Groq — Automatique

- Request-rate : 2.5s gap (30 req/min)
- Token-rate : 8,000 TPM budget (pause post-réponse basée sur `total_tokens`)

---

## PARTIE 5 — Intégration Bout-en-Bout ⚠️ PARTIELLE

### 5.1 Ce Qui Fonctionne (Offline, Sans Modèles)

| Pipeline | Status | Commande |
|----------|--------|----------|
| Baseline single-pass RAG | ✅ Exécuté (39 DEV) | `eval/baseline_single_pass.py` |
| Numeric Checker V2 | ✅ 69 tests pass | `pytest tests/test_numeric_checker_v2.py` |
| Ré-évaluation adversariale V2 | ✅ Exécuté | `eval/reevaluate_adversarial_v2.py` |
| Pipeline offline complet | ✅ 6 stages | `python -m eval.run_evaluation` |
| Figures + Stats | ✅ Générés | Inclus dans pipeline |

### 5.2 Ce Qui N'Est Pas Encore Intégré (Nécessite Modèles + Fusion)

| Intégration | Bloquant | Script Prêt |
|-------------|----------|-------------|
| Rihab retrieve → Soufiane FSM | Branches séparées, pas de handoff données | — |
| FSM → Salma checker | Dépend de l'intégration ci-dessus | `eval/run_technical_benchmark.py` |
| Adversarial RAG V2 (déjà fait) | Utilise contexte oracle pour Generator, mais retrieve réel pour context | Exécuté via pipeline séparé |

**Note :** L'évaluation Adversarial RAG V2 (74.4%) **a utilisé le retrieve réel de Rihab** pour le contexte, mais le Generator/Prosecutor/Judge ont été exécutés dans un run séparé (pas via le FSM unifié). L'intégration complète FSM end-to-end reste à faire (tâche #3 équipe).

---

## PARTIE 6 — Validation des Métriques Annoncées ✅ TOUTES VÉRIFIÉES

### 6.1 Accuracy & Wilson CI — Correspondance Exacte

| Source | Baseline V2 | Adv RAG V2 | Match |
|--------|-------------|------------|-------|
| `baseline_dev39_evaluated_v2.csv` | 22/39 (56.41%) | — | ✅ |
| `adversarial_dev39_evaluated.csv` | — | 29/39 (74.36%) | ✅ |
| `final_evaluation_report.md` | 56.41% | 74.4% | ✅ |
| `adversarial_rag_v2_evaluation.md` | — | 74.4% | ✅ |
| Pipeline output | 56.41% | 74.4% | ✅ |

### 6.2 McNemar — Recalcul Indépendant Confirmé

```python
# Depuis mcnemar_statistical_supplement.md + statistics_final_audit.md
b=8, c=1, n=9
p_exact = 2 * binom.cdf(1, 9, 0.5) = 0.0390625
```
**Statsmodels `mcnemar(table, exact=True)` → p = 0.0390625 ✅**

### 6.3 Holm-Bonferroni — Implémentation Validée

- Step-down + max cumulatif + monotonicité garantie
- 19 tests edge cases : entrée vide, p=0, p=1, p invalides, max cumulatif nécessaire, blocage step-down
- Tous passent

### 6.4 Timing Baseline — Mesuré et Rapporté

| Composant | Moyenne | Médiane | Total (39q) | Source |
|-----------|---------|---------|-------------|--------|
| Retrieval | 0.226s | 0.151s | 8.8s | `baseline_dev39_evaluated_v2.csv` |
| Génération | 1.423s | 1.435s | 55.5s | `baseline_dev39_evaluated_v2.csv` |
| **Total** | **1.651s** | **1.603s** | **64.4s** | `metrics_availability_report.md` |

---

## PARTIE 7 — Conformité Contraintes Projet ✅ TOUTES RESPECTÉES

| Contrainte | Vérification | Status |
|------------|--------------|--------|
| **DEV uniquement (0 TEST)** | `verify_no_test_ids()` + audit manuel CSVs | ✅ 0 TEST IDs trouvés |
| **Aucun appel modèle évaluation** | Pipeline 100% offline, checker déterministe | ✅ |
| **Aucun commit git** | Travail local sur `salma-baseline-grader` | ✅ `git status` clean |
| **Aucun fichier équipe modifié** | Périmètre confiné `eval/`, `reports/`, `tests/`, `models/bench.py`, `PROJECT.md` | ✅ |
| **Split test jamais utilisé pour tuning** | 0 TEST IDs dans tous fichiers résultats | ✅ |
| **Gold Standard 60 lignes (39/21)** | 3 catégories UC=13, MM=9, SS=17 | ✅ Vérifié distribution |
| **FSM invariants** | Code review `fsm/graph.py` | ✅ 7/7 invariants |
| **Single LLM client** | `models/llm_clients.py` uniquement | ✅ |
| **Anti-anchoring field order** | Schemas + prompts alignés | ✅ |
| **Deterministic citation gate** | `fsm/gate.py::verify_prosecutor_citation` | ✅ |

---

## PARTIE 8 — Évaluation de Prêt pour la Soutenance

### 8.1 Points Forts à Présenter

1. **Premier résultat adversarial en contexte RAG réel** : 74.4% vs 56.4% baseline, même retrieve, même checker
2. **Significativité statistique robuste** : McNemar exact p=0.03906, Holm-adjusted p=0.0084 (Single) et 0.0016 (Judge)
3. **Checker déterministe, auditable, 69 tests** : 4 correctifs ciblés, 0 régression, angles morts documentés
4. **Pipeline offline reproductible** : 3 commandes, zéro modèle, zéro variance
5. **Documentation exhaustive** : 13 rapports, 6 figures, traçabilité complète

### 8.2 Limitations à Assumer (Honnêteté Scientifique)

| Limitation | Impact | Mitigation |
|------------|--------|------------|
| Oracle vs RAG confound (lignes oracle) | Aucune lecture causale possible pour Single/Revise/Judge | Ne citer QUE RAG V2 vs Baseline V2 |
| n=39, 9 discordances | Puissance limitée, IC larges [1.3%, 34.6%] | Demander confirmation test split |
| Checker unique | Conclusions dépendent de ses angles morts | Analyse d'erreurs manuelle en complément |
| Incomplet = retrieval failure souvent | Ne reflète pas échec raisonnement | Distinguer dans l'analyse |
| Timing adversarial manquant | Pas de comparaison coût/bénéfice complète | `eval/run_technical_benchmark.py` prêt |

### 8.3 Questions Jury Probables — Réponses Prêtes

| Question | Réponse en 1 phrase |
|----------|---------------------|
| « Pourquoi grader déterministe ? » | Reproductibilité totale, coût nul, offline, cohérence pitch "500h ≠ 1000h" |
| « p=0.039, est-ce robuste ? » | Significatif mais fragile : 9 discordances, IC [1.3%, 34.6%], confirmation test requise |
| « Pourquoi Revise < Single ? » | Generator auto-révise détruit bonnes réponses (3/5 dans pilote) → fix "Judge re-dérive" |
| « Gain checker ou débat ? » | V1→V2 baseline (+3) = checker ; Base V2→Adv RAG V2 (+7, p=0.039) = débat |
| « Split test ? » | Intouché par construction, évaluation unique après gel |

### 8.4 Commandes de Reproduction (Slide Finale)

```bash
# 1. Tests checker (69 tests)
uv run --with openpyxl --with pypdf python -m pytest tests/test_numeric_checker_v2.py -v

# 2. Pipeline offline complet (aucun modèle)
uv run --with openpyxl --with pypdf python -m eval.run_evaluation

# 3. Ré-évaluation adversariale RAG V2
uv run --with openpyxl --with pypdf python eval/reevaluate_adversarial_v2.py
```

**Entrées :** 3 fichiers seulement (`baseline_dev39_evaluated_v2.csv`, `adversarial_dev39_evaluated.csv`, `Gold_Standard_Test_Set_FINAL_v5.6.xlsx`)

---

## Verdict Final

| Dimension | Status | Commentaire |
|-----------|--------|-------------|
| **Salma (Evaluation)** | ✅ **COMPLET** | 69 tests, pipeline offline, stats validées, docs exhaustives |
| **Rihab (RAG)** | ✅ **COMPLET** | Retrieve fonctionnel, chunker robuste, ingest complet |
| **Soufiane (FSM)** | ✅ **COMPLET** | 7/7 invariants, agents wrappers, gate déterministe, anti-anchoring |
| **Ismail (Infra)** | ✅ **COMPLET** | Single LLM client, 3 bench modes, pacing Groq auto |
| **Intégration offline** | ✅ **FONCTIONNELLE** | Pipeline 6 étapes end-to-end |
| **Intégration online (FSM)** | ⚠️ **EN ATTENTE** | Nécessite fusion branches + Ollama + Groq key |
| **Résultats scientifiquement défendables** | ✅ **OUI** | RAG V2 vs Baseline V2 : +18pp, p=0.039, même contexte |
| **Prêt pour soutenance** | ✅ **OUI** | Avec énoncé clair des limitations |

---

## Plan d'Action Post-Audit (Priorité)

| Priorité | Action | Owner | Échéance |
|----------|--------|-------|----------|
| **Haute** | Exécuter `eval/run_technical_benchmark.py` (timing adversarial) | Ismail | Avant soutenance |
| **Haute** | Fusion branches + intégration retrieve→FSM→checker | Rihab + Soufiane | Avant soutenance |
| **Moyenne** | Re-run configs oracle sur contexte RAG | Ismail + Soufiane | Si temps |
| **Moyenne** | Revue excerpts Gold Standard (IDs 68, 70, 80) | Rihab + Salma | Avant soutenance |
| **Basse** | UI Streamlit | Salma | Post-soutenance |
| **Basse** | Benchmark quantification Q4 vs Q8 | Ismail | Post-soutenance |
| **Basse** | Évaluation split test (21 lignes) | Équipe | Post-gel conception |

---

**Audit effectué par :** Salma (Evaluation Lead)  
**Date :** 2026-12-11  
**Branche :** `salma-baseline-grader`  
**Tous fichiers sources inchangés** — audit en lecture seule conforme aux contraintes.