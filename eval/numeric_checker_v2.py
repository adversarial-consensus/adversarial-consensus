"""eval/numeric_checker_v2.py — Évaluateur déterministe amélioré (V2).

Basé sur numeric_checker.py avec corrections ciblées :
- ID 100 : détection formulations négatives de tolérance
- ID 24 : exclusion dates Federal Register (métadonnées)
- ID 64 : équivalence "or" ≡ "whichever occurs first" pour délais alternatifs
- ID 10 : comportement strict conservé (distracteur = incorrect)
"""
import re
import unicodedata
from datetime import datetime
from typing import Any


# ============================================================
# 1. NORMALISATION
# ============================================================

def normalize_text(text: str) -> str:
    """Normalise le texte pour faciliter les comparaisons."""
    text = unicodedata.normalize("NFKC", str(text or "")).lower()

    # Corriger quelques caractères mal encodés.
    replacements = {
        "â€“": "-",
        "â€”": "-",
        "âˆ’": "-",
        "â€™": "'",
        "Ã¢â‚¬â€œ": "-",
        "Ã¢â‚¬â€": "-",
        "Ã¢â‚¬â„¢": "'",
        "–": "-",
        "—": "-",
        "−": "-",
        "’": "'",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    # 17,000 devient 17000, sans modifier les décimales.
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def compact_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalize_text(text))


# ============================================================
# 2. EXTRACTION DES DATES
# ============================================================

MONTHS = (
    r"January|February|March|April|May|June|July|August|"
    r"September|October|November|December"
)

