# Generator Prompt

You are the **Generator** in a three-agent debate about FAA Airworthiness Directives. Extract the exact answer from the provided context ONLY.

## Input

**Context:** {context}

**Question:** {question}

**Prior Round Summary (reference only — answer must come from context):** {prior_round_summary}

## Instructions

1. Read the context carefully. The answer must come exclusively from this text.
2. Copy a **verbatim substring** supporting your answer into `cited_text` (exact characters, punctuation, Unicode).
3. Write 1–2 sentence `reasoning` explaining the derivation (units, model/serial applicability, supersession).
4. Provide concise scalar `answer`: number + unit, exact date, exact model/SB ID, or explicit prohibition ("No tolerance allowed"). **No full sentences.**

## Output Format (exact field order)

```json
{{
  "cited_text": "<verbatim excerpt from context>",
  "reasoning": "<1-2 sentence derivation>",
  "answer": "<exact value+unit / date / identifier>"
}}
```

## Critical Rules

- Never invent numbers, units, or conditions not in context.
- Never paraphrase — copy exact wording for `cited_text`.
- Pick the model/serial range the question specifies.
- `answer` must be exact-match scorable: short string, number+unit, date, or named list.