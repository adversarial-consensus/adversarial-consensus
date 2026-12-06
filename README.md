# Adversarial Consensus

Three-agent debate pipeline (Generator, Prosecutor, Judge) for reducing grounded
numeric, multi-model, and supersession hallucinations on FAA Airworthiness Directives.
See `PROJECT.md` for the full scope, changelogs, and open risks. That file is the
single source of truth.

## Architecture & Model Stack

| Role | Model | Runtime | Key Settings |
|------|-------|---------|--------------|
| **Generator** | `mistral:7b` (v0.3 instruct, Q4_K_M) | Local Ollama | `temperature=0`, `seed=42`, `num_ctx=4096` |
| **Prosecutor** | `qwen2.5:7b` (Q4_K_M) | Local Ollama | `temperature=0`, `seed=42`, `num_ctx=4096` |
| **Judge** | `openai/gpt-oss-120b` | Groq API | `reasoning_effort="low"`, `max_tokens=1000`, context capped at 6,000 chars |

- Generator and Prosecutor swap sequentially on 8 GB VRAM (Ollama keeps one loaded, ~3–5 s switch).
- Reproducibility: `temperature=0`, `seed=42`, `num_ctx=4096` for local models; Groq Judge uses `temperature=0`.
- All LLM calls route through `models/llm_clients.py` (`_chat`, `_groq_chat`, `MAX_CONTEXT_CHARS=6000`).

### Debate FSM (`fsm/graph.py`)

- Unconditional Round 1 Judge: fixes Coverage gap (silent misses).
- Blind-first independent re-derivation: `JudgeOutput.independent_derivation` precedes `final_answer`; no Generator self-revision node.
- Deterministic citation gate (`fsm/gate.py::verify_prosecutor_citation`): Unicode normalization + verbatim check; forces `objection=False` on missing or fabricated citations.
- Round 2: Prosecutor audits Judge R1 `final_answer` (not Generator).
- Hard stop at Round 2 (Round 3 = JSON-parse fallback via `judge_failed` flag only).
- Separate `round_1_summary` (~450 chars, composed from named pieces) vs. immutable `context`.
- Aggregation (`fsm/aggregate.py`) excludes `judge_failed=True` rows from resolved metrics.

## Repository Structure

```
adversarial_consensus/
├── agents/           # Thin LLM wrappers (generator, prosecutor, judge) + shared parsing
├── data/             # Ingestion scripts (federalregister.gov API)
├── docs/             # Legacy (superseded by PROJECT.md)
├── eval/             # Evaluation harness (Salma's numeric auto-grader target)
├── fsm/              # Deterministic layer: gate.py (citation verification), graph.py (LangGraph StateGraph), aggregate.py
├── models/           # llm_clients.py - single LLM interface (Ollama + Groq)
├── prompts/          # Prompt templates (generator.md, prosecutor.md, judge.md)
├── retrieval/        # ChromaDB vector search (Rihab's active work)
├── schemas/          # Pydantic v2 outputs (GeneratorOutput, ProsecutorOutput, JudgeOutput)
├── scripts/          # Utility scripts
├── tests/            # Unit tests (test_gate.py: 13/13 passing)
├── .env.example      # GROQ_API_KEY template
├── CLAUDE.md         # Active codebase rules + archived gold-standard rules
├── PROJECT.md        # Changelogs, risks, team, build order (source of truth)
├── README.md         # This file
├── requirements.txt  # ollama, groq
└── Gold_Standard_Test_Set_FINAL_v5.6.xlsx  # 60-row verified benchmark (39 dev / 21 test)
```

## Setup & Verification

```bash
# 1. Environment
cp .env.example .env
# Edit .env and set GROQ_API_KEY (optional: JUDGE_MODEL=openai/gpt-oss-120b)

# 2. Python deps
pip install -r requirements.txt

# 3. Local models (exact tags)
ollama pull mistral:7b
ollama pull qwen2.5:7b

# 4. Run unit tests (deterministic citation gate)
pytest tests/test_gate.py -v
```

Test split protection: Never tune prompts or run exploratory tests on the 21-row
`test` split (`Split == "test"` in the gold-standard sheet). Dev split (39 rows) only
for instrumentation and pipeline validation.