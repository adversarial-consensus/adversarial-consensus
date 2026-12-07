# Adversarial Consensus --- Project Doc

Last updated: 2026-12-07 (Rihab: RAG pipeline implemented and pushed to
main)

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

## Change log --- 2026-12-05 (gold standard)

-   **Gold-standard dataset is now FULLY COMPLETE**: 60 rows, 100%
    independently verified (0 of 60 have an empty `Verified_By`). Open
    Risk #10, the largest remaining blocker since the dataset was first
    drafted, is RESOLVED.
-   Rows 86, 96, 97, 104 --- previously blocked on missing source PDFs
    (2026-09536, 2024-28790) --- were moved to Parked rather than left
    unresolved. Open Risk #11 resolved this way.
-   Row 81 --- previously tagged "NEEDS HUMAN REVIEW" (question/answer
    mismatch) --- fully rewritten into a real Multi_Model row and
    verified. Open Risk #12 resolved.
-   **Gold-standard dataset no longer blocks anything.** Build Order
    step 1 is fully closed.

## Change log --- 2026-11-30 (models)

-   Local models measured (Ismail): Mistral-7B and Qwen2.5-7B are both
    Q4_K_M. They do NOT fit together in 8 GB VRAM, so Ollama swaps them
    (3-5s per switch). Open Risk #2 resolved.
-   Judge: Llama-3.3-70B is retired on Groq (free/developer).
    Replacement `openai/gpt-oss-120b` confirmed working. Open Risk #1
    updated.
