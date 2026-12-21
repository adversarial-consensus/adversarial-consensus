# Baseline V2 Error Analysis Report

**Generated:** 2026-12-10
**Dataset:** 39 DEV questions (excludes 21 TEST questions)
**Baseline Accuracy:** 22/39 (56.4%)
**Errors:** 17 (12 incorrect, 5 incomplete)

---

## Executive Summary

| Category | Total DEV | Correct | Accuracy | Errors |
|----------|-----------|---------|----------|--------|
| Unit_Confusion | 13 | 7 | 53.8% | 6 |
| Multi_Model | 9 | 3 | 33.3% | 6 |
| Supersession | 17 | 12 | 70.6% | 5 |
| **TOTAL** | **39** | **22** | **56.4%** | **17** |

**Comparison:** Adversarial (Judge) achieves 36/39 (92.3%) â€” +35.9 pp improvement.

---

## Error Classification by Root Cause

### 1. Retrieval Failure (4 errors)
*Retrieved passages did not contain the answer despite sufficient k=10.*

| ID | Category | Question Summary | Retrieved | Issue |
|----|----------|------------------|-----------|-------|
| 22 | Multi_Model | FAA AD 2026-22-03 vs EASA 9 Rotax models | 3 | Critical count not in retrieved text |
| 54 | Multi_Model | BRP-Rotax models excluded (no FAA TC) | 3 | Excluded models list not retrieved |
| 77 | Multi_Model | Connecting Rod P/N LW-13865 ship dates | 3 | Wrong date range (2024-12-05) retrieved |
| 81 | Multi_Model | Airbus A300 C4-605R Variant F | 4 | Only generic "A300-600 series" retrieved |

**Pattern:** Multi_Model questions disproportionately affected â€” specific model lists/numbers not captured by RAG retrieval.

---

### 2. Missing Context in Retrieved Passages (3 errors)
*Answer exists in source PDF but not in top-k retrieved chunks.*

| ID | Category | Missing Element | Retrieved Passages |
|----|----------|-----------------|-------------------|
| 12 | Supersession | Date "January 27, 2026" for SB Rev. 0 | 4 |
| 62 | Supersession | Date "November 8, 2024" for R2 revision | 4 |
| 70 | Supersession | Two intervals: 17,700 and 14,900 hours TIS | 3 |

**Pattern:** Supersession questions need precise revision dates/intervals that may be in different document sections.

---

### 3. Generation Failure â€” Distractor Selection (4 errors)
*Model selected the distractor value despite correct context being available.*

| ID | Category | Ground Truth | Generated | Distractor | Distractor Detected |
|----|----------|--------------|-----------|------------|---------------------|
| 10 | Unit_Confusion | 30 days | 30 days + "12 months" | 12 months | Yes |
| 39 | Unit_Confusion | June 24, 2019 | 110 hours TIS after June 24, 2019 | 110 FH after Feb 17, 2017 | Yes |
| 44 | Supersession | effective date of this AD | December 7, 2026 | November 5, 2025 | No |
| 58 | Supersession | effective date of this AD | December 7, 2026 | November 6, 2025 | No |

**Pattern:**
- Unit_Confusion: Model includes BOTH correct and distractor values â†’ flagged by checker as "extra"
- Supersession: Model picks specific date (bulletin issue date) instead of "effective date of this AD" â€” **the distractor was NOT detected by checker**

---

### 4. Numerical Reasoning Error (2 errors)
*Model computed/extracted wrong number.*

| ID | Category | Ground Truth | Generated | Issue |
|----|----------|--------------|-----------|-------|
| 28 | Multi_Model | 5 models | 67448 (serial number?) | Extracted serial number as count |
| 50 | Unit_Confusion | 6 kg (60 N) | 2 kg (20 N) | Wrong threshold extracted |

---

### 5. Unit Confusion â€” Checker Limitation (2 errors)
*Generated answer semantically correct but checker flags as incomplete due to unit normalization.*

