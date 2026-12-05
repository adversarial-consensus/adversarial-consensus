"""bench.py - VRAM / latency / throughput benchmark for local models (Ollama).

    python models/bench.py single mistral:7b qwen2.5:7b   # each model alone: cold load, tok/s, VRAM, % GPU
    python models/bench.py pair mistral:7b qwen2.5:7b     # deployment shape: do BOTH stay loaded? cost of swapping

Appends to models/bench_results.csv (next to this file). Close Steam/Brave first and keep the laptop plugged in (High performance).
Settings match the pipeline: temperature 0, seed 42, num_ctx 4096.
"""
import csv
import os
import sys
import time

import ollama

OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096}
RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench_results.csv")
SYSTEM = "Answer using ONLY the context. Reply with the short answer only (value and unit), no explanation."
PROMPTS = [
    ("Within how many days after the effective date does AD 2025-18-07 require revising the program?",
     "Paragraph (2) of EASA AD 2024-0238 specifies revising the approved AMP within 12 months after its effective date, "
     "but this AD requires revising the existing maintenance or inspection program within 90 days after the effective date of this AD."),
    ("Where EASA AD 2023-0044 requires compliance in flight hours, what unit does AD 2025-06-04 require?",
     "Where EASA AD 2023-0044 requires compliance in terms of flight hours, this AD requires using hours time-in-service (TIS)."),
    ("For Group 1 Tecnam P2006T, within what hours TIS or days must engine shock mounts be replaced?",
     "Within 25 hours time-in-service (TIS) or 30 days, whichever occurs first after the effective date of this AD, replace the engine shock mounts."),
]


def call(model, q, ctx, keep_alive="5m"):
    t0 = time.time()
    r = ollama.chat(
        model=model,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Context: {ctx}\n\nQuestion: {q}"}],
        options=OPTIONS,
        keep_alive=keep_alive,
    )
    wall = time.time() - t0
    toks = r["eval_count"] or 0
    tps = toks / (r["eval_duration"] / 1e9) if r["eval_duration"] else 0.0
    return {"wall_s": wall, "load_s": (r["load_duration"] or 0) / 1e9, "tok_s": tps, "out_tokens": toks}


def loaded():
    """What Ollama currently keeps loaded: [(name, size_GB, vram_GB)]."""
    out = []
    for m in ollama.ps()["models"]:
        out.append((m["model"], m["size"] / 1e9, m["size_vram"] / 1e9))
    return out


def show_loaded(label):
    print(f"  [{label}] loaded now:")
    for name, size, vram in loaded() or [("(nothing)", 0, 0)]:
        pct = 100 * vram / size if size else 0
        print(f"     {name:35} size {size:5.2f} GB   in VRAM {vram:5.2f} GB   ({pct:.0f}% GPU)")


def single(models):
    rows = []
    for model in models:
        print(f"\n== {model} ==")
        ollama.generate(model=model, prompt="", keep_alive=0)  # unload -> cold start
        time.sleep(2)
        runs = [call(model, *PROMPTS[i % len(PROMPTS)]) for i in range(6)]
        show_loaded(model)
        warm = runs[1:]
        info = loaded()
        size, vram = (info[0][1], info[0][2]) if info else (0, 0)
        row = {"model": model, "cold_load_s": round(runs[0]["load_s"], 1),
               "warm_wall_s": round(sum(r["wall_s"] for r in warm) / len(warm), 2),
               "tok_s": round(sum(r["tok_s"] for r in warm) / len(warm), 1),
               "size_gb": round(size, 2), "vram_gb": round(vram, 2),
               "gpu_pct": round(100 * vram / size) if size else 0}
        print("  ", row)
        rows.append(row)
    return rows


def pair(a, b):
    print(f"\n== PAIR {a} + {b} (both with keep_alive=5m) ==")
    for m in (a, b):
        ollama.generate(model=m, prompt="", keep_alive=0)
    time.sleep(2)
    rows = []
    for i in range(6):
        m = a if i % 2 == 0 else b
        r = call(m, *PROMPTS[i % len(PROMPTS)])
        print(f"  call {i + 1} {m:28} wall {r['wall_s']:.1f}s  load {r['load_s']:.1f}s  {r['tok_s']:.0f} tok/s")
        rows.append({"model": f"pair:{m}", "call": i + 1, "wall_s": round(r["wall_s"], 2),
                     "load_s": round(r["load_s"], 2), "tok_s": round(r["tok_s"], 1)})
    show_loaded("after alternating A/B")
    return rows


if __name__ == "__main__":
    mode, models = sys.argv[1], sys.argv[2:]
    rows = single(models) if mode == "single" else pair(models[0], models[1])
    with open(RESULTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
        if f.tell() == 0:
            w.writeheader()
        w.writerows(rows)
    print(f"\nAppended to {RESULTS}")
