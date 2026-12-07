"""agents/generator.py — Generator agent wrapper using Mistral-7B via Ollama.

Loads prompt from prompts/generator.md, calls models.llm_clients._chat with JSON format,
and returns validated GeneratorOutput with citation verification flag.
"""
import logging
from pathlib import Path

from models.llm_clients import _chat, GENERATOR_MODEL, MAX_CONTEXT_CHARS
from schemas.outputs import GeneratorOutput
from fsm.gate import verify_citation
from agents._parsing import validate_with_retry, truncate_context

logger = logging.getLogger(__name__)

# Load prompt template from disk
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "generator.md"
with PROMPT_PATH.open("r", encoding="utf-8") as f:
    GENERATOR_PROMPT_TEMPLATE = f.read()


def run_generator(
    question: str,
    context: str,
    prior_round_summary: str | None = None,
) -> tuple[GeneratorOutput, bool, float]:
    """Run the Generator agent.

    Args:
        question: The question to answer.
        context: Retrieved context (will be truncated to MAX_CONTEXT_CHARS).
        prior_round_summary: Optional compressed summary of prior debate round.

    Returns:
        Tuple of (GeneratorOutput, citation_verified_flag, elapsed_seconds).
        - citation_verified_flag: True if Generator's cited_text was found verbatim in context (log-only diagnostic).
    """
    # Hard-limit context to MAX_CONTEXT_CHARS, snapping to nearest boundary
    truncated_context = truncate_context(context, MAX_CONTEXT_CHARS)

    # Format prompt — always include prior_round_summary key to avoid KeyError
    prompt_vars = {
        "context": truncated_context,
        "question": question,
        "prior_round_summary": prior_round_summary or "(none — first round)",
    }

    user_prompt = GENERATOR_PROMPT_TEMPLATE.format(**prompt_vars)

    # Call Ollama with JSON format
    raw_out, elapsed = _chat(
        model=GENERATOR_MODEL,
        system="",  # System instructions are embedded in the prompt template
        user=user_prompt,
        as_json=True,
    )

    # Parse and validate with retries
    gen_out = validate_with_retry(
        GeneratorOutput, raw_out, max_retries=2, agent_name="generator"
    )

    # Citation verification (log-only diagnostic; does NOT block or force retry)
    citation_verified = verify_citation(gen_out.cited_text, truncated_context)
    if not citation_verified:
        logger.warning(
            "Generator cited_text not found verbatim in context. cited_text=%r",
            gen_out.cited_text,
        )

    return gen_out, citation_verified, elapsed