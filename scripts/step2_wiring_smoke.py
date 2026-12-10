"""Step 2 wiring smoke: generator_node with REAL retrieve() and a stubbed Generator.

Validates:
- retrieve() is invoked when ad_number is present; raw vs truncated context split.
- retrieval_failed / retrieval_quality_flag diagnostics.
- Passthrough branch (no ad_number) leaves manual context untouched.
"""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.join(REPO_ROOT, "rag_data"))
sys.path.insert(0, REPO_ROOT)

from fsm.graph import generator_node, build_initial_state


def stub_generator(question, context, prior_round_summary=None):
    from schemas.outputs import GeneratorOutput

    return (
        GeneratorOutput(
            cited_text="inspection every 400 hours",
            reasoning="stub",
            answer="400 hours",
        ),
        True,
        0.0,
    )


def main():
    state = build_initial_state(
        row_id="S1",
        question="What is the inspection interval?",
        ad_number="2026-12-09",
        source_excerpt="inspection every 400 hours",
        ground_truth_answer="400 hours",
        context="",
    )
    result = generator_node(state, generator_fn=stub_generator)
    print("retrieval_failed :", result["retrieval_failed"])
    print("quality_flag     :", result["retrieval_quality_flag"])
    print("raw_chars        :", len(result["raw_retrieved_context"]))
    print("truncated_chars  :", len(result["truncated_context"]))
    print("context==truncated:", result["context"] == result["truncated_context"])
    print("ad_number        :", result["ad_number"])
    print("raw head         :", repr(result["raw_retrieved_context"][:120]))
    assert not result["retrieval_failed"]
    assert result["raw_retrieved_context"]
    assert result["context"] == result["truncated_context"]
    assert result["retrieval_quality_flag"] in (
        "excerpt_verbatim",
        "answer_value_present",
        "no_signal",
    )

    # Passthrough branch: no ad_number -> manual context passes through untouched
    state2 = build_initial_state(
        row_id="S2",
        question="q",
        context="The AD requires inspection every 400 hours.",
    )
    result2 = generator_node(state2, generator_fn=stub_generator)
    assert result2["context"] == "The AD requires inspection every 400 hours."
    assert result2["raw_retrieved_context"] == ""
    assert result2["retrieval_failed"] is False
    assert result2["retrieval_quality_flag"] is None
    print("passthrough OK")
    print("ALL SMOKE CHECKS PASSED")


if __name__ == "__main__":
    main()
