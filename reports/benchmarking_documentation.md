# Benchmarking Documentation â€” Measured vs Scripts vs Missing

**Date:** 2026-12-10
**Scope:** Complete inventory of what is measured, what scripts exist, and what is missing for technical benchmarking.

---

## Executive Summary

| System | Timing Captured | Token Metrics | Hardware Metrics | Status |
|--------|-----------------|---------------|------------------|--------|
| Baseline V2 (RAG) | âœ… Full (retrieval + generation) | âŒ No | âŒ No | **Fully Instrumented** |
| Adversarial (Oracle, Pilot) | âŒ Lost (not saved to CSV) | âŒ Lost | âŒ No | **Not Instrumented** |
| Adversarial (FSM Graph) | âœ… Designed in state (`total_elapsed_s`) | âœ… Designed (`judge_tokens`) | âŒ No | **Ready to Run** |
| Local Models (Ollama) | âœ… Via `models/bench.py` | âœ… Tok/s, load_s | âœ… VRAM, RAM (if psutil) | **Available** |

---

## 1. Baseline V2 â€” Measured (Complete)

**Source:** `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv`

| Metric | Mean | Median | Std | N |
|--------|------|--------|-----|---|
| Retrieval Time (s) | 0.226 | 0.151 | â€” | 39 |
| Generation Time (s) | 1.423 | 1.435 | â€” | 39 |
| Total Time (s) | 1.651 | 1.603 | â€” | 39 |
| Context Characters | 5,305 | â€” | â€” | 39 |
| Retrieved Passages | 5.4 | â€” | â€” | 39 |

**By Category:**
| Category | N | Retrieval (s) | Generation (s) | Total (s) |
|----------|---|---------------|----------------|-----------|
| Unit_Confusion | 13 | 0.378 | 1.368 | 1.754 |
| Multi_Model | 9 | 0.137 | 1.596 | 1.733 |
| Supersession | 17 | 0.157 | 1.373 | 1.530 |

**Status:** âœ… **FULLY INSTRUMENTED** â€” All 39 DEV questions have complete timing.

---

## 2. Adversarial â€” Current Pilot Results (Not Instrumented)

**Source:** `results/adversarial_numeric_v2/adversarial_dev39_evaluated.csv`

| Available | Missing |
|-----------|---------|
| Single/Revise/Judge answers | Generation time (Generator) |
| Strict_Correct per mode | Prosecutor time |
| Distractor detection | Judge time (Groq) |
| Missing/Extra analysis | Total debate time |
| Round info (in answers) | Judge tokens |
| Termination reason | Rounds (1 vs 2) |
| | Ollama tokens/sec |

**Root Cause:** Pilot runs (`scripts/pilot/run_dev.py`) called `models.llm_clients` which returns timing, but **never saved to CSV**.

---

## 3. Adversarial â€” FSM Graph (Designed, Ready to Run)

**Source:** `fsm/graph.py` state schema + `eval/run_technical_benchmark.py`

### State Fields Available (Auto-Captured)
| Field | Type | Description |
|-------|------|-------------|
| `total_elapsed_s` | float | Cumulative time across all nodes |
| `judge_tokens` | int | Groq tokens consumed by Judge |
| `round` | int | 1 (R1_CONSENSUS) or 2 (R2_COMPLETE) |
| `termination_reason` | str | "R1_CONSENSUS" \| "R2_COMPLETE" \| "JUDGE_FAILED" |
| `judge_failed` | bool | JSON parse failure in Judge |
| `generator_out` | GeneratorOutput | Full Generator output |
| `prosecutor_out` | ProsecutorOutput | Full Prosecutor output |
| `judge_out` | JudgeOutput | Full Judge output |

### Script: `eval/run_technical_benchmark.py`
```bash
# Run benchmark on DEV set (requires Ollama + GROQ_API_KEY)
python -m eval.run_technical_benchmark Gold_Standard_Test_Set_FINAL_v5.6.xlsx [--limit N]
```

**Outputs:**
- `results/technical_benchmark/adversarial_timing_detail.csv` â€” Per-question breakdown
- `results/technical_benchmark/adversarial_timing_summary.csv` â€” Aggregate statistics

**Measures:**
1. **Single-pass (Generator alone)** â€” Baseline equivalent
2. **Full Debate** â€” Generator â†’ Prosecutor â†’ Judge (up to 2 rounds)
3. **Judge Only (no Prosecutor)** â€” Generator answer â†’ Judge directly

