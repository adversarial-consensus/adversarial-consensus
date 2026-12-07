"""tests/test_parsing.py — Coverage for agents/_parsing.py.

CLAUDE.md §1 mandates that all context truncation go through
``agents/_parsing.truncate_context``; this module had 0% test coverage.
Covers extract_json_object, validate_with_retry, and truncate_context.
"""
from __future__ import annotations

from typing import Callable

import pytest

from agents._parsing import extract_json_object, truncate_context, validate_with_retry
from pydantic import BaseModel, ValidationError


class _Schema(BaseModel):
    value: int


# --------------------------------------------------------------------------- #
# extract_json_object
# --------------------------------------------------------------------------- #
def test_extract_json_object_strips_fences():
    text = '```json\n{"value": 42}\n```'
    assert extract_json_object(text) == '{"value": 42}'


def test_extract_json_object_plain():
    text = '{"value": 7}'
    assert extract_json_object(text) == '{"value": 7}'


def test_extract_json_object_nested():
    text = '{"a": {"b": 1}, "c": 2}'
    assert extract_json_object(text) == '{"a": {"b": 1}, "c": 2}'


def test_extract_json_object_no_braces_returned_as_is():
    assert extract_json_object("hello world") == "hello world"


def test_extract_json_object_unbalanced_returned_as_is():
    assert extract_json_object('{"value": 1') == '{"value": 1'


# --------------------------------------------------------------------------- #
# validate_with_retry
# --------------------------------------------------------------------------- #
def test_validate_with_retry_success():
    out = validate_with_retry(_Schema, '{"value": 3}', agent_name="t")
    assert out.value == 3


def test_validate_with_retry_fails_after_retries():
    with pytest.raises((ValidationError, ValueError)):
        validate_with_retry(_Schema, "not json at all", max_retries=1, agent_name="t")


def test_validate_with_retry_get_raw_refreshes_on_retry():
    calls = {"n": 0}

    def fresh() -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            return "{bad json"
        return '{"value": 9}'

    out = validate_with_retry(_Schema, "{bad json", max_retries=2, get_raw=fresh)
    assert out.value == 9
    assert calls["n"] == 2  # LLM re-invoked once on retry


def test_validate_with_retry_get_raw_still_fails():
    calls = {"n": 0}

    def fresh() -> str:
        calls["n"] += 1
        return "{bad json"

    with pytest.raises((ValidationError, ValueError)):
        validate_with_retry(_Schema, "{bad json", max_retries=1, get_raw=fresh)
    assert calls["n"] == 1  # get_raw invoked once (on the single retry)


# --------------------------------------------------------------------------- #
# truncate_context
# --------------------------------------------------------------------------- #
def test_truncate_context_under_limit_returned_as_is():
    text = "short context"
    assert truncate_context(text, 100) == text


def test_truncate_context_none_and_empty():
    assert truncate_context(None, 10) == ""
    assert truncate_context("", 10) == ""


def test_truncate_context_paragraph_boundary_snap():
    # Paragraph break (\n\n at index 57) lies within the last 20% of the limit
    # (index > 56 for max_chars=70), so it snaps back to the break.
    text = "x" * 57 + "\n\n" + "y" * 50
    result = truncate_context(text, 70)
    assert result == "x" * 57
    assert "\n\n" not in result


def test_truncate_context_whitespace_boundary_snap():
    text = "a b c d e f g h i j k l m n o p q r s t u v"
    result = truncate_context(text, 20)
    # Snaps back to nearest whitespace within the last 20% of the limit.
    assert len(result) <= 20
    assert not result.endswith(" ") or len(result) < 20


def test_truncate_context_hard_truncate_no_boundary():
    text = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"  # 48 a's, no spaces
    result = truncate_context(text, 20)
    assert result == text[:20]
    assert len(result) == 20


def test_truncate_context_longer_than_limit_with_paragraph():
    text = "alpha beta gamma\n\ndelta epsilon zeta eta theta iota kappa lambda mu"
    result = truncate_context(text, 25)
    assert len(result) <= 25
    # Paragraph boundary (\n\n at index 16) is too far back (>20% loss), so it
    # snaps to the nearest whitespace instead: "...gamma\n\ndelta".
    assert result == "alpha beta gamma\n\ndelta"
