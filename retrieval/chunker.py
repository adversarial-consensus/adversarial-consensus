"""chunker.py : découpe un texte d'AD (Federal Register markdown) en passages."""
import hashlib
import re

DASHES = str.maketrans({"–": "-", "—": "-", "‐": "-", "‑": "-"})
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})

# Lignes parasites répétées à chaque page du Federal Register
NOISE_PATTERNS = [
    r"^\s*VerDate .*$",
    r"^\s*Jkt \d+.*$",
    r"^\s*PO \d{5} .*$",
    r"^\s*Frm \d+.*$",
    r"^\s*Fmt \d+.*$",
    r"^\s*Sfmt \d+.*$",
    r"^\s*E:\\FR\\FM\\.*$",
    r"^\s*(Federal Register\s*/\s*Vol\..*)$",
    r"^\s*\d{5}\s+Federal Register\s*/.*$",
    r"^\s*.*\s*/\s*(Rules and Regulations|Proposed Rules)\s*\d*\s*$",
    r"^\s*(Rules and Regulations|Proposed Rules)\s*$",
    r"^\s*\d{5,6}\s*$",
    r"^\s*BILLING CODE .*$",
    r"^\s*[a-z]{3}\d+\s*with\s+.*$",
]
NOISE_RE = [re.compile(p, re.I) for p in NOISE_PATTERNS]

# FR Doc marker avec tiret unicode ou ascii
FR_DOC_END = re.compile(r"\[FR Doc\.?\s*([0-9]{4}[–-][0-9]{4,5})[^\]]*\]", re.I)
AD_NUM = re.compile(r"\bAD\s+(\d{4}-\d{2}-\d{2})\b|Airworthiness Directive \(AD\)\s+(\d{4}-\d{2}-\d{2})", re.I)
# Paragraphes (a), (b), (c)... ou (1), (2)... au début de ligne
PARA_SPLIT = re.compile(r"\n(?=\([a-z0-9]\)\s)")
# Section headers: only AD body subsections (### **...**) and lettered paragraphs with titles like "(a) Title"
# Skip document-level headers (## DEPARTMENT..., ## 14 CFR Part 39, etc.)
SECTION_HEADER = re.compile(
    r"^(?:###\s*\*\*.+\*\*|\([a-z]\)\s+.+)$",
    re.M
)
MAX_WORDS = 300
# If True, prepend "[section_title]\n" to each chunk. Disabled by default.
ADD_SECTION_TITLES = False

# Override ad_number for specific FR Docs where auto-detection picks wrong AD
AD_NUMBER_OVERRIDES = {
    "2026-15455": "2026-15-14",  # File contains multiple ADs; sheet expects 2026-15-14
}

# FR Docs where trailing ADs share the same FR Doc number (no separate marker)
# extract_target_fr_doc will extend to end of file for these
EXTEND_TO_END = {"2026-15455"}


def norm(text: str) -> str:
    return text.translate(DASHES).translate(QUOTES)


def clean_noise(text: str) -> str:
    lines = [ln for ln in text.splitlines() if not any(r.match(ln) for r in NOISE_RE)]
    out = "\n".join(lines)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", out))


def extract_target_fr_doc(text: str, target_fr_doc: str, extend_to_end: bool = None) -> str:
    """Extrait uniquement le document cible (de son début à son marqueur [FR Doc. ...]).

    If extend_to_end is None (default), uses EXTEND_TO_END set for known FR Docs.
    If extend_to_end=True and target is the last unique FR Doc, extracts to end of file
    (for cases where multiple ADs share the same FR Doc number without individual markers).
    """
    # Default: extend for known FR Docs in EXTEND_TO_END
    if extend_to_end is None:
        extend_to_end = target_fr_doc in EXTEND_TO_END

    # Trouve TOUS les marqueurs FR Doc
    fr_doc_pattern = re.compile(r"\[FR Doc\.?\s*([0-9]{4}[–-][0-9]{4,5})[^\]]*\]", re.I)
    matches = list(fr_doc_pattern.finditer(text))

    if not matches:
        return text

    # Get unique FR Doc numbers in order of appearance
    unique_fr_docs = []
    unique_indices = []
    seen = set()
    for i, match in enumerate(matches):
        found_fr_doc = match.group(1).replace("–", "-")
        if found_fr_doc not in seen:
            seen.add(found_fr_doc)
            unique_fr_docs.append(found_fr_doc)
            unique_indices.append(i)

    # Find target in unique FR Docs
    if target_fr_doc not in unique_fr_docs:
        return text  # Target FR Doc not found

    target_unique_idx = unique_fr_docs.index(target_fr_doc)

    # Start = after the previous UNIQUE FR Doc marker (or start of text if first)
    if target_unique_idx == 0:
        start = 0
    else:
        prev_match_idx = unique_indices[target_unique_idx - 1]
        prev_end = matches[prev_match_idx].end()
        line_end = text.find("\n", prev_end)
        start = line_end + 1 if line_end != -1 else prev_end

    # End: default to target FR Doc marker
    target_match_idx = unique_indices[target_unique_idx]
    end = matches[target_match_idx].end()
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    end = line_end

    # EXCEPTION: if extend_to_end and target is the last unique FR Doc, go to end of file
    if extend_to_end and target_unique_idx == len(unique_fr_docs) - 1:
        end = len(text)

    return text[start:end].strip()


