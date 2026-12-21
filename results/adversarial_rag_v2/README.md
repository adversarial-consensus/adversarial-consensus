# results/adversarial_rag_v2 — Real Retrieval (adversarial RAG V2) evaluation outputs

This directory holds the reproducibility-verification outputs for the adversarial RAG V2
benchmark (39 DEV questions, evaluated with Numeric Checker V2).

## Files

- `adversarial_dev39_evaluated.csv` — original scored results produced by the
  adversarial FSM pipeline (source of record for the dev39 benchmark).
- `adversarial_dev39_evaluated_REPRODUCED.csv` — **reproducibility verification artifact**.
  Regenerated independently by `eval/evaluate_real_retrieval.py` from
  `results/dev_benchmark_2026-12-10.csv` + the Gold Standard DEV split. It re-runs the
  Numeric Checker V2 over the same 39 answers and preserves the
  `retrieval_excluded` / `judge_failed` exclusion flags. It is a verification artifact,
  not a replacement for the source-of-record `adversarial_dev39_evaluated.csv`.
  The two files are byte-identical on the key scoring columns (strict/lenient/status),
  confirming the V2 evaluation is reproducible.

## Regeneration

```bash
uv run --with openpyxl --with pypdf python eval/evaluate_real_retrieval.py
```

This writes a fresh `adversarial_dev39_evaluated_REPRODUCED.csv` (never overwrites the
source-of-record file) and prints a comparison against it.
