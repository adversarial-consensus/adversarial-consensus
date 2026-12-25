"""eval/answer_cleaner.py — Conservative cleaning of generated answers.

This module provides functions to clean raw baseline answers while preserving
important semantic information.
The original answer is NEVER modified; a cleaned version is returned in addition
for comparative analysis.
"""
import re
from typing import Optional


def clean_generated_answer(raw: str) -> str:
    """Clean a generated answer conservatively.

    Removes passage annotations "(from Passage X)" and variants, removes
    "Not allowed"/"Not specified" passage prefixes, keeps values/dates/units/
    references, preserves multiple answers and does not keep only the first
    line, and cleans up extra spaces.
    """
    if not raw or not str(raw).strip():
        return ""

    text = str(raw).strip()

    # 1. Remove passage annotations "(from Passage X)" and variants
    # Patterns: "(from Passage 1)", "(from Passage 12)", "[Passage 3]", etc.
    text = re.sub(r'\s*\(from Passage \d+\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[Passage \d+\]', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\(source: Passage \d+\)', '', text, flags=re.IGNORECASE)

    # 2. Remove lines "Not allowed (from Passage X)" / "Not specified (from Passage X)"
    # but keep the informative content "Not allowed" / "Not specified"
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # If the line contains ONLY "Not allowed (from Passage X)" or similar,
        # keep just "Not allowed" or "Not specified"
        line = re.sub(r'^(Not allowed|Not specified)\s*\(from Passage \d+\)\.?$',
                      r'\1', line, flags=re.IGNORECASE)
        line = re.sub(r'^(Not allowed|Not specified)\s*\[Passage \d+\]\.?$',
                      r'\1', line, flags=re.IGNORECASE)
        if line:
            cleaned_lines.append(line)

    # 3. Rejoin lines with \n (preserve multi-answer structure)
    text = '\n'.join(cleaned_lines)

    # 4. Clean up extra spaces and extra line breaks
    text = re.sub(r'[ \t]+', ' ', text)  # multiple spaces/tabs -> one space
    text = re.sub(r'\n{3,}', '\n\n', text)  # 3+ line breaks -> max 2
    text = text.strip()

    return text


def extract_first_answer_line(raw: str) -> str:
    """Extract the first non-empty line of an answer (for quick inspection).

    DO NOT use for the main evaluation — inspection only.
    """
    if not raw:
        return ""
    for line in str(raw).split('\n'):
        line = line.strip()
        if line:
            # Remove passage annotation if present on this line
            line = re.sub(r'\s*\(from Passage \d+\)\.?$', '', line, flags=re.IGNORECASE)
            return line
    return ""


def has_multiple_answer_lines(raw: str) -> bool:
    """Check whether the answer contains several distinct non-empty lines."""
    if not raw:
        return False
    lines = [l.strip() for l in str(raw).split('\n') if l.strip()]
    return len(lines) > 1


if __name__ == "__main__":
    # Tests rapides
    test_cases = [
        "30 days (from Passage 1)\n12 months (from Passage 2)\nUsing the effective date of this AD (from Passage 1)",
        "25 hours time-in-service (TIS) or 30 days",
        "Not allowed (from Passage 6)\nNot specified (from Passage 5)",
        "7 models",
        "9 models: SA226-T, SA226-AT, SA226-T(B), SA226-TC, SA227-AC (C-26A), SA227-AT, SA227-BC (C-26A), SA227-PC, and SA227-TT (300)",
        "",
        "  \n  \n",
        "Single answer (from Passage 3)",
    ]

    print("=" * 60)
    print("TESTS answer_cleaner.py")
    print("=" * 60)
    for i, tc in enumerate(test_cases, 1):
        cleaned = clean_generated_answer(tc)
        first = extract_first_answer_line(tc)
        multi = has_multiple_answer_lines(tc)
        print(f"\n--- Test {i} ---")
        print(f"RAW:      {repr(tc[:80])}")
        print(f"CLEANED:  {repr(cleaned[:80])}")
        print(f"FIRST:    {repr(first)}")
        print(f"MULTI:    {multi}")