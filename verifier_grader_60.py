
from pathlib import Path
import pandas as pd

from eval.numeric_checker_v2 import evaluate_answer



EXCEL_FILE = Path("Gold_Standard_Test_Set_FINAL_v5.6.xlsx")
SHEET_NAME = "Questions"
OUTPUT_DIR = Path("results")
OUTPUT_FILE = OUTPUT_DIR / "validation_grader_60.csv"

REQUIRED_COLUMNS = [
    "ID",
    "Trap_Category",
    "Question",
    "Ground_Truth_Answer",
    "Distractor",
    "Split",
]


def get_status(result):
    """Retrieve the status returned by the Numeric Checker."""
    if isinstance(result, dict):
        return str(result.get("status", "unknown")).lower()
    return "unknown"


def main():
    # Verify the Excel file
    if not EXCEL_FILE.exists():
        raise FileNotFoundError(
            f"Fichier Excel introuvable : {EXCEL_FILE}"
        )

    # Load the data
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET_NAME)

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Colonnes manquantes dans Excel : {missing}"
        )

    if len(df) != 60:
        raise ValueError(
            f"Le dataset doit contenir 60 lignes, trouvé : {len(df)}"
        )

    results = []

    # Test the 60 questions
    for _, row in df.iterrows():

        question_id = row["ID"]
        category = str(row["Trap_Category"]).strip()
        question = str(row["Question"]).strip()

        truth = str(row["Ground_Truth_Answer"]).strip()

        # Verify the correct response
        truth_result = evaluate_answer(
            truth,
            truth,
            category=category,
            question=question,
        )

        truth_status = get_status(truth_result)

        # Verify the distractor
        raw_distractor = row["Distractor"]

        if pd.isna(raw_distractor) or not str(raw_distractor).strip():
            distractor = ""
            distractor_status = "not_available"
            distractor_pass = None
        else:
            distractor = str(raw_distractor).strip()

            distractor_result = evaluate_answer(
                truth,
                distractor,
                distractor=distractor,
                category=category,
                question=question,
            )

            distractor_status = get_status(distractor_result)

            # A distractor is rejected if its status is not "correct".
            distractor_pass = distractor_status != "correct"

        results.append({
            "ID": question_id,
            "Category": category,
            "Split": row["Split"],
            "Ground_Truth": truth,
            "Ground_Truth_Status": truth_status,
            "Ground_Truth_PASS": truth_status == "correct",
            "Distractor": distractor,
            "Distractor_Status": distractor_status,
            "Distractor_PASS": distractor_pass,
        })

    # Create the results directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save the CSV
    results_df = pd.DataFrame(results)
    results_df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

            
    total = len(results_df)

    truth_pass = int(results_df["Ground_Truth_PASS"].sum())

    available = results_df[
        results_df["Distractor_Status"] != "not_available"
    ]

    rejected = int(available["Distractor_PASS"].sum())
    accepted = len(available) - rejected

    print("\n========== VALIDATION NUMERIC GRADER ==========")
    print(f"Nombre de questions       : {total}")
    print(f"Ground Truth correctes    : {truth_pass}/{total}")
    print(f"Ground Truth incorrectes  : {total - truth_pass}/{total}")
    print(f"Distracteurs disponibles  : {len(available)}")
    print(f"Distracteurs rejetés      : {rejected}/{len(available)}")
    print(f"Distracteurs acceptés     : {accepted}/{len(available)}")

            
    print("\n========== RESULTATS PAR CATEGORIE ==========")

    for category, group in results_df.groupby("Category"):
        category_available = group[
            group["Distractor_Status"] != "not_available"
        ]

        category_rejected = int(
            category_available["Distractor_PASS"].sum()
        )

        print(f"\n{category}")
        print(
            f"  Ground Truth : "
            f"{int(group['Ground_Truth_PASS'].sum())}/{len(group)}"
        )
        print(
            f"  Distracteurs rejetés : "
            f"{category_rejected}/{len(category_available)}"
        )

            
    false_accepts = results_df[
        (results_df["Distractor_Status"] == "correct")
    ]

    print("\n========== DISTRACTEURS ACCEPTES ==========")

    if false_accepts.empty:
        print("Aucun distracteur accepté.")
    else:
        print(
            false_accepts[
                ["ID", "Category", "Distractor", "Distractor_Status"]
            ].to_string(index=False)
        )

    print("\nCSV généré :", OUTPUT_FILE.resolve())
    print("============================================")


if __name__ == "__main__":
    main()
