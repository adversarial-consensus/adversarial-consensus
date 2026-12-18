# Integration Preparation — Team Interfaces

**Date:** 2026-12-10  
**Purpose:** Define exact interfaces for integration with Soufiane (Orchestration/UI), Rihab (RAG/Retrieval), Ismail (Models/Infrastructure)

---

## Current Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        ORCHESTRATION (Soufiane)                 │
│  • LangGraph workflow management                                │
│  • UI/API endpoints                                             │
│  • State persistence                                            │
└─────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   RAG/Retrieval │ │  Models/Infra   │ │  Evaluation     │
│   (Rihab)       │ │  (Ismail)       │ │  (Salma - this) │
└─────────────────┘ └─────────────────┘ └─────────────────┘
```

---

## 1. Interface with Rihab — RAG/Retrieval

### Current Baseline V2 Retrieval (Fixed)
```python
# In baseline integration scripts
from retrieval.retriever import Retriever

retriever = Retriever(
    collection_name="adversarial_consensus",
    embedding_model="bge-large-en-v1.5",
    k=10,
    max_context_chars=6000
)

results = retriever.search(question)
# Returns: List[Dict] with keys: text, metadata, score
# Context assembled: "\n\n".join([r["text"] for r in results])[:6000]
```

### Required Interface for Adversarial Integration
```python
# Rihab to provide:
class RetrieverInterface:
    def search(self, question: str, k: int = 10) -> List[RetrievalResult]:
        """Return top-k passages for question."""
        ...

    def get_context(self, question: str, max_chars: int = 6000) -> str:
        """Assemble context string for LLM (truncated to max_chars)."""
        ...

@dataclass
class RetrievalResult:
    text: str           # Passage text
    source_pdf: str     # Source PDF filename
    page: int           # Page number
    score: float        # Similarity score
    metadata: dict      # Additional metadata (AD number, section, etc.)
```

### Integration Points
| Component | Current | Required for Adversarial |
|-----------|---------|--------------------------|
| Generator context | RAG (k=10) | RAG (k=10) — same |
| Prosecutor context | N/A | Same as Generator + Generator's answer |
| Judge context | N/A | Generator + Prosecutor outputs + RAG context |

### Data Format Expectations
- **Source_Excerpt** (oracle): Exact verbatim from PDF (Gold Standard)
- **RAG Context**: Retrieved passages, may be incomplete/noisy
- **Context truncation**: 6000 chars via `agents._parsing.truncate_context()` (boundary-aware)

---

## 2. Interface with Ismail — Models/Infrastructure

### Current LLM Client (Single Source of Truth)
```python
# models/llm_clients.py — ONLY authorized client
from models.llm_clients import _chat, _groq_chat, MAX_CONTEXT_CHARS

# Ollama (local models)
response = _chat(
    model="mistral:7b-instruct-q4_k_m",  # or qwen2.5:7b-instruct-q8_0
    messages=[{"role": "user", "content": prompt}],
    temperature=0.0,
    num_predict=1024
)

# Groq (Judge only)
response = _groq_chat(
    model="gpt-oss-120b",
    messages=[{"role": "user", "content": prompt}],
    temperature=0.0
)
```

### Model Inventory
| Role | Model | Provider | Quantization | Purpose |
|------|-------|----------|--------------|---------|
| Generator | Mistral 7B / Qwen2.5-7B | Ollama | Q4_K_M / Q8_0 | Single-pass / Generator |
| Prosecutor | Mistral 7B / Qwen2.5-7B | Ollama | Q4_K_M / Q8_0 | Objection generation |
| Judge | gpt-oss-120b | Groq | — | Final arbitration |

### Required Interface for FSM Integration
```python
# Ismail to ensure availability:
class ModelInterface:
    def generate(self, prompt: str, model: str, **kwargs) -> str:
        """Unified generation interface."""
        ...

    def get_available_models(self) -> List[str]:
        """List models currently loaded in Ollama."""
        ...

    def check_groq_availability(self) -> bool:
        """Verify GROQ_API_KEY and connectivity."""
        ...
