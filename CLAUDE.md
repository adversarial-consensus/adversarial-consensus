# Gold-Standard Verification Rules (ARCHIVE — reference only)

The gold-standard dataset (60 rows, 100% verified) is complete and no longer blocks
anything. These rules are preserved for audit traceability.

## Non-negotiable rules

1. VERBATIM ONLY. Source_Excerpt must be copied exactly from the PDF
   — no paraphrasing, no "...", no elisions. If the real document has
   an oddity (a genuine typo/inconsistency), preserve it and flag it.
2. NO AD NUMBERS OR FR DOC NUMBERS FROM MEMORY OR PATTERN. Only use
   numbers actually printed in the PDF you're reading. Never guess a
   sequential or nearby number.
3. NO PARAGRAPH, TABLE, STEP, OR SECTION CITATIONS IN THE QUESTION
   TEXT ITSELF. Never write "paragraph (h)(2)" or "Table 2" inside a
   Question cell — this leaks the answer's location. Identify things
   by what they are, not where they sit in the document.
4. NO VERBATIM SECTION HEADINGS as the question text — same leak,
   disguised.
5. EVERY ROW MUST HAVE A REAL, NAMED DISTRACTOR — two values in the
   source that could plausibly be confused. If you can't name one,
   flag the row as weak.
6. ANSWERS MUST BE EXACT-MATCH SCORABLE — short string, number, date,
   or named list. Never a full sentence or yes/no with explanation.
7. ONLY THREE CATEGORIES EXIST: Unit_Confusion, Multi_Model,
   Supersession. Never invent a fourth.
8. Dates/numbers go in as plain text, never as typed date cells.
9. Multi-value answers (lists) must be flagged as needing
   order-independent, all-or-nothing matching.
10. Never state an open NPRM (proposed rule) as if already adopted —
    check the document's own ACTION line and comments-due paragraph.
11. Never fabricate an IBR (Incorporated By Reference) citation —
    only what the AD's own IBR section actually lists.

## Process — follow exactly, one document at a time

- Work through the sheet row by row, grouped by which PDF each row's
  AD_Number/Source_URL points to.
- For each row: open ONLY the PDF that row cites. Do not read other
  unrelated PDFs into context while checking this row.
- Confirm the Source_Excerpt is truly verbatim, confirm the answer
  matches, check the question against rules 3-6.
- If no PDF in this folder matches a row's AD_Number, mark it
  "CANNOT VERIFY — no matching PDF" and move on. Never guess.
- Write results to a new file, `audit_report.md` — do NOT edit the
  sheet directly on this pass.
- Keep a running log in `audit_progress.md` of which rows/AD numbers
  are done, so an interrupted run can resume without restarting.
- Do NOT use PowerShell COM objects or bare `python`/`python3` commands. Always execute Python scripts via `uv run --with openpyxl --with pypdf python <script.py>`.
- Always write Python logic to a `.py` file first and execute the file—never pass inline multi-line code through bash `-c`.

## Output format in audit_report.md

Group by: Confirmed correct / Fix now (exact replacement text) /
Cut (with reason) / Cannot verify / Sheet-wide patterns noticed
across multiple rows.

Be terse. State findings, don't narrate your reasoning process.

## Output format (strict)

Every problem found must include the exact corrected cell value,
ready to paste in — never just a description of what's wrong.
Format every fix as:

Row N, [Column name] → [exact replacement text]

A finding without the replacement text in this format is incomplete.
Do not report something as "flagged" without also giving the fix.

## IBR double-check

For every row, even ones previously marked confirmed, re-check that
its Incorporated_By_Reference value actually matches the AD's own
IBR section in the PDF you have open right now — not what a prior
pass recorded. This field has been repeatedly overwritten with a
different row's citation by mistake; never trust it as already
correct just because it was confirmed before.

## Rule 6 enforcement is explicit, not implicit

For every single row — old or new — explicitly state whether its
Ground_Truth_Answer violates Rule 6 (no full sentences, no yes/no
with explanation). This check is separate from checking whether the
content is factually accurate. A row can be 100% factually correct
and still violate Rule 6 — confirming the fact is true does not
satisfy this check. For any row that starts its answer with "Yes,"
or "No," followed by an explanation, flag it under Rule 6 by name
and give the scalar/short-string rewrite, even if you already
confirmed the underlying fact elsewhere in your output.

## When to recommend deletion, not a rewrite

If a row's answer violates Rule 6 AND you cannot identify a specific
extractable value (a name, number, date, citation) that the question
could instead ask for — only a true/false judgment exists in the
source — recommend DELETE, not rewrite. State explicitly:
"Row N — DELETE, no extractable value available" or
"Row N — REWRITE, extractable value is: [name it]."

## Filename-to-content sanity check

For every PDF, confirm the AD number / FR doc number the filename
implies actually matches the AD number / FR doc number printed
inside that file. If a file is misnamed relative to its own content,
flag it.

## Task D coverage manifest (mandatory)

Any Task D pass (searching PDFs for new candidate trap rows) must
end its output with an explicit list of every PDF filename checked
— not just the ones that yielded a candidate. A pass that finds 0
new traps in a PDF must still name that PDF in the checked list.
Output without this list is incomplete, full stop.

## Report naming