**Captures per configuration:**
- Wall time, FSM elapsed time
- Judge tokens
- Round count (1 vs 2)
- Termination reason
- Judge failure rate

---

## 4. Local Model Benchmarks â€” `models/bench.py`

### Three Modes
```bash
# 1. Single model: cold load + warm runs
python models/bench.py single mistral:7b qwen2.5:7b

# 2. Pair: alternating A/B (deployment shape)
python models/bench.py pair mistral:7b qwen2.5:7b

# 3. Quantization comparison
python models/bench.py quant mistral:7b-q4_k_m mistral:7b-q8_0
```

### Metrics Captured (Per Run)
| Metric | Source | Description |
|--------|--------|-------------|
| `wall_s` | `time.time()` | End-to-end latency |
| `load_s` | `load_duration` | Model load time (cold) |
| `prompt_eval_s` | `prompt_eval_duration` | Prompt processing time |
| `tok_s` | `eval_count / eval_duration` | Generation throughput |
| `prompt_tok_s` | `prompt_eval_count / prompt_eval_duration` | Prompt throughput |
| `out_tokens` | `eval_count` | Output tokens |
| `prompt_tokens` | `prompt_eval_count` | Input tokens |
| `size_gb` | `ollama.ps()` | Model disk size |
| `vram_gb` | `ollama.ps()` | VRAM allocated |
| `gpu_pct` | calculated | VRAM / size % |
| `ram_gb` | `psutil.Process().memory_info().rss` | System RAM (if psutil) |

### Output Files (Appended)
| Mode | File |
|------|------|
| single | `models/bench_results/bench_single.csv` |
| pair | `models/bench_results/bench_pair.csv` |
| quant | `models/bench_results/bench_quantization.csv` |

### Test Prompts (Fixed, Representative)
1. Days for program revision (AD 2025-18-07)
2. Unit conversion: flight hours â†’ hours TIS (AD 2025-06-04)
3. Engine shock mount replacement interval (Tecnam P2006T)

---

## 5. Comparison Matrix â€” What We Can vs Cannot Compare

| Aspect | Baseline V2 | Adversarial (Pilot) | Adversarial (FSM) | Local Bench |
|--------|-------------|---------------------|-------------------|-------------|
| Retrieval Time | âœ… 0.23s mean | âŒ N/A (oracle) | âŒ N/A (oracle) | âŒ N/A |
| Generator Time | âœ… 1.42s mean | âŒ Lost | âœ… Via FSM breakdown | âœ… Warm wall_s |
| Prosecutor Time | âŒ N/A | âŒ Lost | âœ… Via FSM breakdown | âŒ N/A |
| Judge Time (Groq) | âŒ N/A | âŒ Lost | âœ… Via FSM breakdown | âŒ N/A |
| Total Debate Time | âŒ N/A | âŒ Lost | âœ… `total_elapsed_s` | âŒ N/A |
| Judge Tokens (Groq) | âŒ N/A | âŒ Lost | âœ… `judge_tokens` | âŒ N/A |
| Rounds (1 vs 2) | âŒ N/A | âŒ Lost | âœ… `round` | âŒ N/A |
| Termination Reason | âŒ N/A | âŒ Lost | âœ… `termination_reason` | âŒ N/A |
| Ollama Tokens/sec | âŒ No | âŒ No | âŒ Need `eval_duration` | âœ… `tok_s` |
| VRAM Usage | âŒ No | âŒ No | âŒ No | âœ… `vram_gb` |
| System RAM/CPU | âŒ No | âŒ No | âŒ No | âœ… Optional (psutil) |
| Quantization Comparison | âŒ No | âŒ No | âŒ No | âœ… `quant` mode |

---

## 6. Critical Experimental Limitation (Must Be Stated)

> **The Baseline uses RAG retrieval (ChromaDB, ~0.23s retrieval + ~1.4s generation) while the Adversarial pilot results use oracle context (Source_Excerpt from Gold Standard, no retrieval).**
>
> **This means timing AND accuracy comparisons between Baseline and Adversarial DO NOT ISOLATE the architecture effect â€” they confound architecture + context quality.**
>
> **To isolate architecture effect, ONE of these is required:**
> 1. Run Baseline with Oracle context (Source_Excerpt) â€” removes RAG variable
> 2. Run Adversarial with RAG context â€” adds RAG variable to Adversarial
> 3. Run both with same context source

---

## 7. Missing â€” Required for Complete Benchmarking

