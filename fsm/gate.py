"""fsm/gate.py — Pure-Python deterministic verification layer (zero LLM calls).

Provides Unicode/dash/whitespace normalization and citation verification
against retrieved context. No external dependencies beyond stdlib.
"""
import re
from schemas.outputs import ProsecutorOutput


# Unicode normalization mapping
_UNICODE_REPLACEMENTS = {
    "–": "-",   # en-dash
    "—": "-",   # em-dash
    "−": "-",   # U+2212 minus sign
    "‑": "-",   # U+2011 non-breaking hyphen
    "‘": "'",   # left single quote
    "’": "'",   # right single quote
    "“": '"',   # left double quote
    "”": '"',   # right double quote
    " ": " ",  # non-breaking space
}


def normalize_text(text: str) -> str:
    """Collapse whitespace, normalize Unicode dashes/quotes to ASCII.

    Doubled single-quote artifacts ('' -> ") are also collapsed so that
    chunker-emitted ''...'' spans match sheet-emitted "..." spans in a
    verbatim substring test.

    Args:
        text: Input string (may contain newlines, multi-spaces, Unicode punctuation).

    Returns:
        Normalized string with single spaces, ASCII dashes/quotes, no leading/trailing whitespace.
    """
    if text is None:
        return ""
    # Replace Unicode punctuation with ASCII equivalents
    for unicode_char, ascii_char in _UNICODE_REPLACEMENTS.items():
        text = text.replace(unicode_char, ascii_char)
    # Collapse doubled single-quote artifacts ('' -> "): the chunker emits
    # ''...'' around quoted spans while the sheet uses "...", so a verbatim
    # check must treat them as equivalent before the substring test.
    text = text.replace("''", '"')
    # Rejoin PDF line-break hyphenation: "time-in-\nservice" -> "time-in-service"
    text = re.sub(r"-\s+", "-", text)
    # Collapse any whitespace sequence (including newlines, tabs) to single space
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def verify_citation(cited_text: str | None, context: str) -> bool:
    """Check if cited_text appears verbatim in context after normalization.

    Args:
        cited_text: The citation string to verify (may be None or empty).
        context: Full context string to search within.

    Returns:
        True if cited_text is non-empty and its normalized form is a substring
        of the normalized context; False otherwise.
    """
    if not cited_text or not cited_text.strip():
        return False
    norm_cited = normalize_text(cited_text)
    norm_context = normalize_text(context)
    # A 1-character citation (e.g. "1" or "a") is an almost-always-true
    # substring and produces trivial false positives; require real substance.
    if len(norm_cited) < 2:
        return False
    return norm_cited in norm_context


def verify_prosecutor_citation(
    prosecutor_out: ProsecutorOutput, context: str
) -> tuple[ProsecutorOutput, bool]:
    """Verify Prosecutor's cited_text appears verbatim in context after normalization.

    Args:
        prosecutor_out: ProsecutorOutput with objection, cited_text, reason fields.
        context: Full retrieved context string to search within.

    Returns:
        Tuple of (updated_prosecutor_out, citation_verified).
        - If no objection: returns original + True.
        - If objection with verified citation: returns original + True.
        - If objection with unverified/missing citation: returns copy with
          objection=False, reason prefixed with GATE_OVERRIDDEN, and citation_verified=False.
    """
    # No objection → pass through unchanged
    if not prosecutor_out.objection:
        return prosecutor_out, True

    cited_text = prosecutor_out.cited_text
    citation_verified = verify_citation(cited_text, context)

    if citation_verified:
        return prosecutor_out, True

    # Citation not found → override objection
    updated = prosecutor_out.model_copy(
        update={
            "objection": False,
            "reason": f"[GATE_OVERRIDDEN: cited_text not found verbatim in context] {prosecutor_out.reason}",
        }
    )
    return updated, False