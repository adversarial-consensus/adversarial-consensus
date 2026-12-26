"""tests/test_demo_app_clear_ad.py — Regression test for the AD-box clearing bug.

Scenario:
  1. A run happens with AD "2026-21-13" (STATE.ad_number holds it).
  2. The user clears the AD input box (REFS.ad_inp.value = "").
  3. The user runs again — it must REFUSE, because every run must read only
     what is in the box now, never a stale STATE.ad_number.
  4. A refused run must also clear previous results (STATE.data).

Run with: pytest tests/test_demo_app_clear_ad.py -v
"""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest


class _MockGraph:
    """Graph stand-in whose .stream() yields nothing (no LLM invoked)."""

    def stream(self, *args, **kwargs):
        return iter([])


@pytest.fixture(autouse=True)
def _import_app(monkeypatch):
    """Import demo/app once per test; monkeypatch ui.notify so no real popup."""
    import demo.app as app

    # Populate app.REFS with MagicMock stand-ins so _run_debate can touch them.
    for attr in (
        "run_btn",
        "lock_chip",
        "verdict_card",
        "gt_row",
        "gt_toggle",
        "gt_value",
        "step_gen",
        "step_gate",
        "step_pro",
        "step_jud",
        "gen_status",
        "pro_status",
        "jud_status",
        "gen_cite_badge",
        "pro_cite_badge",
        "pro_obj_badge",
        "gen_doing",
        "pro_doing",
        "jud_doing",
        "gen_cited",
        "gen_meta",
        "gen_reason",
        "gen_answer",
        "pro_fact",
        "pro_reason",
        "pro_cited",
        "pro_meta",
        "jud_derivation",
        "jud_reason",
        "jud_answer",
        "jud_meta",
        "question_inp",
        "ad_inp",
        "preflight_banner",
    ):
        setattr(app.REFS, attr, MagicMock())

    # Inputs need a .value attribute.
    app.REFS.question_inp.value = ""
    app.REFS.ad_inp.value = ""

    app.graph = _MockGraph()

    notified = []

    def _notify(msg, **kwargs):
        notified.append((msg, kwargs))

    app.ui.notify = _notify
    app.NOTIFIED = notified  # expose for assertions
    return app


def test_cleared_ad_box_refuses_and_clears_previous_results(_import_app):
    """Clearing the AD box while STATE.ad_number still holds a stale value
    must refuse (read box only, not STATE) and clear previous results."""
    app = _import_app

    # Simulate a prior run that left STATE populated with an old AD.
    app.STATE.ad_number = "2026-21-13"
    app.STATE.question = "Old question?"
    app.STATE.data = {"final_answer": "stale result", "judge_out": object()}

    # User clears the AD input box but the question box still has text.
    app.REFS.ad_inp.value = ""
    app.REFS.question_inp.value = "What is the inspection interval?"

    asyncio.run(app._run_debate())

    # Refusal notification must fire.
    msgs = [m for m, _ in app.NOTIFIED]
    assert any("AD number is required" in m for m in msgs), msgs

    # Previous results must be cleared.
    assert app.STATE.data == {}
    assert app.STATE.question == ""
    assert app.STATE.ad_number == ""

    # Run button re-enabled, system ready.
    assert app.STATE.running is False
    assert app.REFS.run_btn.enabled is True


def test_ad_present_in_box_does_not_refuse_for_missing_ad(_import_app):
    """When the AD box holds a value, the run must not refuse for a missing AD
    (it may fail later for other reasons, but not for missing AD number)."""
    app = _import_app

    app.REFS.ad_inp.value = "2026-21-13"
    app.REFS.question_inp.value = "What is the inspection interval?"
    app.STATE.data = {}

    asyncio.run(app._run_debate())

    msgs = [m for m, _ in app.NOTIFIED]
    assert not any("AD number is required" in m for m in msgs), msgs
