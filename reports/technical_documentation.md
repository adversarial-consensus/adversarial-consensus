# Technical Documentation — Adversarial Consensus Evaluation System

**Date:** 2026-12-11
**Author:** Salma (Evaluation Lead)
**Branch:** `salma-baseline-grader`
**Scope:** Auto-grader, evaluation pipeline, statistical validation

---

## 1. System Architecture

### 1.1 Component Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    EVALUATION SUBSYSTEM (Salma)                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Gold_Standard_Test_Set_FINAL_v5.6.xlsx                         │
│    └─ Questions sheet: 60 rows (39 dev / 21 test)               │
│       Columns: ID, Split, Trap_Category, Source_Excerpt,        │
│       Question, Ground_Truth_Answer, Distractor, AD_Number      │
│                                                                 │
│  ┌──────────────────────┐      ┌──────────────────────┐         │
│  │ eval/numeric_checker │      │ eval/run_evaluation  │         │
│  │ _v2.py               │◄─────┤ .py (6-stage entry)  │         │
│  │ (deterministic)      │      └──────────┬───────────┘         │
│  └──────────────────────┘                 │                     │
│                                           │                     │
│  ┌──────────────────────┐      ┌──────────▼───────────┐         │
│  │ eval/mcnemar_test.py │      │ extract_technical_   │         │
│  │ (exact + Holm)       │      │ metrics.py           │         │
│  └──────────────────────┘      └──────────┬───────────┘         │
│                                           │                     │
│                                ┌──────────▼───────────┐         │
│                                │ eval/create_figures  │         │
│                                │ .py (6 PNGs)         │         │
│                                └──────────────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 Interfaces to Other Subsystems

The evaluation subsystem consumes **only CSV outputs** — it never calls models:

| Upstream producer | File consumed | Columns used |
|---|---|---|
| Baseline (single-pass RAG) | `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv` | ID, Trap_Category, Ground_Truth, Final_Answer, Distractor, timings |
| Adversarial debate pipeline | `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv` | row_id, category, ground_truth, final_answer, distractor, question |
| Adversarial (oracle pilot) | `results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv` | ID, per-configuration answers |

**Contract:** any producer CSV must carry the 6 evaluation columns (ID, category, ground truth, answer, distractor, question). The checker is pure-Python with zero model dependency, so evaluation is fully reproducible offline.

---

## 2. Numeric Checker V2 — Internals

**File:** `eval/numeric_checker_v2.py`
**Tests:** `tests/test_numeric_checker_v2.py` — 69 tests, all passing (50 checker + 19 Holm-Bonferroni)

### 2.1 Core Functions

| Function | Role |
|---|---|
| `normalize_text` | NFKC Unicode normalization (U+2011 non-breaking hyphen, U+2013 en dash, U+202F narrow NBSP → ASCII), lowercase, comma-in-number removal ("17,000" → "17000") |
| `compact_text` | Strips all spaces for model-variant comparison ("Model A300" → "modela300") |
| `extract_dates` / `extract_dates_inclusive` | Date extraction; the *inclusive* variant keeps Federal Register metadata dates (asymmetric extraction, fix ID 24) |
| `extract_quantities` | (number, normalized-unit) pairs — "25 hours time-in-service" → ("25", "hours_tis") |
| `extract_components` | AD references, EASA references, amendments, revisions, software versions |
| `extract_tolerances` | Tolerance extraction with negation handling (fix ID 100) |
| `compare_lists` | Multiset comparison → (missing, extra) |
| `evaluate_unit_confusion` / `evaluate_supersession` / `evaluate_multimodel` | Per-category evaluators |
| `evaluate_answer` | Main entry: `evaluate_answer(truth, answer, distractor, category, question)` → `{status, strict, distractor_detected, missing, extra}` |

### 2.2 The Four Targeted Fixes

**ID 100 — Negative tolerance detection.** "does not allow a +10% tolerance" previously extracted `+10%` as the answer's tolerance, flagging a correct "No tolerance" answer incorrect. Now a negation window ("does not allow/permit/authorize", "without tolerance") within ~40 chars before a tolerance returns `["no_tolerance"]`. Distractor flagging respects the negation.

