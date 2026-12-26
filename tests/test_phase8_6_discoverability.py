"""Phase 8.6 tests: judge-first requirement registry, Quick Find routing, bonus evidence & Ask AI suggestions."""

from __future__ import annotations

import hashlib
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ai.response_generator import NightOwlCopilot
from ai.session_context import SessionContext
from dashboard.app import ANALYTICS_SUB, REPORTS_SUB, TOP_NAV
from dashboard.components.ask_nightowl import SUGGESTED_CARDS, SUGGESTED_GROUPS
from dashboard.requirement_registry import (
    GROUP_TITLES,
    REQUIREMENT_ENTRIES,
    get_requirement,
    search_requirements,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = str(REPO_ROOT / "dashboard" / "app.py")
# Updated after explicitly approved removal of 2 hero badges in executive_overview.py
OVERVIEW_BASELINE_SHA256 = "2A2FA74CBE4AA7429A5682241C66CAC8D8584C855B96ADE628D23A122B914157"


def test_registry_groups_and_official_points() -> None:
    assert set(GROUP_TITLES.keys()) == {"A", "B", "C", "D"}

    mandatory = [e for e in REQUIREMENT_ENTRIES if e.group == "A"]
    assert [e.req_id for e in mandatory] == ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]
    assert sum(e.points or 0 for e in mandatory) == 100

    questions = [e for e in REQUIREMENT_ENTRIES if e.group == "B"]
    assert [e.req_id for e in questions] == [f"Q{i:02d}" for i in range(1, 13)]
    assert all(e.question_id == e.req_id for e in questions)

    bonuses = [e for e in REQUIREMENT_ENTRIES if e.group == "C"]
    assert [e.req_id for e in bonuses] == ["B1", "B2", "B3"]
    # Do not invent individual bonus point allocations
    assert all(e.points is None for e in bonuses)

    extras = [e for e in REQUIREMENT_ENTRIES if e.group == "D"]
    assert len(extras) >= 10
    assert all(e.classification == "Additional Intelligence" for e in extras)

    # Unique IDs and valid destinations
    ids = [e.req_id for e in REQUIREMENT_ENTRIES]
    assert len(ids) == len(set(ids))
    for e in REQUIREMENT_ENTRIES:
        assert e.top_nav in TOP_NAV, f"{e.req_id} invalid top_nav {e.top_nav!r}"
        if e.top_nav == "Analytics" and e.sub_nav is not None:
            assert e.sub_nav in ANALYTICS_SUB, f"{e.req_id} invalid analytics sub_nav {e.sub_nav!r}"
        if e.top_nav == "Reports" and e.sub_nav is not None:
            assert e.sub_nav in REPORTS_SUB, f"{e.req_id} invalid reports sub_nav {e.sub_nav!r}"


def test_quick_find_search_queries() -> None:
    assert any(e.req_id == "M2" for e in search_requirements("M2")["A"])
    assert any(e.req_id == "M1" for e in search_requirements("m1")["A"])
    assert any(e.req_id == "M4" for e in search_requirements("M4")["A"])
    assert any(e.req_id == "Q06" for e in search_requirements("Q6")["B"])
    assert any(e.req_id == "Q12" for e in search_requirements("Q12")["B"])
    assert any(e.req_id == "B2" for e in search_requirements("B2")["C"])
    fc_res = search_requirements("forecast")
    assert any(e.req_id == "B2" for e in fc_res["C"])
    assert any(e.req_id == "EXT-FCBT" for e in fc_res["D"])
    assert any(e.req_id == "M6" for e in search_requirements("CFO")["A"])
    m7_res = search_requirements("AI judgment")["A"]
    assert any(e.req_id == "M7" for e in m7_res)
    assert get_requirement("M7").top_nav == "Reports"
    assert get_requirement("M7").sub_nav == "AI Judgment & Evaluation"
    assert get_requirement("M6").top_nav == "Reports"
    assert get_requirement("M6").sub_nav == "CFO Memo & Downloads"


def test_quick_find_navigation_in_apptest() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception

    # M7 opens actual AI Judgment evidence, NOT Ask AI
    at.button(key="qj_M7").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Reports"
    assert at.session_state["no_nav_sub_reports"] == "AI Judgment & Evaluation"

    # M6 opens CFO Memo
    at.button(key="qj_M6").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Reports"
    assert at.session_state["no_nav_sub_reports"] == "CFO Memo & Downloads"

    # Q06 jumps directly to Business Answers Q06
    at.button(key="qj_Q06").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Business Answers"
    assert at.session_state["ba_active_q"] == "Q06"

    # Q12 jumps directly to Business Answers Q12 (even after Q06)
    at.button(key="qj_Q12").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Business Answers"
    assert at.session_state["ba_active_q"] == "Q12"

    # B1 / B2 open Bonus Insights without errors
    at.button(key="qj_B2").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Bonus Insights"

    # B3 opens Ask AI
    at.button(key="qj_B3").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Ask AI"

    # M2 opens Financial Intelligence
    at.button(key="qj_M2").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Analytics"
    assert at.session_state["no_nav_sub_analytics"] == "Financial Intelligence"

    # Additional Intelligence opens Comparison Workspace
    at.button(key="qj_EXT-CMP").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Analytics"
    assert at.session_state["no_nav_sub_analytics"] == "Comparison Workspace"


def test_overview_page_strictly_unchanged() -> None:
    ov_path = REPO_ROOT / "dashboard" / "components" / "executive_overview.py"
    digest = hashlib.sha256(ov_path.read_bytes()).hexdigest().upper()
    assert digest == OVERVIEW_BASELINE_SHA256


