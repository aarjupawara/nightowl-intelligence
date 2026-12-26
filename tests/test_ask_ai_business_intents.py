"""Regression tests for Ask NightOwl business intent routing, relevance checks & follow-ups."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ai.response_generator import NightOwlCopilot
from ai.session_context import SessionContext


def test_reported_failures_fixed() -> None:
    cop = NightOwlCopilot(mode="public")

    r1 = cop.answer("Can we shutdown the night store", ctx=SessionContext(), allow_llm=False)
    assert r1.execution_status == "ok"
    assert r1.tool_id == "TOOL_RECOMMENDATIONS"
    assert "Zero-Order Eligible Store-Nights" not in r1.answer_summary
    assert "Restructure" in r1.answer_summary
    assert "-6.32" in r1.answer_summary or "INR -6.32" in r1.answer_summary or "−₹6.32" in r1.answer_summary
    assert "Bengaluru" in r1.answer_summary and "Hyderabad" in r1.answer_summary

    r2 = cop.answer("Explain the primary suggestion", ctx=SessionContext(), allow_llm=False)
    assert r2.execution_status == "ok"
    assert r2.tool_id == "TOOL_RECOMMENDATIONS"
    assert "Experiment Methodology & Statistical Limitations" not in r2.answer_summary
    assert "RESTRUCTURE" in r2.answer_summary
    assert "85.72%" in r2.answer_summary


def test_business_intent_categories_and_methodology_preserved() -> None:
    cop = NightOwlCopilot(mode="public")
    cases = [
        ("Can we shut down night delivery?", "TOOL_RECOMMENDATIONS"),
        ("Should Zippto discontinue Night Owl?", "TOOL_RECOMMENDATIONS"),
        ("What should management do?", "TOOL_RECOMMENDATIONS"),
        ("Should we expand night delivery?", "TOOL_RECOMMENDATIONS"),
        ("Should we close Hyderabad night operations?", "TOOL_RECOMMENDATIONS"),
        ("Which city should we retain?", "TOOL_BREAK_EVEN"),
        ("Which city is closest to break-even?", "TOOL_BREAK_EVEN"),
        ("What happens if we close two stores?", "TOOL_STORE_NETWORK"),
        ("Why is night delivery losing money?", "TOOL_UNIT_ECONOMICS_ND"),
        ("Should we continue free delivery?", "TOOL_EXPERIMENT_ECON"),
        ("Why is day delivery faster?", "TOOL_SLA_DELIVERY"),
        ("How can we improve night operations?", "TOOL_RECOMMENDATIONS"),
        ("Are night customers loyal?", "TOOL_CUSTOMER_REPEAT"),
        ("How reliable is the forecast?", "TOOL_FORECAST_MODELS"),
        ("What demand should management expect?", "TOOL_FORECAST_SUMMARY"),
        ("Why are zero-order store-nights included?", "BM25_RETRIEVAL"),
        ("What is ITT?", "BM25_RETRIEVAL"),
        ("What does Holm adjustment mean?", "BM25_RETRIEVAL"),
        ("How was contribution calculated?", "BM25_RETRIEVAL"),
    ]
    for q, exp_tool in cases:
        r = cop.answer(q, ctx=SessionContext(), allow_llm=False)
        assert r.execution_status == "ok", f"{q!r} -> {r.execution_status}: {r.answer_summary}"
        assert r.tool_id == exp_tool, f"{q!r} -> got {r.tool_id}, expected {exp_tool}"

    # Delayed-delivery return rate honest unsupported response
    rd = cop.answer("Do customers return after delayed deliveries?", ctx=SessionContext(), allow_llm=False)
    assert rd.execution_status == "unsupported"
    assert "cancelled" in rd.answer_summary.lower() and "refunded" in rd.answer_summary.lower()


def test_multiturn_city_and_closure_followup() -> None:
    cop = NightOwlCopilot(mode="public")
    ctx = SessionContext()

    r1 = cop.answer("Which city has the worst night margin?", ctx=ctx, allow_llm=False)
    assert r1.execution_status == "ok" and "Hyderabad" in r1.answer_summary

    r2 = cop.answer("Why?", ctx=ctx, allow_llm=False)
    assert r2.execution_status == "ok" and r2.tool_id == "TOOL_CITY_PROFITABILITY"
    assert "Hyderabad" in r2.answer_summary

    r3 = cop.answer("Should we shut it down?", ctx=ctx, allow_llm=False)
    assert r3.execution_status == "ok" and r3.tool_id == "TOOL_RECOMMENDATIONS"
    assert "Hyderabad" in r3.answer_summary

    r4 = cop.answer("What is your primary recommendation?", ctx=ctx, allow_llm=False)
    assert r4.execution_status == "ok" and r4.tool_id == "TOOL_RECOMMENDATIONS"
    assert "RESTRUCTURE" in r4.answer_summary


def test_unmatched_query_abstains_instead_of_irrelevant_doc() -> None:
    cop = NightOwlCopilot(mode="public")
    r = cop.answer("What is the bottom-line guidance for leadership?", ctx=SessionContext(), allow_llm=False)
    assert r.execution_status == "unsupported"
    assert "AI Judgment" not in r.answer_summary
    assert "Rider Availability" not in r.answer_summary


def test_ask_ai_ui_serves_fixed_answers() -> None:
    app_path = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")
    at = AppTest.from_file(app_path, default_timeout=25).run()
    at.radio(key="no_nav_top").set_value("Ask AI").run(timeout=25)
    assert not at.exception
    ask_input = next(ti for ti in at.text_input if "Compare Bengaluru" in (ti.placeholder or ""))
    ask_btn = next(b for b in at.button if b.label == "Ask →")
    ask_input.set_value("Can we shutdown the night store")
    ask_btn.click().run(timeout=25)
    assert not at.exception
    turns = at.session_state["no_copilot_turns"]
    assert turns and turns[-1].tool_id == "TOOL_RECOMMENDATIONS"
    assert "Zero-Order Eligible Store-Nights" not in turns[-1].answer_summary

    ask_input = next(ti for ti in at.text_input if "Compare Bengaluru" in (ti.placeholder or ""))
    ask_btn = next(b for b in at.button if b.label == "Ask →")
    ask_input.set_value("Explain the primary suggestion")
    ask_btn.click().run(timeout=25)
    assert not at.exception
    turns = at.session_state["no_copilot_turns"]
    assert turns and turns[-1].tool_id == "TOOL_RECOMMENDATIONS"
    assert "RESTRUCTURE" in turns[-1].answer_summary