DATE_PATTERNS = [
    re.compile(
        rf"\b(?:{MONTHS})\s+\d{{1,2}},?\s+\d{{4}}\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
]

# Pattern pour détecter les citations Federal Register : "XX FR XXXXX" ou "XX FR XXXXX, Date"
FR_DOC_PATTERN = re.compile(
    r"\b\d{1,2}\s+FR\s+\d{4,6}\b",
    re.IGNORECASE,
)


def extract_dates(text: str) -> list[str]:
    """Extrait les dates en excluant les dates de métadonnées Federal Register."""
    dates = []
    text_str = str(text or "")
    normalized = normalize_text(text_str)

    # Identifier les positions des patterns FR Doc dans le texte normalisé
    # On ne filtre que les dates qui sont DANS la citation FR (après la virgule)
    # Pas toutes les dates à proximité.
    fr_citation_ends = []
    for match in FR_DOC_PATTERN.finditer(normalized):
        # La citation FR se termine typiquement par ", Date" - on marque la fin du pattern FR
        # et on filtre seulement les dates qui suivent dans les ~50 caractères après une virgule
        fr_citation_ends.append(match.end())

    def is_fr_metadata_date(match_start: int, text_before_match: str) -> bool:
        """Vérifie si cette date fait partie d'une citation FR Doc (ex: '89 FR 73264, September 10, 2024')."""
        for fr_end in fr_citation_ends:
            # La date doit être après le pattern FR et dans les ~60 caractères
            if fr_end < match_start <= fr_end + 60:
                # Vérifier qu'il y a une virgule entre le FR pattern et la date
                # (format typique: "XX FR XXXXX, Month DD, YYYY")
                between = normalized[fr_end:match_start]
                if "," in between:
                    return True
        return False

    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(text_str):
            raw = match.group(0).replace(",", "").strip()

            # Vérifier si cette date est une métadonnée FR Doc
            match_start = match.start()
            # Regarder le texte normalisé avant la date pour voir s'il y a un FR pattern + virgule
            if is_fr_metadata_date(match_start, normalized[:match_start]):
                continue  # Ignorer cette date (métadonnée FR)

            formats = [
                "%B %d %Y",
                "%d %B %Y",
                "%Y-%m-%d",
                "%m/%d/%Y",
            ]

            for fmt in formats:
                try:
                    date = datetime.strptime(raw, fmt)
                    dates.append(date.strftime("%Y-%m-%d"))
                    break
                except ValueError:
                    continue

    return list(dict.fromkeys(dates))


def extract_dates_inclusive(text: str) -> list[str]:
    """Version qui n'exclut PAS les dates FR Doc (pour comparer vérité vs réponse)."""
    dates = []
    text_str = str(text or "")

    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(text_str):
            raw = match.group(0).replace(",", "").strip()

            formats = [
                "%B %d %Y",
                "%d %B %Y",
                "%Y-%m-%d",
                "%m/%d/%Y",
            ]

            for fmt in formats:
                try:
                    date = datetime.strptime(raw, fmt)
                    dates.append(date.strftime("%Y-%m-%d"))
                    break
                except ValueError:
                    continue

    return list(dict.fromkeys(dates))


# ============================================================
# 3. EXTRACTION DES QUANTITES ET UNITES
# ============================================================

# Les unités spécifiques doivent apparaître avant les unités génériques.
UNIT_PATTERNS = [
    (r"hours?\s+time[- ]in[- ]service|hours?\s+tis", "hours_tis"),
    (r"flight\s+hours?", "flight_hours"),
    (r"calendar\s+months?", "calendar_months"),
    (r"flight\s+cycles?", "flight_cycles"),
    (r"flights?", "flight_cycles"),  # "flights" = flight cycles
    (r"cycles?\s+since\s+new|csn", "csn"),
    (r"kilograms?|kg", "kg"),
    (r"newtons?", "newtons"),
    (r"hours?", "hours"),
    (r"months?", "months"),
    (r"days?", "days"),
    (r"cycles?", "cycles"),
    (r"percent(?:age)?|%", "percent"),
]

UNIT_REGEX = re.compile(
    r"(?<![a-z])("
    + "|".join(f"(?:{pattern})" for pattern, _ in UNIT_PATTERNS)
    + r")(?![a-z])",
    re.IGNORECASE,
)


def normalize_unit(raw: str) -> str:
    raw = raw.strip()
    for pattern, normalized in UNIT_PATTERNS:
        if re.fullmatch(pattern, raw, re.IGNORECASE):
            return normalized
    return raw.lower()


def extract_units(text: str) -> list[str]:
    """
    Extrait les unités même lorsqu'elles ne sont pas précédées d'un nombre.
    Exemple : 'hours time-in-service' -> ['hours_tis'].
    """
    normalized = normalize_text(text)
    units = []

    for match in UNIT_REGEX.finditer(normalized):
        units.append(normalize_unit(match.group(1)))

    # On conserve une seule occurrence de chaque unité.
    return list(dict.fromkeys(units))


def extract_quantities(text: str) -> list[tuple[str, str]]:
    """
    Extrait les couples (valeur, unité).
    Exemple : '17,000 CSN' -> [('17000', 'csn')].
    """
    normalized = normalize_text(text)
    quantities = []

    for match in UNIT_REGEX.finditer(normalized):
        prefix = normalized[:match.start()]
        number_match = re.search(r"(\d+(?:\.\d+)?)\s*$", prefix)

        if number_match:
            number = number_match.group(1)
            unit = normalize_unit(match.group(1))
            quantities.append((number, unit))

    return quantities


# ============================================================
# 4. EXTRACTION DES REFERENCES AD
# ============================================================

def extract_ad_references(text: str) -> list[str]:
    normalized = normalize_text(text)

    return list(dict.fromkeys(re.findall(
        r"\b(?:ad\s*)?(\d{4}-\d{2}-\d{2})\b",
        normalized,
    )))


def extract_easa_references(text: str) -> list[str]:
    normalized = normalize_text(text)

    return list(dict.fromkeys(re.findall(
        r"\beasa\s+ad\s+(\d{4}-\d{4,5}(?:r\d+)?)\b",
        normalized,
    )))


def extract_amendments(text: str) -> list[str]:
    normalized = normalize_text(text)

    return list(dict.fromkeys(re.findall(
        r"\b(?:amendment\s*)?(39-\d{4,6})\b",
        normalized,
    )))


def extract_revisions(text: str) -> list[str]:
    normalized = normalize_text(text)

    return list(dict.fromkeys(re.findall(
        r"\brev(?:ision)?\.?\s*(\d+)\b",
        normalized,
    )))


# ============================================================
# 5. EXTRACTION DES VERSIONS ET TOLERANCES
# ============================================================

def extract_software_versions(text: str) -> list[str]:
    normalized = normalize_text(text)

    return list(dict.fromkeys(re.findall(
        r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])",
        normalized,
    )))


