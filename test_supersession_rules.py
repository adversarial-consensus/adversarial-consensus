
from eval.numeric_checker import evaluate_answer

tests = [
    {
        "name": "ID 12 - Mauvaise revision",
        "truth": "Tecnam Service Bulletin SB 969-CS-Ed. 3 Rev. 0, dated January 27, 2026",
        "answer": "Tecnam Service Bulletin SB 969-CS-Ed. 3 Rev. 1, dated April 3, 2026",
        "question": "Which earlier Tecnam service bulletin revision?",
        "expected": "incorrect",
    },
    {
        "name": "ID 70 - Mauvais intervalle",
        "truth": "17,700 hours TIS; 14,900 hours TIS",
        "answer": "15,000 hours TIS",
        "question": "What is the revised inspection interval?",
        "expected": "incorrect",
    },
    {
        "name": "ID 71 - Mauvaise version logicielle",
        "truth": "2.12.1",
        "answer": "2.11.1",
        "question": "What EEC software version is required?",
        "expected": "incorrect",
    },
    {
        "name": "ID 72 - Mauvaise reference EASA",
        "truth": "EASA AD 2023-0059",
        "answer": "EASA AD 2025-0124",
        "question": "Which EASA AD is terminated?",
        "expected": "incorrect",
    },
    {
        "name": "ID 100 - Mauvaise tolerance",
        "truth": "No tolerance",
        "answer": "+10% tolerance",
        "question": "What tolerance does this AD allow?",
        "expected": "incorrect",
    },
]

passed = 0
failed = 0

print("\n========== TESTS SUPERSESSION ==========\n")

for test in tests:

    result = evaluate_answer(
        truth=test["truth"],
        answer=test["answer"],
        category="Supersession",
        question=test["question"],
    )

    actual = result["status"]
    expected = test["expected"]

    if actual == expected:
        passed += 1
        label = "PASS"
    else:
        failed += 1
        label = "FAIL"

    print(f"[{label}] {test['name']}")
    print("Attendu :", expected)
    print("Obtenu :", actual)

    if actual != expected:
        print("Manquants :", result["missing"])
        print("Supplementaires :", result["extra"])

    print("-" * 60)

print("\n========== BILAN ==========")
print("Reussis :", passed)
print("Echoues :", failed)
print("Total :", len(tests))
