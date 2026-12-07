"""agents/prosecutor.py — Prosecutor agent wrapper using Qwen2.5-7B via Ollama.

Loads prompt from prompts/prosecutor.md, calls models.llm_clients._chat with JSON format,
parses ProsecutorOutput, and immediately runs verify_prosecutor_citation from fsm.gate.
"""
import logging
from pathlib import Path

from models.llm_clients import _chat, PROSECUTOR_MODEL, MAX_CONTEXT_CHARS
from schemas.outputs import GeneratorOutput, ProsecutorOutput
from fsm.gate import verify_prosecutor_citation
from agents._parsing import validate_with_retry, truncate_context

logger = logging.getLogger(__name__)

# Load prompt template from disk
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "prosecutor.md"
with PROMPT_PATH.open("r", encoding="utf-8") as f:
    PROSECUTOR_PROMPT_TEMPLATE = f.read()


def run_prosecutor(
    question: str,
    context: str,
    target_answer: str,
    target_cited_text: str | None = None,
) -> tuple[ProsecutorOutput, bool, float]:
    """Run the Prosecutor agent with citation verification gate.

    Args:
        question: The question being debated.
        context: Retrieved context (will be truncated to MAX_CONTEXT_CHARS).
        target_answer: The candidate answer under audit (Generator's answer in Round 1,
            Judge's final_answer in Round 2).
        target_cited_text: The citation supporting the candidate answer (Generator's
            cited_text in Round 1; "N/A (auditing Judge R1 answer)" or None in Round 2).

    Returns:
        Tuple of (verified_ProsecutorOutput, citation_verified_flag, elapsed_seconds).
        - verified_ProsecutorOutput: ProsecutorOutput after fsm.gate verification.
        - citation_verified_flag: True if Prosecutor's cited_text was found verbatim in context.
        - elapsed_seconds: Wall-clock time for the LLM call.
    """
    # Hard-limit context to MAX_CONTEXT_CHARS, snapping to nearest boundary
    truncated_context = truncate_context(context, MAX_CONTEXT_CHARS)

    # Default for target_cited_text if not provided (Round 2 case)
    if target_cited_text is None:
        target_cited_text = "N/A (auditing Judge R1 answer)"

    # Format prompt
    user_prompt = PROSECUTOR_PROMPT_TEMPLATE.format(
        context=truncated_context,
        question=question,
        target_answer=target_answer,
        target_cited_text=target_cited_text,
    )

    # Call Ollama with JSON format
    raw_out, elapsed = _chat(
        model=PROSECUTOR_MODEL,
        system="",  # System instructions are embedded in the prompt template
        user=user_prompt,
        as_json=True,
    )

    # Parse and validate with retries
    prosecutor_out = validate_with_retry(
        ProsecutorOutput, raw_out, max_retries=2, agent_name="prosecutor"
    )

    # Run deterministic citation verification gate
    verified_out, citation_verified = verify_prosecutor_citation(prosecutor_out, truncated_context)

    return verified_out, citation_verified, elapsed