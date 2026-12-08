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


def extract_dates(text: str) -> list[str]:
    dates = []

    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(str(text or "")):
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
    normalized = normalize_text(text)

    # Dans ce projet, "No tolerance", "Zero tolerance" et "0%"
    # représentent la même information.
    if (
        re.search(r"\bno\s+tolerance\b|\bzero\s+tolerance\b", normalized)
        or re.search(r"(?<![\d.])0(?:\.0+)?\s*%", normalized)
    ):
        return ["no_tolerance"]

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

    missing = {}
    extra = {}

    # Dates.
    missing["dates"], extra["dates"] = compare_lists(
        expected["dates"],
        predicted["dates"],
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
