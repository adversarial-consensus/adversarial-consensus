"""Minimal end-to-end smoke test of retrieval.retrieve() against the local rag_data.

- Imports retrieve() from retrieval/retrieve.py (on branch main / agents/debate-loop).
- Runs with CWD = rag_data/ so the relative DB_DIR "chroma_db" resolves to the
  extracted index at rag_data/chroma_db (no disk changes: we never write to it).
- Takes ONE known AD number from the gold sheet (Questions tab, a dev row)
  and calls retrieve(question, ad_number, k=10, max_chars=6000) once.
"""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# retrieve() addresses the index via the relative path "chroma_db", so run from
# rag_data/ where the extracted index actually lives. Repo root stays importable.
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

import openpyxl  # noqa: E402  (only to source the AD number/question from the gold sheet)
from retrieval.retrieve import retrieve  # noqa: E402

SHEET = os.path.join(REPO_ROOT, "Gold_Standard_Test_Set_FINAL_v5.6.xlsx")


def pick_dev_row():
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    for r in rows[1:]:
        if r[idx["ID"]] is None:
            continue
        if str(r[idx["Split"]]) == "dev" and not str(r[idx["AD_Number"]]).startswith("FR Doc"):
            return r[idx["AD_Number"]], r[idx["Question"]], r[idx["Source_Excerpt"]]
    raise SystemExit("No dev row with a plain AD_Number found")


def main():
    ad_number, question, excerpt = pick_dev_row()
    print(f"AD number (from sheet): {ad_number!r}")
    print(f"Question (from sheet):  {question!r}")
    print(f"Gold excerpt head:      {excerpt[:100]!r}")
    print(f"CWD: {os.getcwd()}")
    print("Index dir: chroma_db (relative to CWD)")
    print("-" * 70)

    hits = retrieve(question, ad_number, k=10, max_chars=6000)
    total = sum(len(h["text"]) for h in hits)
    print(f"chunks_returned: {len(hits)}")
    print(f"total_chars:     {total} (budget 6000)")
    print("-" * 70)
    for i, h in enumerate(hits, 1):
        print(f"[{i}] score={h['score']:.4f} ad_number={h['ad_number']!r} "
              f"doc_type={h['doc_type']!r} fr_doc={h.get('fr_doc')!r} len={len(h['text'])}")
        print(f"    {h['text'][:220].replace(chr(10), ' | ')}")
        print()


if __name__ == "__main__":
    main()
