"""eval/answer_cleaner.py — Nettoyage conservateur des réponses générées.

Ce module fournit des fonctions pour nettoyer les réponses brutes du baseline
tout en conservant l'information sémantique importante.
La réponse originale n'est JAMAIS modifiée ; une version nettoyée est retournée
en complément pour analyse comparative.
"""
import re
from typing import Optional


def clean_generated_answer(raw: str) -> str:
    """Nettoie une réponse générée de manière conservatrice.

    Règles :
    - Retire les annotations de passage "(from Passage X)" et variantes
    - Retire les préfixes "Not allowed (from Passage X)" / "Not specified (from Passage X)"
    - Conserve les valeurs, dates, unités, références importantes
    - Ne supprime PAS les réponses multiples (lignes séparées par \n)
    - Ne garde PAS automatiquement seulement la première ligne
    - Nettoie les espaces superflus

    Args:
        raw: Réponse brute telle que générée par le modèle.

    Returns:
        Réponse nettoyée, ou chaîne vide si l'entrée est vide/None.
    """
    if not raw or not str(raw).strip():
        return ""

    text = str(raw).strip()

    # 1. Retirer les annotations "(from Passage X)" et variantes
    # Patterns : "(from Passage 1)", "(from Passage 12)", "[Passage 3]", etc.
    text = re.sub(r'\s*\(from Passage \d+\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[Passage \d+\]', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\(source: Passage \d+\)', '', text, flags=re.IGNORECASE)

    # 2. Retirer les lignes "Not allowed (from Passage X)" / "Not specified (from Passage X)"
    # mais conserver le contenu informatif "Not allowed" / "Not specified"
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Si la ligne ne contient QUE "Not allowed (from Passage X)" ou similaire,
        # on garde juste "Not allowed" ou "Not specified"
        line = re.sub(r'^(Not allowed|Not specified)\s*\(from Passage \d+\)\.?$',
                      r'\1', line, flags=re.IGNORECASE)
        line = re.sub(r'^(Not allowed|Not specified)\s*\[Passage \d+\]\.?$',
                      r'\1', line, flags=re.IGNORECASE)
        if line:
            cleaned_lines.append(line)

    # 3. Rejoindre les lignes avec \n (conserver structure multi-réponses)
    text = '\n'.join(cleaned_lines)

    # 4. Nettoyer espaces multiples et retours ligne superflus
    text = re.sub(r'[ \t]+', ' ', text)  # espaces/tabs multiples -> un espace
    text = re.sub(r'\n{3,}', '\n\n', text)  # 3+ sauts ligne -> 2 max
    text = text.strip()

    return text


def extract_first_answer_line(raw: str) -> str:
    """Extrait la première ligne non-vide d'une réponse (pour analyse rapide).

    NE PAS utiliser pour l'évaluation principale — seulement pour inspection.
    """
    if not raw:
        return ""
    for line in str(raw).split('\n'):
        line = line.strip()
        if line:
            # Retirer annotation de passage si présente sur cette ligne
            line = re.sub(r'\s*\(from Passage \d+\)\.?$', '', line, flags=re.IGNORECASE)
            return line
    return ""


def has_multiple_answer_lines(raw: str) -> bool:
    """Vérifie si la réponse contient plusieurs lignes non-vides distinctes."""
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