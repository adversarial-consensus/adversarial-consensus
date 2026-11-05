# Adversarial Consensus — Project Doc
Last updated: 2026-11-05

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

## Test Set (hard requirement, not optional)
Must be deliberately adversarial, not random. Three categories, locked
to match what the Prosecutor can score on OBJECTIVE criteria per the
pitch — this constraint is why the list below is closed, not just a
starting point:
- [ ] Unit/quantity confusion (hours vs. cycles, serial number ranges)
- [ ] Multi-model ADs — different intervals for different aircraft
      models/serial ranges in the SAME document
- [ ] Amendment/supersession — an older interval visible in the text
      alongside the current one

**Explicitly OUT of scope for the primary set** (decided 2026-11-05,
after review of proposed additions): exception/exclusion-applicability
questions ("does clause X apply or not"), date-precision-only questions
with no unit/model/supersession confusion, and procedural-interpretation
questions ("once vs. per-inspection"). These fail the pitch's own
"objective criteria" test — they require semantic/legal judgment, not
a number comparison, which means they'd need the SECONDARY eval metric
(FActScore/NLI) to score, not the primary Prosecutor mechanism the
whole pitch is built around. Any gold-standard row in one of these
shapes gets cut or rewritten to a numeric-extractable question, not
recategorized into a 4th dropdown value.

**One stretch candidate, not yet in scope:** cross-document confusion —
a numeric value bleeding from one AD into an answer about a different,
surface-similar AD (realistic once retrieval pulls chunks from two
similar ADs into one context, and already plausible given AD 2024-05-06
and AD 2024-18-01 are both Leonardo helicopter ADs in the current gold
set). This IS a numbers error and fits the pitch's mechanism — if time
allows after the 3 required categories hit target coverage, this can
become category 4 with its own worked example documented here first.
Do not add rows under this category before that documentation exists.

If by end of Day 1 any of the three required categories has zero
examples, go find more before moving on — a test set skewed toward easy
unit-confusion questions alone pushes baseline accuracy near ceiling and
leaves no headroom to show the debate loop helps. Budget 6-10 hrs manual
curation + annotation total (100-150 examples, dev/test split, never
tune on test).

## Stack (current — verify before trusting, catalogs change)
- Generator: Mistral-7B-Instruct, local via Ollama
  -> FLAG: proposal to professor named Llama-3.1-8B-Instruct. Confirm
     with team whether this substitution is intentional and documented
     anywhere the professor would see, or needs reverting.
- Prosecutor: Qwen2.5-7B-Instruct, local via Ollama (matches proposal —
  different model family from Generator, to avoid shared blind spots,
  per pitch)
- Judge: Llama-3.3-70B-Versatile via Groq free API
  -> FLAG: proposal named Llama-3.1-70B-Versatile. Plausibly Groq
     deprecated 3.1 in favor of 3.3 — NOT CONFIRMED, verify live:
     curl https://api.groq.com/openai/v1/models
- Retrieval: metadata filter (model + AD number) BEFORE dense search
  over ChromaDB, bge-large-en-v1.5 embeddings — never dense-only
- Ingestion: federalregister.gov/api/v1/documents.json, FAA RULE docs
- Chunking: regex on \n\([a-z]\)\s+ — hand-validate on 5-10 real ADs
  first (STILL UNVALIDATED as of 2026-11-05)
- Orchestration: LangGraph StateGraph, hard stop at round 2 (3 fallback
  only), summarize prior rounds not full replay
- Local quantization: benchmarking Q4_K_M vs Q8_0 (Ismail). NOTE: Q8_0
  roughly doubles VRAM vs Q4_K_M for the same model — on 8GB VRAM,
  running Mistral-7B + Qwen2.5-7B concurrently at Q8_0 likely will not
  fit. Check VRAM math before burning time benchmarking a config that
  can't run both models together.
- Eval: deterministic numeric-match checker (regex/extraction against
  gold values) = PRIMARY metric ("Auto-Grader" in Salma's brief means
  THIS, not an LLM-as-judge grader — keep it cheap, deterministic, and
  undebatable). This operationalizes the pitch's "500h ≠ 1000h" line —
  do not let this drift back toward FActScore-as-primary, that would
  contradict the pitch. Built and validated BEFORE any agent
  orchestration code. Required baseline: Judge model single-pass + RAG,
  no debate, on Groq. Report confidence intervals / McNemar's test, not
  raw deltas. FActScore/NLI secondary only, for non-numeric claims (and
  per the scope decision above, non-numeric claims are explicitly
  excluded from the primary gold set, not just downgraded).
  KNOWN UNRESOLVED: checker does not yet handle range-typed gold
  answers (e.g. "-0012 through -0040", gold set row 3). Decide with
  Salma: extend checker to parse ranges, or rewrite affected questions
  to scalar answers. Blocking for any row with a range-shaped answer.
