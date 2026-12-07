"""agents/judge.py — Judge agent wrapper using openai/gpt-oss-120b via Groq.

Loads prompt from prompts/judge.md, calls models.llm_clients._groq_chat,
parses JudgeOutput, and returns validated output with fallback on failure.
"""
import logging
from pathlib import Path

from models.llm_clients import (
    _groq_chat,
    JUDGE_MODEL,
    MAX_CONTEXT_CHARS,
)
from schemas.outputs import GeneratorOutput, ProsecutorOutput, JudgeOutput
from agents._parsing import validate_with_retry, truncate_context

logger = logging.getLogger(__name__)

# Load prompt template from disk
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "judge.md"
with PROMPT_PATH.open("r", encoding="utf-8") as f:
    JUDGE_PROMPT_TEMPLATE = f.read()

# Fallback JudgeOutput when API fails or JSON is unparseable
def _fallback_judge_output(generator_out: GeneratorOutput) -> JudgeOutput:
    """Create a fallback JudgeOutput that defaults to the Generator's answer."""
    return JudgeOutput(
        independent_derivation="Fallback: Judge API unavailable or unparseable.",
        final_answer=generator_out.answer,
        matches_generator=True,
        matches_prosecutor_claim=False,
        reason="JUDGE_API_FAILED",
    )


def run_judge(
    question: str,
    context: str,
    generator_out: GeneratorOutput,
    prosecutor_out: ProsecutorOutput,
    citation_verified: bool,
    prior_round_summary: str | None = None,
) -> tuple[JudgeOutput, bool, float, int]:
    """Run the Judge agent.

    Args:
        question: The question being debated.
        context: Retrieved context (will be truncated to MAX_CONTEXT_CHARS).
        generator_out: GeneratorOutput from the Generator step.
        prosecutor_out: Verified ProsecutorOutput from the Prosecutor step.
        citation_verified: Boolean from fsm.gate indicating if Prosecutor's citation was verified.
        prior_round_summary: Optional compressed summary of prior debate round.

    Returns:
        Tuple of (JudgeOutput, judge_failed, elapsed_seconds, total_tokens).
        - judge_failed: True if Judge API failed or JSON was unparseable after retries.
        - total_tokens: Total tokens used (0 if judge_failed).
    """
    # Hard-limit context to MAX_CONTEXT_CHARS, snapping to boundary
    truncated_context = truncate_context(context, MAX_CONTEXT_CHARS)

    # Determine prosecutor_verdict string
    prosecutor_verdict = "DISAGREE" if prosecutor_out.objection else "AGREE"

    # Format prompt — always include prior_round_summary key to avoid KeyError
    prompt_vars = {
        "context": truncated_context,
        "question": question,
        "generator_answer": generator_out.answer,
        "generator_cited_text": generator_out.cited_text,
        "prosecutor_verdict": prosecutor_verdict,
        "prosecutor_fact_needed": prosecutor_out.fact_needed,
        "prosecutor_cited_text": prosecutor_out.cited_text or "",
        "prosecutor_reason": prosecutor_out.reason,
        "citation_verified_flag": str(citation_verified).lower(),
        "prior_round_summary": prior_round_summary or "(none — first round)",
    }

    user_prompt = JUDGE_PROMPT_TEMPLATE.format(**prompt_vars)

    # Call Groq
    response, elapsed = _groq_chat(
        system="",  # System instructions are embedded in the prompt template
        user=user_prompt,
    )

    # Handle API failure (rate-limit exhaustion)
    if response is None:
        fallback = _fallback_judge_output(generator_out)
        return fallback, True, elapsed, 0

    # Extract raw text
    raw_out = (response.choices[0].message.content or "").strip()

    # Parse and validate with retries
    try:
        judge_out = validate_with_retry(
            JudgeOutput, raw_out, max_retries=2, agent_name="judge"
        )
        judge_failed = False
    except (Exception,) as e:
        logger.warning(
            "judge: JSON validation failed after retries: %s. Raw output: %s",
            e,
            raw_out[:500],
        )
        fallback = _fallback_judge_output(generator_out)
        return fallback, True, elapsed, response.usage.total_tokens

    return judge_out, judge_failed, elapsed, response.usage.total_tokens