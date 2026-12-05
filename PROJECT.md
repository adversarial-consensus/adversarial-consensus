# Adversarial Consensus — Project Doc
Last updated: 2026-11-30 (Ismail: local models, Judge, VRAM)

## Change log — 2026-11-30 (models only)
- **Local models measured (Ismail):** Mistral-7B and Qwen2.5-7B are both Q4_K_M. They do NOT fit together in 8 GB VRAM, so Ollama swaps them (3-5 s per switch). Open Risk #2 resolved.
- **Judge:** Llama-3.3-70B is retired on Groq (free/developer). Proposed replacement openai/gpt-oss-120b works on Ismail's free account. Open Risk #1 updated. Confirmed by the team.
- **Generator = Mistral-7B** in all local tests (proposal said Llama-3.1-8B). Confirmed by the team (Open Risk #13).

### Decisions confirmed by the team
1. Generator Mistral-7B-Instruct (v0.3) instead of Llama-3.1-8B. Proposal and slides to be updated.
2. Judge openai/gpt-oss-120b (Groq) instead of Llama-3.3-70B / Llama-3.1-70B.
3. Q4_K_M as the only official quantization; model swapping accepted (Q8_0 only as an optional single-model reference).

## Pitch (as proposed to professor, Oct 26 2026 — source of truth for problem framing)
LLMs answer with the same confidence whether right or wrong. RAG grounds
the answer in documents, but nothing questions the answer once generated.
Solution: three-agent debate — Generator drafts from retrieved docs,
Prosecutor hunts for errors (especially wrong numbers) using corpus
evidence, Judge accepts or sends back for correction. Debate stops on
agreement or after 2-3 rounds.

Research questions (verbatim from pitch):
- Is disagreement between agents linked to a higher error rate?
- Does the debate reduce errors compared to a single-pass answer?

## Goal
Reduce LLM hallucination via the three-agent debate pipeline above,
applied to FAA Airworthiness Directives (ADs).

## Research Question (operationalized)
NOT "does the model know obscure AD facts" (RAG alone solves that).
IS: given CORRECT retrieved context, does the Generator still fail to
faithfully extract the right number (swap intervals between similar
models, mix a superseded value with current, misapply a clause to the
wrong serial-number range). Grounded/faithfulness hallucination, not a
knowledge gap. This is the operational form of the pitch's two research
questions above.

## Why FAA ADs (from pitch, verbatim reasoning)
- Strict numbers: ADs contain precise limits (e.g. "inspection every
  500 flight hours")
- Weak point of LLMs: standard LLMs mix up or round these numbers
- Easy to verify: Prosecutor can accept/reject on objective criteria —
  500h ≠ 1000h. This is why the eval metric below is deterministic
  numeric match, not FActScore — objective criteria is the pitch's own
  stated mechanism, and only numeric claims support it.
- High stakes: a wrong number in aviation maintenance is a safety issue

## Test Set — STATUS: CONTENT COMPLETE, FINAL VERIFICATION IN PROGRESS
Final size: **64 rows** (not the original 100-150 target — see note
below). Three categories, locked to match what the Prosecutor can
score on OBJECTIVE criteria per the pitch:
- Unit/quantity confusion (hours vs. cycles, serial number ranges) —
  **23 examples**
- Multi-model ADs — different intervals for different aircraft
  models/serial ranges in the SAME document — **12 examples**
  (thinnest category; nonzero and usable for McNemar's test at this
  project's scale, but do not let it shrink further)
- Amendment/supersession — an older interval visible in the text
  alongside the current one — **28 examples**
- **1 row still tagged "NEEDS HUMAN REVIEW"** — content/category
  mismatch found during final cleanup (question and answer did not
  match each other), not yet resolved, not counted in the 63 above

**Why 64, not 100-150:** the original range was set before anyone had
annotated a single row under full rigor. In practice, every row that
survived review required real adjacent-distractor sourcing, verbatim
excerpt verification against the actual PDF, and independent
cross-checking — far more effort per row than originally scoped. After
multiple full audit passes (manual + AI-assisted, cross-checked against
source PDFs), 64 is the number of rows that are factually correct,
non-duplicate, in-scope, and properly categorized. Chasing the original
upper bound would have meant trading rigor for volume, which directly
undermines the eval method below (a padded set with weak traps pushes
baseline accuracy toward ceiling — see Open Risks #6, resolved by NOT
padding). This is a deliberate scope decision, not an incomplete task.

**Split:** 46 dev / 18 test (~72% / 28%), no AD number appears in both
splits (checked, confirmed clean as of last sheet version).

**Explicitly OUT of scope for the primary set** (decided 2026-11-05,
reconfirmed through several rounds of rejected candidates): exception/
exclusion-applicability questions ("does clause X apply or not"),
date-precision-only questions with no unit/model/supersession
confusion, procedural-interpretation questions ("once vs.
per-inspection"), and cost-of-compliance table questions. These fail
the pitch's own "objective criteria" test — they require semantic/legal
judgment, not a number comparison, which means they'd need the
SECONDARY eval metric (FActScore/NLI), not the primary Prosecutor
mechanism the whole pitch is built around. Any gold-standard row in one
of these shapes gets cut or rewritten to a numeric-extractable
question, never recategorized into a 4th dropdown value. A full batch
of such rows (15+ across several rounds) was found, rejected, and
parked rather than force-fit — see Parked tab in the sheet.

**Cross-document confusion category:** still not started. Remains a
documented stretch goal only, same as before — not pursued this round
given time constraints and the decision to stop adding rows (above).

## Stack (current — verify before trusting, catalogs change)
- Generator: Mistral-7B-Instruct (Ollama `mistral:7b` = v0.3 instruct, Q4_K_M), local via Ollama
  -> CONFIRMED by the team (all local tests use it). The proposal to the professor named
     Llama-3.1-8B-Instruct. Reason for the change: the professor's remark
     (reported by Ismail) that agents must not come from the same model
     family. With Mistral / Qwen / gpt-oss the three agents are three
     different families. Update the slides ("Technologies") and document
     this before any presentation of results (Open Risk #13).
- Prosecutor: Qwen2.5-7B-Instruct (Ollama `qwen2.5:7b`, Q4_K_M), local via
  Ollama (matches proposal — different model family from Generator, to
  avoid shared blind spots, per pitch)
- Judge: **openai/gpt-oss-120b via Groq free tier** — PROPOSED by Rihab,
  verified technically on Ismail's account 2026-11-30, CONFIRMED by the team.
  - Why: llama-3.3-70b-versatile is retired on Groq for free/developer
    accounts (shutdown announced for 2026-08-16, Groq deprecations page)
    and is not in the model list of Ismail's account. The proposal's
    llama-3.1-70b-versatile is not in the list either (its deprecation date
    was not verified directly; Rihab reports 2025-01-24).
    qwen/qwen3.6-27b was retired too (shutdown 2026-09-14, Groq changelog).
    Its successor qwen/qwen3.8-27b exists but is NOT recommended as Judge:
    same family as the Prosecutor.
  - Test on Ismail's account: model listed, one call OK (~1 s), JSON reply
    valid in 2/2 tests, reasoning_effort "low" and "medium" accepted.
  - It is a reasoning model: reasoning tokens count as output tokens. Use
    max_tokens ~1000, reasoning_effort "low" by default, and ask for JSON
    {"final_answer", "reason"}.
  - Free limits seen in Ismail's console (organization level): 30 requests/min,
    1,000 requests/day, 8,000 tokens/min, 200,000 tokens/day. Measured: ~370-470
    tokens for a small Judge call. A request above the per-minute token limit
    is rejected, so cap the context sent to the Judge (models/llm_clients.py cuts it at
    6,000 characters) and pace calls. Limits are per organization: each
    member uses their own key; never commit keys.
  - Plan B (untested): gpt-oss-20b local via Ollama. It does not fit fully in
    8 GB VRAM (Rihab estimates ~16 GB), so it would run split CPU/GPU:
    slower, weaker, and it would change the comparison.
  - Confound, now measured in a pilot: the Judge (120B) is far larger than
    the Generator (7B), so the baseline "same big model, single pass, no debate"
    was run on the dev rows (oracle context, rough checker, one run). Result:
    gpt-oss-120b alone scored about the same as the debate with the Judge
    (lenient 35/39 vs 37/39; strict 33/39 vs 29/39). It fixed errors the debate
    missed (the Prosecutor never objected, so the Judge was not called), but its
    answers are shorter and drop parts of compound answers. Tiny n, provisional
    rows, descriptive only: no evidence yet that debate beats the big model
    alone, and the pitch question (debate vs single pass) is not answered.
- Retrieval: metadata filter (model + AD number) BEFORE dense search
  over ChromaDB, bge-large-en-v1.5 embeddings — never dense-only
- Ingestion: federalregister.gov/api/v1/documents.json, FAA RULE docs
  — NOT YET STARTED (blocked on gold standard, now unblocked — this is
  the next active work item, see Build Order)
- Chunking: regex on \n\([a-z]\)\s+ — STILL UNVALIDATED against real AD
  formatting. Target chunk size, once validated: 150-300 tokens,
  hard-capped at 512 (bge-large-en-v1.5's limit), with a sentence-level
  fallback split for any structural chunk that exceeds ~400-450 tokens
  (expected for multi-model interval tables — exactly the content the
  Multi_Model gold-standard rows test, so don't let this silently
  truncate). Light overlap (20-30 tokens) recommended only between
  fallback sub-splits of one oversized chunk, not between unrelated
  structural chunks.
- Orchestration: LangGraph StateGraph, hard stop at round 2 (3 fallback
  only), summarize prior rounds not full replay
- Local quantization: Q4_K_M is the official configuration. Measured
  (Ismail; RTX 3070 laptop 8 GB, 32 GB RAM, Ollama 0.40.18):
  - `ollama show`: Mistral-7B v0.3 and Qwen2.5-7B are both Q4_K_M.
  - Each model alone: 100% GPU (`ollama ps`: Mistral 5.0 GB, Qwen 4.8 GB at
    num_ctx 4096).
  - Both together do NOT fit (9.8 GB loaded vs ~8.3 GB free VRAM). Alternating
    calls reloaded the model every time (3.1-3.3 s for Mistral, 3.5-4.7 s for
    Qwen per switch) and only one stayed loaded. Speed once loaded: 69-81
    tok/s (Mistral), 57-72 tok/s (Qwen; varies from run to run); a short answer takes ~0.3 s.
  - Q8_0 NOT benchmarked yet. Sizes: Mistral q8_0 7.7 GB (Ollama library
    page; ~1.75x Q4_K_M, not 2x); Qwen2.5-7B Q8_0 ~7.5-8.1 GB (community
    GGUF pages, not confirmed on Ollama's page). Two together cannot fit; one
    alone is borderline and may split CPU/GPU, so its speed is not comparable
    with Q4_K_M. Use Q8_0 only as a single-model reference (VRAM/latency
    labelled as partial offload).
  - Idea, not implemented: run the eval stage by stage over all questions
    (all Generator calls, then all Prosecutor calls) to cut the model swaps.
- Eval: deterministic numeric-match checker (regex/extraction against
  gold values) = PRIMARY metric. NOT YET BUILT — this is the next
  active work item after ingestion validation (see Build Order).
  Required baseline: Judge model single-pass + RAG, no debate, on Groq.
  Report confidence intervals / McNemar's test, not raw deltas.
  FActScore/NLI secondary only, for non-numeric claims (none exist in
  the final gold set — all out-of-scope non-numeric rows were cut or
  parked, see Test Set above).
  RESOLVED: range-typed gold answers (e.g. "-0012 through -0040") were
  rewritten to scalar-extractable questions during gold-standard
  cleanup rather than left for the checker to parse as ranges. Decide
  with Salma whether any remaining row still needs range support
  before building the checker — check the final sheet for any
  surviving range-shaped Ground_Truth_Answer values first.
- Judge reliability test: known-answer set incl. Prosecutor raising a
  FALSE objection on an already-correct answer — does Judge resist it
  — NOT YET BUILT
- Reproducibility: temperature=0 / fixed seed on reported runs, log
  full transcripts per debate round. Local models: temperature 0, seed 42,
  num_ctx 4096. Groq Judge: temperature 0 but no seed, so outputs can differ
  between runs. Record model tags (`ollama list`), the Groq model id and
  reasoning_effort in the README.
- Infra: Camber (GitHub Student Pack), Groq free tier (Judge only), zero
  paid compute. Ismail's machine: HP Omen, RTX 3070 laptop 8 GB VRAM, 32 GB
  RAM, Ollama 0.40.18.

## Open Risks (update status as resolved)
1. [~] Groq catalog churns — PARTIALLY RESOLVED (2026-11-30). Verified live
       on Ismail's account (Groq SDK model list + console limits): no Llama
       3.x model is available; openai/gpt-oss-120b is, and a test call works.
       llama-3.3-70b-versatile: retired 2026-08-16 (Groq deprecations page).
       llama-3.1-70b-versatile (proposal): not available (deprecation date
       not verified directly). Proposed Judge: openai/gpt-oss-120b.
       Team confirmed gpt-oss-120b. STILL OPEN: update proposal/slides; Groq may retire
       models again, so keep the model id in one variable (GROQ_MODEL) and
       re-run models/groq_test.py before every official run.
2. [x] Mistral-7B + Qwen2.5-7B concurrent VRAM — RESOLVED 2026-11-30
       (Ismail): they do NOT fit together in 8 GB even at Q4_K_M; official
       runs use Q4_K_M with model swapping (3-5 s per switch). See Local
       quantization. STILL TO DO: optional Q8_0 single-model reference;
       stage-by-stage eval to cut swaps.
3. [ ] Regex chunker unvalidated on real AD formatting — STILL OPEN,
       now the next active work item (Build Order step 2).
4. [ ] Dense retrieval may not discriminate numeric near-misses —
       metadata filter mitigates, don't drop it. STILL OPEN, untestable
       until ingestion exists.
5. [x] AD numbers sometimes incorporated-by-reference, not in FR text —
       CONFIRMED and now consistently tracked per-row in the gold set's
       Incorporated_By_Reference column, verified against each AD's own
       IBR section rather than left as generic boilerplate.
6. [x] Non-adversarial test set — RESOLVED by enforcing a hard rule
       across every gold-standard round: every row needs a real, named,
       adjacent distractor in the source text, not just a correct fact.
       Multiple rounds of rows lacking this were caught and cut rather
       than counted toward coverage.
7. [x] Wrong source-document cross-links — RESOLVED. The FR Doc
       2026-21012 / 2026-20930 mixup was corrected, and this exact
       failure mode (a PDF covering two distinct FR documents in one
       file) recurred at least twice more during later sourcing and was
       caught both times before affecting the sheet.
8. [x] AD_Number corrupted to raw dates — RESOLVED, confirmed no
       date-typed AD_Number cells remain in the final sheet as of the
       last check.
9. [x] Factually wrong gold-standard answer (AD 2024-18-01 supersession
       status) — RESOLVED after several rounds; final version correctly
       reflects that the source was an open NPRM, not an adopted rule,
       at time of the document.
10. [ ] Verified_By — PARTIALLY RESOLVED, STILL OPEN. As of the last
        full check, 46 of 64 rows have an empty Verified_By field. A
        new Self_Reviewed_By column was added to separately record
        rows that had an AI-assisted first-pass review by the row's
        own author — this is tracked but does NOT count as independent
        verification. Self-verification (same person in Added_By and
        Verified_By) is explicitly disallowed; this rule caught real,
        confirmed errors in several rows that had been marked verified
        under a less reliable process, so it stays in force.
        REMAINING WORK: get all 46 rows independently checked against
        their source PDFs before the gold set can be called fully
        trustworthy. This is the single largest remaining blocker.
11. [ ] NEW: 4 rows (97, 101, 103, 96) are marked as needing PDF
        confirmation — their source documents were not available during
        the last audit round, so specific factual claims (conflicting
        EASA AD citations, an unconfirmed distractor) remain unresolved.
        Source these PDFs or park the rows.
12. [ ] NEW: 1 row (81, "NEEDS HUMAN REVIEW") has a question and answer
        that do not match each other — needs a full rewrite or parking,
        not a patch.
13. [~] Generator/Judge model-name drift from the original pitch — CONFIRMED
        by the team: Generator Mistral-7B (proposal: Llama-3.1-8B), Judge
        openai/gpt-oss-120b (proposal: Llama-3.1-70B; this file before:
        Llama-3.3-70B). STILL TO DO: update the proposal/slides and tell the
        professor before any results presentation.
14. [ ] NEW: Groq free-tier limits (8,000 tokens/min, 200,000 tokens/day,
        1,000 requests/day, organization level). Keep Judge prompts short,
        pace calls, one key per member. Real retrieval passages will make
        Judge prompts larger than in a small test (~230 prompt tokens).

## Local tooling for the models (Ismail)
| File | Purpose |
|---|---|
| models/llm_clients.py | generate() / prosecute() / single_pass() (Ollama); judge() / big_single_pass() (Groq: 429 retry, token pacing, 6,000-char context cap). Models and settings via env vars GENERATOR_MODEL, PROSECUTOR_MODEL, GROQ_MODEL, GROQ_REASONING_EFFORT |
| models/bench.py | VRAM / latency / tok/s: `single` and `pair` modes |
| models/groq_test.py, models/groq_judge_test.py | check Groq access, model list, and token use of a Judge call |

Run on Ismail's machine: models/llm_clients.py (Ollama calls, Groq helper, `big_single_pass`), both Groq tests, models/bench.py `pair` and `single`. Only stub-tested so far: the env-var model overrides (GENERATOR_MODEL / PROSECUTOR_MODEL).

## Team
- **Soufiane — Orchestration & Agent Logic**
  - LangGraph StateGraph (debate FSM)
  - Prompt engineering for all 3 agents (Generator, Prosecutor, Judge),
    context management across rounds
  - Routing logic + circuit-breaker, hard stop at round 3
  - Led gold-standard curation, cleanup, and audit coordination
- **Ismail — Infrastructure & Local Models**
  - Local runtime via Ollama / GGUF — DONE: Mistral-7B and Qwen2.5-7B run 100% on GPU; interface in models/llm_clients.py (generate / prosecute / single_pass / judge)
  - Quantization benchmark (Q4_K_M vs Q8_0) + VRAM management — VRAM question DONE (they do not fit together; swap); Q8_0 benchmark NOT started
  - Latency / token throughput optimization — first measurements done (models/bench.py pair); stage-by-stage eval not implemented
  - Groq Judge access check — DONE (gpt-oss-120b works on his account)
- **Rihab — RAG Pipeline & Embeddings**
  - FAA AD ingestion (API), regex structural chunking — next active
    work item, not yet started
  - Embedding model (bge-large-en-v1.5) + ChromaDB config
  - Vector search tuning (top-k, similarity thresholds) feeding the
    Generator
  - Provided the most thorough and consistently accurate gold-standard
    audits across the whole curation process; caught every major
    correctness bug that made it into the final sheet
- **Salma — Interface, Baseline & Benchmarking**
  - Streamlit UI showing the debate live (objections, verdict steps)
  - Baseline implementation: Judge model single-pass + RAG on Groq
  - Auto-Grader script = the deterministic numeric-match checker
    (primary metric, not LLM-as-judge) + precision metrics — not yet
    built; no range-answer support needed per current final gold set
    (confirm no range-shaped answers remain before building)

## Day 1 — Gold Standard Dataset — STATUS: CONTENT COMPLETE, PENDING FINAL VERIFICATION
64 rows, all in-scope (3 locked categories only), zero known duplicates,
zero known fabricated AD/FR-doc numbers, zero date-typed AD_Number
cells, zero empty Distractor cells, clean dev/test split with no
source-document leakage. Local Source_PDF filenames used in place of
web URLs for reliability.

**Remaining blockers before Day 1 can be called fully closed:**
- 46 of 64 rows still need independent Verified_By sign-off (see Open
  Risk #10 — the main remaining task)
- 4 rows pending PDF confirmation (Open Risk #11)
- 1 row needs rewrite or parking (Open Risk #12)

Per-row requirement, unchanged: AD number, a trap question (tagged to
one of the 3 required categories) with a real named distractor,
verbatim source excerpt, incorporated-by-reference citation, dev/test
split assignment, Added_By, and independent Verified_By — all in the
shared sheet.

## Build Order
1. Day 1 gold-standard annotation — CONTENT COMPLETE at 64 rows (see
   status above). Verification sign-off is the only remaining task
   before this step is fully closed; does not block starting step 2
   in parallel.
2. Validate ingestion/chunking/retrieval on 5-10 real ADs — NEXT ACTIVE
   WORK ITEM. Rihab to lead.
3. Build numeric-match evaluator (needed to measure steps 1 and 2)
4. Only then: agent/debate orchestration