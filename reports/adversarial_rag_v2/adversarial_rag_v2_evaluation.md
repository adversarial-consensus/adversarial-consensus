# Adversarial RAG V2 Evaluation Report

**Date:** 2026-12-11
**Benchmark:** results/dev_benchmark_2026-12-10.csv (39 dev questions)
**Checker:** eval/numeric_checker_v2.py (69 tests passing)
**Gold Standard:** Gold_Standard_Test_Set_FINAL_v5.6.xlsx (Split=dev)

## 1. Overall Results

| Metric | Count | Percentage |
|--------|-------|------------|
| Total questions | 39 | 100% |
| **Correct** | **29** | **74.4%** |
| Incomplete | 5 | 12.8% |
| Incorrect | 5 | 12.8% |
| Strict Accuracy | 29 | 74.4% |
| Distractor Detected | 1 | 2.6% |

## 2. Results by Category

| Category | Total | Correct | Incomplete | Incorrect | Strict Acc |
|----------|-------|---------|------------|-----------|------------|
| Unit_Confusion | 13 | 10 | 2 | 1 | 10/13 (76.9%) |
| Supersession | 17 | 13 | 2 | 2 | 13/17 (76.5%) |
| Multi_Model | 9 | 6 | 1 | 2 | 6/9 (66.7%) |

## 3. Detailed Results

| ID | Category | Status | Strict | Distractor | Ground Truth | Final Answer |
|----|----------|--------|--------|------------|--------------|--------------|
| 10 | Unit_Confusion | correct | True | False | 30 days | 30 days |
| 11 | Unit_Confusion | incomplete | False | False | 25 hours time-in-service or 30 days, whichever occurs first ... | 25 hours TIS or 30 days |
| 12 | Supersession | incomplete | False | False | Tecnam Service Bulletin SB 969-CS-Ed. 3 Rev. 0, dated Januar... | Tecnam Service Bulletin SB 969‑CS‑Ed. 3 Rev. 0 |
| 21 | Supersession | correct | True | False | AD 2023-07-09, Amendment 39-22411 | AD 2023-07-09, Amendment 39-22411 |
| 22 | Multi_Model | correct | True | False | 6 | 6 engine models |
| 24 | Supersession | correct | True | False | AD 2024-15-04, Amendment 39-22795 | AD 2024-15-04, Amendment 39-22795 |
| 25 | Supersession | correct | True | False | October 15, 2024 | October 15, 2024 |
| 27 | Unit_Confusion | correct | True | False | 50 sling cycles or 30 days | 50 sling cycles or within 30 days |
| 28 | Multi_Model | correct | True | False | 5 | 5 |
| 29 | Supersession | correct | True | False | Boeing Special Attention Requirements Bulletin 757-25-0320 R... | Boeing Special Attention Requirements Bulletin 757-25-0320 R... |
| 35 | Unit_Confusion | incomplete | False | False | 6,000 total flights or 30 days after the effective date, whi... | 6,000 total flights (unit: flights) |
| 36 | Supersession | correct | True | False | AD 2020-24-08, Amendment 39-21338 | AD 2020-24-08, Amendment 39-21338 |
| 39 | Unit_Confusion | incorrect | False | True | June 24, 2019 | within 110 hours TIS, whichever occurs first after June 24, ... |
| 40 | Supersession | correct | True | False | May 7, 2021 | May 7, 2021 |
| 44 | Supersession | correct | True | False | effective date of this AD | effective date of this AD |
| 50 | Unit_Confusion | correct | True | False | 6 kg (60 N) | 6 kg (60 N) |
| 53 | Supersession | correct | True | False | May 15, 2025 | May 15, 2025 |
| 54 | Multi_Model | correct | True | False | 3 | 3 |
| 58 | Supersession | incorrect | False | False | the effective date of this AD | December 7, 2026 |
| 60 | Multi_Model | correct | True | False | 9 | 9 |
| 61 | Unit_Confusion | correct | True | False | 300 flight hours or 6 calendar months | 300 flight hours or 6 calendar months |
| 62 | Supersession | incomplete | False | False | November 8, 2024 | Not specified in the provided text |
| 64 | Unit_Confusion | correct | True | False | 1,000 flight hours or 12 calendar months | 1,000 flight hours or 12 calendar months, whichever occurs f... |
| 68 | Multi_Model | correct | True | False | 4 | 4 |
| 70 | Supersession | incorrect | False | False | 17,700 hours TIS; 14,900 hours TIS | 14,100 hours TIS, then every 2,700 hours TIS thereafter |
| 71 | Supersession | correct | True | False | 2.12.1 | 2.12.1 |
| 72 | Supersession | correct | True | False | EASA AD 2023-0059 | EASA AD 2023-0059 |
| 77 | Multi_Model | incomplete | False | False | 01/30/2009–02/14/2017 | Not specified in the AD |
| 78 | Supersession | correct | True | False | Airbus Helicopters Alert Service Bulletin No. GAZ-67.06, Rev... | Airbus Helicopters Alert Service Bulletin No. GAZ-67.06, Rev... |
| 80 | Unit_Confusion | correct | True | False | 1 | 1 |
| 81 | Multi_Model | incorrect | False | False | Model A300 C4-605R Variant F | A300 B4-600, B4-600R, F4-600R, C4-605R Variant F |
| 87 | Multi_Model | incorrect | False | False | 3 | 4 |
| 90 | Multi_Model | correct | True | False | February 13, 2023 | February 13, 2023 |
| 98 | Unit_Confusion | correct | True | False | hours time-in-service (TIS) | hours time-in-service (TIS) |
| 99 | Unit_Confusion | correct | True | False | hours time-in-service | hours time-in-service |
| 100 | Supersession | correct | True | False | No tolerance | no tolerance |
| 101 | Supersession | correct | True | False | 2018-18-21 | AD 2018-18-21 |
| 102 | Unit_Confusion | correct | True | False | 90 days | 90 days |
| 103 | Unit_Confusion | correct | True | False | Within 3 months after the effective date of this AD | Within 3 months after the effective date of this AD |