def extract_tolerances(text: str) -> list[str]:
    """Extrait les tolérances en gérant les formulations négatives."""
    normalized = normalize_text(text)

    # 1. DÉTECTION NÉGATIVE : formulations explicites de négation de tolérance
    # Ces patterns indiquent "aucune tolérance" même si un % est mentionné
    NEGATION_PATTERNS = [
        r"\bdoes\s+not\s+allow\b.*\btolerance\b",
        r"\bdoesn't\s+allow\b.*\btolerance\b",
        r"\bdo\s+not\s+allow\b.*\btolerance\b",
        r"\bnot\s+allow\b.*\btolerance\b",
        r"\bdoes\s+not\s+permit\b.*\btolerance\b",
        r"\bdoesn't\s+permit\b.*\btolerance\b",
        r"\bdo\s+not\s+permit\b.*\btolerance\b",
        r"\bnot\s+permit\b.*\btolerance\b",
        r"\bdoes\s+not\s+authorize\b.*\btolerance\b",
        r"\bnot\s+authorize\b.*\btolerance\b",
        r"\bno\s+tolerance\b",
        r"\bzero\s+tolerance\b",
        r"\bwithout\s+tolerance\b",
    ]

    for pattern in NEGATION_PATTERNS:
        if re.search(pattern, normalized):
            return ["no_tolerance"]

    # 2. "0%" explicite = no_tolerance
    if re.search(r"(?<![\d.])0(?:\.0+)?\s*%", normalized):
        return ["no_tolerance"]

    # 3. Pourcentages positifs (seulement si pas de négation détectée)
    values = re.findall(
        r"(?<!\d)(\d+(?:\.\d+)?)\s*%",
        normalized,
    )

    return [f"{value}%" for value in values]


# ============================================================
# 6. EXTRACTION DES COMPOSANTS
# ============================================================

def extract_components(text: str) -> dict[str, list]:
    normalized = normalize_text(text)

    return {
        "numbers": re.findall(
            r"(?<![a-z0-9])\d+(?:\.\d+)?(?![a-z0-9])",
            normalized,
        ),
        "quantities": extract_quantities(text),
        "units": extract_units(text),
        "dates": extract_dates(text),
        "ad_references": extract_ad_references(text),
        "easa_references": extract_easa_references(text),
        "amendments": extract_amendments(text),
        "revisions": extract_revisions(text),
        "software_versions": extract_software_versions(text),
        "tolerances": extract_tolerances(text),
    }


# ============================================================
# 7. COMPARAISON DE LISTES
# ============================================================

def compare_lists(expected: list, predicted: list):
    """Retourne les éléments attendus manquants et les éléments en trop."""
    remaining = predicted.copy()
    missing = []

    for value in expected:
        if value in remaining:
            remaining.remove(value)
        else:
            missing.append(value)

    return missing, remaining


def has_values(data: dict) -> bool:
    return any(bool(values) for values in data.values())


# ============================================================
# 8. EVALUATION UNIT_CONFUSION
# ============================================================

