# Adversarial Consensus — Project Doc
Last updated: 2026-12-10 (Soufiane: RAG integration into debate FSM complete — real retrieve() wired to generator_node, live dev benchmark n=39 run; Rihab: RAG pipeline implemented and pushed to main; orchestration FSM, anti-anchoring prompts, deterministic citation gate, and agent wrappers built on agents/debate-loop)

## Change log --- 2026-12-10 (RAG integration, Soufiane)

-   `generator_node` in `fsm/graph.py` wired to real `retrieval.retrieve.retrieve(question, ad_number, k=10, max_chars=6000)`:
    -   raw vs truncated context kept as separate state fields (`raw_retrieved_context`, `truncated_context`);
    -   `retrieval_quality_flag` computed (`excerpt_verbatim` / `answer_value_present` / `no_signal` / `None`);
    -   `retrieval_excluded` short-circuit added — no generation on empty context, these rows excluded from aggregate match-rate stats (same pattern as `judge_failed`).
-   `fsm/aggregate.py`: fixed the all-excluded branch that was hardcoding `retrieval_excluded_count` to 0 — now uses computed `len(retrieval_excluded)`.
-   `fsm/gate.py`: added `''` → `"` doubled-quote normalization for chunker artifacts (`_UNICODE_REPLACEMENTS` and `normalize_text`).
-   Live dev benchmark results (n=39, all rows, real retrieval, run on Ismail's machine):
    -   judge_failed=0, retrieval_excluded=0;
    -   matches_generator_rate=0.667, matches_prosecutor_claim_rate=0.615, generator_citation_verified_rate=0.513;
    -   matches_generator_rate and matches_prosecutor_claim_rate are agreement rates between pipeline components, NOT accuracy against Ground_Truth_Answer — that comparison still requires Salma's checker, not yet built.
-   `retrieval_quality_flag` breakdown across the 39 rows: excerpt_verbatim=14, answer_value_present=15, no_signal=10 — exact match to the earlier static `verify_retrieval.py` harness, confirming retrieval behavior is stable between the standalone harness and live FSM invocation.
-   Critical finding from targeted citation check on 4 no_signal rows (22, 29, 68, 77): generator_citation_verified=True held on all 4 despite wrong or incomplete final answers on 3 of them. Citation verification confirms the Generator didn't fabricate a quote; it says nothing about whether the quote was the right one to answer the question. Three distinct causes found:
    -   (a) retrieval surfaced a real but irrelevant passage (rows 22, 77);
    -   (b) Generator cited the right passage but answered with a list instead of the required scalar count — Rule-6-style extraction miss (row 68, same pattern as earlier row 60 finding);
    -   (c) row 29 was actually answered correctly by the Generator but misclassified as no_signal by the retrieval harness due to a chunker artifact, not a real retrieval failure (see next item).
-   Two chunker-layer bugs found and root-caused, handed to Rihab, NOT YET FIXED:
    -   (1) markdown `**` bold markers inserted during chunking break verbatim contiguity for citation matching (confirmed on row 29 and earlier on row 11);
    -   (2) boilerplate (FR "List of Subjects" headers, docket/contact info, CAA applicability preamble) occasionally outranks the actual answer-bearing passage in dense retrieval (confirmed on rows 22, 28, 29, 68, 77, 87).
-   New scripts added: `scripts/smoke_retrieve.py`, `scripts/verify_retrieval.py`, `scripts/step2_wiring_smoke.py`, `scripts/step4_single_row_demo.py`, `scripts/step5_dev_benchmark.py` (resumable, incremental-write), `scripts/recompute_aggregate.py`, `scripts/step5b_citation_check.py`.

## Change log --- 2026-12-07 (RAG pipeline, Rihab)

-   RAG pipeline implementation pushed to `main` in commit `4a4edd9`.
    Files: `retrieval/chunker.py`, `retrieval/ingest.py`,
    `retrieval/retrieve.py`, and `retrieval/update_metadata.py`.
-   FAA document ingestion: 33 FAA AD documents processed (28 final
    rules + 5 NPRM). The Federal Register three-column PDF extraction
    issue was fixed during text conversion; the conversion tool still
    needs to be documented.
-   ChromaDB indexing: 803 chunks indexed using `BAAI/bge-large-en-v1.5`
    embeddings. The 5 NPRM documents detected are: `2026-20930`,
    `2026-21008`, `2026-21012`, `2026-22564`, `2026-22664`.
-   Retrieval implementation:
    `retrieve(question, ad_number, k=10, max_chars=6000)` filters by AD
    number or FR Doc identifier before dense similarity search, then
    returns whole passages within a 6,000-character context budget for
    the Judge.
-   Dev retrieval results (`n=39`, provisional; test split not used):
    -   Strict criterion: the complete `Source_Excerpt` appears in one
        retrieved passage at rank \<= 3: **21/39 (53.8%)**.
    -   Rank 1: **15/39 (38.5%)**.
    -   Rank \<= 5: **22/39 (56.4%)**.
    -   Soft criterion: at least 90% of the excerpt's words appear
        somewhere in the returned context: **37/39 (94.9%)**.
    -   The soft score measures lexical coverage, not answer accuracy or
        retrieval quality by itself.
    -   Remaining soft failures include ID 77 (ranking) and ID 81
        (excerpt split across chunks).
-   ID 71 fix: FR Doc `2026-15455` contains two ADs (`2026-15-01` and
    `2026-15-14`). The chunker now handles this document using
    `EXTEND_TO_END`, ensuring that the target AD content is included.
-   Experiments not retained: hybrid BM25 + RRF and section-title
    prefixes did not improve the overall dev results. Section-title
    prefixes remain disabled through `ADD_SECTION_TITLES = False`.
-   Gold-standard items requiring review: IDs 68, 70 and 80 have
    `Source_Excerpt` passages that are not verbatim matches to the
    published source text.
-   `data/` and `chroma_db/` are not stored in Git. The retrieval data
    and index were shared with Soufiane as `rag_data.zip`.
-   The 21-row test split has not been used for tuning and must be
    evaluated only once at the final evaluation stage.

## Change log --- 2026-12-06 (pilot & ablation)

-   **Full 39-row dev pilot & Prosecutor ablation run (Ismail):**
    Executed single-pass same-checker comparison
    (`scripts/pilot/run_dev.py`, `scripts/pilot/rescore.py`, results
    saved in `results/dev_results_ablation39.csv` on branch
    `ismail-pilot-scripts`) across `single`, `revise`, `judge` (full
    debate with Prosecutor), and `judge_noprosec` (Judge reviewing
    `single` with zero Prosecutor critique).
-   **Results (n=39 dev rows, oracle context, provisional rough
    checker):**
    -   `single` (Mistral-7B alone): strict **28/39** (71.8%), lenient
        **36/39** (92.3%).
    -   `revise` (Generator self-revision from Prosecutor feedback):
        strict **26/39** (66.7%), lenient **34/39** (87.2%) --- McNemar
        vs `single`: better 1, worse 3 ($p = 0.62$).
    -   `judge` (Full debate: Generator + Prosecutor + Judge): strict
        **30/39** (76.9%), lenient **37/39** (94.9%) --- McNemar vs
        `single`: better 2, worse 1 ($p = 1.00$).
    -   `judge_noprosec` (Generator + Judge alone, no Prosecutor):
        strict **29/39** (74.4%), lenient **36/39** (92.3%) --- McNemar
        vs `single`: better 2, worse 2 ($p = 1.00$).
-   **Key ablation findings:**
    -   Judge-alone (`judge_noprosec`) independently fixes silent-miss
        errors (ID 60) and Generator errors (ID 58), but flipped a
        previously-correct answer on ID 100 (`"No tolerance allowed."`
        $\rightarrow$ `"0%"`). With the Prosecutor confirming `AGREE`
        (`judge`), ID 100 stayed correct (`"no tolerance"`), giving full
        debate a +1 row edge (`37/39` vs `36/39` lenient; `30/39` vs
        `29/39` strict).
    -   Prosecutor generated 5/36 false alarms (IDs 24, 50, 53, 54, 80);
        `revise` degraded 3/5 correct answers (`34/39`), whereas `judge`
        rejected 5/5 false alarms.
    -   Because `single` already achieves 36/39 on oracle excerpts
        (ceiling effect), McNemar $p$-values are non-significant
        ($p = 1.00$); true Prosecutor impact remains to be measured
        under noisy RAG retrieval and the test split.

## Change log --- 2026-12-06 (orchestration & agent logic)

- **Core debate pipeline built on branch `agents/debate-loop` (Soufiane):**
  - Anti-anchoring Pydantic v2 schemas (`schemas/outputs.py`: `GeneratorOutput`, `ProsecutorOutput`, `JudgeOutput`) forcing reasoning/citation/derivation before scalar commitment.
  - Token-tight, anti-sycophancy prompt templates (`prompts/{generator,prosecutor,judge}.md`) with plain `.format()` placeholders and single-context interpolation (staying within Groq's 8,000 TPM cap); `prompts/prosecutor.md` JSON example braces doubled so `str.format()` no longer raises on lone braces.
  - Pure-Python deterministic citation verification gate (`fsm/gate.py`: `normalize_text`, `verify_citation`, `verify_prosecutor_citation`) with Unicode dash/quote/non-breaking-hyphen/minus/NBSP normalization, minimum cited-text length guard (`>= 2` chars), and PDF hyphenated line-break rejoining — 13/13 unit tests passing in `tests/test_gate.py`.
  - Thin agent wrappers (`agents/{generator,prosecutor,judge}.py`, shared boundary-aware `truncate_context` in `agents/_parsing.py`) built cleanly over Ismail's `models/llm_clients.py` runtime (`_chat`, `_groq_chat`, `MAX_CONTEXT_CHARS = 6000`); `validate_with_retry` exposes an optional `get_raw=` retry hook in `agents/_parsing.py` (the Judge falls back gracefully on unparseable JSON; Generator/Prosecutor re-parse identical text on retry), plus `truncate_context` None guard.
  - LangGraph `StateGraph` debate FSM (`fsm/graph.py`) and aggregation helper (`fsm/aggregate.py`): unconditional Round 1 Judge (fixes Coverage gap), blind-first independent Judge re-derivation with zero Generator self-revision (fixes Robustness gap), Round 2 Prosecutor auditing Judge R1 answer, hard stop at Round 2 (Round 3 JSON-parse fallback only), separate `round_1_summary` vs. immutable `context`, separate reporting of `judge_failed=True` rows; `round` stays `1` on `R1_CONSENSUS` and becomes `2` only on `R2_CONSENSUS`/`R2_HARD_STOP`, with cumulative `judge_tokens` across rounds; `row_id` coerced to `str` in `judge_failed_row_ids`.
- **COMPLETE:** Stage 6 (`tests/test_graph_topology.py`, 14/14) + Stage 7 parsing (`tests/test_parsing.py`, 15/15) + Stage 8 (`tests/test_judge_reliability.py`, 4/4 live Groq reliability tests across all 3 false-alarm modes + positive control on `dev` rows) — **46/46 collected tests pass** (4 skip without `GROQ_API_KEY`). `build_initial_state()` convenience helper added to `fsm/graph.py` and exported from `fsm/__init__.py`. Ready to merge into `main`. The 21-row `test` split remains untouched.

### Critical open item — NOT a gold-standard issue, an orchestration/eval design issue

Ismail instrumented the pilot (dev rows, oracle context, rough non-final
checker, n=39 --- tiny n, descriptive only, provisional). Generator
wrong on only 3/39 (ceiling effect --- not enough real errors yet to
measure the debate properly; needs real retrieval + test split to be
informative).

Breakdown of the 3 failure modes found:

(a) Prosecutor objects, answer is actually wrong (IDs 29, 58) --- 2
    cases. Row 29 may be a checker-direction artifact (right answer,
    wrong surface form) rather than a genuine Generator error ---
    UNCONFIRMED, ask Ismail whether excluding it changes the "fixed 1/2"
    numbers below.

(b) Prosecutor stays silent, answer is wrong (ID 60) --- 1 case. Judge
    is never invoked, so the debate mechanism gets no chance to help
    here no matter how good the Judge is. This is a COVERAGE gap.

(a') Prosecutor objects, answer was actually already correct --- 5/36
correct answers (14%; IDs 24, 50, 53, 54, 80) --- false alarms.

Two further findings on how the pipeline currently handles disagreement:

-   When the GENERATOR self-revises based on the Prosecutor's objection,
    it destroys 3 previously-correct answers (50, 54, 80) --- it trusts
    false alarms. Fixed only 1/2 of genuine errors either way.
-   When the JUDGE decides independently from the original retrieved
    context instead, it keeps 5/5 correct answers against the same false
    alarms (far more robust), but still only fixes 1/2 of genuine errors
    --- same correction ceiling as self-revision. So Judge-decides is a
    ROBUSTNESS fix (doesn't get fooled by bad objections), not by itself
    a correction-rate fix.
-   Ablation check (`judge` 37/39 vs `judge_noprosec` 36/39): calling
    the Judge without the Prosecutor matches full debate on 38/39 rows
    (fixing IDs 58 and 60), but flipped ID 100
    (`"No tolerance allowed."` $\rightarrow$ `"0%"`) where Prosecutor
    agreement preserved the right answer.
-   Prosecutor's false-alarm reasons are themselves often wrong, and
    fall into at least 3 distinct failure types, each needing a
    different fix:
    -   Flags a real discrepancy in the source but one that isn't
        actually relevant to what the question asked (ID 53) --- fix:
        tighten Prosecutor prompt to state which specific fact the
        question needs before citing any discrepancy.
    -   Flat misread --- claims something is absent from context when
        it's actually present (ID 54) --- fix: citation-verification
        (does the literal string the Prosecutor cites actually appear in
        the passage).
    -   Picks the wrong bound of a stated range (ID 50) --- fix: NEITHER
        of the above catches this; needs a separate bounds-comparison
        check.
    -   Code-based citation verification (Ismail's proposal) only
        catches a subset of false alarms (24, 53) --- do not expect it
        to solve the whole false-alarm problem on its own.

THREE SEPARATE DESIGN FIXES NEEDED, not one:

1.  COVERAGE (fixes mode b): call the Judge on every question, not only
    Prosecutor-flagged ones. Cost estimate \~20k tokens/39 rows
    (\~500/question; measured 32,789 tokens for full ablation pass) ---
    cheap against the 200k tokens/day Groq limit. Adopt as default.
    Watch the 8,000 tokens/min cap, pace calls.
2.  ROBUSTNESS (fixes the self-revision damage from a'): the JUDGE
    always re-derives the answer independently from the original
    retrieved context --- never just approves/rejects the Generator's
    self-revision. Remove "Generator self-revises from Prosecutor
    feedback" as an FSM step entirely.
3.  PRECISION (reduces a' at the source, before it reaches the Judge):
    tighten the Prosecutor's prompt per the 3 failure types above
    (relevance check, citation-verification, range-bounds check) ---
    these need separate handling, not one generic fix.

None of this is a final result --- n is tiny and the real measurement
only happens with real retrieval + the test split + Salma's final
checker. But the MECHANISMS found (silent misses happen; self-revision
is destructive; objections can be hallucinated in at least 3 distinct
ways) are actionable now for FSM/prompt design, independent of final
rates.

## Pitch (as proposed to professor, Oct 26 2026 --- source of truth for problem framing)

LLMs answer with the same confidence whether right or wrong. RAG grounds
the answer in documents, but nothing questions the answer once
generated. Solution: three-agent debate --- Generator drafts from
retrieved docs, Prosecutor hunts for errors (especially wrong numbers)
using corpus evidence, Judge accepts or sends back for correction.
Debate stops on agreement or after 2-3 rounds.

Research questions (verbatim from pitch):

-   Is disagreement between agents linked to a higher error rate?
-   Does the debate reduce errors compared to a single-pass answer?

## Goal

Reduce LLM hallucination via the three-agent debate pipeline above,
applied to FAA Airworthiness Directives (ADs).

## Research Question (operationalized)

NOT "does the model know obscure AD facts" (RAG alone solves that). IS:
given CORRECT retrieved context, does the Generator still fail to
faithfully extract the right number (swap intervals between similar
models, mix a superseded value with current, misapply a clause to the
wrong serial-number range). Grounded/faithfulness hallucination, not a
knowledge gap. This is the operational form of the pitch's two research
questions above.

## Why FAA ADs (from pitch, verbatim reasoning)

-   Strict numbers: ADs contain precise limits (e.g. "inspection every
    500 flight hours")
-   Weak point of LLMs: standard LLMs mix up or round these numbers
-   Easy to verify: Prosecutor can accept/reject on objective criteria
    --- 500h ≠ 1000h. This is why the eval metric below is deterministic
    numeric match, not FActScore --- objective criteria is the pitch's
    own stated mechanism, and only numeric claims support it.
-   High stakes: a wrong number in aviation maintenance is a safety
    issue

## Test Set --- STATUS: COMPLETE, 100% VERIFIED

Final size: **60 rows**, all independently verified.

-   Unit/quantity confusion --- **21 examples**
-   Multi-model ADs --- **13 examples** (thinnest category; nonzero,
    usable for McNemar's test at this project's scale)
-   Amendment/supersession --- **26 examples**

**Split:** 39 dev / 21 test (\~65% / 35%), no AD number appears in both
splits (confirmed, full sheet-wide check).

**26 rows parked** (out-of-scope categories, duplicates, unresolved
source conflicts, or blocked on PDFs that never arrived) --- see Parked
tab for reasons per row.

**Explicitly OUT of scope for the primary set**:
exception/exclusion-applicability questions, date-precision-only
questions with no unit/model/supersession confusion,
procedural-interpretation questions, and cost-of-compliance table
questions --- these fail the pitch's "objective criteria" test
(semantic/legal judgment, not a number comparison).

**Cross-document confusion category:** still not started. Documented
stretch goal only.

## Stack (current — verify before trusting, catalogs change)

- Generator: Mistral-7B-Instruct (Ollama `mistral:7b` = v0.3 instruct, Q4_K_M), local via Ollama
  -> CONFIRMED by the team. Proposal named Llama-3.1-8B-Instruct. Reason:
     a professor remark (relayed by Ismail, not yet independently
     re-confirmed) that agents must not share a model family. Update the
     slides ("Technologies") and document this before any presentation
     of results (Open Risk #13 — STILL NOT DONE).
- Prosecutor: Qwen2.5-7B-Instruct (Ollama `qwen2.5:7b`, Q4_K_M), local via
  Ollama (matches proposal)
- Judge: openai/gpt-oss-120b via Groq free tier — confirmed working on
  Ismail's account. llama-3.3-70b-versatile and llama-3.1-70b-versatile
  (proposal) are both retired/unavailable on Groq free tier. Reasoning
  model — reasoning tokens count as output; use max_tokens ~1000,
  reasoning_effort "low" by default, request JSON {"final_answer","reason"}.
  Free limits (org-level): 30 req/min, 1,000 req/day, 8,000 tokens/min,
  200,000 tokens/day — cap context sent to Judge at 6,000 chars, pace calls.
- Retrieval: IMPLEMENTED (Rihab). Metadata filter on AD number or FR
  Doc identifier BEFORE dense search over ChromaDB,
  `bge-large-en-v1.5` embeddings with the appropriate query prefix,
  cosine similarity, whole passages up to 6,000 characters. The models
  metadata is stored but is not currently used as a filter.
- Ingestion: DONE (Rihab). 33 FAA AD documents processed: 28 final
  rules + 5 NPRM. PDFs converted to clean text.
- Chunking: Two implementations exist:
  - On `main` (Rihab): structural chunker — splits on paragraph/section boundaries, handles oversized paragraphs and Markdown tables, removes page headers and duplicate chunks. Average chunk size ~770 chars. Uses 300-word threshold, not a strict 150-300-token target or hard 512-token cap. Validated on 33 documents.
  - On `agents/debate-loop` (design spec): regex on `\n\([a-z]\)\s+` — target 150-300 tokens, hard-capped at 512, sentence-level fallback split for oversized multi-model interval tables, light overlap (20-30 tokens) only between fallback sub-splits. Not yet validated against real AD formatting.
- Orchestration: Core debate pipeline (FSM, prompts, citation gate, agent wrappers) **built on branch `agents/debate-loop`** — LangGraph StateGraph (`fsm/graph.py`), deterministic citation gate + normalizer (`fsm/gate.py`, 13/13 unit tests passing in `tests/test_gate.py`), aggregation excluding `judge_failed` and `retrieval_excluded` rows (`fsm/aggregate.py`), anti-anchoring Pydantic v2 schemas (`schemas/outputs.py`), token-tight prompts (`prompts/{generator,prosecutor,judge}.md`), and thin agent wrappers with boundary-aware context truncation (`agents/{generator,prosecutor,judge}.py`, `agents/_parsing.py`) over `models/llm_clients.py`; unconditional Round 1 Judge, no Generator self-revision, Round 2 Prosecutor audits Judge R1 answer, hard stop at Round 2 (Round 3 JSON-parse fallback only), compressed `round_1_summary` separate from immutable `context`. `generator_node` wired to real `retrieval.retrieve.retrieve()` on `agents/debate-loop`; `retrieval_excluded` short-circuit added (no generation on empty context). Stages 6+7+8 complete: `test_graph_topology.py` 14/14, `test_parsing.py` 15/15, `test_judge_reliability.py` 4/4 (46/46 collected pass; 4 skip without `GROQ_API_KEY`). `build_initial_state()` convenience helper added to `fsm/graph.py` and exported from `fsm/__init__.py`.
- Local quantization: Q4_K_M is the official configuration (Mistral-7B +
  Qwen2.5-7B do not fit together at Q4_K_M in 8GB; official runs use
  model swapping, 3-5s per switch). Q8_0 single-model reference only,
  not benchmarked yet.
- Eval: deterministic numeric-match checker = PRIMARY metric. NOT YET
  BUILT (Salma, partially blocked) — this is now urgent given the pilot
  result above used a rough, non-final checker.
  RESOLVED: no range-typed gold answers remain in the final 60-row set.
- Judge reliability test: known-answer set incl. Prosecutor raising a
  FALSE objection on an already-correct answer — does Judge resist it
  — NEXT UP (Soufiane, Stage 8 after Stage 6 stub topology test).
- Reproducibility: temperature=0, seed 42, num_ctx 4096 for local models.
  Groq Judge: temperature 0, no seed (outputs can vary between runs).
  Record model tags and reasoning_effort in the README for every run.
- Infra: Camber (GitHub Student Pack), Groq free tier (Judge only), zero
  paid compute. Ismail's machine: HP Omen, RTX 3070 laptop 8GB VRAM.

## Open Risks (update status as resolved)

1. [~] Groq catalog churns — judge model confirmed working as of
       2026-11-30. STILL OPEN: update proposal/slides; keep model id in
       one env var, re-verify before every official run.
2. [x] Mistral-7B + Qwen2.5-7B concurrent VRAM — RESOLVED: do not fit
       together even at Q4_K_M; official runs use model swapping.
3. [x] Regex/structural chunker validated on real AD formatting —
       RESOLVED 2026-12-07 (Rihab). Structural chunker on `main` validated
       on 33 documents. Regex-based design on `agents/debate-loop` not
       yet validated; remaining retrieval misses documented in dev evaluation.
4. [~] Dense retrieval may not discriminate numeric near-misses —
       PARTLY MEASURED on dev only (n=39, provisional). Within-AD ranking
       misses remain (e.g. ID 77). Not measured on test.
5. [x] AD numbers sometimes incorporated-by-reference — RESOLVED,
       tracked per-row in final sheet.
6. [x] Non-adversarial test set — RESOLVED, every row has a real named
       adjacent distractor.
7. [x] Wrong source-document cross-links — RESOLVED.
8. [x] AD_Number corrupted to raw dates — RESOLVED.
9. [x] Factually wrong gold-standard answer — RESOLVED.
10. [x] Verified_By — FULLY RESOLVED 2026-12-05. 60 of 60 live rows
        independently verified. This was the largest remaining
        gold-standard blocker; it is closed.
11. [x] Rows pending PDF confirmation — RESOLVED by parking (sources
        never arrived).
12. [x] Row 81 question/answer mismatch — RESOLVED, rewritten and
        verified.
13. [~] Generator/Judge model-name drift from the original pitch —
        CONFIRMED by the team, reasoning documented in Stack above.
        STILL TO DO: actually update the proposal/slides shown to the
        professor — flagged repeatedly, not yet executed.
14. [ ] Groq free-tier limits — keep Judge prompts short, pace calls,
        one key per member.
15. [x] Pilot run (instrumented by Ismail) confirmed 3 distinct
        Prosecutor/Judge failure modes (silent misses, destructive
        Generator self-revision on false alarms, and false alarms from 3
        root causes). **The three design fixes (Coverage: unconditional R1
        Judge; Robustness: Judge blind-first independent re-derivation
        with no Generator self-revision; Precision: Prosecutor 3
        sequential gates + deterministic `verify_citation` gate) are
        IMPLEMENTED in code on `agents/debate-loop` (schemas/, prompts/,
        fsm/, agents/) with citation gate guards (min `>= 2` char cited
        text + PDF hyphenated line-break normalization), escaped braces in
        `prompts/prosecutor.md`, `validate_with_retry(..., get_raw=...)`
        retry hook + graceful JSON fallback across all 3 agents,
        `build_initial_state()` helper, `row_id` string coercion in
        `fsm/aggregate.py`, and cumulative `judge_tokens`. Tests:
        `test_gate.py` 13/13, `test_graph_topology.py` 14/14,
        `test_parsing.py` 15/15, `test_judge_reliability.py` 4/4 on `dev`
        rows (46/46 collected pass; 4 skip without `GROQ_API_KEY`). Stage
        6 + 7 + 8 suites are COMPLETE. Ready to merge into `main`. Still
        open: integration with real retrieval + Salma's official checker,
        and dev/test evaluation once those complete — the 21-row `test`
        split remains untouched until then.

## Team

- **Soufiane — Orchestration & Agent Logic**
  - LangGraph StateGraph (debate FSM) — **BUILT on `agents/debate-loop`** (`fsm/graph.py`, `fsm/aggregate.py`; Stage 6 stub test complete, 14/14)
  - Prompt engineering for all 3 agents & deterministic citation gate — **DONE on `agents/debate-loop`** (`prompts/{generator,prosecutor,judge}.md`, `schemas/outputs.py`, `agents/{generator,prosecutor,judge}.py`, `fsm/gate.py` + 13/13 tests in `tests/test_gate.py`)
  - Judge reliability test — **DONE** (`tests/test_judge_reliability.py`, 4/4 live Groq reliability tests across all 3 false-alarm modes + positive control on `dev` rows)
  - RAG integration: Rihab's `retrieve()` wired into `generator_node` in `fsm/graph.py` — **DONE** (`raw_retrieved_context` vs `truncated_context` kept separate, `retrieval_quality_flag` computed, `retrieval_excluded` short-circuit added)
  - Led gold-standard curation and audit coordination through completion
- **Ismail — Infrastructure & Local Models**
  - Local runtime via Ollama/GGUF — DONE (`models/llm_clients.py`)
  - VRAM question — DONE (models swap, do not fit together)
  - Groq Judge access — DONE (`gpt-oss-120b` confirmed working)
  - Q8_0 single-model benchmark — not started (lower priority)
  - 39-row dev pilot & no-Prosecutor ablation (`scripts/pilot/run_dev.py`, `scripts/pilot/rescore.py`, `results/dev_results_ablation39.csv`) — DONE
- **Rihab — RAG Pipeline & Embeddings**
  - FAA AD ingestion and document cleaning — DONE (33 documents)
  - Structural chunking and metadata handling — DONE (`retrieval/chunker.py`, `retrieval/update_metadata.py`)
  - ChromaDB indexing with `bge-large-en-v1.5` — DONE (803 chunks)
  - Dense retrieval function `retrieve(question, ad_number, k=10, max_chars=6000)` — DONE and pushed to main on 2026-12-07 (commit `4a4edd9`)
  - Dev retrieval evaluation — DONE provisionally (strict 21/39 = 53.8% at rank \<= 3; soft 37/39 = 94.9% lexical coverage)
  - Shared `rag_data.zip` with Soufiane
  - Remaining: support integration and debugging with Soufiane; review Gold Standard excerpt issues (IDs 68, 70, 80)
- **Salma — Interface, Baseline & Benchmarking**
  - Streamlit UI — in progress
  - Single-pass baseline — the pilot result above used this; needs re-running once the real checker exists
  - Auto-Grader (deterministic numeric-match checker) — NOT YET BUILT, now urgent given Open Risk #15

## Build Order

1. Gold-standard annotation — FULLY COMPLETE (60 rows, 100% verified).
   No longer blocks anything.
2. Validate ingestion/chunking/retrieval on the 33 FAA AD documents —
   COMPLETE through dev-split real-retrieval benchmarking (Soufiane,
   2026-12-10). `retrieve()` wired into `generator_node` in `fsm/graph.py`;
   live dev benchmark n=39 run with real retrieval:
   judge_failed=0, retrieval_excluded=0, matches_generator_rate=0.667,
   matches_prosecutor_claim_rate=0.615, generator_citation_verified_rate=0.513;
   retrieval_quality_flag breakdown: excerpt_verbatim=14,
   answer_value_present=15, no_signal=10 (matches static verify_retrieval.py
   harness exactly).
3. Build and validate numeric-match evaluator — Salma. **CURRENT BLOCKING
   ITEM** for actual accuracy numbers; required before official evaluation.
   matches_generator_rate and matches_prosecutor_claim_rate are agreement
   rates between pipeline components, NOT accuracy against
   Ground_Truth_Answer — that comparison still requires Salma's checker,
   not yet built.
4. Core orchestration (FSM, prompts, citation gate, agent wrappers) built on `agents/debate-loop` — **COMPLETE**: debate FSM (`round` stays `1` on `R1_CONSENSUS`, `2` on `R2` completion), citation gate (min `>= 2` char cited text + PDF hyphenated line-break normalization), escaped braces in `prompts/prosecutor.md`, `validate_with_retry(..., get_raw=...)` retry hook + graceful JSON fallback across all 3 agents, `build_initial_state()` helper, `row_id` string coercion in `fsm/aggregate.py`, cumulative `judge_tokens`. Tests: `test_gate.py` 13/13, `test_graph_topology.py` 14/14, `test_parsing.py` 15/15, `test_judge_reliability.py` 4/4 on `dev` rows (46/46 collected pass; 4 skip without `GROQ_API_KEY`). RAG integration complete (`retrieve()` wired to `generator_node`). The 21-row `test` split remains untouched until Salma's checker is merged.
5. Run the full dev benchmark with real retrieval (baseline and debate)
   using the official checker — unblocked once step 3 (Salma's checker) is done.
6. Perform the final test evaluation on the 21-row test split exactly
   once, after all design decisions and tuning are frozen.
7. Compute confidence intervals and McNemar's test; finalize results,
   report and presentation slides before the presentations beginning
   December 15, 2026.