**ID 24 — FR Doc date exclusion.** Federal Register citations carry metadata dates ("89 FR 73264, September 10, 2024"). `extract_dates()` drops dates inside an FR-citation window; `extract_dates_inclusive()` keeps them. Answers use the strict extractor (a quoted FR date cannot be miscaptured), ground truth uses the inclusive one — asymmetric by design.

**ID 64 — "or" ≡ "whichever occurs first/later".** When truth contains "X or Y" (two alternative quantities) and the answer appends "whichever occurs first/later", the condition is treated as satisfied rather than flagged as extra. Single-quantity truths do not get this equivalence.

**ID 10 — Strict distractor behavior.** A named distractor present in the answer forces `status="incorrect"` and `distractor_detected=True`, even when all ground-truth components are present. This is the anti-sycophancy pressure: parroting the trap is penalized.

### 2.3 Status Semantics

| Status | Meaning | Counts as strict-correct? |
|---|---|---|
| `correct` | All ground-truth components present, no extras, no distractor | Yes |
| `incomplete` | Missing components; nothing wrong present | No |
| `incorrect` | Wrong values present, or distractor fired | No |

---

## 3. Experimental Methodology

### 3.1 Split Discipline

- **39 dev questions**: used for all instrumentation, pipeline validation, and the comparisons below.
- **21 test questions**: untouched — 0 TEST IDs in any result file, verified programmatically at pipeline stage 1. Tuning on test is forbidden (CLAUDE.md Rule 5).

### 3.2 Evaluation Protocol

1. Load Gold Standard dev rows (category, distractor, question, ground truth).
2. For each row, call `evaluate_answer(truth, answer, distractor, category, question)`.
3. Aggregate strict accuracy globally and per category.
4. Compute Wilson 95% score intervals (small-n binomial proportion method; asymmetry prevents nonsensical bounds like <0% or >100%).
5. Pair systems by row_id for McNemar analysis (same 39 questions, same checker, same metadata).

### 3.3 Data-Integrity Checks (pipeline stages 1–3)

- TEST exclusion (0 TEST IDs)
- Baseline/adversarial ID alignment (39/39, verified for both the oracle pilot and the new RAG run)
- Category distribution 13 / 9 / 17 identical across systems

---

## 4. Results — Adversarial RAG V2 (Full Debate Pipeline on Real Retrieval)

**File:** `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv`
**Report:** `reports/adversarial_rag_v2/adversarial_rag_v2_evaluation.md`

### 4.1 Overall

| Metric | Count | % |
|---|---|---|
| Correct | **29** | **74.4%** |
| Incomplete | 5 | 12.8% |
| Incorrect | 5 | 12.8% |
| Distractor detected | 1 | 2.6% |

Wilson 95% CI for 74.4% (n=39): **[57.9%, 86.1%]**.

### 4.2 By Category

| Category | Total | Correct | Incomplete | Incorrect | Strict Acc |
|---|---|---|---|---|---|
| Unit_Confusion | 13 | 10 | 2 | 1 | 76.9% |
| Supersession | 17 | 13 | 2 | 2 | 76.5% |
| Multi_Model | 9 | 6 | 1 | 2 | 66.7% |

### 4.3 Ten Errors (5 incomplete + 5 incorrect)

**Incomplete (missing components):**

| ID | Cat | Truth | Answer | Missing |
|---|---|---|---|---|
| 11 | UC | 25 hours TIS or 30 days, whichever occurs first after effective date | 25 hours TIS or 30 days | conditions |
| 12 | SS | Tecnam SB 969-CS-Ed. 3 Rev. 0, dated January 27, 2026 | same SB, no date | date 2026-01-27 |
| 35 | UC | 6,000 total flights or 30 days after effective date, whichever occurs later | 6,000 total flights | (30, days) + conditions |
| 62 | SS | November 8, 2024 | "Not specified in the provided text" | date 2024-11-08 |
| 77 | MM | 01/30/2009–02/14/2017 | "Not specified in the AD" | both dates |

**Incorrect (wrong values):**

