
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

# Ajouter la racine du projet au chemin Python
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from retrieval import retrieve as retrieval_module

retrieve = retrieval_module.retrieve
retrieval_module.DB_DIR = str(ROOT / "retrieval" / "chroma_db")
from models.llm_clients import single_pass


DATASET = ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
OUTPUT = ROOT / "results" / "baseline_single_pass_dev39.csv"


def build_context(passages):
    """Construire le contexte à partir des passages récupérés."""
    parts = []

    for i, passage in enumerate(passages, start=1):
        parts.append(
            f"[Passage {i} | Score: {passage.get('score', 0):.3f}]\n"
            f"{passage.get('text', '')}"
        )

    return "\n\n".join(parts)


def run_baseline(limit=None, output_path=OUTPUT):
    print("=" * 60)
    print("BASELINE SINGLE-PASS RAG - MISTRAL 7B")
    print("=" * 60)

    # Charger uniquement les questions DEV
    df = pd.read_excel(DATASET, sheet_name="Questions")
    dev_df = df[df["Split"].astype(str).str.lower() == "dev"].copy()

    if limit is not None:
        dev_df = dev_df.head(limit)

    print(f"Questions à traiter : {len(dev_df)}")
    print("Modèle : Mistral 7B")
    print("Mode : Single-Pass RAG (sans débat)")
    print()

    results = []

    for index, (_, row) in enumerate(dev_df.iterrows(), start=1):
        question_id = row["ID"]
        question = str(row["Question"])
        ad_number = str(row["AD_Number"])

        print(f"[{index}/{len(dev_df)}] Question ID : {question_id}")

        retrieval_seconds = 0.0
        generation_seconds = 0.0
        passages = []
        context = ""
        answer = ""
        error = ""

        total_start = time.perf_counter()

        # 1. Récupération RAG
        try:
            retrieval_start = time.perf_counter()

            passages = retrieve(
                question=question,
                ad_number=ad_number,
                k=10,
                max_chars=6000
            )

            retrieval_seconds = time.perf_counter() - retrieval_start
            context = build_context(passages)

            print(f"   Passages récupérés : {len(passages)}")

        except Exception as exc:
            error = f"Retrieval error: {exc}"
            print(f"   ERREUR RAG : {exc}")

        # 2. Génération avec Mistral
        try:
            answer, generation_seconds = single_pass(question, context)

            print(f"   Temps génération : {generation_seconds:.2f} s")
            print(f"   Réponse : {str(answer)[:150]}")

        except Exception as exc:
            error = (error + " | " if error else "") + f"Generation error: {exc}"
            print(f"   ERREUR génération : {exc}")

        total_seconds = time.perf_counter() - total_start

        # 3. Enregistrer le résultat
        results.append({
            "ID": question_id,
            "AD_Number": ad_number,
            "Trap_Category": row["Trap_Category"],
            "Question": question,
            "Ground_Truth_Answer": row["Ground_Truth_Answer"],
            "Retrieved_Passages": len(passages),
            "Context_Characters": len(context),
            "Context": context,
            "Generated_Answer": answer,
            "Retrieval_Time_s": round(retrieval_seconds, 3),
            "Generation_Time_s": round(generation_seconds, 3),
            "Total_Time_s": round(total_seconds, 3),
            "Error": error
        })

        print()

    # 4. Export CSV
    output_path = Path(output_path)
    if not output_path.is_absolute():
        output_path = ROOT / output_path

    output_path.parent.mkdir(parents=True, exist_ok=True)

    results_df = pd.DataFrame(results)
    results_df.to_csv(output_path, index=False, encoding="utf-8-sig")

    print("=" * 60)
    print("BASELINE TERMINÉ")
    print(f"Questions traitées : {len(results)}")
    print(f"Résultats enregistrés : {output_path}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Nombre maximal de questions à traiter"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(OUTPUT),
        help="Chemin du fichier CSV de sortie"
    )

    args = parser.parse_args()

    run_baseline(
        limit=args.limit,
        output_path=args.output
    )
