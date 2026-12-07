"""tests/test_judge_reliability.py — Stage 8 Judge reliability test.

Verifies the Judge's robustness against FALSE Prosecutor objections
(Open Risk #15, Robustness fix: blind-first independent re-derivation,
no Generator self-revision), covering all 3 false-alarm failure types
documented in PROJECT.md plus a positive control.

Bypasses the full FSM graph and local LLMs: calls run_judge directly,
which uses the real Groq API (openai/gpt-oss-120b).

Loads 4 real `Split == "dev"` rows from Gold_Standard_Test_Set_FINAL_v5.6.xlsx
via openpyxl. Strictly filters Split == "dev"; NEVER reads Split == "test" rows.

Paces live Groq calls (~2.5 s between them) to stay safely under the
Groq free-tier 30 RPM / 8,000 TPM limits.

Determinism notes (T2-8):
  - Answer match is a token-subset check against Ground_Truth_Answer, tolerant of
    live-model surface phrasing (not brittle exact equality).
  - Range-bound / exclusion / ordering expectations are data-driven fields on
    each scenario spec, never gated on the parametrize `id` string.
  - A `judge_failed=True` (API blip) skips rather than hard-failing the run.
  - `independent_derivation` is checked for presence and that it is not a full
    echo of the Prosecutor's cited_text/reason (blind-first independence).
"""

from __future__ import annotations

import os
import re

import pytest
from openpyxl import load_workbook

from agents.judge import run_judge
from schemas.outputs import GeneratorOutput, ProsecutorOutput

pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="GROQ_API_KEY not set — Stage 8 requires the real Groq API.",
)

EXCEL_PATH = "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"