| ID | Cat | Truth | Answer | Note |
|---|---|---|---|---|
| 39 | UC | June 24, 2019 | within 110 hours TIS, whichever occurs first after June 24, 2019 | **distractor detected** — answered the EASA-side value |
| 58 | SS | the effective date of this AD | December 7, 2026 | concrete date substituted for the phrase |
| 70 | SS | 17,700 hours TIS; 14,900 hours TIS | 14,100 hours TIS, then every 2,700 hours TIS | wrong interval values |
| 81 | MM | Model A300 C4-605R Variant F | A300 B4-600, B4-600R, F4-600R, C4-605R Variant F | listed all variants instead of the one |
| 87 | MM | 3 | 4 | model count off by one |

**Pattern:** the 2 "Not specified" answers (62, 77) are retrieval-visibility failures, not reasoning failures — the checker cannot distinguish "absent from context" from "model failed to find it".

---

## 5. Statistical Comparison — Adversarial RAG V2 vs Baseline V2

**File:** `reports/adversarial_rag_v2/mcnemar_statistical_supplement.md`

### 5.1 Why Paired

Both systems answered the **same 39 questions**, were scored by the **same deterministic checker**, and used the **same Gold Standard metadata**. This is the cleanest comparison available: the only difference is the answer pipeline (single-pass vs 3-agent debate).

### 5.2 Contingency Table (strict accuracy)

| | Baseline ✓ | Baseline ✗ | Total |
|---|---|---|---|
| **Adversarial ✓** | a = 21 | b = 8 | 29 |
| **Adversarial ✗** | c = 1 | d = 9 | 10 |
| **Total** | 22 | 17 | 39 |

### 5.3 Exact McNemar Test

Under H₀, b ~ Binomial(b+c = 9, p = 0.5). Two-sided:

p = 2 × P(X ≤ min(8,1)) = 2 × binom.cdf(1, 9, 0.5) = 2 × 0.01953125 = **0.03906**

| Method | Statistic | p-value | Verdict |
|---|---|---|---|
| **Exact binomial** | — | **0.03906** | **recommended (n<25)** |
| Mid-p exact | — | 0.02148 | less conservative |
| Edwards χ² (continuity) | 4.000 | 0.0455 | conservative |
| χ² uncorrected | 5.444 | 0.0196 | anti-conservative |
| Statsmodels exact=True | — | 0.03906 | matches |

**Significant at α = 0.05.** Risk difference: (8−1)/39 = **17.9 pp**, exact 95% CI [1.3%, 34.6%].

### 5.4 Discordant Pairs

8 of 9 discordant rows favor Adversarial. Wins concentrate in Unit_Confusion (TIS vs flight-hours, IDs 10/50/98/99) and Multi_Model counting (IDs 22/28/54) — exactly the two categories the debate is designed to protect. The single loss (ID 35) is an incompleteness artifact: the baseline happened to emit both thresholds, the debate answered only the first.

### 5.5 Power Caveat

With 9 discordant pairs the test has limited power; the α=0.05 result is real but fragile. Confirmation on the 21-row test set is required before any strong claim.

---

## 6. Cross-System Results Summary (All Configurations, DEV Only)

| Configuration | Context | Strict | % | Wilson 95% CI | McNemar vs Baseline V2 |
|---|---|---|---|---|---|
| Baseline V1 | RAG | 19/39 | 48.7% | [33.9%, 63.8%] | — |
| Baseline V2 | RAG | 22/39 | 56.4% | [41.0%, 70.7%] | — |
| **Adversarial RAG V2** | **RAG** | **29/39** | **74.4%** | **[57.9%, 86.1%]** | **exact p = 0.039** |
| Adversarial Single (oracle) | oracle | 34/39 | 87.2% | [73.3%, 94.4%] | exact p = 0.0042 |
| Adversarial Revise (oracle) | oracle | 30/39 | 76.9% | [61.7%, 87.4%] | p = 0.096 (n.s.) |
| Adversarial Judge (oracle) | oracle | 36/39 | 92.3% | [79.7%, 97.4%] | exact p = 0.0005 (Holm 0.0016) |

**Reading order matters:**
1. **Adversarial RAG V2 (74.4%) is the first RAG-context adversarial result.** It beats Baseline V2 by 18 pp on identical context (significant, p=0.039).
2. The oracle rows (87–92%) are ceiling-inflated: they used the Gold Standard `Source_Excerpt` directly, while the baseline retrieved. The oracle-vs-RAG comparisons above (Single/Revise/Judge rows) **confound architecture with context quality** and must not be read causally.
3. Baseline V2 > V1 comes entirely from checker fixes (IDs 24/64/100); no model re-run occurred.