| ID | Category | Ground Truth | Generated | Checker Issue |
|----|----------|--------------|-----------|---------------|
| 98 | Unit_Confusion | hours time-in-service (TIS) | Time-in-service (TIS) | Missing "hours_" prefix in unit |
| 99 | Unit_Confusion | hours time-in-service | Time-in-service (TIS) | Missing "hours_" prefix in unit |

**Root cause:** Checker expects `hours_tis` normalized unit; model outputs "Time-in-service (TIS)" without explicit "hours". Semantically equivalent but fails exact-match.

---

### 6. Incomplete Answer â€” Missing Qualifiers (3 errors)
*Core answer present but missing required condition/qualifier.*

| ID | Category | Missing Qualifier | EvalStatus |
|----|----------|-------------------|------------|
| 11 | Unit_Confusion | "whichever occurs first", "after the effective date" | incomplete |
| 12 | Supersession | Date "January 27, 2026" | incomplete |
| 54 | Multi_Model | Count "3" (model names given but count not stated) | incomplete |

---

### 7. Other / Unclassified (2 errors)

| ID | Category | Issue |
|----|----------|-------|
| 87 | Multi_Model | Ground truth: "3"; Model: "2, 772-60, 772B-60, 772C-60" â€” listed 3 models but said "2" as count |
| 70 | Supersession | (Also counted above) Generated completely wrong intervals (14,100 / 2,700) |

---

## Error Distribution by Category

### Unit_Confusion (6 errors, 13 total â†’ 53.8% accuracy)
| ID | Root Cause | EvalStatus |
|----|------------|------------|
| 10 | Distractor inclusion (both values generated) | incorrect |
| 11 | Missing qualifiers | incomplete |
| 39 | Distractor inclusion (both deadlines generated) | incorrect |
| 50 | Wrong numerical threshold | incorrect |
| 98 | Unit normalization (checker) | incomplete |
| 99 | Unit normalization (checker) | incomplete |

**Key insight:** 4/6 involve distractor interference or unit normalization â€” the model "knows" but checker or generation format fails.

### Multi_Model (6 errors, 9 total â†’ 33.3% accuracy)
| ID | Root Cause | EvalStatus |
|----|------------|------------|
| 22 | Retrieval failure (count not in context) | incorrect |
| 28 | Numerical reasoning (serial as count) | incorrect |
| 54 | Retrieval failure + incomplete (count not stated) | incomplete |
| 77 | Retrieval failure (wrong dates retrieved) | incorrect |
| 81 | Retrieval failure (generic vs specific) | incorrect |
| 87 | Count/Listing mismatch | incorrect |

**Key insight:** **5/6 are retrieval failures** â€” RAG cannot fetch specific model lists/counts from PDFs.

### Supersession (5 errors, 17 total â†’ 70.6% accuracy)
| ID | Root Cause | EvalStatus |
|----|------------|------------|
| 12 | Missing context (date not retrieved) | incomplete |
| 44 | Distractor selection (bulletin date vs effective date) | incorrect |
| 58 | Distractor selection (bulletin date vs effective date) | incorrect |
| 62 | Missing context (date not retrieved) | incorrect |
| 70 | Missing context + wrong intervals | incorrect |

**Key insight:** 3/5 involve missing revision dates in retrieval; 2/5 are "effective date of this AD" vs bulletin issue date confusion.

---

## Actionable Improvements for Baseline V3

### Priority 1: Retrieval Enhancement (Addresses 8 errors)
| Improvement | Target Errors | Expected Impact |
|-------------|---------------|-----------------|
| Increase k from 10 â†’ 20 | 22, 54, 77, 81, 12, 62, 70 | +5-7 accuracy |
| Hybrid search (BM25 + dense) | All retrieval failures | Better exact-match for P/N, model names |
| Section-aware chunking (keep tables together) | 22, 54, 28, 87 | Preserves model lists/counts |
| Add metadata filter (AD number, section) | 44, 58, 12, 62 | Targets "effective date" sections |

### Priority 2: Prompt Engineering (Addresses 4 errors)
| Improvement | Target Errors | Expected Impact |
|-------------|---------------|-----------------|
| Explicit "output ONLY the exact answer, no alternatives" | 10, 39 | Prevents distractor inclusion |
| Add "effective date of this AD" as required phrasing | 44, 58 | Counters bulletin-date bias |
| Require count + list for "how many" questions | 28, 54, 87 | Forces explicit count |