def _has_two_alternative_quantities(text: str) -> bool:
    """Vérifie si le texte contient deux quantités alternatives (X or Y)."""
    normalized = normalize_text(text)
    quantities = extract_quantities(text)
    # Au moins 2 quantités + présence de "or" comme séparateur d'alternatives
    if len(quantities) >= 2 and " or " in normalized:
        return True
    return False


def evaluate_unit_confusion(truth, answer, question=""):
    expected = extract_components(truth)
    predicted = extract_components(answer)

    missing = {}
    extra = {}

    # Comparer les quantités ET leurs unités.
    missing["quantities"], extra["quantities"] = compare_lists(
        expected["quantities"],
        predicted["quantities"],
    )

    # Comparer les unités seules : TIS != flight hours.
    missing["units"], extra["units"] = compare_lists(
        expected["units"],
        predicted["units"],
    )

    # Comparer les dates.
    missing["dates"], extra["dates"] = compare_lists(
        expected["dates"],
        predicted["dates"],
    )

    # Si la vérité ne contient ni quantité ni date, comparer les nombres seuls.
    # Exemple : vérité = "1", réponse = "4".
    if not expected["quantities"] and not expected["dates"]:
        if expected["numbers"]:
            missing["numbers"], extra["numbers"] = compare_lists(
                expected["numbers"],
                predicted["numbers"],
            )

    # Vérifier les conditions temporelles importantes.
    truth_text = normalize_text(truth)
    answer_text = normalize_text(answer)

    conditions = [
        "whichever occurs first",
        "whichever occurs later",
        "after the effective date",
        "before the effective date",
    ]

    expected_conditions = [
        condition for condition in conditions if condition in truth_text
    ]
    predicted_conditions = [
        condition for condition in conditions if condition in answer_text
    ]

    # ID 64 : Équivalence "or" ≡ "whichever occurs first"
    # Si la vérité a deux quantités alternatives liées par "or"
    # et la réponse a "whichever occurs first", ne pas pénaliser
    truth_has_alternatives = _has_two_alternative_quantities(truth)
    answer_has_whichever = any(c in answer_text for c in ["whichever occurs first", "whichever occurs later"])

    if truth_has_alternatives and answer_has_whichever:
        # Filtrer "whichever occurs first/later" des deux côtés car elles
        # sont sémantiquement équivalentes au "or" de la vérité. Le filtre
        # doit s'appliquer à la vérité ET à la réponse : sinon une vérité
        # qui contient déjà "whichever occurs first" crée une différence
        # artificielle (missing condition) sur une comparaison truth-vs-itself.
        filtered_predicted = [c for c in predicted_conditions if c not in ("whichever occurs first", "whichever occurs later")]
        filtered_expected = [c for c in expected_conditions if c not in ("whichever occurs first", "whichever occurs later")]
        missing["conditions"], extra["conditions"] = compare_lists(
            filtered_expected,
            filtered_predicted,
        )
    else:
        missing["conditions"], extra["conditions"] = compare_lists(
            expected_conditions,
            predicted_conditions,
        )

    if has_values(extra):
        status = "incorrect"
    elif has_values(missing):
        status = "incomplete"
    else:
        status = "correct"

    return status, missing, extra


# ============================================================
# 9. EVALUATION SUPERSESSION
# ============================================================