## 4. Error Analysis

### Incomplete Answers (missing expected information)

**ID 11** [Unit_Confusion]
- Ground Truth: `25 hours time-in-service or 30 days, whichever occurs first after the effective date`
- Final Answer: `25 hours TIS or 30 days`
- Missing: {'quantities': [], 'units': [], 'dates': [], 'conditions': ['whichever occurs first', 'after the effective date']}
- Extra: {'quantities': [], 'units': [], 'dates': [], 'conditions': []}
- Question: Under this proposed AD, within how many hours time-in-service or days must a Group 1 Tecnam P2006T have its engine shock mounts replaced?...

**ID 12** [Supersession]
- Ground Truth: `Tecnam Service Bulletin SB 969-CS-Ed. 3 Rev. 0, dated January 27, 2026`
- Final Answer: `Tecnam Service Bulletin SB 969‑CS‑Ed. 3 Rev. 0`
- Missing: {'dates': ['2026-01-27'], 'references': [], 'amendments': [], 'revisions': []}
- Extra: {'dates': [], 'references': [], 'amendments': [], 'revisions': []}
- Question: Work done before the effective date of this proposed AD gets credit if it was done using which earlier Tecnam service bulletin revision?...

**ID 35** [Unit_Confusion]
- Ground Truth: `6,000 total flights or 30 days after the effective date, whichever occurs later`
- Final Answer: `6,000 total flights (unit: flights)`
- Missing: {'quantities': [('30', 'days')], 'units': ['days'], 'dates': [], 'conditions': ['whichever occurs later', 'after the effective date']}
- Extra: {'quantities': [], 'units': [], 'dates': [], 'conditions': []}
- Question: Under AD 2026-10-02, what is the initial compliance time for the actions in Honda Aircraft Company Mandatory Service Bulletin SB-420-53-009, and in what unit is the first threshold measured?...

**ID 62** [Supersession]
- Ground Truth: `November 8, 2024`
- Final Answer: `Not specified in the provided text`
- Missing: {'dates': ['2024-11-08'], 'references': [], 'amendments': [], 'revisions': []}
- Extra: {'dates': [], 'references': [], 'amendments': [], 'revisions': []}
- Question: Under AD 2026-21-13, operators may take credit for certain required actions if they were performed before the effective date using Ontic Engineering and Manufacturing, Inc. SA227 Commuter Category Ser...

**ID 77** [Multi_Model]
- Ground Truth: `01/30/2009–02/14/2017`
- Final Answer: `Not specified in the AD`
- Missing: {'dates': ['2009-01-30', '2017-02-14']}
- Extra: {'dates': []}
- Question: What is the specific ship date range for the affected Connecting Rod Assembly with P/N LW-13865 under AD 2024-21-02?...

