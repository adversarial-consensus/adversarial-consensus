"""checker.py - rough answer matcher used by the pilot scripts.
Salma's checker is the official one; this file only fixes the obvious traps found in the pilot:
  - short numeric truths ('3') must match a whole token, not a substring ('iSc3', '915')
  - numbers inside identifiers ('iSc3', 'B787') are not counted as numbers
  - '(TIS)' = 'time-in-service', articles ('the') ignored, dashes / commas / quotes normalised
Known weakness: it does NOT check units or words ('in days' vs 'in flights' still passes if the numbers match).
"""
import re


def norm(s):
    s = s.lower()
    for ch in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212":  # all hyphen/dash look-alikes (gpt-oss uses U+2011)
        s = s.replace(ch, "-")
    s = s.replace("\u2019", "'")
    s = re.sub(r"(?<=\d),(?=\d)", "", s)          # strip commas inside numbers
    s = re.sub(r"\s*\(tis\)", "", s)               # drop "(TIS)" after time-in-service
    s = re.sub(r"\btis\b", "time-in-service", s)   # TIS = time-in-service
    s = re.sub(r"[^\w\s\-\.%+/]", "", s)
    s = re.sub(r"\bthe\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s):
    return {w.rstrip(".") for w in norm(s).split()}


def is_match(truth, answer):
    t, a = norm(truth), norm(answer)
    if re.fullmatch(r"[\d\.\-/]+", t):             # purely numeric truth: whole-token match only
        return t.rstrip(".") in tokens(answer)
    return t == a or t in a


def nums(s):
    return set(re.findall(r"(?<![a-z0-9])\d+(?:[-/]\d+)*", norm(s)))


def is_lenient(truth, answer):
    """All numbers/identifiers of the truth appear in the answer (can over-accept extra text)."""
    t = nums(truth)
    return t <= nums(answer) if t else is_match(truth, answer)