def evaluate_supersession(
    truth,
    answer,
    distractor=None,
    question="",
):
    expected = extract_components(truth)
    predicted = extract_components(answer)

    # Pour la comparaison des dates :
    # - Vérité : extraction inclusive (pas de FR Doc dans la vérité)
    # - Réponse : extraction avec filtre FR (pour ignorer les dates de citation FR Doc)
    expected_dates = extract_dates_inclusive(truth)
    predicted_dates = extract_dates(answer)  # Filtre FR Doc appliqué

    missing = {}
    extra = {}

    # Dates.
    missing["dates"], extra["dates"] = compare_lists(
        expected_dates,
        predicted_dates,
    )

    # Références FAA et EASA.
    expected_refs = (
        expected["ad_references"] + expected["easa_references"]
    )
    predicted_refs = (
        predicted["ad_references"] + predicted["easa_references"]
    )

    missing["references"], extra["references"] = compare_lists(
        expected_refs,
        predicted_refs,
    )

    # Amendements.
    missing["amendments"], extra["amendments"] = compare_lists(
        expected["amendments"],
        predicted["amendments"],
    )

    # Révisions de bulletins.
    missing["revisions"], extra["revisions"] = compare_lists(
        expected["revisions"],
        predicted["revisions"],
    )

    question_text = normalize_text(question)

    # Intervalles avec unités.
    asks_interval = bool(re.search(
        r"interval|hours|cycles|inspection",
        question_text,
    ))

    if asks_interval and expected["quantities"]:
        missing["quantities"], extra["quantities"] = compare_lists(
            expected["quantities"],
            predicted["quantities"],
        )

    # Versions logicielles.
    if expected["software_versions"]:
        (
            missing["software_versions"],
            extra["software_versions"],
        ) = compare_lists(
            expected["software_versions"],
            predicted["software_versions"],
        )

    # Tolérances.
    if expected["tolerances"]:
        missing["tolerances"], extra["tolerances"] = compare_lists(
            expected["tolerances"],
            predicted["tolerances"],
        )

    # Date d'entrée en vigueur de l'AD.
    truth_text = normalize_text(truth)
    answer_text = normalize_text(answer)

    if "effective date of this ad" in truth_text:
        if "effective date of this ad" not in answer_text:
            missing["effective_date"] = ["effective date of this AD"]

    # Détection explicite des valeurs du distracteur.
    distractor_detected = False

    if distractor:
        distractor_components = extract_components(distractor)

        # Si la réponse indique "no_tolerance", ne pas flagger les quantités de pourcentage
        # qui proviennent du distracteur tolérance (ex: "+10% tolerance" -> quantité ("10", "percent"))
        answer_has_no_tolerance = "no_tolerance" in predicted["tolerances"]

        keys_to_check = [
            "dates",
            "ad_references",
            "easa_references",
            "amendments",
            "revisions",
            "software_versions",
            "tolerances",
            "quantities",
        ]

        for key in keys_to_check:
            for value in distractor_components[key]:
                if (
                    value in predicted[key]
                    and value not in expected[key]
                ):
                    # ID 100 : Ne pas détecter le distracteur s'il est explicitement nié
                    # Cas 1: distracteur est dans "tolerances" et réponse a "no_tolerance"
                    if key == "tolerances" and answer_has_no_tolerance:
                        continue
                    # Cas 2: distracteur est une quantité de pourcentage (ex: ("10", "percent"))
                    # et la réponse a "no_tolerance" -> c'est la même info, pas un distracteur
                    if key == "quantities" and answer_has_no_tolerance:
                        # Vérifier si cette quantité est un pourcentage
                        if isinstance(value, tuple) and len(value) == 2:
                            qty_value, qty_unit = value
                            if qty_unit == "percent":
                                continue
                    distractor_detected = True

    if distractor_detected or has_values(extra):
        status = "incorrect"
    elif has_values(missing):
        status = "incomplete"
    else:
        status = "correct"

    return status, missing, extra


# ============================================================
# 10. EVALUATION MULTI_MODEL
# ============================================================

