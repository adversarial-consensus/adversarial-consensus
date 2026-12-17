
from eval.numeric_checker import evaluate_answer


# ============================================================
# TESTS DU NUMERIC CHECKER
# ============================================================

tests = [

    # MULTI_MODEL : les chiffres des noms de modèles
    {
        "name": "ID 54 - Identifiants des moteurs",
        "truth": "3",
        "answer": "3 (BRP-Rotax Model 915 iSc2 A, 915 iSc3 A, and 916 iSc3 B)",
        "category": "Multi_Model",
        "question": "How many specific BRP-Rotax engine models are included?",
        "expected": "correct",
    },

    {
        "name": "ID 68 - Modeles Boeing",
        "truth": "4",
        "answer": "4 models: 737-700, -700C, -800, and -900ER",
        "category": "Multi_Model",
        "question": "Exactly how many specific Boeing 737 series models are subject to AD?",
        "expected": "correct",
    },

    {
        "name": "ID 87 - Modeles Trent",
        "truth": "3",
        "answer": "3 (RB211 Trent 768-60, 772-60, and 772B-60)",
        "category": "Multi_Model",
        "question": "How many Rolls-Royce Deutschland RB211 Trent engine models?",
        "expected": "correct",
    },

    # MULTI_MODEL : mauvais nombre
    {
        "name": "ID 60 - Mauvais nombre",
        "truth": "9",
        "answer": "11 airplane models",
        "category": "Multi_Model",
        "question": "Exactly how many specific Ontic airplane models?",
        "expected": "incorrect",
    },

    # MULTI_MODEL : plage de dates
    {
        "name": "ID 77 - Plage de dates correcte",
        "truth": "01/30/2009–02/14/2017",
        "answer": "01/30/2009-02/14/2017",
        "category": "Multi_Model",
        "question": "What is the specific ship date range?",
        "expected": "correct",
    },

    # MULTI_MODEL : variante exacte
    {
        "name": "ID 81 - Variante Airbus",
        "truth": "Model A300 C4-605R Variant F",
        "answer": "A300 C4–605R Variant F",
        "category": "Multi_Model",
        "question": "Which specific Airbus A300 model variant?",
        "expected": "correct",
    },

    # MULTI_MODEL : date
    {
        "name": "ID 90 - Date de fabrication",
        "truth": "February 13, 2023",
        "answer": "February 13, 2023",
        "category": "Multi_Model",
        "question": "Before what manufacture date?",
        "expected": "correct",
    },

    # UNIT_CONFUSION : information supplementaire incorrecte
    {
        "name": "ID 39 - Valeur supplementaire",
        "truth": "June 24, 2019",
        "answer": "110 hours TIS, whichever occurs first after June 24, 2019",
        "category": "Unit_Confusion",
        "question": "What deadline does AD require instead?",
        "expected": "incorrect",
    },

    # UNIT_CONFUSION : condition manquante
    {
        "name": "ID 11 - Condition manquante",
        "truth": "25 hours time-in-service or 30 days, whichever occurs first after the effective date",
        "answer": "25 hours time-in-service (TIS) or 30 days",
        "category": "Unit_Confusion",
        "question": "Within how many hours or days?",
        "expected": "incomplete",
    },

    # SUPERSESSION : tirets differents
    {
        "name": "ID 24 - Reference AD",
        "truth": "AD 2024-15-04, Amendment 39-22795",
        "answer": "AD 2024–15–04, Amendment 39–22795",
        "category": "Supersession",
        "expected": "correct",
    },
]


# ============================================================
# EXECUTION
# ============================================================

passed = 0
failed = 0

print("\n========== TESTS NUMERIC CHECKER ==========\n")

for test in tests:

    result = evaluate_answer(
        truth=test["truth"],
        answer=test["answer"],
        category=test["category"],
        question=test.get("question", ""),
    )

    actual = result["status"]
    expected = test["expected"]

    success = actual == expected

    if success:
        passed += 1
        label = "PASS"
    else:
        failed += 1
        label = "FAIL"

    print(f"[{label}] {test['name']}")
    print("Attendu :", expected)
    print("Obtenu  :", actual)

    if not success:
        print("Manquants :", result["missing"])
        print("Supplementaires :", result["extra"])

    print("-" * 55)


print("\n========== BILAN ==========")
print("Tests reussis :", passed)
print("Tests echoues :", failed)
print("Total :", len(tests))