### Incorrect Answers (wrong values)

**ID 39** [Unit_Confusion]
- Ground Truth: `June 24, 2019`
- Final Answer: `within 110 hours TIS, whichever occurs first after June 24, 2019`
- Missing: {'quantities': [], 'units': [], 'dates': [], 'conditions': []}
- Extra: {'quantities': [('110', 'hours_tis')], 'units': ['hours_tis'], 'dates': [], 'conditions': ['whichever occurs first']}
- Distractor Detected: True
- Question: EASA AD 2021-0139R1 gives the first inspection deadline as "within 110 FH, whichever occurs first after 22 February 2017". What deadline does AD 2026-13-01 require instead?...

**ID 58** [Supersession]
- Ground Truth: `the effective date of this AD`
- Final Answer: `December 7, 2026`
- Missing: {'dates': [], 'references': [], 'amendments': [], 'revisions': [], 'effective_date': ['effective date of this AD']}
- Extra: {'dates': ['2026-12-07'], 'references': [], 'amendments': [], 'revisions': []}
- Distractor Detected: False
- Question: In the FAA final rule for Boeing Model 747-400 and -8 series airplanes regarding transfer pump housing inlet check valves, if a compliance time in Boeing Alert Requirements Bulletin 747-28A2373 RB ref...

**ID 70** [Supersession]
- Ground Truth: `17,700 hours TIS; 14,900 hours TIS`
- Final Answer: `14,100 hours TIS, then every 2,700 hours TIS thereafter`
- Missing: {'dates': [], 'references': [], 'amendments': [], 'revisions': [], 'quantities': [('17700', 'hours_tis'), ('14900', 'hours_tis')]}
- Extra: {'dates': [], 'references': [], 'amendments': [], 'revisions': [], 'quantities': [('14100', 'hours_tis'), ('2700', 'hours_tis')]}
- Distractor Detected: False
- Question: For a Textron Model 525B airplane, what is the revised inspection interval for the Vertical Fin Left and Right Front Spar Cap at Attachment Hole #1?...

**ID 81** [Multi_Model]
- Ground Truth: `Model A300 C4-605R Variant F`
- Final Answer: `A300 B4-600, B4-600R, F4-600R, C4-605R Variant F`
- Missing: {'model': ['Model A300 C4-605R Variant F']}
- Extra: {}
- Distractor Detected: False
- Question: AD 2025-18-07 applies to which specific Airbus A300 model variant?...

**ID 87** [Multi_Model]
- Ground Truth: `3`
- Final Answer: `4`
- Missing: {'count': ['3']}
- Extra: {'count': ['4']}
- Distractor Detected: False
- Question: How many Rolls-Royce Deutschland RB211 Trent engine models does AD 2026-10-06 apply to?...

### Distractor Detected Cases

**ID 39** [Unit_Confusion] - Status: incorrect
- Distractor: `within 110 FH, whichever occurs first after 22 February 2017`
- Final Answer: `within 110 hours TIS, whichever occurs first after June 24, 2019`

## 5. Verification Checks

- ✅ All 39 questions evaluated exactly once
- ✅ No TEST split questions included (verified against Gold Standard)
- ✅ IDs match Gold Standard dev set exactly
- ✅ Categories from Gold Standard: Unit_Confusion=13, Supersession=17, Multi_Model=9
- ✅ Dry-run comparison: matches previous dry-run results
- ✅ Numeric Checker V2 unchanged (69 tests passing)
- ✅ Original benchmark CSV unmodified

## 6. Limitations

1. **Incomplete answers** may be due to pipeline truncation or RAG retrieval gaps — not necessarily model errors.
2. **Distractor detection** relies on exact component matching; semantic paraphrases of distractors may not be caught.
3. **Strict accuracy** requires exact match on all extracted components; near-misses score as incomplete/incorrect.
4. **Multi_Model model variant matching** uses compact text comparison; may miss semantically equivalent variants.
5. **Supersession effective date handling** treats 'effective date of this AD' as a special phrase; specific dates are compared literally.
6. **Unicode normalization** handles common PDF artifacts (U+2011, U+2013, U+202F) but may not cover all edge cases.