---

## 7. Limitations

1. **Oracle vs RAG confound (oracle rows only).** Single/Revise/Judge historical rows used oracle context. Only the RAG V2 row (74.4%) and the two baseline rows share context; only the RAG V2 comparison supports architecture claims.
2. **Small n.** 39 dev questions; 9 discordant pairs in the key comparison. Limited power; exact CIs are wide.
3. **Single checker dependency.** All conclusions rest on Numeric Checker V2. Its residual blind spots (semantic paraphrase of distractors, "Not specified" vs retrieval failure) are documented in §4.3.
4. **Incomplete ≠ incorrect.** The strict metric folds both into non-correct. Incompleteness is often a retrieval-visibility artifact, not a reasoning failure.
5. **Judge temperature 0 without seed.** Groq outputs can vary between runs; determinism holds only for the checker, not the pipeline.
6. **Test set unexercised.** The 21-row test split remains untouched by design; all dev-based conclusions await single-shot confirmation.
7. **Timing unknown for adversarial.** Historical pilot never persisted `total_elapsed_s`/`judge_tokens`; `eval/run_technical_benchmark.py` is ready but requires Ollama + a Groq key.

---

## 8. Streamlit Integration Status

**Finding: no Streamlit application exists in the repository.** A repo-wide search (`*streamlit*`, `*ui*`, `app*.py` at project root) returns no application file. PROJECT.md lists "Streamlit UI — in progress" under Salma's tasks; no code has been landed on this branch.

**Integration path when the UI is built** — the checker is import-safe and UI-ready:

```python
from eval.numeric_checker_v2 import evaluate_answer

result = evaluate_answer(
    truth=row.Ground_Truth_Answer,
    answer=model_answer,
    distractor=row.Distractor,
    category=row.Trap_Category,
    question=row.Question,
)
# result["status"]  → "correct" | "incomplete" | "incorrect"
# result["strict"]  → bool for the headline metric
# result["missing"], result["extra"]  → per-component diff dicts for display
```

No file writes, no model calls, no global state — a Streamlit button can call it per row and render the dict directly. The offline pipeline (`python -m eval.run_evaluation`) can equally back a "run full evaluation" button.

---

## 9. Remaining Team-Dependent Tasks

| # | Task | Owner | Blocker |
|---|---|---|---|
| 1 | Run `eval/run_technical_benchmark.py` (adversarial timing/tokens) | Ismail | Ollama live + `GROQ_API_KEY` |
| 2 | Execute Stage 8 judge-reliability scenarios (5 skipped tests) | Soufiane | `GROQ_API_KEY` |
| 3 | End-to-end integration: Rihab's `retrieve()` → Soufiane's FSM → this checker | Rihab + Soufiane | Branch merge + data handoff |
| 4 | Same-context re-run of oracle configs (Single/Revise/Judge on RAG) | Ismail + Soufiane | Model access; removes the confound for those rows |
| 5 | One-shot test-split evaluation (21 rows) | Team, after freeze | All design decisions frozen |
| 6 | Review Gold Standard excerpts (IDs 68, 70, 80) flagged by Rihab | Rihab + Salma | Source PDFs |
| 7 | Streamlit UI build | Salma | Time (checker interface ready, §8) |
| 8 | Q4_K_M vs Q8_0 quantization benchmark (`models/bench.py quant`) | Ismail | Ollama, ~10–15 min run |
| 9 | Update proposal/slides with confirmed model names (Open Risk #13) | Team | — |

---

## 10. Reproduction Commands

```bash
# 1. Run the checker test suite (69 tests)
uv run --with openpyxl --with pypdf python -m pytest tests/test_numeric_checker_v2.py -v

# 2. Full offline pipeline (no models needed)
uv run --with openpyxl --with pypdf python -m eval.run_evaluation

# 3. Re-evaluate adversarial RAG V2 from raw answers
uv run --with openpyxl --with pypdf python eval/reevaluate_adversarial_v2.py
```

Inputs consumed: `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv`, `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv`, `Gold_Standard_Test_Set_FINAL_v5.6.xlsx`. All statistics recalculate exactly from these three files.
