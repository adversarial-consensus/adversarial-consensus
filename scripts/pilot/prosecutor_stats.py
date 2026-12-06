"""scripts/pilot/prosecutor_stats.py - separate the two failure modes of the debate (no model calls, no tokens).

    python -m scripts.pilot.prosecutor_stats results/dev_results.csv

For each row: was the Generator's first answer correct (checker.py, rough), and did the Prosecutor object?
  (a) objected + answer wrong   -> did the Judge / the revise step fix it?        [working as intended]
  (a') objected + answer right  -> false alarm: did the Judge / revise keep it?
  (b) silent  + answer wrong    -> wrong answer passes through (Judge never called) [the one to fix]
Swap checker.is_lenient for Salma's checker as soon as it is ready.
"""
import csv
import sys

from scripts.pilot.checker import is_lenient

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
configs = [c for c in ("revise", "judge", "big") if c in rows[0]]


def good(r, col):
    return is_lenient(r["truth"], r[col])


obj = [r for r in rows if r["prosecutor_verdict"] == "DISAGREE"]
sil = [r for r in rows if r["prosecutor_verdict"] != "DISAGREE"]
a = [r for r in obj if not good(r, "single")]
a2 = [r for r in obj if good(r, "single")]
b = [r for r in sil if not good(r, "single")]
tn = [r for r in sil if good(r, "single")]
ids = lambda rs: ", ".join(r["ID"] for r in rs) or "-"

wrong = len(a) + len(b)
print(f"Rows: {len(rows)} | Generator wrong (rough checker): {wrong} | Prosecutor objected on {len(obj)}\n")
print(f"(a)  objected, answer wrong : {len(a):2}  IDs {ids(a)}")
print(f"(a') objected, answer right : {len(a2):2}  IDs {ids(a2)}   <- false alarms")
print(f"(b)  silent,   answer wrong : {len(b):2}  IDs {ids(b)}   <- missed errors")
print(f"     silent,   answer right : {len(tn):2}")
if wrong:
    print(f"\nRecall on wrong answers: {len(a)}/{wrong}   |   False alarms: {len(a2)}/{len(a2) + len(tn)} of correct answers")
for c in ("revise", "judge"):
    if c in configs:
        print(f"{c:7}: fixed {sum(good(r, c) for r in a)}/{len(a)} of (a);  kept {sum(good(r, c) for r in a2)}/{len(a2)} of (a')")
if "big" in configs:
    print(f"big    : correct on {sum(good(r, 'big') for r in b)}/{len(b)} of (b) (errors the debate missed)")
print("\nPrompt/prosecutor reasons on false alarms:")
for r in a2:
    print(f"  ID {r['ID']}: {r['prosecutor_reason'][:110]}")
print("\nTiny n: descriptive only. Correctness here = rough checker (unit errors pass).")
