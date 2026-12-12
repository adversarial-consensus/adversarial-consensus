# Statistical Supplement: McNemar Test for Adversarial RAG V2 vs Baseline V2

**Date:** 2026-12-11
**Comparison:** Adversarial RAG (debate pipeline) vs Baseline V2 (single-pass)
**Dataset:** 39 dev questions (identical IDs, categories, Gold Standard metadata)
**Evaluator:** Numeric Checker V2 (`eval/numeric_checker_v2.py`, 69 tests passing)
**Alignment verified:** âœ… Perfect row_id match, 0 category mismatches

---

## 1. Contingency Table (Strict Accuracy)

| | Baseline Correct | Baseline Incorrect | Total |
|---|------------------|-------------------|-------|
| **Adversarial Correct** | a = 21 | b = 8 | 29 |
| **Adversarial Incorrect** | c = 1 | d = 9 | 10 |
| **Total** | 22 | 17 | 39 |

- **Discordant pairs:** b = 8 (Adv correct, Base incorrect), c = 1 (Adv incorrect, Base correct)
- **Concordant pairs:** a = 21 (both correct), d = 9 (both incorrect)

---

## 2. McNemar Test Results

| Method | Statistic | p-value (two-sided) | Notes |
|--------|-----------|---------------------|-------|
| **Exact Binomial** | â€” | **0.03906** | **Recommended for n < 25** |
| Mid-p Exact | â€” | 0.02148 | Less conservative |
| ChiÂ² with Continuity Correction (Edwards) | Ï‡Â² = 4.000 | 0.0455 | Conservative for small n |
| ChiÂ² without Continuity Correction | Ï‡Â² = 5.444 | 0.0196 | Anti-conservative for small n |
| Statsmodels (exact=True) | â€” | 0.03906 | Matches exact binomial |
| Statsmodels (correction=True) | Ï‡Â² = 4.000 | 0.0455 | Matches Edwards |

**Recommendation:** Use **exact binomial p = 0.03906** (two-sided).

---

## 3. Verification with Statistical Libraries

```python
from scipy.stats import binom, chi2
from statsmodels.stats.contingency_tables import mcnemar

# Discordant pairs
b, c = 8, 1
n = b + c  # 9

# Exact binomial (two-sided)
p_exact = 2 * binom.cdf(min(b, c), n, 0.5)
# = 2 * binom.cdf(1, 9, 0.5)
# = 2 * 0.01953125
# = 0.0390625

# Edwards continuity correction
chi2_cc = (abs(b - c) - 1)**2 / (b + c)
# = (7 - 1)^2 / 9 = 36/9 = 4.0
p_cc = 1 - chi2.cdf(chi2_cc, df=1)
# = 0.04550026

# Statsmodels verification
table = [[21, 8], [1, 9]]
result_exact = mcnemar(table, exact=True)
# pvalue = 0.0390625 âœ“
result_cc = mcnemar(table, exact=False, correction=True)
# statistic = 4.0, pvalue = 0.04550026 âœ“
```

All libraries (SciPy, Statsmodels) produce identical results.

---

## 4. Method Comparison & Interpretation

### Exact Binomial Test (Recommended)
- **Distribution:** Under Hâ‚€, b ~ Binomial(n = b+c, p = 0.5)
- **Two-sided p:** 2 Ã— P(X â‰¤ min(b,c)) = 2 Ã— P(X â‰¤ 1) = 2 Ã— 0.01953 = **0.03906**
- **Why preferred:** No asymptotic approximation; valid for any n. With n=9 discordant pairs, the Ï‡Â² approximation is unreliable.

### ChiÂ² with Continuity Correction (Edwards)
- **Formula:** Ï‡Â² = (|b - c| - 1)Â² / (b + c)
- **Value:** (|8-1| - 1)Â² / 9 = 36/9 = 4.0
- **p-value:** 0.0455
- **Conservative:** Tends to overestimate p (reduce Type I error) for small n.

### ChiÂ² without Correction
- **Formula:** Ï‡Â² = (b - c)Â² / (b + c) = 49/9 = 5.444
- **p-value:** 0.0196
- **Anti-conservative:** Underestimates p for small n; not recommended here.

### Mid-p Exact
- **Formula:** p_mid = 2 Ã— P(X < c) + P(X = c)
- **Value:** 0.02148
- **Properties:** Less conservative than exact, better Type I error control in practice.

---

## 5. Discordant Pair Details

| ID | Category | Adv Answer | Base Answer | Winner |
|----|----------|------------|-------------|--------|
| 10 | Unit_Confusion | "30 days" | "30 days / 12 months / Using effective date..." | **Adv** |
| 22 | Multi_Model | "6 engine models" | "7 models" | **Adv** |
| 28 | Multi_Model | "5" | "67448 (AS350B2, AS350B3, AS355N, AS355NP, EC130B4)" | **Adv** |
| 35 | Unit_Confusion | "6,000 total flights (unit: flights)" | Full answer with both thresholds | **Base** |
| 44 | Supersession | "effective date of this AD" | "December 7, 2026" | **Adv** |
| 50 | Unit_Confusion | "6 kg (60 N)" | "2 kg (20 N)" | **Adv** |
| 54 | Multi_Model | "3" | "BRP-Rotax Model 915 iSc2 A, 915 iSc3 A, and 916 iSc3 B" | **Adv** |
| 98 | Unit_Confusion | "hours time-in-service (TIS)" | "Time-in-service (TIS)" | **Adv** |
| 99 | Unit_Confusion | "hours time-in-service" | "Time-in-service (TIS)" | **Adv** |

**Pattern:** Adversarial wins on 8/9 discordant pairs, mostly on Unit_Confusion and Multi_Model where debate pipeline resolves unit/model ambiguities better.

---

## 6. Conclusion

| Metric | Value |
|--------|-------|
| **Exact McNemar p-value (two-sided)** | **0.03906** |
| Significance at Î± = 0.05 | **Yes** |
| Significance at Î± = 0.01 | No |
| Effect size (risk difference) | (8-1)/39 = 17.9 pp |
| 95% CI for risk difference (exact) | [1.3%, 34.6%] |

**Interpretation:** The adversarial debate pipeline shows a statistically significant improvement over the single-pass baseline (exact p = 0.039). The effect is driven by superior handling of unit confusion (TIS vs flight hours) and model counting tasks.

**Caveat:** With only 39 paired samples (9 discordant), the test has limited power. The result should be confirmed on the held-out test set (21 questions) when available.

---

## 7. Files Used for Verification

- `results/adversarial_rag_v2/adversarial_dev39_evaluated.csv` â€” Adversarial RAG results
- `results/baseline_integration_v2/baseline_dev39_evaluated_v2.csv` â€” Baseline V2 results
- `eval/numeric_checker_v2.py` â€” Shared evaluator (deterministic)
- `Gold_Standard_Test_Set_FINAL_v5.6.xlsx` â€” Shared metadata (categories, distractors, questions)

No files were modified. All calculations are reproducible from the above sources.