| Missing Capability | Required For | Effort | Script Exists? |
|--------------------|--------------|--------|----------------|
| Adversarial FSM timing capture | Architecture comparison | Low (run script) | âœ… `run_technical_benchmark.py` |
| Adversarial with RAG context | Fair architecture comparison | Medium (integrate retriever) | âŒ Needs integration |
| Baseline with Oracle context | Isolate RAG effect | Low (swap context) | âŒ Needs script |
| Per-node timing in FSM | Generator vs Prosecutor vs Judge | Medium (instrument nodes) | âŒ Partial (total only) |
| Ollama `eval_duration` capture in FSM | Tok/s in debate | Low (add to state) | âŒ |
| VRAM monitoring during debate | Resource profiling | Medium (psutil + ollama.ps) | âŒ |
| System RAM/CPU during debate | Resource profiling | Low (psutil) | âŒ |
| Cold vs warm model loads in debate | Realistic deployment | Medium | âŒ |
| Batch benchmarking automation | CI/CD integration | Medium | âŒ |

---

## 8. Recommended Execution Order

### Phase 1: Complete Adversarial Instrumentation (This Week)
```bash
# 1. Run FSM benchmark with Oracle context (current script)
python -m eval.run_technical_benchmark Gold_Standard_Test_Set_FINAL_v5.6.xlsx

# 2. Verify outputs
# results/technical_benchmark/adversarial_timing_detail.csv
# results/technical_benchmark/adversarial_timing_summary.csv
```

### Phase 2: Fair Architecture Comparison (Next Week)
```bash
# 3. Integrate RAG retriever into FSM benchmark
#    - Modify run_technical_benchmark.py to use Rihab's RetrieverInterface
#    - Replace `context = row["Source_Excerpt"]` with `retriever.get_context(question)`

# 4. Run Baseline with Oracle context (control)
#    - Swap Baseline context to Source_Excerpt
#    - Re-run baseline_integration_v2
```

### Phase 3: Local Model Characterization (Parallel)
```bash
# 5. Run quantization comparison (Q4_K_M vs Q8_0)
python models/bench.py quant mistral:7b-q4_k_m mistral:7b-q8_0

# 6. Run pair benchmark (deployment shape: Generator + Prosecutor)
python models/bench.py pair mistral:7b qwen2.5:7b

# 7. Install psutil for RAM/CPU
pip install psutil
```

### Phase 4: Production Benchmarking (Ongoing)
```bash
# 8. Add per-node timing to FSM (instrument graph nodes)
# 9. Add VRAM/RAM capture to FSM state
# 10. Automate in CI with --limit for smoke tests
```

---

## 9. File Inventory

### Generated by Evaluation Pipeline
| File | Description |
|------|-------------|
| `results/technical_benchmark/metrics_availability_report.md` | This document's source |
| `results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv` | Accuracy + Wilson CIs by category |
| `results/technical_benchmark/adversarial_timing_detail.csv` | **After Phase 1** Per-question FSM timing |
| `results/technical_benchmark/adversarial_timing_summary.csv` | **After Phase 1** Aggregate FSM timing |

### Generated by Local Benchmarks
| File | Description |
|------|-------------|
| `models/bench_results/bench_single.csv` | Single model cold/warm |
| `models/bench_results/bench_pair.csv` | Pair deployment shape |
| `models/bench_results/bench_quantization.csv` | Quantization comparison |

### Scripts
| Script | Purpose | Status |
|--------|---------|--------|
| `eval/run_evaluation.py` | Offline evaluation orchestrator | âœ… Complete |
| `eval/extract_technical_metrics.py` | Metrics extraction from results | âœ… Complete |
| `eval/run_technical_benchmark.py` | FSM timing capture | âœ… Ready (needs Ollama+Groq) |
| `models/bench.py` | Local model VRAM/latency/throughput | âœ… Complete (3 modes) |
| `eval/create_figures.py` | 6-figure generation | âœ… Complete |

---

## 10. Conclusion

**Current State:** Baseline fully instrumented; Adversarial FSM designed but not yet run; Local benchmarks available.

**Immediate Action:** Run `eval/run_technical_benchmark.py` to capture Adversarial FSM timing (Phase 1).

**Key Blocker:** Requires Ollama running (Mistral 7B, Qwen2.5-7B) and GROQ_API_KEY for Judge.

**Fair Comparison Requires:** RAG integration into Adversarial benchmark (Phase 2) OR Oracle context for Baseline.