def test_overview_story_mode_all_8_slides() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception
    at.button(key="ov_launch_story").click().run(timeout=25)
    assert not at.exception
    for expected_idx in range(8):
        assert at.session_state["no_story_idx"] == expected_idx
        if expected_idx < 7:
            at.button(key="sm_next").click().run(timeout=25)
            assert not at.exception, f"Story Mode slide {expected_idx + 2} raised: {at.exception}"
    at.button(key="sm_exit").click().run(timeout=25)
    assert not at.exception


def test_suggested_ai_questions_supported() -> None:
    assert len(SUGGESTED_GROUPS) == 10
    assert len(SUGGESTED_CARDS) == sum(len(v) for v in SUGGESTED_GROUPS.values())
    cp = NightOwlCopilot(mode="public")
    for q in SUGGESTED_CARDS:
        resp = cp.answer(q, ctx=SessionContext())
        assert resp.execution_status == "ok", f"Unsupported suggestion {q!r}: {resp.execution_status}"
        assert resp.tool_id, f"Missing tool_id for {q!r}"
        assert resp.answer_summary.strip(), f"Empty answer for {q!r}"


def test_financial_reset_dynamic_insights_and_expander_removed() -> None:
    from dashboard.components.filters import CITIES, HOUR_BANDS

    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception

    # Open Financial Intelligence
    at.button(key="qj_M2").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["no_nav_top"] == "Analytics"
    assert at.session_state["no_nav_sub_analytics"] == "Financial Intelligence"

    # Removed expander must not appear; underlying artifacts still exist
    assert all("View store break-even & promotion tables" not in ex.label for ex in at.expander)
    assert (REPO_ROOT / "outputs" / "store_break_even.csv").exists()
    assert (REPO_ROOT / "outputs" / "promotion_performance.csv").exists()

    # Narrow all 5 filters
    at.multiselect(key="fin_cities").set_value(["Bengaluru"]).run(timeout=25)
    at.radio(key="fin_band").set_value("Night").run(timeout=25)
    at.multiselect(key="fin_groups").set_value(["control"]).run(timeout=25)
    at.multiselect(key="fin_hbands").set_value(["night_00_03"]).run(timeout=25)
    at.slider(key="fin_weeks").set_value((10, 12)).run(timeout=25)
    assert not at.exception
    assert "What Changed?" in " ".join(m.value for m in at.markdown)

    # Reset twice repeatedly with zero exceptions and full default restoration
    for _ in range(2):
        at.button(key="fin_reset").click().run(timeout=25)
        assert not at.exception
        assert sorted(at.session_state["fin_cities"]) == sorted(CITIES)
        assert at.session_state["fin_band"] == "Both"
        assert sorted(at.session_state["fin_groups"]) == ["control", "free_delivery"]
        assert sorted(at.session_state["fin_hbands"]) == sorted(HOUR_BANDS)
        assert tuple(at.session_state["fin_weeks"]) == (9, 16)

    # Empty cities and zero-order hour band handled safely
    at.multiselect(key="fin_cities").set_value([]).run(timeout=25)
    assert not at.exception
    assert any("No data is available for the selected filters" in w.value for w in at.warning)

    at.button(key="fin_reset").click().run(timeout=25)
    at.multiselect(key="fin_hbands").set_value(["early_morning_04_05"]).run(timeout=25)
    assert not at.exception
    assert any("No data is available for the selected filters" in w.value for w in at.warning)


def test_business_answers_search_removed_rel_buttons_and_prev_next() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception
    at.radio(key="no_nav_top").set_value("Business Answers").run(timeout=25)
    assert not at.exception

    # Search input removed
    assert all(ti.key != "ba_search" for ti in at.text_input)

    # Q01 boundary: Previous disabled, Next -> Q02
    assert at.session_state["ba_q_radio"] == "Q01"
    assert at.button(key="ba_prev").disabled is True
    at.button(key="ba_next").click().run(timeout=25)
    assert not at.exception
    assert at.session_state["ba_q_radio"] == "Q02"
    assert at.session_state["ba_active_q"] == "Q02"

    # Q03–Q06 related buttons removed; Prev/Next navigate reliably
    for qid in ("Q03", "Q04", "Q05", "Q06"):
        at.radio(key="ba_q_radio").set_value(qid).run(timeout=25)
        assert not at.exception
        assert all(b.key != f"ba_rel_{qid}" for b in at.button), f"ba_rel_{qid} should be removed"

    # Verify Q03 Prev->Q02, Next->Q03, Next->Q04
    at.button(key="qj_Q03").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q03"
    at.button(key="ba_prev").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q02"
    at.button(key="ba_next").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q03"
    at.button(key="ba_next").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q04"

    # Verify Q06 Prev->Q05, Next->Q06, Next->Q07 (and Q07 related button still exists)
    at.button(key="qj_Q06").click().run(timeout=25)
    at.button(key="ba_prev").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q05"
    at.button(key="ba_next").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q06"
    at.button(key="ba_next").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q07"
    assert any(b.key == "ba_rel_Q07" for b in at.button)

    # Q12 boundary: Next disabled, Prev -> Q11
    at.button(key="qj_Q12").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q12"
    assert at.button(key="ba_next").disabled is True
    at.button(key="ba_prev").click().run(timeout=25)
    assert at.session_state["ba_q_radio"] == "Q11"
