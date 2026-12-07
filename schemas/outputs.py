"""schemas/outputs.py — Strict Pydantic v2 output models for Generator, Prosecutor, Judge.

Field order is CRITICAL for ProsecutorOutput and JudgeOutput: it acts as our
anti-anchoring / independent-derivation sequence in the JSON schema that the
LLMs must follow. Do not reorder.
"""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class GeneratorOutput(BaseModel):
    """Generator draft answer with citation and reasoning."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    cited_text: str = Field(
        description="Verbatim excerpt from retrieved_context that supports the answer. Must appear exactly in context."
    )
    reasoning: str = Field(
        description="1-2 sentence explanation of how the answer was derived from the cited text (units, model applicability, supersession)."
    )
    answer: str = Field(
        description="Exact value AND unit copied from context (e.g., '90 days', '500 flight hours', 'No tolerance allowed'). No explanation. Concise scalar or named list only."
    )


class ProsecutorOutput(BaseModel):
    """Prosecutor objection with mandatory fact-needed and range gates (exact field order required)."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Anti-anchoring sequence — must come FIRST in JSON output
    fact_needed: str = Field(
        description="The exact target fact/entity/condition the question asks for (e.g., 'compliance interval in hours time-in-service', 'whichever occurs first bound'). State this BEFORE any discrepancy check."
    )
    is_range_type: bool = Field(
        description="True if the fact_needed involves a range with two bounds and a 'whichever occurs first/later' qualifier."
    )
    range_low_found: Optional[str] = Field(
        default=None,
        description="Lower bound found in context (e.g., '25 hours time-in-service'), ONLY if is_range_type is true. Empty string if not found."
    )
    range_high_found: Optional[str] = Field(
        default=None,
        description="Upper bound found in context (e.g., '30 days'), ONLY if is_range_type is true. Empty string if not found."
    )
    cited_text: Optional[str] = Field(
        default=None,
        description="Verbatim excerpt from retrieved_context supporting the objection. Must pass verbatim substring check in fsm/gate.py."
    )
    objection: bool = Field(
        description="True if a genuine discrepancy exists between Generator answer and context for the fact_needed."
    )
    reason: str = Field(
        description="1-2 concise sentences for objection/agreement, referencing fact_needed and cited_text."
    )


class JudgeOutput(BaseModel):
    """Judge final decision with mandatory independent derivation first (exact field order required)."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Independent derivation — MUST precede final_answer and comparison booleans
    independent_derivation: str = Field(
        description="2-3 terse sentences re-deriving the answer from original retrieved_context ONLY, ignoring Generator and Prosecutor outputs. Must state exact value/unit found."
    )
    final_answer: str = Field(
        description="Exact value AND unit as written in context (e.g., '90 days', '500 flight hours'). Concise scalar or named list only."
    )
    matches_generator: bool = Field(
        description="True if final_answer equals Generator's answer (exact string match after normalization)."
    )
    matches_prosecutor_claim: bool = Field(
        description="True if final_answer equals Prosecutor's corrected_answer claim (when objection=True)."
    )
    reason: str = Field(
        description="One-sentence justification for the decision, referencing independent_derivation."
    )