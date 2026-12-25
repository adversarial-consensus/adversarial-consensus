# Adversarial Consensus

Three-agent debate pipeline (Generator → Prosecutor → Judge) for reducing grounded numeric,
multi-model, and supersession hallucinations on FAA Airworthiness Directives.
See `PROJECT.md` for the full scope, changelogs, and open risks. That file is the source of truth.

## Table of contents

- [The problem](#the-problem)
- [Research questions](#research-questions)
- [The solution](#the-solution)
- [The dataset](#the-dataset)
- [Setup, hardware, and exact commands](#setup-hardware-and-exact-commands)
- [Results](#results)
- [Prompt design](#prompt-design)
- [Limitations](#limitations)
- [Team roles](#team-roles)
- [Not yet verified in this session](#not-yet-verified-in-this-session)

## The problem

LLMs state wrong numbers confidently, even with the right text in front of them. That matters for
FAA Airworthiness Directives (ADs): ADs contain precise limits (e.g. "inspection every 500 flight
hours"), and a wrong number in aviation maintenance is a safety issue. Standard LLMs mix up or round
these numbers — swap inspection intervals between similar models, mix a superseded value with the
current one, or misapply a clause to the wrong serial-number range. RAG grounds the answer in
documents, but nothing questions the answer once it is generated. The project's operational question:
given correct retrieved context, does the Generator still fail to faithfully extract the right
number? That is grounded/faithfulness hallucination, not a knowledge gap, and it is scored with
deterministic numeric match (objective criteria), not FActScore-style semantic judgment.

## Research questions

Verbatim from the pitch (Oct 26, 2026):

1. **Is disagreement between agents linked to a higher error rate?** Not measured. The pipeline
   records agreement rates (e.g. live dev benchmark: `matches_generator_rate=0.667`,
   `matches_prosecutor_claim_rate=0.615`), but the repo contains no analysis linking disagreement to
   error rate.
2. **Does the debate reduce errors compared to a single-pass answer?** Measured on the 39-row dev
   split. Observed accuracies: Adversarial Judge 36/39 (92.31%) vs Adversarial Single (Generator
   alone) 34/39 (87.18%) vs Baseline V2 (single-pass RAG) 22/39 (56.41%). Paired McNemar on the
   same 39 dev questions: Baseline V2 vs Judge significant (exact p = 0.000519, Holm-adjusted
   p = 0.001557); Baseline V2 vs Single significant (p = 0.004181, Holm-adjusted p = 0.008362);
   Baseline V2 vs Revise not significant (p = 0.096252). Critical confound: the historical
   adversarial numbers were produced with **oracle context** (`Source_Excerpt` from the gold
   standard), while the Baseline used real RAG retrieval — so the gap does not isolate the debate
   architecture from context quality. The only same-context comparison is Adversarial RAG V2
   (real retrieval, 29/39 = 74.4%) vs Baseline V2 (22/39 = 56.41%), exact McNemar p = 0.03906
   (risk difference 17.9 pp, 95% CI [1.3%, 34.6%]), which is significant but on n = 39 with only
   9 discordant pairs — limited power, to be confirmed on the held-out 21-row test set.

## The solution

Components:
- **RAG** (Rihab): `retrieval.retrieve.retrieve(question, ad_number, k=10, max_chars=6000)`.
  ChromaDB index (803 chunks, 33 FAA AD documents: 28 final rules + 5 NPRM), embeddings
  `BAAI/bge-large-en-v1.5`, cosine similarity, metadata filter on AD number or FR Doc identifier
  before dense search. Whole passages within a 6,000-character budget.
- **Generator** (Mistral-7B via Ollama): drafts the answer from retrieved context only, with a
  verbatim `cited_text`, short `reasoning`, and a concise scalar `answer`.
- **Prosecutor** (Qwen2.5-7B via Ollama): audits the candidate answer with three sequential gates
  (the fact the question needs → verbatim citation presence → range bounds), then `objection` +
  `reason`.
- **Judge** (gpt-oss-120b via Groq): independently re-derives the answer from context first
  (`independent_derivation`), then compares (`final_answer`, `matches_generator`,
  `matches_prosecutor_claim`, `reason`).
- **Citation gate** (`fsm/gate.py`, pure Python, no LLM): Unicode normalization plus verbatim
  substring check; forces `objection=False` when the Prosecutor's citation is missing or fabricated.

Real flow (including Round 2 and exclusions):

```text
Question + ad_number
      │
      ▼
┌─────────────────────┐
│ generator_node      │── retrieve(question, ad_number, k=10, max_chars=6000)
│ (Mistral-7B, Ollama)│   ChromaDB filter-by-AD → dense search → raw_retrieved_context
└──────────┬──────────┘           truncate_context (6,000-char boundary-aware cap) → context
           │                          │
           │                          └─ retrieval failed AND no context → retrieval_excluded=True
           │                              (short-circuit: no generation; excluded from match-rate stats)
           ▼
┌─────────────────────┐
│ Generator (Round 1) │── cited_text → reasoning → answer
│                     │   citation verified log-only (never blocks or forces retry)
└──────────┬──────────┘
           ▼
┌─────────────────────┐
│ Prosecutor (Round 1)│── fsm/gate.py::verify_prosecutor_citation
│                     │   forces objection=False if cited_text not verbatim in context
└──────────┬──────────┘
           ▼
┌─────────────────────┐
│ Judge (Round 1,     │── independent_derivation FIRST (blind-first, ignores
│ unconditional)      │   Generator and Prosecutor), then final_answer,
│                     │   matches_generator, matches_prosecutor_claim, reason
└──────────┬──────────┘
           │ R1 disagreement? (Prosecutor objection OR Judge ≠ Generator)
      Yes ─┴─ No
           │      └─ R1_CONSENSUS → round stays 1, end
           ▼
┌─────────────────────┐
│ Round 2: Prosecutor │── audits Judge's R1 final_answer (not the Generator's)
│                     │   → Judge again → HARD STOP at Round 2
│                     │   (no Round 3 node; Round 3 JSON-parse fallback only
│                     │    via judge_failed flag)
└──────────┬──────────┘
           │
           ▼
┌────────────────────────────────────┐
│ aggregate_debate_results           │
│ excludes judge_failed=True rows    │
│ excludes retrieval_excluded rows   │
│ from match-rate stats; reports     │
│ both counts and row ids separately │
└────────────────────────────────────┘
```

FSM invariants preserved in `fsm/graph.py`: unconditional Round 1 Judge; no Generator
self-revision node; `round` increments strictly inside `judge_node` (router is read-only);
hard stop at Round 2; separate `round_1_summary` (~450 chars, composed from named pieces)
vs. immutable `context`; `build_initial_state()` convenience helper.

## The dataset

Gold standard: `Gold_Standard_Test_Set_FINAL_v5.6.xlsx`, sheet `Questions` — **60 rows,
100% verified**, no longer blocking anything (archived verification rules in `CLAUDE.md`).

- Split: 39 dev / 21 test (~65% / 35%); no AD number appears in both splits (confirmed,
  full sheet-wide check). The 21-row test split is untouched: 0 TEST IDs in any result file,
  verified programmatically by the offline pipeline.
- 26 rows parked (out-of-scope categories, duplicates, unresolved source conflicts, blocked
  on PDFs that never arrived) — see Parked tab for reasons per row.

Three trap categories (the only three; no fourth invented):

| Category | Dev rows | What it tests |
|----------|----------|---------------|
| Unit_Confusion | 13 | Unit/quantity confusion (hours time-in-service vs flight hours, intervals) |
| Multi_Model | 9 | Which models / how many models an AD applies to |
| Supersession | 17 | Which earlier AD / amendment applies; effective date of this AD vs bulletin date |

Each row has: ID, AD_Number, Question, Source_Excerpt (verbatim from the PDF), Ground_Truth_Answer
(short string / number / date / named list, exact-match scorable), Distractor, Trap_Category, Split.
Every row has a real named distractor — two values in the source that could plausibly be confused.
Explicitly out of scope for the primary set: exception/exclusion-applicability questions,
date-precision-only questions with no unit/model/supersession confusion, procedural-interpretation
questions, and cost-of-compliance table questions (these fail the pitch's "objective criteria" test).
Cross-document confusion is a documented stretch goal, not started.

## Setup, hardware, and exact commands

### Setup

```bash
# 1. Environment
# Export GROQ_API_KEY in PowerShell before any Groq call (Judge only;
# local-only runs need no key). Not committed to the repo.
# $env:GROQ_API_KEY = "<your-groq-api-key>"

# 2. Python dependencies
pip install -r requirements.txt    # ollama, groq, chromadb, sentence-transformers, pandas, openpyxl

# 3. Local models (exact tags)
ollama pull mistral:7b
ollama pull qwen2.5:7b
```

All LLM calls route through `models/llm_clients.py` (`_chat`, `_groq_chat`, `MAX_CONTEXT_CHARS=6000`).
Export `GROQ_API_KEY` in PowerShell before any Groq call (local-only runs need no key).

### Hardware

- Ismail's machine: HP Omen laptop, RTX 3070, 8 GB VRAM (Camber / GitHub Student Pack; Groq free
  tier for the Judge only; zero paid compute).
- Mistral-7B + Qwen2.5-7B do not fit together at Q4_K_M; official runs swap models, ~3–5 s per
  switch. Q8_0 is a single-model reference only, not benchmarked.
- Groq free-tier limits (org-level): 30 req/min, 1,000 req/day, 8,000 tokens/min, 200,000
  tokens/day. Judge prompts are kept short, calls paced (~2.5 s between Groq calls), Judge context
  capped at 6,000 chars.

### Exact commands

Run the app (NiceGUI workbench, reads `results/dev_benchmark_2026-12-10.csv`):

```bash
python demo/app.py
```

Run unit tests (deterministic, no model keys needed except Stage 8):

```bash
pytest tests/test_gate.py -v
uv run --with openpyxl --with pypdf python -m pytest tests/ -v
```

Suite status: 138 passed, 0 skipped, 0 failed (138 collected). All tests pass — the 5 judge reliability
scenarios in `tests/test_judge_reliability.py` were run successfully by Ismail (he is the one who can
run local/Groq model calls), so nothing is skipped.

Run the offline evaluation pipeline (no model calls; 6 stages: input checks, metrics + Wilson CIs,
paired McNemar + Holm-Bonferroni, 6 figures):

```bash
python -m eval.run_evaluation
```

Regenerate the Adversarial RAG V2 scoring from the real-retrieval benchmark:

```bash
uv run --with openpyxl --with pypdf python eval/evaluate_real_retrieval.py
```

Capture Adversarial FSM timing (runnable with Ollama + Groq API key):

```bash
python -m eval.run_technical_benchmark Gold_Standard_Test_Set_FINAL_v5.6.xlsx
```

Local model benchmarks (Q4_K_M vs Q8_0, single/pair/quant modes):

```bash
python models/bench.py single mistral:7b qwen2.5:7b
python models/bench.py pair mistral:7b qwen2.5:7b
python models/bench.py quant mistral:7b-q4_k_m mistral:7b-q8_0
```

Test split protection: never tune prompts or run exploratory tests on the 21-row test split
(`Split == "test"`); dev split (39 rows) only for instrumentation and pipeline validation.

## Results

All numbers below are from the 39-row dev split evaluated with `eval/numeric_checker_v2.py`
(69 tests passing; deterministic exact-match checker; `strict == lenient` under current rules).
No TEST-split results exist.

Accuracy (strict):

| Configuration | Correct | Accuracy | Wilson 95% CI |
|---|---|---|---|
| Baseline V1 | 19/39 | 48.72% | [33.86%, 63.80%] |
| Baseline V2 | 22/39 | 56.41% | [40.98%, 70.70%] |
| Adversarial Single (oracle context) | 34/39 | 87.18% | [73.29%, 94.40%] |
| Adversarial Revise (oracle context) | 30/39 | 76.92% | [61.66%, 87.35%] |
| Adversarial Judge (oracle context) | 36/39 | 92.31% | [79.68%, 97.35%] |
| Adversarial RAG V2 (real retrieval) | 29/39 | 74.4% | [57.9%, 86.1%] |

By category (Judge, oracle context): Unit_Confusion 76.92%, Multi_Model 100.00%,
Supersession 100.00%. By category (Adversarial RAG V2, real retrieval):
Unit_Confusion 10/13 (76.9%), Supersession 13/17 (76.5%), Multi_Model 6/9 (66.7%).

Paired McNemar (same 39 dev questions):

| Comparison | b (Adv right, Base wrong) | c (Base right, Adv wrong) | Exact p | Holm-adjusted p | Significant (α=0.05) |
|---|---|---|---|---|---|
| Baseline V2 vs Adversarial Judge | 15 | 1 | 0.000519 | 0.001557 | Yes |
| Baseline V2 vs Adversarial Single | 14 | 2 | 0.004181 | 0.008362 | Yes |
| Baseline V2 vs Adversarial Revise | 13 | 5 | 0.096252 | 0.096252 | No |

Same-context comparison (both RAG): Adversarial RAG V2 vs Baseline V2 — exact McNemar p = 0.03906
(a=21 both correct, b=8, c=1, d=9 both incorrect), risk difference 17.9 pp, 95% exact CI
[1.3%, 34.6%]. Limited power (n=39, 9 discordant pairs); confirm on the test set.

Baseline V2 timing (39 questions): retrieval 0.226 s mean (0.151 s median), generation 1.423 s
mean, total 1.651 s mean per question (~64.4 s total). Adversarial timing can be captured by running `eval/run_technical_benchmark.py` (requires Ollama + Groq API key). The FSM tracks `total_elapsed_s`/`judge_tokens`; not yet executed in this session.

Live dev benchmark (n=39, real retrieval, FSM): `judge_failed=0`, `retrieval_excluded=0`,
`matches_generator_rate=0.667`, `matches_prosecutor_claim_rate=0.615`,
`generator_citation_verified_rate=0.513`; retrieval quality flags: `excerpt_verbatim=14`,
`answer_value_present=15`, `no_signal=10`. These are agreement rates between pipeline components,
not accuracy against Ground_Truth_Answer.

Dev retrieval (static harness, n=39): strict — complete `Source_Excerpt` in one retrieved passage
at rank ≤ 3: 21/39 (53.8%); rank 1: 15/39 (38.5%); rank ≤ 5: 22/39 (56.4%). Soft — ≥90% of
excerpt words somewhere in context: 37/39 (94.9%). Soft score is lexical coverage, not answer
accuracy.

Known error patterns (dev): Multi_Model is the weakest category everywhere (baseline 3/9 =
33.3%; retrieval failures on IDs 22, 54, 77, 81); distractor inclusion (IDs 10, 39);
"effective date of this AD" vs bulletin date confusion (IDs 44, 58); unit normalization
(IDs 98, 99 — "Time-in-service (TIS)" vs "hours time-in-service").

## Prompt design

All prompts live in `prompts/{generator,prosecutor,judge}.md`, use plain `.format()` placeholders
only (no Jinja2), and interpolate `{context}` exactly once. Field order in `schemas/outputs.py`
is the anti-anchoring sequence and the prompts mirror it in their JSON examples.

### Per agent

**Generator**
- Job: extract the exact answer from the provided context only.
- Model: `mistral:7b` (Mistral-7B-Instruct v0.3, Q4_K_M), local Ollama, `temperature=0`,
  `seed=42`, `num_ctx=4096`.
- Inputs: `context`, `question`, `prior_round_summary`.
- Output schema (`GeneratorOutput`): `cited_text` → `reasoning` → `answer` (anti-anchoring order:
  citation and reasoning before the scalar commitment).
- Key parts: verbatim `cited_text` copied exactly from context; 1–2 sentence `reasoning` on units/
  model applicability / supersession; concise scalar `answer` (number + unit, exact date, model/SB
  ID, or explicit prohibition such as "No tolerance allowed"); no full sentences.

**Prosecutor**
- Job: verify a candidate answer against context using three sequential gates.
- Model: `qwen2.5:7b` (Qwen2.5-7B-Instruct, Q4_K_M), local Ollama, `temperature=0`, `seed=42`,
  `num_ctx=4096`.
- Inputs: `context`, `question`, `target_answer`, `target_cited_text`.
- Output schema (`ProsecutorOutput`): `fact_needed` → `is_range_type` → `range_low_found` →
  `range_high_found` → `cited_text` → `objection` → `reason` (gate order is the field order).
- Key parts: Gate 1 states exactly what the question asks for (anti-anchoring/relevance); Gate 2
  treats the candidate answer as an untrusted hypothesis and requires exact verbatim `cited_text`
  (enforced by deterministic Python substring match in `fsm/gate.py`); Gate 3 handles range/dual
  thresholds (`is_range_type`, both bounds). `objection: true` only for a genuine contradiction on
  `fact_needed`. The prompt's JSON braces are doubled so `str.format()` no longer raises on lone
  braces.

**Judge**
- Job: independently re-derive the answer from context first, then compare.
- Model: `openai/gpt-oss-120b` via Groq free tier (reasoning model; `reasoning_effort="low"`,
  `max_tokens=1000`, `temperature=0`; context capped at 6,000 chars).
- Inputs: `context`, `question`, Generator's answer/cited text, Prosecutor's verdict/fact
  needed/cited text/reason, `citation_verified_flag`, `prior_round_summary`.
- Output schema (`JudgeOutput`): `independent_derivation` → `final_answer` → `matches_generator` →
  `matches_prosecutor_claim` → `reason` (independent derivation must precede comparison booleans).
- Key parts: derive solely from context before any comparison; never "approve"/"reject" the
  Generator directly; `citation_verified_flag=false` means the Prosecutor's objection lacks verbatim
  support and is weighed heavily.

### Design decisions (failure seen → what changed → did evidence show it helped)

**Field order / anti-anchoring sequence**
- Failure: models committing to a scalar before grounding (anchoring on the candidate answer).
- Change: `schemas/outputs.py` forces citation/reasoning/derivation fields before `answer`/`final_answer`; prompts mirror the order.
- Evidence: design principle recorded in `CLAUDE.md`; not measured as an isolated ablation on dev rows.

**Prosecutor's three sequential checks (relevance → citation → range bounds)**
- Failure: pilot false alarms fell into 3 root causes — (a) discrepancy irrelevant to the question
  (ID 53), (b) flat misread, claims something absent that is present (ID 54), (c) wrong bound of a
  stated range (ID 50). 5/36 correct answers degraded by false alarms in `revise` (IDs 24, 50,
  53, 54, 80).
- Change: three gates reflected in field order; deterministic `verify_prosecutor_citation` gate
  overrides `objection` when `cited_text` is not verbatim in context (catches 24, 53).
- Evidence: citation gate verified on dev rows; gate overrides false objections, but it catches only
  a subset of false alarms — ID 50-style bound errors need separate handling; the Prosecutor's own
  reasons are often wrong, so the fix is three separate gates, not one generic fix.

**Judge derives independently (blind-first), no self-revision**
- Failure: when the Generator self-revised from Prosecutor feedback it destroyed 3 previously-correct
  answers (50, 54, 80) by trusting false alarms, and fixed only 1/2 of genuine errors. Mode (b):
  Prosecutor stayed silent on a wrong answer (ID 60), so the debate never got a chance to help —
  a coverage gap.
- Change: Judge always re-derives from the original retrieved context before comparing; Generator
  self-revision node removed entirely from the FSM; Judge called unconditionally in Round 1.
- Evidence: ablation — `judge_noprosec` (Generator + Judge, no Prosecutor) kept 5/5 correct answers
  against the same false alarms and fixed IDs 58 and 60, but still fixed only 1/2 of genuine errors
  (robustness fix, not a correction-rate fix). Full debate `judge` = 30/39 strict vs `judge_noprosec`
  29/39; ID 100 (`"No tolerance allowed."`) flipped to `"0%"` without the Prosecutor, stayed correct
  with it (+1 row).

**Unconditional Round 1 Judge**
- Failure: silent misses — wrong answers never flagged by the Prosecutor never reached the Judge.
- Change: Round 1 Judge always runs, regardless of Prosecutor output; `round` stays 1 on
  `R1_CONSENSUS`, becomes 2 only on Round 2 completion.
- Evidence: coverage fix recorded in FSM invariants (`test_graph_topology.py`); cost estimate
  ~20k tokens / 39 rows (~500/question; measured 32,789 tokens for the full ablation pass) against
  the 200k tokens/day Groq limit.

**Context and token limits**
- Failure: context too large for the Judge's Groq free-tier limits; unpaced calls hit the 30 req/min cap.
- Change: `MAX_CONTEXT_CHARS = 6000`, boundary-aware `truncate_context` snapping to paragraph /
  whitespace boundaries; `retrieve()` keeps whole passages within 6,000 chars; Groq calls paced
  ~2.5 s apart (30 req/min) and paced by returned tokens against the 8,000 tokens/min budget.
- Evidence: recorded in `models/llm_clients.py` and `CLAUDE.md`; not measured as an ablation.

**Why the citation gate is code, not a prompt**
- Failure: LLM prompts cannot guarantee verbatim citation; fabricated citations slip through as
  false alarms.
- Change: pure-Python `fsm/gate.py` normalizes Unicode dashes/quotes/NBSP, rejoins PDF hyphenated
  line breaks, treats doubled quote artifacts (`''` → `"`) as equivalent, requires ≥ 2 chars of
  cited text, and checks verbatim substring presence.
- Evidence: 13/13 unit tests pass in `tests/test_gate.py`; live dev finding — `generator_citation_verified=True`
  held on all 4 `no_signal` rows (22, 29, 68, 77) despite wrong/incomplete answers on 3 of them,
  proving citation verification confirms no fabrication but says nothing about whether the quote was
  the right one to answer the question.

## Limitations

State plainly, no hype:

- **Dev split only.** All published numbers are on the 39-row dev split unless a test result
  exists. The 21-row test split is untouched and must be evaluated exactly once, after all design
  decisions are frozen.
- **Dev scores may be optimistic.** Prompts were shaped using dev rows, so dev results reflect the
  same data used for design.
- **Context confound.** The historical adversarial numbers (Single 87.18%, Revise 76.92%, Judge
  92.31%) used oracle context (`Source_Excerpt`); the Baseline used real RAG retrieval. The
  observed gap cannot be attributed solely to the debate architecture. The same-context comparison
  (Adversarial RAG V2 74.4% vs Baseline V2 56.41%, p = 0.03906) isolates context quality better
  but is limited to n = 39.
- **Judge is far larger than the Generator** (gpt-oss-120b vs Mistral-7B), so the gain cannot all
  be credited to debate. An earlier pilot checker measured `big_single_pass` (`gpt-oss-120b` alone)
  at **33/39 (84.62%) Strict / 35/39 (89.74%) Lenient**, vs. 30/39 Strict / 37/39 Lenient for the
  full Judge (source file not retained in the repo).
- **Citation verified does not mean correct.** Verbatim citation can hold on wrong or incomplete
  answers (dev rows 22, 29, 68, 77).
- **Limited power.** n = 39 dev rows, 9 discordant pairs in the RAG-vs-RAG McNemar; confirm on
  the 21-row test set.
- **Multi_Model is the weakest category** (retrieval cannot reliably fetch specific model lists /
  counts; soft retrieval coverage 94.9% but strict verbatim excerpt at rank ≤ 3 is only 53.8%).
- **Revise is worse than Single** (30/39 vs 34/39 strict): Prosecutor feedback degraded correct
  answers — this motivated removing Generator self-revision.
- **Adversarial timing can be captured** by running `eval/run_technical_benchmark.py` (requires Ollama + Groq API key). The FSM tracks `total_elapsed_s`/`judge_tokens`; not yet executed in this session.
- **Stage 8 judge reliability tests** (5 scenarios) — all pass, run by Ismail; Judge reliability
  on live gpt-oss-120b verified on dev rows.
- **Known bugs not fixed:** markdown `**` bold markers inserted during chunking break verbatim
  contiguity (rows 29, 11); boilerplate (FR "List of Subjects", docket/contact info, CAA preamble)
  occasionally outranks the answer-bearing passage (rows 22, 28, 29, 68, 77, 87); Gold Standard
  excerpts for IDs 68, 70, 80 are not verbatim matches to the published source text.
- **Q8_0 single-model reference** (`models/bench.py quant` mode) is available but not benchmarked.

## Team roles

- **Soufiane — Orchestration & Agent Logic.** LangGraph StateGraph debate FSM
  (`fsm/graph.py`, `fsm/aggregate.py`); prompts for all 3 agents and deterministic citation gate
  (`prompts/`, `schemas/outputs.py`, `fsm/gate.py`); agent wrappers
  (`agents/{generator,prosecutor,judge}.py`, `agents/_parsing.py`); RAG retrieval wired into
  `generator_node` (`raw_retrieved_context` vs `truncated_context`, `retrieval_quality_flag`,
  `retrieval_excluded` short-circuit); gold-standard curation and audit coordination.
- **Ismail — Infrastructure & Local Models.** Local runtime via Ollama/GGUF
  (`models/llm_clients.py`); VRAM / model-swapping answer; Groq Judge access
  (`gpt-oss-120b` confirmed working); 39-row dev pilot and no-Prosecutor ablation
  (`scripts/pilot/run_dev.py`, `scripts/pilot/rescore.py`, `results/dev_results_ablation39.csv`).
- **Rihab — RAG Pipeline & Embeddings.** FAA AD ingestion and cleaning (33 documents); structural
  chunking and metadata handling (`retrieval/chunker.py`, `retrieval/update_metadata.py`);
  ChromaDB indexing with `BAAI/bge-large-en-v1.5` (803 chunks); `retrieve(question, ad_number,
  k=10, max_chars=6000)` (pushed to `main` 2026-12-07); dev retrieval evaluation (strict
  21/39 at rank ≤ 3; soft 37/39 = 94.9%).
- **Salma — Baseline & Benchmarking.** Numeric Checker V2
  (`eval/numeric_checker_v2.py`, 69 tests, 4 targeted fixes); offline evaluation pipeline
  (`eval/run_evaluation.py`); statistical validation (`eval/mcnemar_test.py`, exact McNemar +
  Holm-Bonferroni, validated against statsmodels); 6 figures; verification reports in `reports/`.
- **Interface — NiceGUI workbench (`demo/app.py`) — DONE.** Soufiane, in collaboration with Ismail.

## Not yet verified in this session

- `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv` (29/39) and the ablation
  `results/dev_results_ablation39.csv` can be re-run end-to-end with Ollama models and a Groq API key;
  not executed in this session; reported as recorded in the repo.
- Research question 1 (disagreement linked to higher error rate) was not measured anywhere in the
  repo.
- Test counts in `PROJECT.md` were stale ("118 collected, 113 pass, 5 skipped"); corrected to
  **138 collected, 138 passed, 0 skipped, 0 failed** — all tests pass, including the 5 judge
  reliability scenarios run by Ismail. `test_gate.py` 15/15, `test_graph_topology.py` 16/16,
  `test_parsing.py` 15/15, all confirmed.
- Groq-dependent steps (Judge runs, Stage 8 tests, `eval/run_technical_benchmark.py`) require a `GROQ_API_KEY`, exported per PowerShell session (`$env:GROQ_API_KEY = "..."`); not committed to the repo, not executed in this session, but runnable whenever the key is exported.
- `docs/` is referenced in the repository structure but does not exist on disk (legacy, superseded
  by `PROJECT.md`).
- The end-to-end pipeline (RAG → FSM → Numeric Checker V2 in a single run) has not been executed;
  components are individually validated only.