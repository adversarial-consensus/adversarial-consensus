"""agents/_parsing.py — Shared JSON extraction, validation, and context helpers.

Provides robust extraction of JSON objects from LLM output (including markdown-fenced
code blocks), Pydantic model validation with retries, and context truncation.
"""
import json
import logging
import re
from typing import Callable, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)


def extract_json_object(text: str) -> str:
    """Extract the outermost valid JSON object from text, stripping markdown fences.

    Scans every top-level brace region and returns the first one that parses as
    valid JSON. This avoids returning a brace fragment that appears in LLM prose
    (e.g. ``The answer is {30 days}.\n\n```json\n{...}\n```) or inside a string
    value, which would otherwise be handed to validation as malformed JSON.

    Args:
        text: Raw LLM output, possibly containing ```json ... ``` fences.

    Returns:
        A JSON-string candidate (outermost balanced {...} that parses), or the
        original text if no braces are found / none parse (validation then fails
        and retry logic applies).
    """
    import json

    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text.strip())

    def _balanced_end(s: str, start: int) -> int:
        """Index just past the matching closing brace for the ``{`` at ``start``."""
        depth = 0
        for i, ch in enumerate(s[start:], start=start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i + 1
        return -1

    # Try each top-level brace region; return the first that parses as JSON.
    search_from = 0
    while True:
        start = text.find("{", search_from)
        if start == -1:
            return text  # No braces found, return as-is (will fail validation)
        end = _balanced_end(text, start)
        if end == -1:
            return text  # Unbalanced braces, return as-is
        candidate = text[start:end]
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            search_from = end  # This region wasn't valid JSON; try the next one


def validate_with_retry(
    schema_cls: Type[T],
    raw_text: str,
    max_retries: int = 2,
    agent_name: str = "agent",
    get_raw: Optional[Callable[[], str]] = None,
) -> T:
    """Parse and validate JSON with retries on ValidationError/JSONDecodeError.

    Args:
        schema_cls: Pydantic model class to validate against.
        raw_text: Raw text from LLM (may contain markdown fences).
        max_retries: Maximum number of retry attempts (default 2).
        agent_name: Name of the agent for logging.
        get_raw: Optional callable that returns fresh LLM output on each retry
            attempt. When provided, retries re-invoke the LLM to obtain new text;
            when omitted (default), retries re-parse the same ``raw_text``, so a
            persistently malformed payload fails identically on every attempt.

    Returns:
        Validated Pydantic model instance.

    Raises:
        ValidationError: If validation fails after all retries.
        JSONDecodeError: If JSON parsing fails after all retries.
    """
    last_error = None
    current = raw_text

    for attempt in range(max_retries + 1):
        try:
            json_str = extract_json_object(current)
            return schema_cls.model_validate_json(json_str)
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
            if attempt < max_retries:
                if get_raw is not None:
                    current = get_raw()
                logger.warning(
                    "%s: JSON validation failed (attempt %d/%d): %s. Raw output: %s",
                    agent_name,
                    attempt + 1,
                    max_retries,
                    e,
                    raw_text[:500],
                )
            else:
                logger.warning(
                    "%s: JSON validation failed after %d retries: %s. Raw output: %s",
                    agent_name,
                    max_retries,
                    e,
                    raw_text[:500],
                )

    raise last_error


def truncate_context(context: str, max_chars: int) -> str:
    """Truncate context to max_chars, snapping back to nearest paragraph/whitespace boundary.

    Args:
        context: The context string to truncate.
        max_chars: Maximum character limit (e.g., 6000 for Groq free tier).

    Returns:
        Truncated context string. Never splits mid-word or mid-number if a boundary
        exists within the last 20% of the limit; otherwise hard-truncates.
    """
    if context is None:
        return ""
    if len(context) <= max_chars:
        return context
    # Try to snap back to nearest paragraph boundary (\n\n)
    truncated = context[:max_chars]
    para_boundary = truncated.rfind("\n\n")
    if para_boundary > max_chars * 0.8:  # Only use if we don't lose too much
        return truncated[:para_boundary]
    # Otherwise snap to nearest whitespace
    ws_boundary = truncated.rfind(" ")
    if ws_boundary > max_chars * 0.8:
        return truncated[:ws_boundary]
    # Fallback: hard truncate
    return truncated