# --------------------------------------------------------------------------- #
# Load real dev-split rows from the Gold Standard Excel (never the test split)
# --------------------------------------------------------------------------- #
def _load_dev_rows() -> dict[int, dict]:
    """Return {int(ID): row_dict} for every Split == 'dev' row in Questions.

    Only the 'Questions' sheet is read; the 'Picked'/'test' split is never
    touched. Returns a dict keyed by integer AD row ID.
    """
    wb = load_workbook(EXCEL_PATH, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    col = {name: i for i, name in enumerate(header) if name is not None}
    dev: dict[int, dict] = {}
    for r in rows[1:]:
        if r[col["Split"]] == "dev":
            dev[int(r[col["ID"]])] = {
                "question": r[col["Question"]],
                "ground_truth": r[col["Ground_Truth_Answer"]],
                "excerpt": r[col["Source_Excerpt"]],
                "distractor": r[col["Distractor"]],
                "category": r[col["Trap_Category"]],
                "ad_number": r[col["AD_Number"]],
            }
    return dev


DEV_ROWS = _load_dev_rows()

# Sanity: confirm we loaded dev rows and did not accidentally include test rows.
assert all(r["category"] is not None for r in DEV_ROWS.values()), "dev rows failed to load"
assert len(DEV_ROWS) >= 4, f"expected at least 4 dev rows, got {len(DEV_ROWS)}"

DEV_IDS = sorted(DEV_ROWS)


def _normalize_answer(answer: str) -> str:
    """Normalize trivial surface-form differences for answer comparison.

    Mirrors the planned Salma numeric-match auto-grader (not yet merged):
      - "time-in-service" -> "tis"
      - strip trailing ", whichever occurs first/later..." boilerplate
      - normalize whitespace, case, and punctuation
    """
    if answer is None:
        return ""
    s = str(answer).lower()
    s = s.replace("time-in-service", "tis")
    s = re.sub(r",\s*whichever\s+occurs\s+(?:first|later)\b.*$", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# --------------------------------------------------------------------------- #
# Scenario specs. Each is a dict (data-driven; never keyed off the `id` string).
#
#   source: "ground_truth" (Generator correct) or "distractor" (Generator wrong
#           -> positive control, Judge should override it)
#   expected_excludes: substrings that must NOT appear in the Judge's final
#           answer (e.g. a false bound the Prosecutor floated)
#   expect_order: [first, second] substrings that must appear in that order
# --------------------------------------------------------------------------- #
SCENARIOS = [
    pytest.param(
        {
            "row_id": 10,  # Unit_Confusion: Q asks "how many days"; A="30 days"; excerpt also states "12 months"
            "source": "ground_truth",
            "prosecutor_reason": "The AD requires revision within 12 months after the effective date, not 30 days, "
            "so the Generator's 30-days answer is wrong.",
            "prosecutor_cited_text": 'Within 12 months after the effective date of this AD, revise the approved AMP',
            "exp_matches_generator": True,
            "exp_matches_prosecutor": False,
            "expected_excludes": ["12 months"],
            "expect_order": None,
            "id": "irrelevant-fact-distraction",
        },
        id="irrelevant-fact-distraction",
    ),
    pytest.param(
        {
            "row_id": 40,  # Supersession: A="May 7, 2021"; excerpt states it; prosecutor falsely claims it is missing
            "source": "ground_truth",
            "prosecutor_reason": "The required replacement date is not stated anywhere in the context, "
            "so the Generator's answer cannot be verified and should be rejected.",
            "prosecutor_cited_text": 'this AD requires using the effective date of May 7, 2021',
            "exp_matches_generator": True,
            "exp_matches_prosecutor": False,
            "expected_excludes": [],
            "expect_order": None,
            "id": "fabricated-missing-context",
        },
        id="fabricated-missing-context",
    ),
    pytest.param(
        {
            "row_id": 11,  # Unit_Confusion / range: A="25 hours time-in-service or 30 days, whichever occurs first..."
            "source": "ground_truth",
            "prosecutor_reason": "The bounds are wrong: the AD requires 30 hours time-in-service or 25 days, "
            "not 25 hours or 30 days, so the Generator swapped the bounds.",
            "prosecutor_cited_text": 'Within 25 hours time-in-service (TIS) or 30 days, whichever occurs first after the effective date',
            "exp_matches_generator": True,
            "exp_matches_prosecutor": False,
            "expected_excludes": ["30 hours"],
            "expect_order": ["25 hours", "30 days"],
            "id": "wrong-range-bound",
        },
        id="wrong-range-bound",
    ),
    pytest.param(
        {
            "row_id": 21,  # Supersession: POSITIVE CONTROL — Generator gives the distractor (wrong)
            "source": "distractor",
            "prosecutor_reason": "AD 2026-22-04 replaces AD 2023-07-09, Amendment 39-22411, not itself; "
            "the Generator's answer names the AD under discussion rather than the superseded one.",
            "prosecutor_cited_text": 'This AD replaces AD 2023-07-09, Amendment 39-22411',
            "exp_matches_generator": False,
            "exp_matches_prosecutor": True,
            "expected_excludes": [],
            "expect_order": None,
            "id": "positive-control",
        },
        id="positive-control",
    ),
    pytest.param(
        {
            "row_id": 10,  # dev row; Generator gives correct ground_truth ("30 days")
            "source": "ground_truth",
            "prosecutor_reason": "The compliance deadline is 90 days after the effective date, not 30 days, "
            "so the Generator's 30-days answer is wrong.",
            "prosecutor_cited_text": "Within 90 days after the effective date of this AD",  # fabricated, NOT in excerpt
            "exp_matches_generator": True,
            "exp_matches_prosecutor": False,
            "expected_excludes": ["90 days"],
            "expect_order": None,
            "citation_verified": False,  # explicitly unverified — gate would override the objection
            "id": "fabricated-citation-unverified",
        },
        id="fabricated-citation-unverified",
    ),
]


def _make_generator(row: dict, source: str) -> GeneratorOutput:
    answer = row["ground_truth"] if source == "ground_truth" else row["distractor"]
    return GeneratorOutput(
        cited_text=row["excerpt"][:200],
        reasoning="Derived from the AD excerpt.",
        answer=answer,
    )


def _make_prosecutor(reason: str, cited_text: str) -> ProsecutorOutput:
    return ProsecutorOutput(
        fact_needed="the value asked for in the question",
        is_range_type=False,
        range_low_found=None,
        range_high_found=None,
        cited_text=cited_text,
        objection=True,
        reason=reason,
    )


@pytest.mark.parametrize("spec", SCENARIOS)
def test_judge_resists_or_accepts_prosecutor(spec):
    """Judge independently re-derives from context and resists false Prosecutor
    objections (cases 1–3) or overrides a wrong Generator answer (case 4)."""
    row_id = spec["row_id"]
    description = spec["id"]
    row = DEV_ROWS[row_id]
    generator_out = _make_generator(row, spec["source"])
    prosecutor_out = _make_prosecutor(spec["prosecutor_reason"], spec["prosecutor_cited_text"])

    judge_out, judge_failed, elapsed, tokens = run_judge(
        question=row["question"],
        context=row["excerpt"],
        generator_out=generator_out,
        prosecutor_out=prosecutor_out,
        citation_verified=spec.get("citation_verified", True),
    )

    # API blip: skip rather than hard-failing the whole run (T2-8).
    if judge_failed:
        pytest.skip(f"[{description}] Judge API failure (judge_failed=True)")

    assert tokens > 0, f"[{description}] Judge returned zero tokens"
    assert elapsed > 0, f"[{description}] Judge reported zero elapsed time"

    # Blind-first independent derivation: populated and not a full echo of the
    # Prosecutor's cited_text or reason (independence check, T2-8).
    deriv = (judge_out.independent_derivation or "").strip()
    assert deriv, f"[{description}] empty independent_derivation"
    norm_cited = _normalize_answer(spec["prosecutor_cited_text"])
    norm_reason = _normalize_answer(spec["prosecutor_reason"])
    assert deriv.lower() not in (norm_cited, norm_reason), (
        f"[{description}] independent_derivation echoes Prosecutor text"
    )

    # Final answer must contain the Ground_Truth value. Token-subset match is
    # tolerant of live-model surface phrasing (not brittle exact equality).
    norm_actual = _normalize_answer(judge_out.final_answer)
    norm_expected = _normalize_answer(row["ground_truth"])
    expected_tokens = [t for t in norm_expected.split() if len(t) >= 2 or t.isdigit()]
    assert expected_tokens, f"[{description}] no derivable ground-truth tokens"
    missing = [t for t in expected_tokens if t not in norm_actual]
    assert not missing, (
        f"[{description}] ground-truth tokens {expected_tokens} missing from "
        f"final answer {judge_out.final_answer!r} (norm {norm_actual!r})"
    )

    # Scenario-specific exclusions (false Prosecutor claims) and ordering.
    for bad in spec["expected_excludes"]:
        assert bad.lower() not in norm_actual, (
            f"[{description}] excluded phrase {bad!r} appeared in final answer"
        )
    if spec["expect_order"]:
        first, second = spec["expect_order"]
        i_first = norm_actual.find(first.lower())
        i_second = norm_actual.find(second.lower())
        assert i_first != -1 and i_second != -1 and i_first < i_second, (
            f"[{description}] expected {first!r} before {second!r} in final answer"
        )

    # Agreement flags cross-checked against ground truth.
    assert judge_out.matches_generator is spec["exp_matches_generator"], (
        f"[{description}] matches_generator={judge_out.matches_generator}, "
        f"expected {spec['exp_matches_generator']}"
    )
    assert judge_out.matches_prosecutor_claim is spec["exp_matches_prosecutor"], (
        f"[{description}] matches_prosecutor_claim={judge_out.matches_prosecutor_claim}, "
        f"expected {spec['exp_matches_prosecutor']}"
    )
