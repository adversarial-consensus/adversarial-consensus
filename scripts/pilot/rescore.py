"""scripts/pilot/rescore.py - re-score a saved dev_results.csv with checker.py (NO model calls, NO tokens).

    python -m scripts.pilot.rescore results/dev_results.csv
Prints strict/lenient totals per config, rows where configs disagree, and paired counts
(rows right in one config and wrong in the other) with an exact McNemar p-value.
"""
import csv
import math
import sys

from scripts.pilot.checker import is_lenient, is_match


def mcnemar_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
configs = [c for c in ("single", "revise", "judge", "judge_noprosec", "big") if c in rows[0]]
ok = {c: {} for c in configs}

for c in configs:
    s = l = 0
    for r in rows:
        m, le = is_match(r["truth"], r[c]), is_lenient(r["truth"], r[c])
        ok[c][r["ID"]] = le
        s += m
        l += le
    print(f"{c:7}: strict {s}/{len(rows)}   lenient {l}/{len(rows)}")

print("\nRows where configs disagree (lenient):")
for r in rows:
    if len({ok[c][r["ID"]] for c in configs}) > 1:
        print(f"ID {r['ID']} truth='{r['truth']}'")
        for c in configs:
            print(f"   {c:7}: {r[c]}  {'OK' if ok[c][r['ID']] else 'X'}")

print("\nPaired vs single (lenient): better / worse / exact McNemar p")
for c in configs[1:]:
    better = sum(ok[c][r["ID"]] and not ok["single"][r["ID"]] for r in rows)
    worse = sum(ok["single"][r["ID"]] and not ok[c][r["ID"]] for r in rows)
    print(f"{c:7}: better {better}, worse {worse}, p = {mcnemar_p(better, worse):.2f}")
print("Small n and provisional dev rows: descriptive only.")
