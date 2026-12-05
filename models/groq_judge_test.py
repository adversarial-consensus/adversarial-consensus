"""groq_judge_test.py - realistic Judge call: token usage, latency, JSON validity.

Run AFTER groq_test.py works:
    $env:GROQ_API_KEY = "gsk_..."
    python models/groq_judge_test.py

Free plan limit for gpt-oss-120b is 8,000 tokens/minute, 200,000/day, so this
script prints the real token usage of one Judge call to size the pipeline.
It makes only 2 calls and waits 30 s between them.
"""
import json
import os
import time

from groq import Groq

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
client = Groq(api_key=os.environ["GROQ_API_KEY"])

SYSTEM = (
    "You are the Judge in a debate about an FAA Airworthiness Directive. Use ONLY the context. "
    "Decide the final answer after reading the Generator answer and the Prosecutor critique. "
    'Reply ONLY with JSON: {"final_answer": "<value and unit>", "reason": "<one sentence>"}'
)
USER = (
    "Context: Where EASA AD 2024-0238 specifies revising 'the approved AMP' within 12 months after its "
    "effective date, this AD requires revising the existing maintenance or inspection program within "
    "90 days after the effective date of this AD.\n\n"
    "Question: Within how many days after the effective date does AD 2025-18-07 require the revision?\n\n"
    "Generator answer: 90 days\n"
    "Prosecutor critique: DISAGREE - the answer should be 12 months.\n"
)

for effort in ("low", "medium"):
    t0 = time.time()
    r = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}],
        temperature=0,
        max_tokens=1000,
        reasoning_effort=effort,
    )
    text = r.choices[0].message.content or ""
    try:
        parsed = json.loads(text)
        ok = "valid JSON"
    except json.JSONDecodeError:
        parsed, ok = None, "NOT valid JSON"
    u = r.usage
    print(f"[{effort}] {time.time() - t0:.1f}s | prompt={u.prompt_tokens} completion={u.completion_tokens} "
          f"total={u.total_tokens} | finish={r.choices[0].finish_reason} | {ok}")
    print("   ", parsed if parsed else repr(text))
    if effort == "low":
        time.sleep(30)  # stay under the 8K tokens/minute limit
