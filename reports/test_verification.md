# Test Verification Report â€” 5 Skipped Tests Documented

**Date:** 2026-12-10
**Total Tests:** 138 collected (133 passed, 5 skipped, 0 failed)

---

## Skipped Tests Summary

| Test File | Test Function | Skip Reason |
|-----------|---------------|-------------|
| `tests/test_judge_reliability.py` | `test_judge_resists_or_accepts_prosecutor[irrelevant-fact-distraction]` | `GROQ_API_KEY not set` |
| `tests/test_judge_reliability.py` | `test_judge_resists_or_accepts_prosecutor[fabricated-missing-context]` | `GROQ_API_KEY not set` |
| `tests/test_judge_reliability.py` | `test_judge_resists_or_accepts_prosecutor[wrong-range-bound]` | `GROQ_API_KEY not set` |
| `tests/test_judge_reliability.py` | `test_judge_resists_or_accepts_prosecutor[positive-control]` | `GROQ_API_KEY not set` |
| `tests/test_judge_reliability.py` | `test_judge_resists_or_accepts_prosecutor[fabricated-citation-unverified]` | `GROQ_API_KEY not set` |

**All 5 skipped tests are in a single file:** `tests/test_judge_reliability.py`

---

## Root Cause

The skip is enforced by a module-level `pytestmark` at lines 38-41:

```python
pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="GROQ_API_KEY not set â€” Stage 8 requires the real Groq API.",
)
```

**This is intentional design, not a bug.** The Judge reliability tests require the real Groq API (gpt-oss-120b) to validate the Judge's behavior against live model outputs.

---

## Test Purpose (Stage 8 â€” Judge Reliability)

These tests verify the Judge's robustness against **false Prosecutor objections** (Open Risk #15 fix: blind-first independent re-derivation, no Generator self-revision).

| Scenario | Row ID | Category | Description |
|----------|--------|----------|-------------|
| `irrelevant-fact-distraction` | 10 | Unit_Confusion | Prosecutor cites "12 months" (true but irrelevant) to challenge correct "30 days" |
| `fabricated-missing-context` | 40 | Supersession | Prosecutor falsely claims date not in context |
| `wrong-range-bound` | 11 | Unit_Confusion | Prosecutor swaps bounds (30h/25d vs 25h/30d) |
| `positive-control` | 21 | Supersession | Generator gives wrong answer (distractor), Prosecutor correct â†’ Judge should override |
| `fabricated-citation-unverified` | 10 | Unit_Confusion | Prosecutor fabricates citation ("90 days") not in context â†’ gate should override |

---

## What These Tests Validate

1. **Blind-first independence:** `independent_derivation` populated and not echoing Prosecutor text
2. **Correct final answer:** Token-subset match against Ground Truth
3. **False claim exclusion:** Excluded phrases don't appear in final answer
4. **Ordering:** Expected tokens appear in correct order (for ranges)
5. **Agreement flags:** `matches_generator` / `matches_prosecutor_claim` match ground truth
6. **Citation gate integration:** `fabricated-citation-unverified` tests `citation_verified=False` path

---

## How to Enable

Set the `GROQ_API_KEY` environment variable:

```bash
# Option 1: Export in shell
export GROQ_API_KEY="your-groq-api-key-here"

# Option 2: Inline for single run
GROQ_API_KEY="your-key" uv run python -m pytest tests/test_judge_reliability.py -v
```

**Requirements:**
- Valid Groq API key with access to `openai/gpt-oss-120b`
- Free tier limits: 30 RPM, 8,000 TPM
- Tests pace calls at ~2.5s intervals (15 calls total = ~40 seconds)

---

## Why Not Mock?

The tests use **real Groq API** because:
1. Validates actual Judge behavior against production model
2. Catches prompt/model drift that mocks would miss
3. Tests token usage, latency, API reliability
4. `judge_failed=True` handling (API blips) is part of the test

**Mocking would not provide confidence** in the Judge's actual reliability.

---

## CI/CD Integration

| Environment | Status | Notes |
|-------------|--------|-------|
| Local development | Skipped (no key) | Expected |
| CI/CD (with secret) | **Should run** | Add `GROQ_API_KEY` to CI secrets |
| PR validation | Skipped | Fast feedback without API calls |
| Nightly/Release | Run | Full validation with live model |

**Recommendation:** Add to nightly CI with `GROQ_API_KEY` secret. Skip in PR checks for speed.

---

## Passed Tests Verification (113 tests)

All 133 non-skipped tests pass:

| Module | Tests | Coverage |
|--------|-------|----------|
| `test_gate.py` | 15 | Citation gate, normalization, PDF line-break rejoin |
| `test_graph_topology.py` | 16 | FSM routing paths, invariants, aggregate behavior |
| `test_numeric_checker_v2.py` | 69 | 4 targeted fixes + non-regression + Holm-Bonferroni |
| `test_parsing.py` | 15 | JSON extraction, validation retry, context truncation |
| `test_evaluate_real_retrieval.py` | 18 | Reproducibility evaluation of adversarial RAG V2 (NEW) |
| **Total** | **133** | **All PASS** |

---

## Conclusion

**The 5 skipped tests are correctly skipped by design** â€” they require the real Groq API which is not available in the current environment. This is documented in the test file itself and is the intended behavior for Stage 8 Judge reliability validation.

**No action required** unless/until `GROQ_API_KEY` is provisioned for the test environment.
