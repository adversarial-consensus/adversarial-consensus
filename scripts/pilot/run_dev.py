"""scripts/pilot/run_dev.py - pilot run on DEV rows: single-pass vs debate (Generator revises) vs debate + Judge.

Run from the repo root:
    python -m scripts.pilot.run_dev Gold_Standard_Test_Set_FINAL_v5.6.xlsx 10
    python -m scripts.pilot.run_dev Gold_Standard_Test_Set_FINAL_v5.6.xlsx 39 judge judge-all big
Flags after the row count: sanity | judge | judge-all | scratch | big
  judge      run the Groq Judge when the Prosecutor disagrees (needs GROQ_API_KEY)
  judge-all  Judge on EVERY row (measures the 'Prosecutor silent' failure)
  scratch    the Judge derives the answer from the context first, ignoring the others
  big        baseline: the big model answering alone (no debate)
  sanity     test the Prosecutor on wrong answers (the Distractor)

The sheet can be the .xlsx or an exported CSV. Context = Source_Excerpt (oracle context, NO retrieval yet):
this measures the models, not the retriever. Test rows are never run here.
Results go to results/dev_results.csv (the results/ folder is git-ignored).
"""
import csv
import io
import os
import sys

from models.llm_clients import big_single_pass, generate, judge, prosecute, single_pass
from scripts.pilot.checker import is_lenient, is_match


def read_rows(path):
    """Read the exported sheet. Handles: a real Excel file (even if named .csv), CSV in UTF-8 / Windows
    code pages, and ';' or tab separators (Excel in French/Arabic locales)."""
    raw = open(path, "rb").read()
    if raw[:2] == b"PK":  # .xlsx is a zip file, whatever the extension says
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)  # BytesIO: ignores the file extension
        names = [n for n in ("Gold_Standard_Test_Set", "Questions") if n in wb.sheetnames]
        ws = wb[names[0]] if names else wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(it)]

        def cell(v):
            if v is None:
                return ""
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            return str(v)

        return [{header[i]: cell(v) for i, v in enumerate(row) if i < len(header)} for row in it]
    text = None
    for enc in ("utf-8-sig", "cp1252", "cp1256", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        delim = csv.Sniffer().sniff(text[:3000], delimiters=",;\t").delimiter
    except csv.Error:
        delim = ","
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delim))


def load_dev(path):
    rows = read_rows(path)
    if not rows or "Split" not in rows[0]:
        raise SystemExit(f"Column 'Split' not found. Columns read: {list(rows[0].keys()) if rows else 'none'}")
    return [r for r in rows if r.get("Split", "").strip().lower() == "dev"
            and r.get("Question") and r.get("Source_Excerpt") and r.get("Ground_Truth_Answer")]


def sanity(rows):
    """Does the Prosecutor catch a wrong answer? Uses the Distractor as the wrong answer."""
    print("\n--- Prosecutor sanity test (wrong answers) ---")
    caught = total = 0
    for r in rows:
        wrong = (r.get("Distractor") or "").strip()
        if not wrong or wrong.lower() == "none" or is_match(r["Ground_Truth_Answer"], wrong):
            continue
        v, _ = prosecute(r["Question"], r["Source_Excerpt"], wrong)
        total += 1
        caught += v["verdict"] == "DISAGREE"
        print(f"ID {r['ID']}: wrong='{wrong}' -> {v['verdict']}")
    if total:
        print(f"Caught {caught}/{total} wrong answers")


def main():
    path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    flags = sys.argv[3:]
    use_judge = "judge" in flags
    use_big = "big" in flags
    judge_all = "judge-all" in flags
    no_prosec = "no-prosec" in flags
    scratch = "scratch" in flags
    rows = load_dev(path)[:n]
    print(f"Running {len(rows)} DEV rows{' with Judge' if use_judge else ''}{' on every row' if use_judge and judge_all else ''}{' (scratch prompt)' if use_judge and scratch else ''}\n")

    names = ["single", "revise"] + (["judge"] if use_judge else []) + (["judge_noprosec"] if no_prosec else []) + (["big"] if use_big else [])
    strict = {k: 0 for k in names}
    lenient = {k: 0 for k in names}
    judge_tokens = 0
    out = []

    for r in rows:
        q, ctx, truth = r["Question"], r["Source_Excerpt"], r["Ground_Truth_Answer"]
        a1, _ = single_pass(q, ctx)
        v, _ = prosecute(q, ctx, a1)
        answers = {"single": a1}
        if use_big:
            answers["big"], _, tok = big_single_pass(q, ctx)
            judge_tokens += tok
        status = "agreed"
        critique = v.get("reason", "")
        if v.get("corrected_answer"):
            critique += f" Suggested answer: {v['corrected_answer']}"

        agreed = v["verdict"] == "AGREE"
        if agreed:
            answers["revise"] = a1
        else:
            status = "disputed"
            answers["revise"], _ = generate(q, ctx, feedback=critique)
        if use_judge:
            if no_prosec:
                j_np, _, tok = judge(q, ctx, a1, "", scratch=scratch)
                judge_tokens += tok
                answers["judge_noprosec"] = j_np["final_answer"]
            if agreed and not judge_all:
                answers["judge"] = a1                      # Judge not called when the Prosecutor is silent
            else:
                note = critique if not agreed else "The Prosecutor found no problem with this answer."
                j, _, tok = judge(q, ctx, a1, note, scratch=scratch)
                judge_tokens += tok
                answers["judge"] = j["final_answer"]
                if agreed:
                    status = "agreed (judge called)"
                if j["judge_failed"]:
                    status += " (judge failed)"

        print(f"ID {r['ID']} [{r.get('Trap_Category','')}] truth='{truth}'  prosecutor={v['verdict']}")
        row = {"ID": r["ID"], "truth": truth, "status": status,
               "prosecutor_verdict": v["verdict"], "prosecutor_reason": v.get("reason", "")}
        for k in names:
            m, l = is_match(truth, answers[k]), is_lenient(truth, answers[k])
            strict[k] += m
            lenient[k] += l
            print(f"   {k:7}: {answers[k]}  strict={'OK' if m else 'X'} lenient={'OK' if l else 'X'}")
            row.update({k: answers[k], f"{k}_strict": m, f"{k}_lenient": l})
        if status != "agreed":
            print(f"   prosecutor reason: {v.get('reason','')}")
        out.append(row)

    total = len(rows)
    print()
    for k in names:
        print(f"{k:7}: strict {strict[k]}/{total}   lenient {lenient[k]}/{total}")
    if use_judge:
        fixed = sum(1 for o in out if not o["single_lenient"] and o["judge_lenient"])
        broken = sum(1 for o in out if o["single_lenient"] and not o["judge_lenient"])
        print(f"Judge vs single (lenient): fixed {fixed}, broke {broken}")
    if use_judge or use_big:
        print(f"Groq tokens used this run: {judge_tokens} (free limit 200,000/day)")
    print("Pilot only: small n, rough checker. Salma's checker is the official one.")

    os.makedirs("results", exist_ok=True)
    with open("results/dev_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("Saved results/dev_results.csv")

    if "sanity" in flags:
        sanity(rows)


if __name__ == "__main__":
    main()
