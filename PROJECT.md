# Adversarial Consensus — Project Doc
Last updated: [update this line whenever you edit anything below]

## Goal
Reduce LLM hallucination via a three-agent debate pipeline (Generator,
Prosecutor, Judge) applied to FAA Airworthiness Directives (ADs).

## Research Question
NOT "does the model know obscure AD facts" (RAG alone solves that).
IS: given CORRECT retrieved context, does the Generator still fail to
faithfully extract the right number (swap intervals between similar
models, mix a superseded value with current, misapply a clause to the
wrong serial-number range). Grounded/faithfulness hallucination, not a
knowledge gap.

## Test Set (hard requirement, not optional)
Must be deliberately adversarial, not random:
- ADs with multiple models/serial ranges, different intervals, same doc
- ADs with amendment/supersession history
- Near-duplicate ADs (same manufacturer/part, different models)
A random/easy test set pushes baseline near ceiling -> no headroom to
show debate helps -> no finding to report. Budget 6-10 hrs manual
curation + annotation (100-150 examples, dev/test split, never tune on
test).

## Stack (current — verify before trusting, catalogs change)
- Generator: Mistral-7B-Instruct, local via Ollama
- Prosecutor: Qwen2.5-7B-Instruct, local via Ollama
- Judge: Llama-3.3-70B-Versatile via Groq free API
  -> VERIFY LIVE: curl https://api.groq.com/openai/v1/models
- Retrieval: metadata filter (model + AD number) BEFORE dense search
  over ChromaDB, bge-large-en-v1.5 embeddings — never dense-only
- Ingestion: federalregister.gov/api/v1/documents.json, FAA RULE docs
- Chunking: regex on \n\([a-z]\)\s+ — hand-validate on 5-10 real ADs
  first
- Orchestration: LangGraph StateGraph, hard stop at round 2 (3 fallback
  only), summarize prior rounds not full replay
- Eval: deterministic numeric-match checker = PRIMARY metric, built
  before agent code. Required baseline: Llama-3.3-70B single-pass + RAG,
  no debate. Report confidence intervals / McNemar's test, not raw
  deltas. FActScore/NLI secondary.
- Judge reliability test: known-answer set incl. Prosecutor raising a
  FALSE objection on an already-correct answer — does Judge resist it
- Reproducibility: temperature=0 / fixed seed on reported runs, log
  full transcripts per debate round
- Infra: Camber (GitHub Student Pack), Groq free tier (Judge only), zero
  paid compute

## Open Risks (update status as resolved)
1. [ ] Groq catalog churns — verify llama-3.3-70b-versatile live
2. [ ] Mistral-7B + Qwen2.5-7B concurrent VRAM on ONE machine (official
       runs only — never distributed across laptops)
3. [ ] Regex chunker unvalidated on real AD formatting
4. [ ] Dense retrieval may not discriminate numeric near-misses —
       metadata filter mitigates, don't drop it
5. [ ] AD numbers sometimes incorporated-by-reference, not in FR text
6. [ ] Non-adversarial test set = no reportable finding

## Team
Soufiane Tahiri, Rihab Ahsissi, Salma Qate, Akhchine Ismail.
Roles: 

## Build Order
1. Pilot: 10-20 Q single-pass RAG (no debate), mixed easy/adversarial,
   measure extraction error rate given correct context — confirms the
   domain produces the failure mode before building anything else
2. Validate ingestion/chunking/retrieval on 5-10 real ADs
3. Build numeric-match evaluator (needed for step 1 and 2 measurement)
4. Only then: agent/debate orchestration