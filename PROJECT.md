# Adversarial Consensus — Project Doc
Last updated: 2026-11-23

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
- Generator: Mistral-7B-Instruct, local via Ollama
  -> STILL UNRESOLVED: proposal to professor named Llama-3.1-8B-Instruct.
     This discrepancy has not been reconciled with the team or the
     professor as of this update. Decide and document before any
     presentation of results.
- Prosecutor: Qwen2.5-7B-Instruct, local via Ollama (matches proposal —
  different model family from Generator, to avoid shared blind spots,
  per pitch)
- Judge: Llama-3.3-70B-Versatile via Groq free API
  -> STILL UNRESOLVED: proposal named Llama-3.1-70B-Versatile. Live
     verification against Groq's current catalog has not been done.
     Run: curl https://api.groq.com/openai/v1/models before trusting
     this model name in any run.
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
- Local quantization: benchmarking Q4_K_M vs Q8_0 (Ismail). NOTE: Q8_0
  roughly doubles VRAM vs Q4_K_M for the same model — on 8GB VRAM,
  running Mistral-7B + Qwen2.5-7B concurrently at Q8_0 likely will not
  fit. Check VRAM math before burning time benchmarking a config that
  can't run both models together. STILL UNCONFIRMED as of this update.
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
  full transcripts per debate round
- Infra: Camber (GitHub Student Pack), Groq free tier (Judge only), zero
  paid compute

## Open Risks (update status as resolved)
1. [ ] Groq catalog churns — verify llama-3.3-70b-versatile live, AND
       confirm whether llama-3.1-70b-versatile (the proposal's stated
       model) is still available or was actually deprecated. STILL
       OPEN.
2. [ ] Mistral-7B + Qwen2.5-7B concurrent VRAM on ONE machine for
       OFFICIAL benchmark runs — STILL OPEN, not addressed during
       gold-standard work.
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
13. [ ] NEW: Generator/Judge model-name drift from the original pitch
        (see Stack above) has never been reconciled or documented
        anywhere the professor would see it. Decide and document before
        any results presentation.

## Team
- **Soufiane — Orchestration & Agent Logic**
  - LangGraph StateGraph (debate FSM)
  - Prompt engineering for all 3 agents (Generator, Prosecutor, Judge),
    context management across rounds
  - Routing logic + circuit-breaker, hard stop at round 3
  - Led gold-standard curation, cleanup, and audit coordination
- **Ismail — Infrastructure & Local Models**
  - Local runtime via Ollama / GGUF
  - Quantization benchmark (Q4_K_M vs Q8_0) + VRAM management for
    Mistral-7B and Qwen2.5-7B (8GB VRAM — see stack note above)
  - Latency / token throughput optimization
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