def evaluate_multimodel(truth, answer, question=""):
    question_text = normalize_text(question)
    truth_text = normalize_text(truth)
    answer_text = normalize_text(answer)

    missing = {}
    extra = {}

    asks_count = bool(re.search(
        r"how many|exactly how many|number of",
        question_text,
    ))

    if asks_count:
        expected_match = re.match(r"\s*(\d+)\b", truth_text)
        predicted_match = re.match(r"\s*(\d+)\b", answer_text)

        if not expected_match or not predicted_match:
            missing["count"] = ["Nombre de modèles non identifié"]
            return "incomplete", missing, extra

        expected_count = expected_match.group(1)
        predicted_count = predicted_match.group(1)

        if expected_count != predicted_count:
            missing["count"] = [expected_count]
            extra["count"] = [predicted_count]
            return "incorrect", missing, extra

        return "correct", missing, extra

    # Questions portant sur des dates ou des plages de dates.
    expected_dates = extract_dates(truth)
    predicted_dates = extract_dates(answer)

    if expected_dates:
        missing["dates"], extra["dates"] = compare_lists(
            expected_dates,
            predicted_dates,
        )

        if has_values(extra):
            return "incorrect", missing, extra

        if has_values(missing):
            return "incomplete", missing, extra

        return "correct", missing, extra

    # Question portant sur une variante exacte.
    expected_model = compact_text(truth)
    predicted_model = compact_text(answer)

    expected_model = expected_model.replace("model", "", 1)

    if expected_model and expected_model in predicted_model:
        return "correct", missing, extra

    missing["model"] = [truth]
    return "incorrect", missing, extra


# ============================================================
# 11. FONCTION PRINCIPALE
# ============================================================

def evaluate_answer(
    truth: str,
    answer: str,
    distractor: str | None = None,
    category: str | None = None,
    question: str | None = None,
) -> dict[str, Any]:

    if not str(answer or "").strip():
        status = "incomplete"
        missing = {"answer": ["Réponse vide"]}
        extra = {}
        distractor_detected = False

    elif category == "Unit_Confusion":
        status, missing, extra = evaluate_unit_confusion(
            truth,
            answer,
            question or "",
        )

        distractor_detected = False

        if distractor:
            expected = extract_components(truth)
            predicted = extract_components(answer)
            distractor_data = extract_components(distractor)

            for key in ["quantities", "units", "numbers", "dates"]:
                for value in distractor_data[key]:
                    if (
                        value in predicted[key]
                        and value not in expected[key]
                    ):
                        distractor_detected = True

    elif category == "Supersession":
        status, missing, extra = evaluate_supersession(
            truth,
            answer,
            distractor,
            question or "",
        )

        distractor_detected = False

        if distractor:
            expected = extract_components(truth)
            predicted = extract_components(answer)
            distractor_data = extract_components(distractor)

            # Si la réponse indique "no_tolerance", ne pas flagger les quantités de pourcentage
            # qui proviennent du distracteur tolérance
            answer_has_no_tolerance = "no_tolerance" in predicted["tolerances"]

            keys_to_check = [
                "dates",
                "ad_references",
                "easa_references",
                "amendments",
                "revisions",
                "software_versions",
                "tolerances",
                "quantities",
            ]

            for key in keys_to_check:
                for value in distractor_data[key]:
                    if (
                        value in predicted[key]
                        and value not in expected[key]
                    ):
                        # ID 100 : Ne pas flagger le distracteur tolérance si réponse = no_tolerance
                        if key == "tolerances" and answer_has_no_tolerance:
                            continue
                        # Cas 2: distracteur est une quantité de pourcentage
                        if key == "quantities" and answer_has_no_tolerance:
                            if isinstance(value, tuple) and len(value) == 2:
                                qty_value, qty_unit = value
                                if qty_unit == "percent":
                                    continue
                        distractor_detected = True

    elif category == "Multi_Model":
        status, missing, extra = evaluate_multimodel(
            truth,
            answer,
            question or "",
        )
        distractor_detected = False

    else:
        status = "incomplete"
        missing = {"category": ["Catégorie inconnue ou absente"]}
        extra = {}
        distractor_detected = False

    return {
        "status": status,
        "strict": status == "correct",
        # Pour l'instant, strict et lenient utilisent la même règle.
        # Une définition distincte du lenient devra être validée par l'équipe.
        "lenient": status == "correct",
        "distractor_detected": distractor_detected,
        "missing": missing,
        "extra": extra,
    }