```

### FSM Graph Requirements (from `fsm/graph.py`)
```python
# State passed between nodes:
class DebateState(TypedDict):
    question: str
    context: str              # RAG context (6000 chars max)
    round: int                # 1 or 2
    generator_answer: str
    generator_cited_text: str
    prosecutor_objection: ProsecutorOutput
    judge_r1_answer: JudgeOutput
    judge_r2_answer: JudgeOutput  # Only if Round 2
    final_answer: str
    total_elapsed_s: float
    judge_tokens: int
    citation_verified: bool
    # ... other fields
```

### Infrastructure Needs
| Need | Status | Owner |
|------|--------|-------|
| Ollama running with Mistral 7B Q4_K_M | Required | Ismail |
| Ollama running with Qwen2.5-7B Q8_0 | Optional | Ismail |
| GROQ_API_KEY in env | Required for Judge | Ismail |
| ChromaDB with bge-large-en-v1.5 embeddings | Required for RAG | Rihab |
| PDF corpus indexed in ChromaDB | Required | Rihab |

---

## 3. Interface with Soufiane — Orchestration/UI

### Current FSM Entry Point
```python
# fsm/graph.py
from fsm.graph import build_initial_state, compile_graph

# Build initial state (round=1, defaults set)
state = build_initial_state(
    question="...",
    context="...",  # RAG context or oracle
    round=1
)

# Compile and run
graph = compile_graph()
result = graph.invoke(state)

# Result contains:
# - result["final_answer"]
# - result["round"] (1 or 2)
# - result["termination_reason"] ("R1_CONSENSUS" | "R2_COMPLETE" | "JUDGE_FAILED")
# - result["total_elapsed_s"]
# - result["judge_tokens"]
```

### Required Orchestration Interface
```python
# Soufiane to provide:
class OrchestrationInterface:
    def run_debate(self, question: str, context: str) -> DebateResult:
        """Execute full Generator→Prosecutor→Judge pipeline."""
        ...

    def run_batch(self, questions: List[Dict]) -> List[DebateResult]:
        """Batch execution with progress tracking."""
        ...

    def get_state_snapshot(self, run_id: str) -> DebateState:
        """Resume/interrupt capability."""
        ...

@dataclass
class DebateResult:
    question_id: int
    final_answer: str
    round: int
    termination_reason: str
    generator_output: GeneratorOutput
    prosecutor_output: ProsecutorOutput
    judge_output: JudgeOutput
    total_time_s: float
    judge_tokens: int
    citation_verified: bool
```

### UI/API Requirements
| Endpoint | Method | Input | Output |
|----------|--------|-------|--------|
| `/debate` | POST | `{question, context?}` | `DebateResult` |
| `/debate/batch` | POST | `[{question, context?}]` | `[DebateResult]` |
| `/models/status` | GET | — | `{ollama: [...], groq: bool}` |
| `/retrieval/search` | POST | `{query, k}` | `[RetrievalResult]` |

### State Persistence
- LangGraph checkpointer (SQLite/PostgreSQL)
- Required for: resume, audit trail, UI state display
- Schema: `checkpoints(thread_id, checkpoint_ns, checkpoint, metadata)`

---

## 4. Evaluation Integration (This Work — Salma)

### Offline Evaluation Pipeline (No Models Required)
```bash
# Run full evaluation from existing results
python -m eval.run_evaluation

