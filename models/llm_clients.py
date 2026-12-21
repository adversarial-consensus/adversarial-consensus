"""models/llm_clients.py - model interface for the debate pipeline (Ollama local + Groq Judge).

Soufiane imports (from the repo root):
    from models.llm_clients import generate, prosecute, judge, single_pass
Salma can reuse big_single_pass(question, context): the Judge's big model answering alone
(the "no debate" baseline). Smoke test:  python -m models.llm_clients
"""
import json
import os
import time

# ---- Config (record this in the README for reproducibility) ----
GENERATOR_MODEL = os.getenv("GENERATOR_MODEL", "mistral:7b")
PROSECUTOR_MODEL = os.getenv("PROSECUTOR_MODEL", "qwen2.5:7b")
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096}
KEEP_ALIVE = "5m"

GEN_SYSTEM = (
    "You answer questions about FAA Airworthiness Directives using ONLY the context. "
    "Reply with the short answer only: the exact value AND its unit, copied from the context. "
    "If the context says something is not allowed or not required, say that explicitly "
    "(for example: 'No tolerance allowed'). No explanation."
)

PROS_SYSTEM = (
    "You are a strict verifier for FAA Airworthiness Directive answers. "
    "Compare the proposed answer with the context. Check every number, unit "
    "(hours time-in-service vs flight hours, cycles, days, months), 'whichever occurs "
    "first/later', dates and amendment numbers. "
    'Reply ONLY with JSON: {"verdict": "AGREE" or "DISAGREE", '
    '"reason": "<one sentence>", "corrected_answer": "<value and unit, or empty if AGREE>"}'
)


def _chat(model, system, user, as_json=False):
    import ollama  # lazy import so local-only use needs no ollama
    kwargs = {"format": "json"} if as_json else {}
    t0 = time.time()
    r = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options=OPTIONS,
        keep_alive=KEEP_ALIVE,
        **kwargs,
    )
    return r["message"]["content"].strip(), time.time() - t0


def generate(question, context, feedback=None):
    """Generator: returns (answer, seconds). feedback = Prosecutor/Judge critique for a retry."""
    user = f"Context: {context}\n\nQuestion: {question}"
    if feedback:
        user += f"\n\nA reviewer found a problem with your previous answer: {feedback}\nGive a corrected answer."
    return _chat(GENERATOR_MODEL, GEN_SYSTEM, user)


def prosecute(question, context, answer):
    """Prosecutor: returns (dict with verdict/reason/corrected_answer, seconds)."""
    user = f"Context: {context}\n\nQuestion: {question}\n\nProposed answer: {answer}"
    raw, dt = _chat(PROSECUTOR_MODEL, PROS_SYSTEM, user, as_json=True)
    try:
        out = json.loads(raw)
        verdict = str(out.get("verdict", "")).upper()
        if verdict not in ("AGREE", "DISAGREE"):
            verdict = "DISAGREE"
        out["verdict"] = verdict
    except json.JSONDecodeError:
        out = {"verdict": "DISAGREE", "reason": f"unparseable output: {raw[:100]}", "corrected_answer": ""}
    return out, dt


def single_pass(question, context):
    """Baseline: Generator alone, same prompt and settings (no Prosecutor)."""
    return generate(question, context)


# ---- Judge (Groq, cloud) ----
JUDGE_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
JUDGE_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "low")  # low | medium | high
MAX_CONTEXT_CHARS = 6000   # keeps each Judge call far below the 8K tokens/minute free limit
JUDGE_TPM_BUDGET = 7000    # pace calls to stay under the 8,000 tokens/minute free limit

# ---- Groq free-tier request-rate pacing ----
# 30 requests/minute => one request every 2 seconds minimum. 2.5s gap
# leaves margin for retries and clock drift.
# Enforced inside _groq_chat so every caller is paced automatically,
# not just the test loop. Token-based pacing (8,000 TPM) is applied per
# call after the response, using JUDGE_TPM_BUDGET.
GROQ_CALL_GAP_S = 2.5
_groq_last_call = 0.0


def _pace_groq_call():
    """Enforce a minimum gap between Groq API calls (request-rate pacing).

    Called internally by _groq_chat on every invocation so any caller —
    test or production loop — is automatically paced against the 30 req/min
    free-tier cap.
    """
    global _groq_last_call
    elapsed = time.time() - _groq_last_call
    if elapsed < GROQ_CALL_GAP_S and _groq_last_call != 0.0:
        time.sleep(GROQ_CALL_GAP_S - elapsed)
    _groq_last_call = time.time()