-   Generator = Mistral-7B in all local tests (proposal said
    Llama-3.1-8B). Confirmed by the team (Open Risk #13) --- reason: a
    professor remark, relayed by Ismail (not yet independently
    re-confirmed), that the 3 agents must be different model families.

### Critical open item --- NOT a gold-standard issue, an orchestration/eval design issue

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

## Stack (current --- verify before trusting, catalogs change)

-   Generator: Mistral-7B-Instruct (Ollama `mistral:7b` = v0.3 instruct,
    Q4_K_M), local via Ollama -\> CONFIRMED by the team. Proposal named
    Llama-3.1-8B-Instruct. Reason: a professor remark (relayed by
    Ismail, not yet independently re-confirmed) that agents must not
    share a model family. Update the slides ("Technologies") and
    document this before any presentation of results (Open Risk #13 ---
    STILL NOT DONE).
-   Prosecutor: Qwen2.5-7B-Instruct (Ollama `qwen2.5:7b`, Q4_K_M), local
    via Ollama (matches proposal).
-   Judge: `openai/gpt-oss-120b` via Groq free tier --- confirmed
    working on Ismail's account. `llama-3.3-70b-versatile` and
    `llama-3.1-70b-versatile` (proposal) are both retired/unavailable on
    Groq free tier. Reasoning model --- reasoning tokens count as
    output; use max_tokens \~1000, reasoning_effort "low" by default,
    request JSON `{"final_answer","reason"}`. Free limits (org-level):
    30 req/min, 1,000 req/day, 8,000 tokens/min, 200,000 tokens/day ---
    cap context sent to Judge at 6,000 chars, pace calls.
-   Retrieval: IMPLEMENTED (Rihab). Metadata filter on AD number or FR
    Doc identifier BEFORE dense search over ChromaDB,
    `bge-large-en-v1.5` embeddings with the appropriate query prefix,
    cosine similarity, whole passages up to 6,000 characters. The models
    metadata is stored but is not currently used as a filter.
-   Ingestion: DONE (Rihab). 33 FAA AD documents processed: 28 final
    rules + 5 NPRM. PDFs converted to clean text.
-   Chunking: IMPLEMENTED and validated on the 33 documents (Rihab).
    Splits on paragraph/section boundaries, handles oversized paragraphs
    and Markdown tables, removes page headers and duplicate chunks.
    Average chunk size is approximately 770 characters. NOTE: the
    current implementation uses a 300-word threshold, not a strict
    150-300-token target or a hard 512-token cap.
-   Orchestration: LangGraph StateGraph, hard stop at round 2 (3
    fallback only), summarize prior rounds not full replay. NOT YET
    BUILT --- Soufiane's active task.
-   Local quantization: Q4_K_M is the official configuration
    (Mistral-7B + Qwen2.5-7B do not fit together at Q4_K_M in 8GB;
    official runs use model swapping, 3-5s per switch). Q8_0
    single-model reference only, not benchmarked yet.
-   Eval: deterministic numeric-match checker = PRIMARY metric. NOT YET
    BUILT (Salma, status to be confirmed) --- required before final
    evaluation. The 39-row pilot used a rough, non-final checker. No
    range-typed gold answers remain in the final 60-row set.
-   Judge reliability test: known-answer set incl. Prosecutor raising a
    FALSE objection on an already-correct answer --- does Judge resist
    it --- NOT YET BUILT (Soufiane's task; important to test whether the
    Judge can be swayed either direction).
-   Reproducibility: temperature=0, seed 42, num_ctx 4096 for local
    models. Groq Judge: temperature 0, no seed (outputs can vary between
    runs). Record model tags and reasoning_effort in the README for
    every run.
-   Infra: Camber (GitHub Student Pack), Groq free tier (Judge only),
    zero paid compute. Ismail's machine: HP Omen, RTX 3070 laptop 8GB
    VRAM.

## Open Risks (update status as resolved)

1.  \[\~\] Groq catalog churns --- judge model confirmed working as of
    2026-11-30. STILL OPEN: update proposal/slides; keep model id in one
    env var, re-verify before every official run.
2.  [x] Mistral-7B + Qwen2.5-7B concurrent VRAM --- RESOLVED: do not fit
    together even at Q4_K_M; official runs use model swapping.
3.  [x] Regex/structural chunker validated on real AD formatting ---
    RESOLVED 2026-12-07 (Rihab). Remaining retrieval misses are
    documented in the dev evaluation.
4.  \[\~\] Dense retrieval may not discriminate numeric near-misses ---
    PARTLY MEASURED on dev only (n=39, provisional). Within-AD ranking
    misses remain (e.g. ID 77). Not measured on test.
5.  [x] AD numbers sometimes incorporated-by-reference --- RESOLVED,
    tracked per-row in final sheet.
6.  [x] Non-adversarial test set --- RESOLVED, every row has a real
    named adjacent distractor.
7.  [x] Wrong source-document cross-links --- RESOLVED.
8.  [x] AD_Number corrupted to raw dates --- RESOLVED.
9.  [x] Factually wrong gold-standard answer --- RESOLVED.
10. [x] Verified_By --- FULLY RESOLVED 2026-12-05. 60 of 60 live rows
    independently verified. This was the largest remaining gold-standard
    blocker; it is closed.
11. [x] Rows pending PDF confirmation --- RESOLVED by parking (sources
    never arrived).
12. [x] Row 81 question/answer mismatch --- RESOLVED, rewritten and
    verified.
13. \[\~\] Generator/Judge model-name drift from the original pitch ---
    CONFIRMED by the team, reasoning documented in Stack above. STILL TO
    DO: actually update the proposal/slides shown to the professor ---
    flagged repeatedly, not yet executed.
14. [ ] Groq free-tier limits --- keep Judge prompts short, pace calls,
    one key per member.
15. \[\~\] IN PROGRESS, 2026-12-06: Pilot run & Prosecutor ablation
    instrumented by Ismail (`results/dev_results_ablation39.csv` on
    branch `ismail-pilot-scripts`) confirmed 3 distinct Prosecutor/Judge
    failure modes (silent misses, destructive Generator self-revision on
    false alarms, and false alarms from 3 root causes) and showed
    `judge` (37/39 lenient) outperforming `judge_noprosec` (36/39) by
    preserving ID 100. STILL TO DO: implement the 3 required design
    fixes (coverage, robustness, precision) in LangGraph/prompts and
    re-measure with real retrieval + Salma's official checker.

## Team

-   **Soufiane --- Orchestration & Agent Logic**
    -   LangGraph StateGraph (debate FSM) --- NOT YET BUILT, active
        task.
    -   Prompt engineering for all 3 agents --- NOT YET BUILT, active
        task, now higher priority given Open Risk #15.
    -   Judge reliability test --- NOT YET BUILT, active task.
    -   Led gold-standard curation and audit coordination through
        completion.
    -   RAG integration: connect Rihab's `retrieve()` function to the
        LangGraph workflow.
-   **Ismail --- Infrastructure & Local Models**
    -   Local runtime via Ollama/GGUF (`models/llm_clients.py`) ---
        DONE.
    -   VRAM question (`models/bench.py`, `models/bench_results.csv`)
        --- DONE (models swap, do not fit together).
    -   Groq Judge access (`models/groq_test.py`,
        `models/groq_judge_test.py`) --- DONE (`gpt-oss-120b` confirmed
        working).
    -   39-row dev pilot & no-Prosecutor ablation
        (`scripts/pilot/run_dev.py`, `scripts/pilot/rescore.py`,
        `results/dev_results_ablation39.csv`) --- DONE.
    -   Q8_0 single-model benchmark --- NOT STARTED (lower priority).
-   **Rihab --- RAG Pipeline & Embeddings**
    -   FAA AD ingestion and document cleaning --- DONE (33 documents).
    -   Structural chunking and metadata handling --- DONE
        (`retrieval/chunker.py`, `retrieval/update_metadata.py`).
    -   ChromaDB indexing with `bge-large-en-v1.5` --- DONE (803
        chunks).
    -   Dense retrieval function
        `retrieve(question, ad_number, k=10, max_chars=6000)` --- DONE
        and pushed to main on 2026-12-07 (commit `4a4edd9`).
    -   Dev retrieval evaluation --- DONE provisionally (strict 21/39 =
        53.8% at rank \<= 3; soft 37/39 = 94.9% lexical coverage).
    -   Shared `rag_data.zip` with Soufiane.
    -   Remaining: support integration and debugging with Soufiane;
        review Gold Standard excerpt issues (IDs 68, 70, 80).
-   **Salma --- Interface, Baseline & Benchmarking**
    -   Streamlit UI --- status to be confirmed.
    -   Single-pass baseline --- pilot result exists; needs re-running
        once the official checker and real retrieval are integrated.
    -   Auto-Grader (deterministic numeric-match checker) --- status to
        be confirmed; required for final evaluation.

## Build Order

1.  Gold-standard annotation --- FULLY COMPLETE (60 rows, 100%
    verified). No longer blocks anything.
2.  Validate ingestion/chunking/retrieval on the 33 FAA AD documents ---
    DONE on the dev split (Rihab, 2026-12-07). `retrieve()` is ready for
    LangGraph integration and baseline evaluation. The pilot using
    oracle context must be re-run with real retrieval.
3.  Build and validate numeric-match evaluator --- Salma. Required
    before official evaluation.
4.  Integrate retrieval and build agent/debate orchestration ---
    Soufiane. Connect `retrieve()` to LangGraph, implement the three
    agents and the required coverage, robustness and precision fixes.
5.  Run the full dev benchmark with real retrieval (baseline and debate)
    using the official checker.
6.  Perform the final test evaluation on the 21-row test split exactly
    once, after all design decisions and tuning are frozen.
7.  Compute confidence intervals and McNemar's test; finalize results,
    report and presentation slides before the presentations beginning
    December 15, 2026.