# Outputs:
# - results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv
# - results/statistical_tests/mcnemar_results.csv (+ Holm-Bonferroni)
# - reports/figures/*.png (6 figures)
# - reports/final_evaluation_report.md
```

### Inputs Required from Team
| From | Artifact | Format |
|------|----------|--------|
| Rihab | Baseline RAG results | `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv` |
| Ismail/Sou | Adversarial FSM results | `results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv` |
| Rihab | Gold Standard DEV split | `Gold_Standard_Test_Set_FINAL_v5.6.xlsx` (sheet: Questions, Split=dev) |

### Evaluation Outputs for Team
| Artifact | Consumers |
|----------|-----------|
| `final_evaluation_report.md` | All — project summary |
| `baseline_vs_adversarial_accuracy_comparison.csv` | Rihab (RAG tuning), Ismail (model selection) |
| `mcnemar_results.csv` + `mcnemar_report.md` | All — statistical significance |
| `metrics_availability_report.md` | Ismail (benchmarking gaps) |
| `figures/*.png` | All — presentations |

---

## 5. Integration Checklist

### Pre-Integration (Current State)
- [x] Baseline V2 evaluation complete (39 DEV, numeric_checker_v2)
- [x] Adversarial numeric evaluation complete (39 DEV, 3 modes)
- [x] Statistical tests validated (McNemar exact + Holm-Bonferroni)
- [x] Figures generated (6 PNGs)
- [x] Final report drafted

### Rihab (RAG) — Required
- [ ] ChromaDB index with full PDF corpus
- [ ] `RetrieverInterface` implementation matching spec
- [ ] Context truncation at 6000 chars (boundary-aware)
- [ ] Metadata includes: AD_Number, Source_PDF, page, section

### Ismail (Models) — Required
- [ ] Ollama: Mistral 7B Q4_K_M loaded
- [ ] Ollama: Qwen2.5-7B Q8_0 loaded (optional but recommended)
- [ ] GROQ_API_KEY configured for gpt-oss-120b
- [ ] `models/llm_clients.py` as single source of truth (no duplicates)

### Soufiane (Orchestration) — Required
- [ ] LangGraph workflow compiled from `fsm/graph.py`
- [ ] Checkpointer configured for state persistence
- [ ] API endpoints for `/debate`, `/debate/batch`, `/models/status`
- [ ] FSM invariants preserved (unconditional R1 Judge, no Generator self-revision, Round 2 Prosecutor audits Judge R1)

### Joint — Required
- [ ] End-to-end test: Question → Retrieval → Debate → Evaluation
- [ ] Baseline with RAG context vs Adversarial with RAG context (fair comparison)
- [ ] Benchmark timing capture via `eval/run_technical_benchmark.py`

---

## 6. Key Constraints (Non-Negotiable)

| Constraint | Source | Enforcement |
|------------|--------|-------------|
| **39 DEV only, 0 TEST** | Gold Standard protocol | `verify_no_test_ids()` in pipeline |
| **Single LLM client** | CLAUDE.md Rule 1 | `models/llm_clients.py` only |
| **FSM invariants** | CLAUDE.md Rule 2 | Code review of `fsm/graph.py` |
| **Anti-anchoring field order** | CLAUDE.md Rule 3 | Schema + prompt alignment |
| **Deterministic citation gate** | CLAUDE.md Rule 4 | `fsm/gate.py::verify_prosecutor_citation` |
| **Test split protection** | CLAUDE.md Rule 5 | Never tune on TEST (21 rows) |
| **Oracle vs RAG confound** | This audit | Must be stated in all reports |

---

## 7. Contact / Escalation

| Role | Name | Responsibility |
|------|------|----------------|
| Evaluation Lead | Salma | Numeric checker, statistics, benchmarking, reports |
| RAG/Retrieval | Rihab | ChromaDB, retriever, embeddings, context assembly |
| Models/Infra | Ismail | Ollama, Groq, quantization, hardware monitoring |
| Orchestration/UI | Soufiane | LangGraph, API, state persistence, UI |

**Integration Slack Channel:** `#adversarial-consensus-integration`  
**Weekly Sync:** Mondays 10:00 CET  
**Blockers:** Escalate immediately via Slack with `@channel`