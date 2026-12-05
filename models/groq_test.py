"""groq_test.py - check that the Judge model works on YOUR Groq account.

Setup (PowerShell, key is never written in a file or committed):
    pip install groq
    $env:GROQ_API_KEY = "gsk_..."
    python models/groq_test.py
"""
import os
import time

from groq import Groq

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
client = Groq(api_key=os.environ["GROQ_API_KEY"])

# 1. Which models does this account really see?
ids = sorted(m.id for m in client.models.list().data)
print("Models available:", ids)
print(f"{MODEL} available: {MODEL in ids}\n")

# 2. One real call, same style as the Judge
t0 = time.time()
r = client.chat.completions.create(
    model=MODEL,
    messages=[
        {"role": "system", "content": "You are a judge. Answer with the short final answer only."},
        {"role": "user", "content": "Context: this AD requires revising the program within 90 days after the effective date.\n"
                                    "Question: Within how many days? Answer:"},
    ],
    temperature=0,
    max_tokens=800,  # gpt-oss is a reasoning model: leave room for its reasoning tokens
)
print(f"Reply ({time.time() - t0:.1f}s): {r.choices[0].message.content!r}")
print("Finish reason:", r.choices[0].finish_reason)