- Judge reliability test: known-answer set incl. Prosecutor raising a
  FALSE objection on an already-correct answer — does Judge resist it
- Reproducibility: temperature=0 / fixed seed on reported runs, log
  full transcripts per debate round
- Infra: Camber (GitHub Student Pack), Groq free tier (Judge only), zero
  paid compute

## Open Risks (update status as resolved)
1. [ ] Groq catalog churns — verify llama-3.3-70b-versatile live, AND
       confirm whether llama-3.1-70b-versatile (the proposal's stated
       model) is still available or was actually deprecated
2. [ ] Mistral-7B + Qwen2.5-7B concurrent VRAM on ONE machine for
       OFFICIAL benchmark runs (never distributed across laptops) —
       check Ismail's quantization benchmark results against this
3. [ ] Regex chunker unvalidated on real AD formatting
4. [ ] Dense retrieval may not discriminate numeric near-misses —
       metadata filter mitigates, don't drop it
5. [ ] AD numbers sometimes incorporated-by-reference, not in FR text
       — CONFIRMED present in gold set: rows testing EASA AD 2026-0045
       content incorporated into FAA AD doc 2026-20930
6. [ ] Non-adversarial test set = no reportable finding — see trap
       category checklist above
7. [ ] NEW, 2026-11-05: Gold-standard sheet had a wrong source document
       cross-link (rows initially citing FR Doc 2026-21012, an
       unrelated AW169 AD, for content that actually belongs to FR Doc
       2026-20930) — corrected, but establishes that Source_URL values
       need verifying against actual PDF text, not trusted on sight.
8. [ ] NEW: AD_Number column corrupted to raw dates (not AD number
       strings) in multiple gold-set rows as of last sheet check —
       breaks the metadata filter in Retrieval above for those rows
       until fixed. Re-check full sheet before ingestion.
9. [ ] NEW: at least one gold-standard answer (AD 2024-18-01
       supersession status) was factually wrong — asserted a completed
       supersession when the source document is still an open NPRM
       (comments due Nov 30, 2026). Full gold set needs a correctness
       pass, not just a completeness pass, before being trusted as
       ground truth.
10. [ ] NEW: Verified_By column empty across the full gold set as of
        last check — per the sheet's own legend, zero rows currently
        count as "done." Needs a second-reviewer pass before Day 1 can
        be called complete.

## Team
- **Soufiane — Orchestration & Agent Logic**
  - LangGraph StateGraph (debate FSM)
  - Prompt engineering for all 3 agents (Generator, Prosecutor, Judge),
    context management across rounds
  - Routing logic + circuit-breaker, hard stop at round 3
- **Ismail — Infrastructure & Local Models**
  - Local runtime via Ollama / GGUF
  - Quantization benchmark (Q4_K_M vs Q8_0) + VRAM management for
    Mistral-7B and Qwen2.5-7B (8GB VRAM — see stack note above)
  - Latency / token throughput optimization
- **Rihab — RAG Pipeline & Embeddings**
  - FAA AD ingestion (API), regex structural chunking
  - Embedding model (bge-large-en-v1.5) + ChromaDB config
  - Vector search tuning (top-k, similarity thresholds) feeding the
    Generator
- **Salma — Interface, Baseline & Benchmarking**
  - Streamlit UI showing the debate live (objections, verdict steps)
  - Baseline implementation: Judge model single-pass + RAG on Groq
  - Auto-Grader script = the deterministic numeric-match checker
    (primary metric, not LLM-as-judge) + precision metrics; needs range-
    answer support decided (see Stack > Eval, known unresolved)

## Day 1 — Gold Standard Dataset (everyone, together)
Status as of 2026-11-05: in progress, NOT complete. ~12 rows drafted
across the team. Known blockers before Day 1 can close:
- 4 rows used out-of-scope categories (Exception/Date/Action confusion)
  — need re-tagging into the 3 required categories or cutting
- At least 1 row has a confirmed-wrong gold answer, sitting in the
  TEST split
- AD_Number corrupted (raw dates) on several rows
- Zero rows have passed Verified_By cross-check
- 1 row (ID 5) incomplete/stub

Per-row requirement, unchanged: AD number, a trap question (tagged to
one of the 3 required categories), exact ground-truth answer, verbatim
source excerpt, incorporated-by-reference flag, dev/test split
assignment — all in the shared sheet.

## Build Order
1. Day 1 gold-standard annotation (above) — doubles as the pilot check
   that the domain actually produces the hallucination failure mode.
   NOT YET COMPLETE — see Day 1 status above, close the blockers before
   treating this step as done.
2. Validate ingestion/chunking/retrieval on 5-10 real ADs
3. Build numeric-match evaluator (needed to measure steps 1 and 2) —
   including range-answer handling decision
4. Only then: agent/debate orchestration