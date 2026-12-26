"""Regression tests for the Ask NightOwl Verified Question Library and Quick Jump audit."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from ai.response_generator import NightOwlCopilot
from ai.session_context import SessionContext
from ai.verified_questions import (
    CATEGORY_ORDER,
    VERIFIED_QUESTIONS,
    get_featured_questions,
    get_grouped_questions,
)
from dashboard.requirement_registry import REQUIREMENT_ENTRIES

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = str(REPO_ROOT / "dashboard" / "app.py")


def test_every_verified_question_executes_and_matches() -> None:
    cop = NightOwlCopilot(mode="public")
    qids = [q.qid for q in VERIFIED_QUESTIONS]
    assert len(qids) == len(set(qids)), "Duplicate question IDs in registry"

    for vq in VERIFIED_QUESTIONS:
        r = cop.answer(vq.question, ctx=SessionContext(), allow_llm=False)
        assert r.execution_status == "ok", f"{vq.qid} ({vq.question!r}) -> {r.execution_status}: {r.answer_summary}"
        assert r.intent == vq.expected_intent, f"{vq.qid}: expected intent {vq.expected_intent}, got {r.intent}"
        assert r.tool_id == vq.expected_tool, f"{vq.qid}: expected tool {vq.expected_tool}, got {r.tool_id}"
        assert vq.expected_substring.lower() in r.answer_summary.lower(), (
            f"{vq.qid} ({vq.question!r}) missing {vq.expected_substring!r} in:\n{r.answer_summary[:300]}"
        )


def test_official_12_exact_wording_matches_csv() -> None:
    ba = pd.read_csv(REPO_ROOT / "outputs" / "business_answers.csv")
    official = [q for q in VERIFIED_QUESTIONS if q.category == "Official Business Questions (Q01–Q12)"]
    assert len(official) == 12
    assert [q.question for q in official] == ba["official_question"].astype(str).tolist()


def test_featured_and_categories_non_empty() -> None:
    feat = get_featured_questions()
    assert 6 <= len(feat) <= 8
    grouped = get_grouped_questions()
    assert list(grouped.keys()) == list(CATEGORY_ORDER)
    assert all(len(v) > 0 for v in grouped.values())


def test_unsupported_query_suggests_verified_library_questions() -> None:
    cop = NightOwlCopilot(mode="public")
    r = cop.answer("What is the weather in Bengaluru tonight?", ctx=SessionContext(), allow_llm=False)
    assert r.execution_status == "unsupported"
    assert 1 <= len(r.suggested_follow_ups) <= 3
    lib_qs = {q.question for q in VERIFIED_QUESTIONS}
    assert all(sq in lib_qs for sq in r.suggested_follow_ups)


def test_ask_ai_library_ui_clickable_and_no_duplicates() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    at.radio(key="no_nav_top").set_value("Ask AI").run(timeout=25)
    assert not at.exception
    md_text = " ".join(m.value for m in at.markdown)
    assert "Explore Verified Business Questions" in md_text
    # Click featured primary recommendation button
    at.button(key="feat_q_LIB-MD-01").click().run(timeout=25)
    assert not at.exception
    turns = at.session_state["no_copilot_turns"]
    assert len(turns) == 1
    assert turns[0].tool_id == "TOOL_RECOMMENDATIONS"
    assert "RESTRUCTURE" in turns[0].answer_summary


def test_quick_jump_audit_all_entries_valid_and_obsolete_removed() -> None:
    ids = [e.req_id for e in REQUIREMENT_ENTRIES]
    assert "EXT-SIM" not in ids
    assert "EXT-BE" not in ids
    assert "EXT-SENS" not in ids
    assert ids.count("EXT-BESENS") == 1
    assert [e.title for e in REQUIREMENT_ENTRIES].count("Break-Even & Sensitivity Analysis") == 1
    labels = " ".join(e.quick_find_label + " " + (e.supporting or "") for e in REQUIREMENT_ENTRIES)
    assert "Profitability Simulator" not in labels
    assert "Scenario Simulator" not in labels
    assert "rider capacity helper" not in labels.lower()

    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception
    # Click every single Quick Jump entry (M1–M7, Q01–Q12, B1–B3, all EXT-*)
    for entry in REQUIREMENT_ENTRIES:
        at.button(key=f"qj_{entry.req_id}").click().run(timeout=25)
        assert not at.exception, f"Quick Jump failed on {entry.req_id}: {at.exception}"
        assert at.session_state["no_nav_top"] == entry.top_nav, f"{entry.req_id} wrong top_nav"
        if entry.top_nav == "Analytics" and entry.sub_nav:
            assert at.session_state["no_nav_sub_analytics"] == entry.sub_nav, f"{entry.req_id} wrong analytics sub"
        if entry.top_nav == "Reports" and entry.sub_nav:
            assert at.session_state["no_nav_sub_reports"] == entry.sub_nav, f"{entry.req_id} wrong reports sub"
        if entry.question_id:
            assert at.session_state["ba_active_q"] == entry.question_id, f"{entry.req_id} wrong ba_active_q"

    # Verify intended visible content exists at each repaired Quick Jump target
    at.button(key="qj_EXT-RET").click().run(timeout=25)
    assert any("Customer Retention by City & Delivery Offer" in ex.label for ex in at.expander)
    at.button(key="qj_EXT-PROMO").click().run(timeout=25)
    assert any("Promotions & Customer Repeat Behaviour" in ex.label for ex in at.expander)
    at.button(key="qj_EXT-REFDEL").click().run(timeout=25)
    assert "Refund Rate (%) by Delivery Delay Band" in str([c.proto for c in at.get("plotly_chart")]) or any("Refund Rate" in m.value for m in at.markdown)
    at.button(key="qj_EXT-BESENS").click().run(timeout=25)
    assert [t.label for t in at.tabs] == ["Sensitivity & Break-Even", "Store Network & Fixed Costs"]
    at.button(key="qj_EXT-NET").click().run(timeout=25)
    assert "Store Network & Fixed Costs" in [t.label for t in at.tabs]
