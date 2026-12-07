"""tests/test_gate.py — Unit tests for fsm/gate.py verification layer.

Run with: pytest tests/test_gate.py -v
"""
import pytest
from schemas.outputs import ProsecutorOutput
from fsm.gate import normalize_text, verify_prosecutor_citation


class TestNormalizeText:
    """Tests for normalize_text function."""

    def test_collapses_whitespace_and_newlines(self):
        """Collapses any sequence of whitespace/newlines into single space."""
        text = "  Hello   \n\n\t  World  "
        assert normalize_text(text) == "Hello World"

    def test_normalizes_en_dash(self):
        """Normalizes en-dash (U+2013) to ASCII hyphen."""
        text = "2024–0133R1"
        assert normalize_text(text) == "2024-0133R1"

    def test_normalizes_em_dash(self):
        """Normalizes em-dash (U+2014) to ASCII hyphen."""
        text = "2024—0133R1"
        assert normalize_text(text) == "2024-0133R1"

    def test_normalizes_curly_quotes(self):
        """Normalizes directional quotes to straight ASCII quotes."""
        text = "‘Within 30 days’"
        assert normalize_text(text) == "'Within 30 days'"

    def test_normalizes_double_curly_quotes(self):
        """Normalizes double directional quotes to straight ASCII quotes."""
        text = "“Within 30 days”"
        assert normalize_text(text) == '"Within 30 days"'

    def test_none_returns_empty(self):
        """None input returns empty string."""
        assert normalize_text(None) == ""


class TestVerifyProsecutorCitation:
    """Tests for verify_prosecutor_citation function."""

    def test_no_objection_passes_through(self):
        """objection=False returns unchanged with citation_verified=True."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval in flight hours for Model A",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text=None,
            objection=False,
            reason="Generator answer matches context for Model A",
        )
        context = "Model A requires inspection within 500 flight hours."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result is prosecutor_out  # same object returned
        assert result.objection is False

    def test_exact_citation_match(self):
        """Verbatim cited_text keeps objection=True and citation_verified=True."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval in flight hours for Model A",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text="within 500 flight hours",
            objection=True,
            reason="Generator said 1000 hours but context says 500 flight hours",
        )
        context = "Model A requires inspection within 500 flight hours after the effective date."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result.objection is True
        assert result is prosecutor_out  # same object returned

    def test_leading_trailing_whitespace_match(self):
        """cited_text with extra outer spaces/newlines still passes."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval in flight hours for Model A",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text="  \n  within 500 flight hours  \t  ",
            objection=True,
            reason="Generator said 1000 hours but context says 500 flight hours",
        )
        context = "Model A requires inspection within 500 flight hours after the effective date."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result.objection is True

    def test_internal_pdf_whitespace_and_dash_normalization(self):
        """Context with multi-spaces, line breaks, en-dashes, curly quotes matches clean cited_text."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="revision deadline for maintenance program",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text= 'revising the existing maintenance or inspection program, as applicable, within 90 days after the effective date',
            objection=True,
            reason="Generator said 12 months but context says 90 days",
        )
        # Context simulates PDF extraction artifacts: multi-spaces, line breaks, en-dash, curly quotes
        context = (
            "Paragraph (2) of EASA AD 2024–0238 specifies revising the approved AMP "
            "within 12 months after its effective date,\n\n  but this AD requires  \n\n"
            "revising the existing maintenance or inspection program, as applicable, "
            "within 90 days after the effective date of this AD."
        )

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result.objection is True

    def test_fabricated_or_missing_citation_forces_objection_false(self):
        """None, empty, or hallucinated cited_text forces objection=False with GATE_OVERRIDDEN."""
        # Case 1: None cited_text
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text=None,
            objection=True,
            reason="Generator answer is wrong",
        )
        context = "Inspect within 500 flight hours."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is False
        assert result.objection is False
        assert "GATE_OVERRIDDEN" in result.reason
        assert "cited_text not found verbatim in context" in result.reason

    def test_empty_cited_text_forces_objection_false(self):
        """Empty cited_text forces objection=False with GATE_OVERRIDDEN."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text="",
            objection=True,
            reason="Generator answer is wrong",
        )
        context = "Inspect within 500 flight hours."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is False
        assert result.objection is False
        assert "GATE_OVERRIDDEN" in result.reason

    def test_hallucinated_citation_forces_objection_false(self):
        """Hallucinated cited_text (not in context) forces objection=False with GATE_OVERRIDDEN."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval in flight hours for Model A",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text="within 1000 flight hours",  # Not in context
            objection=True,
            reason="Generator said 500 but it should be 1000",
        )
        context = "Model A requires inspection within 500 flight hours after the effective date."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is False
        assert result.objection is False
        assert "GATE_OVERRIDDEN" in result.reason

    def test_spaced_numeric_range_still_matches(self):
        """A spaced numeric range ("500 - 600 flight hours") appearing identically in
        both cited_text and context still verifies after normalization: both sides get
        the same ``-\\s+`` -> ``-`` transformation, so the substring relationship holds."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="inspection interval range",
            is_range_type=True,
            range_low_found="500",
            range_high_found="600",
            cited_text="500 - 600 flight hours",
            objection=True,
            reason="Generator cited the wrong bound of the stated range",
        )
        context = "Inspection interval is 500 - 600 flight hours for Model A."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result.objection is True

    def test_dash_linebreak_rejoin_is_same_on_both_sides(self):
        """The PDF line-break rejoin transform applies identically to cited_text and
        context, so a dash-hyphenated phrase across a line break still matches when
        both sides contain the same transform."""
        prosecutor_out = ProsecutorOutput(
            fact_needed="compliance interval",
            is_range_type=False,
            range_low_found=None,
            range_high_found=None,
            cited_text="time-in-service",
            objection=True,
            reason="Generator said flight hours but context says time-in-service",
        )
        # Context simulates a PDF line break inside the hyphenated term
        context = "The AD requires inspection every time-in-\nservice for Model A."

        result, verified = verify_prosecutor_citation(prosecutor_out, context)

        assert verified is True
        assert result.objection is True