Write results to audit_report_<YYYY-MM-DD>_<short-task-name>.md
(e.g. audit_report_2026-11-17_rule6-sweep.md). Never overwrite a
prior audit_report file. If audit_progress.md already lists rows
as done from a prior session, do not re-verify their factual
correctness — only do the narrower check this session's prompt
asks for.

## Duplicate-checking scope

When checking any candidate row for duplicates — in Task D or any
other candidate-generation task — you must compare it against ALL
of: the full live Questions tab, the Parked tab, and every other
candidate in the current batch. Comparing only within the current
batch is not sufficient and has caused real duplicates to be marked
PASS in a prior pass. If a candidate matches the same AD_Number and
tests the same underlying fact as any row in Questions or Parked,
mark it as a duplicate of that row's ID, even if the question is
phrased differently.

## Column insertion safety

Whenever a new column is inserted into Questions or any other tab,
explicitly check and re-verify every existing data validation's range
afterward — inserting a column shifts the columns after it, but
existing validation ranges do not automatically move with them. This
caused a real bug (a dev/test dropdown ending up on the IBR column
after Self_Reviewed_By was inserted). Report validation ranges
before and after any column insertion, every time.

## Confirmed no-IBR rows

Rows for AD_Numbers 2026-14-10, 2026-21-08, and 2026-03-06 have been
manually confirmed to have no incorporated material — their
Incorporated_By_Reference value of "None" is correct and intentional,
not a placeholder needing a PDF check. Do not re-flag these unless
the row's content changes.

---

# Python Codebase & Orchestration Rules (ACTIVE)

These rules govern the debate pipeline codebase on branch `agents/debate-loop`.

## 1. LLM client reuse — single source of truth

- Use `models/llm_clients.py` exclusively: `_chat` (Ollama), `_groq_chat` (Groq), `MAX_CONTEXT_CHARS = 6000`.
- No duplicate LLM clients, no hardcoded model slugs in agent wrappers.
- All context truncation goes through `agents/_parsing.truncate_context` (boundary-aware, 6000-char cap).

## 2. FSM invariants — `fsm/graph.py` must preserve

- Unconditional Round 1 Judge call (coverage fix — fixes silent misses).
- No Generator self-revision node (robustness fix — self-revision destroys correct answers).
- Round 2 Prosecutor audits Judge's R1 `final_answer` (not Generator's).
- `round` increments strictly inside `judge_node` (lines 154, 181) — router is read-only.
- Hard stop at Round 2 (Round 3 JSON-parse fallback only via `judge_failed`).
- Separate `round_1_summary` (composed from named pieces, ~450 chars) vs. immutable `context`.

## 3. Anti-anchoring field order — schemas, prompts, outputs aligned

- `schemas/outputs.py` field order = anti-anchoring sequence:
  - `GeneratorOutput`: `cited_text` → `reasoning` → `answer`
  - `ProsecutorOutput`: `fact_needed` → `is_range_type` → `range_low_found` → `range_high_found` → `cited_text` → `objection` → `reason`
  - `JudgeOutput`: `independent_derivation` → `final_answer` → `matches_generator` → `matches_prosecutor_claim` → `reason`
- Prompts (`prompts/*.md`) mirror this exact order in their JSON examples.
- Plain `.format()` placeholders only — no Jinja2 `{% if %}` or `{{ }}` syntax.
- `{context}` interpolated exactly once per prompt (no duplicate context blocks).

## 4. Deterministic citation gate & aggregation

- All Prosecutor objections route through `fsm/gate.py::verify_prosecutor_citation` (normalizes Unicode, checks verbatim presence, forces `objection=False` when citation missing/fabricated).
- `fsm/aggregate.py::aggregate_debate_results` excludes `judge_failed=True` rows from resolved metrics; reports `judge_failed_count` and `judge_failed_row_ids` separately.

## 5. Test split protection

- Never tune prompts, run exploratory tests, or optimize on the 21-row `test` split (`Split == "test"`).
- Dev split (39 rows) only for instrumentation and pipeline validation.

## 6. Test execution

- Run tests via `pytest` (e.g., `uv run --with openpyxl --with pypdf python -m pytest tests/ -v`).
- No bare `python -c` inline scripts; write test logic to `.py` files.

## 7. Public helpers & citation guards

- `fsm/graph.py` exports `build_initial_state()` (defaults: `round=1`, `total_elapsed_s=0.0`, `judge_tokens=0`, `citation_verified=True`, etc.) for constructing a complete `DebateState`; `round` stays `1` on `R1_CONSENSUS` and becomes `2` only on `R2` completion. `fsm/gate.py` citation guards require cited text of `>= 2` chars and rejoin PDF hyphenated line breaks before verbatim substring matching.
- `DebateState` fields added in the RAG integration (2026-12-10): `retrieval_excluded` (bool — short-circuit when retrieval failed and no context available; excluded from aggregate match-rate stats same as `judge_failed`), `ad_number` (str — retrieval filter key), `raw_retrieved_context` (str — full raw context from `retrieve()`), `truncated_context` (str — model-input form after `truncate_context`), `retrieval_failed` (bool — whether retrieval raised or returned no hits), `retrieval_quality_flag` (`Optional[str]` — `excerpt_verbatim` / `answer_value_present` / `no_signal` / `None`), `source_excerpt` (`Optional[str]` — gold field, eval-only), `ground_truth_answer` (`Optional[str]` — gold field, eval-only).