### Priority 3: Numeric Checker Refinement (Addresses 2 errors)
| Improvement | Target Errors | Expected Impact |
|-------------|---------------|-----------------|
| Accept "Time-in-service (TIS)" â‰¡ "hours time-in-service" | 98, 99 | +2 accuracy (semantic equivalence) |
| Normalize unit synonyms: TIS, hours TIS, hours_tis | 98, 99 | Same as above |

### Priority 4: Generation Constraints (Addresses 3 errors)
| Improvement | Target Errors | Expected Impact |
|-------------|---------------|-----------------|
| Structured output (JSON with answer/qualifiers fields) | 11, 12, 54 | Ensures qualifiers extracted |
| Force "Count: X" prefix for counting questions | 28, 54, 87 | Prevents listing without count |

---

## Projected V3 Accuracy

| Category | Current | Projected (with P1+P2) | Gap to Adversarial |
|----------|---------|------------------------|-------------------|
| Unit_Confusion | 53.8% | ~77% (7/13 â†’ 10/13) | -0% (Adv: 77%) |
| Multi_Model | 33.3% | ~67% (3/9 â†’ 6/9) | -33% (Adv: 100%) |
| Supersession | 70.6% | ~88% (12/17 â†’ 15/17) | -12% (Adv: 100%) |
| **Overall** | **56.4%** | **~77% (30/39)** | **-15% (Adv: 92%)** |

**Remaining gap primarily from:** Oracle context advantage (Adversarial uses Source_Excerpt), irreducible retrieval limits on specific model enumeration.

---

## Appendix: Full Error Table

| ID | Category | GT Answer | Generated | EvalStatus | Root Cause |
|----|----------|-----------|-----------|------------|------------|
| 10 | Unit_Confusion | 30 days | 30 days + 12 months | incorrect | Distractor inclusion |
| 11 | Unit_Confusion | 25 hrs TIS or 30 days, whichever first after eff. date | 25 hrs TIS or 30 days | incomplete | Missing qualifiers |
| 12 | Supersession | SB 969-CS-Ed. 3 Rev. 0, Jan 27, 2026 | SB 969-CS-Ed. 3 Rev. 0 | incomplete | Missing date (retrieval) |
| 22 | Multi_Model | 6 | 7 models | incorrect | Retrieval failure |
| 28 | Multi_Model | 5 | 67448 (serial) | incorrect | Numerical reasoning |
| 39 | Unit_Confusion | June 24, 2019 | 110 hrs TIS after June 24, 2019 | incorrect | Distractor inclusion |
| 44 | Supersession | effective date of this AD | Dec 7, 2026 | incorrect | Distractor selection |
| 50 | Unit_Confusion | 6 kg (60 N) | 2 kg (20 N) | incorrect | Wrong threshold |
| 54 | Multi_Model | 3 | 915 iSc2 A, 915 iSc3 A, 916 iSc3 B | incomplete | Retrieval + missing count |
| 58 | Supersession | effective date of this AD | Dec 7, 2026 | incorrect | Distractor selection |
| 62 | Supersession | Nov 8, 2024 | Nov 27, 2026 | incorrect | Missing date (retrieval) |
| 70 | Supersession | 17,700; 14,900 hrs TIS | 14,100 then 2,700 | incorrect | Retrieval + wrong intervals |
| 77 | Multi_Model | 01/30/2009â€“02/14/2017 | 2024-12-05 to undefined | incorrect | Retrieval failure |
| 81 | Multi_Model | Model A300 C4-605R Variant F | A300-600 series | incorrect | Retrieval failure |
| 87 | Multi_Model | 3 | 2, 772-60, 772B-60, 772C-60 | incorrect | Count/list mismatch |
| 98 | Unit_Confusion | hours time-in-service (TIS) | Time-in-service (TIS) | incomplete | Unit normalization |
| 99 | Unit_Confusion | hours time-in-service | Time-in-service (TIS) | incomplete | Unit normalization |