JUDGE_SYSTEM = (
    "You are the Judge in a debate about an FAA Airworthiness Directive. Use ONLY the context. "
    "The Generator answer and the Prosecutor critique can each be wrong: decide from the context, "
    "not from who sounds more confident. If the Generator answer is supported by the context, keep it. "
    "Give the exact value AND unit as written in the context. "
    'Reply ONLY with JSON: {"final_answer": "<value and unit>", "reason": "<one sentence>"}'
)

JUDGE_SYSTEM_SCRATCH = (
    "You are the Judge in a debate about an FAA Airworthiness Directive. Use ONLY the context. "
    "First work out the answer to the question yourself from the context, ignoring the other answers. "
    "Only then compare it with the Generator answer and the Prosecutor critique (the critique may be empty, "
    "wrong, or about something that is not in the answer). Your final answer is the one the context supports, "
    "with the exact value AND unit as written in the context. "
    'Reply ONLY with JSON: {"final_answer": "<value and unit>", "reason": "<one sentence>"}'
)

_groq_client = None


def _groq():
    global _groq_client
    if _groq_client is None:
        from groq import Groq  # imported lazily so local-only use needs no Groq key
        key = os.environ.get("GROQ_API_KEY")
        if not key:
            raise SystemExit('GROQ_API_KEY is not set in this PowerShell window. Run: $env:GROQ_API_KEY = "gsk_..."  then try again.')
        _groq_client = Groq(api_key=key)
    return _groq_client


def _groq_chat(system, user):
    """One Groq call with 429 retry and token pacing. Returns (response or None, seconds)."""
    import groq

    _pace_groq_call()
    t0 = time.time()
    for attempt in range(4):
        try:
            r = _groq().chat.completions.create(
                model=JUDGE_MODEL,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0,
                max_tokens=1000,
                reasoning_effort=JUDGE_EFFORT,
            )
            pause = r.usage.total_tokens * 60 / JUDGE_TPM_BUDGET - (time.time() - t0)
            if pause > 0:
                time.sleep(pause)
            return r, time.time() - t0
        except groq.RateLimitError:  # 429: wait and retry
            time.sleep(15 * (attempt + 1))
    return None, time.time() - t0


def judge(question, context, answer, critique, scratch=False):
    """Judge: returns (dict with final_answer/reason/judge_failed, seconds, total_tokens).
    scratch=True: the Judge first derives the answer from the context alone, then compares.
    On rate-limit exhaustion or invalid JSON it falls back to the Generator answer, judge_failed=True."""
    user = (
        f"Context: {context[:MAX_CONTEXT_CHARS]}\n\nQuestion: {question}\n\n"
        f"Generator answer: {answer}\nProsecutor critique: {critique}"
    )
    r, dt = _groq_chat(JUDGE_SYSTEM_SCRATCH if scratch else JUDGE_SYSTEM, user)
    if r is None:
        return {"final_answer": answer, "reason": "judge rate-limited", "judge_failed": True}, dt, 0
    text = (r.choices[0].message.content or "").replace("```json", "").replace("```", "").strip()
    try:
        out = json.loads(text)
        out["final_answer"] = str(out["final_answer"]).strip()
        out["judge_failed"] = False
    except (json.JSONDecodeError, KeyError, TypeError):
        out = {"final_answer": answer, "reason": "judge output not valid JSON", "judge_failed": True}
    return out, dt, r.usage.total_tokens


def big_single_pass(question, context):
    """Fairness baseline: the Judge's big model answers ALONE (no debate), same prompt as the Generator.
    Returns (answer, seconds, total_tokens). Needed to separate 'debate helps' from 'bigger model helps'."""
    user = f"Context: {context[:MAX_CONTEXT_CHARS]}\n\nQuestion: {question}"
    r, dt = _groq_chat(GEN_SYSTEM, user)
    if r is None:
        return "", dt, 0
    return (r.choices[0].message.content or "").strip(), dt, r.usage.total_tokens


if __name__ == "__main__":
    # Smoke test on the two tricky rows (100 and 5-style answers)
    tests = [
        (
            "AD 2025-10-02: the MCAI allows a +10% tolerance to the calendar compliance time. What tolerance does this AD allow?",
            "Where Note 1 of EASA AD 2023-0030 specifies that a tolerance of +10% may be applied to the calendar compliance time, this AD does not allow that tolerance.",
        ),
        (
            "Within how many days after the effective date does AD 2025-18-07 require revising the maintenance program?",
            "Paragraph (2) of EASA AD 2024-0238 specifies revising the approved AMP within 12 months after its effective date, but this AD requires revising the existing maintenance or inspection program, as applicable, within 90 days after the effective date of this AD.",
        ),
    ]
    for q, ctx in tests:
        ans, t1 = generate(q, ctx)
        verdict, t2 = prosecute(q, ctx, ans)
        print(f"Q: {q}\n  generator ({t1:.1f}s): {ans}\n  prosecutor ({t2:.1f}s): {verdict}\n")