def doc_metadata(fr_doc: str, text: str) -> dict:
    t = norm(text)
    # Strip markdown formatting (* and #) before searching for ACTION:
    t_clean = re.sub(r"[\*#]+", "", t)
    # Détection NPRM vs RULE : regarde la phrase après ACTION: dans les 4000 premiers caractères
    action_sentence = ""
    for line in t_clean[:4000].splitlines():
        line_stripped = line.strip()
        if "ACTION:" in line_stripped.upper():
            # Prend la phrase complète après ACTION:
            idx = line_stripped.upper().find("ACTION:")
            action_sentence = line_stripped[idx + len("ACTION:"):].strip()
            break
    action_upper = action_sentence.upper()
    if "NOTICE OF PROPOSED RULEMAKING" in action_upper or "NPRM" in action_upper:
        doc_type = "NPRM"
    else:
        doc_type = "RULE"
    ad = None
    if doc_type == "RULE":
        # En-tête officiel : "Amendment 39-xxxxx; AD 2026-22-03"
        m = re.search(r"Amendment\s+39-\d+;\s*AD\s+(\d{4}-\d{2}-\d{2})", t[:3000], re.I)
        if not m:
            m = re.search(r"\bAD\s+(\d{4}-\d{2}-\d{2})\b", t[:3000])
        ad = m.group(1) if m else None
    else:
        # NPRM: ad_number = "FR Doc <fr_doc>"
        ad = f"FR Doc {fr_doc}"
    models = re.findall(r"Model[s]?\s+([A-Z0-9][\w\-/, ]{2,60}?)(?:\s+(?:airplanes|helicopters|engines)|,\s+certificated)", t[:6000])
    # Apply override if exists
    if fr_doc in AD_NUMBER_OVERRIDES:
        ad = AD_NUMBER_OVERRIDES[fr_doc]
    return {
        "fr_doc": fr_doc,
        "ad_number": ad or f"FR Doc {fr_doc}",
        "doc_type": doc_type,
        "models": "; ".join(dict.fromkeys(m.strip() for m in models))[:300],
    }


def _split_long(par: str):
    """Découpe un paragraphe trop long par phrases, sans couper en plein milieu d'une liste."""
    # Préserve les tableaux markdown (lignes avec |)
    lines = par.split("\n")
    chunks, cur = [], []
    cur_words = 0
    in_table = False

    for line in lines:
        is_table_line = "|" in line and not line.strip().startswith("#")
        words = len(line.split())

        if is_table_line:
            in_table = True
        elif in_table and not is_table_line and not line.strip():
            in_table = False

        if cur_words + words > MAX_WORDS and cur and not in_table:
            chunks.append("\n".join(cur))
            # Chevauchement d'une phrase/ligne
            cur = cur[-1:] if len(cur) > 1 else []
            cur_words = sum(len(l.split()) for l in cur)
        cur.append(line)
        cur_words += words

    if cur:
        chunks.append("\n".join(cur))
    return chunks


def _extract_sections(text: str):
    """Return list of (line_idx, section_title) for all section headers in text."""
    lines = text.split("\n")
    sections = []
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if SECTION_HEADER.match(line_stripped):
            # Clean up the title
            title = line_stripped.lstrip("# ").strip()
            # Remove markdown bold/italic markers
            title = re.sub(r"[\*#]+", "", title).strip()
            if title:
                sections.append((i, title))
    return sections


def _get_current_section(line_idx: int, sections: list) -> str:
    """Get the most recent section title at or before line_idx."""
    current = ""
    for sec_idx, title in sections:
        if sec_idx <= line_idx:
            current = title
        else:
            break
    return current


def chunk_text(text: str):
    text = FR_DOC_END.sub("", clean_noise(norm(text)))
    lines = text.split("\n")

    # Pre-extract all section headers
    sections = _extract_sections(text)

    out = []
    for par in PARA_SPLIT.split(text):
        par = par.strip()
        if not par:
            continue

        # Find the line index of this paragraph's first line in original text
        first_line = par.split("\n")[0].strip()
        line_idx = 0
        for i, l in enumerate(lines):
            if l.strip() == first_line:
                line_idx = i
                break

        # Get current section title
        section_title = _get_current_section(line_idx, sections)

        if len(par.split()) <= MAX_WORDS:
            if ADD_SECTION_TITLES and section_title:
                out.append(f"[{section_title}]\n{par}")
            else:
                out.append(par)
        else:
            for sub_chunk in _split_long(par):
                if ADD_SECTION_TITLES and section_title:
                    out.append(f"[{section_title}]\n{sub_chunk}")
                else:
                    out.append(sub_chunk)
    return out


def chunk_id(fr_doc: str, text: str) -> str:
    h = hashlib.sha1(re.sub(r"\s+", " ", text).encode()).hexdigest()[:12]
    return f"{fr_doc}-{h}"