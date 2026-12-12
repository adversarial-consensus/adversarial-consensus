# Statistics Final Audit Report â€” Independent Verification

**Date:** 2026-12-10
**Scope:** McNemar exact tests + Holm-Bonferroni correction (m=3) on 39 DEV questions
**Source Data:** `baseline_dev39_evaluated_v2.csv` + `adversarial_dev39_evaluated.csv`
**Verification:** All values independently recalculated from source CSVs

---

## 1. Accuracy Counts (Verified)

| System | Correct | Total | Accuracy |
|--------|---------|-------|----------|
| Baseline V2 | 22 | 39 | 56.41% |
| Adversarial Single | 34 | 39 | 87.18% |
| Adversarial Revise | 30 | 39 | 76.92% |
| Adversarial Judge | 36 | 39 | 92.31% |

**Source:** `baseline['Strict_Correct_V2'].sum()` and `adv['Strict_Correct_{Single,Revise,Judge}'].sum()`

---

## 2. Wilson 95% Confidence Intervals (Score Interval) â€” Verified

Formula: Wilson score interval with z=1.96

| System | Point Estimate | CI Lower | CI Upper | Matches CSV |
|--------|----------------|----------|----------|-------------|
| Baseline V2 | 0.5641 | 0.4098 | 0.7070 | âœ“ |
| Adversarial Single | 0.8718 | 0.7329 | 0.9440 | âœ“ |
| Adversarial Revise | 0.7692 | 0.6166 | 0.8735 | âœ“ |
| Adversarial Judge | 0.9231 | 0.7968 | 0.9735 | âœ“ |

**All four CIs match `mcnemar_results.csv` exactly.**

---

## 3. McNemar Discordant Pairs â€” Verified

| Comparison | b (Baseline wrong, Adv right) | c (Baseline right, Adv wrong) | n = b+c | Exact p-value | Matches CSV |
|------------|------------------------------|------------------------------|---------|---------------|-------------|
| V2 vs Judge | 15 | 1 | 16 | 0.000519 | âœ“ |
| V2 vs Single | 14 | 2 | 16 | 0.004181 | âœ“ |
| V2 vs Revise | 13 | 5 | 18 | 0.096252 | âœ“ |

**Method:** Exact binomial test (n â‰¤ 25 for all three).
p = 2 Ã— Î£áµ¢â‚Œâ‚€áµ C(n,i) Ã— 0.5â¿ where k = min(b,c)

**All three p-values match CSV exactly.**

---

## 4. Holm-Bonferroni Correction (m=3) â€” Verified

### Step-by-Step Calculation

**Input p-values (original order):** [0.004181, 0.096252, 0.000519]
**Labels:** [Single, Revise, Judge]
**Î± = 0.05**

| Rank | Original Index | Label | Raw p | Multiplier (m-rank+1) | Adjusted (raw) | Cumulative Max | Threshold (Î±/(m-rank+1)) | Significant |
|------|----------------|-------|-------|----------------------|----------------|----------------|--------------------------|-------------|
| 1 | 2 | Judge | 0.000519 | 3 | 0.001557 | 0.001557 | 0.016667 | **Yes** |
| 2 | 0 | Single | 0.004181 | 2 | 0.008362 | 0.008362 | 0.025000 | **Yes** |
| 3 | 1 | Revise | 0.096252 | 1 | 0.096252 | 0.096252 | 0.050000 | No |

### Final Results (Original Order)

| Comparison | Raw p | Holm Adjusted p | Holm Threshold | Significant (Î±=0.05) |
|------------|-------|-----------------|----------------|---------------------|
| V2 vs Single | 0.004181 | 0.008362 | 0.025 | **Yes** |
| V2 vs Revise | 0.096252 | 0.096252 | 0.050 | No |
| V2 vs Judge | 0.000519 | 0.001557 | 0.016667 | **Yes** |

**All values match `mcnemar_results.csv` columns `holm_raw_p`, `holm_adjusted_p`, `holm_threshold`, `holm_significant` exactly.**

---

## 5. Key Statistical Conclusions (Verified)

| Comparison | Significance | Interpretation |
|------------|--------------|----------------|
| Baseline V2 vs Adversarial Judge | **Significant** (p=0.0005, Holm adj=0.0016) | Judge mode significantly outperforms Baseline V2 |
| Baseline V2 vs Adversarial Single | **Significant** (p=0.0042, Holm adj=0.0084) | Single mode significantly outperforms Baseline V2 |
| Baseline V2 vs Adversarial Revise | **Not Significant** (p=0.0963, Holm adj=0.0963) | Revise mode does NOT significantly outperform Baseline V2 after correction |

---

## 6. Method Selection Justification

| Comparison | b+c | Method Used | Rationale |
|------------|-----|-------------|-----------|
| V2 vs Judge | 16 | Exact binomial | b+c â‰¤ 25 |
| V2 vs Single | 16 | Exact binomial | b+c â‰¤ 25 |
| V2 vs Revise | 18 | Exact binomial | b+c â‰¤ 25 |

**Rule:** Exact binomial when b+c â‰¤ 25; Edwards continuity-corrected Ï‡Â² otherwise. All three use exact.

---

## 7. Critical Confound (Must Be Stated in Any Report)

> **Adversarial used Oracle Context (Source_Excerpt from gold standard). Baseline used RAG Context (ChromaDB retrieval, k=10, 6000 chars).**
>
> The +35.9 pp accuracy gap (92.3% vs 56.4%) **cannot be attributed solely to the debate architecture**. It conflates:
> 1. Architecture effect (Generatorâ†’Prosecutorâ†’Judge vs single-pass)
> 2. Context quality effect (Oracle vs RAG)
>
> To isolate architecture, run Baseline with Oracle context or Adversarial with RAG context.

---

## 8. Files Verified

| File | Status |
|------|--------|
| `results/statistical_tests/mcnemar_results.csv` | âœ“ All values match independent calculation |
| `results/statistical_tests/mcnemar_report.md` | âœ“ Contains Holm section with correct values |
| `results/technical_benchmark/baseline_vs_adversarial_accuracy_comparison.csv` | âœ“ Category-level Wilson CIs present |
| `eval/mcnemar_test.py` | âœ“ Holm-Bonferroni implementation correct (13 tests pass) |

---

## 9. Audit Summary

âœ… **All statistical results independently verified and correct.**

- 4/4 Wilson CIs match
- 3/3 Exact McNemar p-values match
- 3/3 Discordant pair counts match
- 3/3 Holm-Bonferroni adjusted p-values match (including cumulative max and step-down)
- 3/3 Significance decisions match

**No discrepancies found.** The statistical pipeline is sound.
