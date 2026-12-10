"""Step 1 — retrieval-only verification harness (no FSM/agent changes).

For each of the 39 dev rows in the gold sheet:
  1. calls retrieve(question, ad_number, k=10, max_chars=6000)
  2. checks whether the gold Source_Excerpt appears verbatim inside the
     returned context, using fsm/gate.py's normalize_text/verify_citation
     directly (normalization logic is reused, not reimplemented)
  3. For rows where the excerpt does NOT match verbatim, checks whether the
     Ground_Truth_Answer value itself appears in the retrieved context (same
     normalize_text normalization) -> answer_value_present
  4. flags rows where the ad_number lookup returned zero chunks

Writes one row per dev example to dev_retrieval_verification.csv:
  row_id, ad_number, chunks_returned, excerpt_verbatim_match,
  answer_value_present, notes

This measures whether Rihab's chunker (Markdown-table reformatting, page-header
stripping) breaks verbatim citation matching even where retrieval ranking is
correct.
"""
import csv
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# retrieve() addresses the index via the relative path "chroma_db", which the
# extracted rag_data provides at rag_data/chroma_db. Run from there (no disk
# writes to the index) and keep the repo importable for both retrieval and fsm.
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

import openpyxl  # noqa: E402
from fsm.gate import verify_citation  # noqa: E402  (reuse: normalization NOT reimplemented)
from retrieval.retrieve import retrieve  # noqa: E402

SHEET = os.path.join(REPO_ROOT, "Gold_Standard_Test_Set_FINAL_v5.6.xlsx")
OUTPUT_CSV = os.path.join(REPO_ROOT, "dev_retrieval_verification.csv")
K = 10
MAX_CHARS = 6000


def load_dev_rows():
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    dev = []
    for r in rows[1:]:
        if r[idx["ID"]] is None:
            continue
        if str(r[idx["Split"]]) != "dev":
            continue
        dev.append(
            {
                "row_id": int(r[idx["ID"]]),
                "ad_number": r[idx["AD_Number"]],
                "question": r[idx["Question"]],
                "excerpt": r[idx["Source_Excerpt"]],
                "answer": r[idx["Ground_Truth_Answer"]],
            }
        )
    dev.sort(key=lambda d: d["row_id"])
    return dev


def main():
    rows = load_dev_rows()
    print(f"Dev rows loaded: {len(rows)} (expect 39)")
    print(f"retrieve(question, ad_number, k={K}, max_chars={MAX_CHARS})")
    print("=" * 90)

    results = []
    for d in rows:
        rid, ad_number, question, excerpt, answer = (
            d["row_id"], d["ad_number"], d["question"], d["excerpt"], d["answer"],
        )
        note_parts = []
        try:
            hits = retrieve(question, ad_number, k=K, max_chars=MAX_CHARS)
        except Exception as exc:  # retrieval infrastructure failure
            results.append(
                [rid, ad_number, 0, False, False, f"RETRIEVE_ERROR: {exc}"]
            )
            print(f"ID {rid:>3} AD {ad_number}: ERROR {exc}")
            continue

        chunks_returned = len(hits)
        total_chars = sum(len(h["text"]) for h in hits)
        note_parts.append(f"total_chars={total_chars}")

        if chunks_returned == 0:
            note_parts.append("ZERO_CHUNKS_RETURNED")
            results.append(
                [rid, ad_number, 0, False, False, "; ".join(note_parts)]
            )
            print(f"ID {rid:>3} AD {ad_number}: 0 chunks")
            continue

        context = "\n".join(h["text"] for h in hits)
        match = verify_citation(excerpt, context)

        # Answer-presence check: only meaningful when the excerpt failed to match.
        answer_present = False
        if not match:
            answer_present = verify_citation(answer, context)
            note_parts.append(
                f"answer_value_present={answer_present}"
            )

        # Where it matched (if at all): per-passage, to distinguish a ranking
        # miss from an excerpt split across chunk boundaries.
        passage_rank = None
        for rank, h in enumerate(hits, 1):
            if verify_citation(excerpt, h["text"]):
                passage_rank = rank
                break
        if match:
            if passage_rank is not None:
                note_parts.append(f"verbatim_match_in_passage_rank={passage_rank}")
            else:
                note_parts.append("verbatim_match_across_passage_boundary_only")
        else:
            note_parts.append("no_verbatim_match_in_context")

        results.append(
            [rid, ad_number, chunks_returned, match, answer_present,
             "; ".join(note_parts)]
        )
        print(
            f"ID {rid:>3} AD {ad_number}: chunks={chunks_returned} "
            f"match={match} answer_present={answer_present} total_chars={total_chars}"
        )

    results.sort(key=lambda r: r[0])
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["row_id", "ad_number", "chunks_returned", "excerpt_verbatim_match",
             "answer_value_present", "notes"]
        )
        writer.writerows(results)

    n_match = sum(1 for r in results if r[3])
    n_answer = sum(1 for r in results if r[4])
    n_zero = sum(1 for r in results if r[2] == 0)
    print("=" * 90)
    print(f"Wrote {len(results)} rows to {OUTPUT_CSV}")
    print(f"excerpt_verbatim_match=True : {n_match}/{len(results)}")
    print(f"answer_value_present=True   : {n_answer}/{len(results)}")
    print(f"zero chunks returned        : {n_zero}/{len(results)}")


if __name__ == "__main__":
    main()
