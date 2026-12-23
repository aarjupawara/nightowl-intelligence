"""Tests for Ask NightOwl intent routing, tools, parity, follow-ups, and API fallback."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from ai.intent_router import route_question
from ai.parameter_validator import validate_parameters
from ai.provider_adapter import explain_with_optional_llm
from ai.query_executor import execute_tool, is_local_warehouse_available
from ai.response_generator import NightOwlCopilot
from ai.session_context import SessionContext


def test_official_12_questions_verified() -> None:
    cop = NightOwlCopilot(mode="public")
    expected = {
        "Q01": "316,981",
        "Q02": "32,123,771.74",
        "Q03": "16.8904%",
        "Q04": "475.08",
        "Q05": "80.3122%",
        "Q06": "-21.52",
        "Q07": "Hyderabad",
        "Q08": "85.7159%",
        "Q09": "2.7188%",
        "Q10": "3,702",
        "Q11": "102,224",
        "Q12": "0.746706",
    }
    for qid, token in expected.items():
        r = cop.answer(f"Show official answer {qid}", allow_llm=False)
        assert r.execution_status == "ok", f"{qid} failed: {r.answer_summary}"
        assert r.tool_id == "TOOL_OFFICIAL_ANSWERS"
        assert token in r.answer_summary, f"{qid} missing {token}: {r.answer_summary}"


def test_metric_aliases_and_parameter_validation() -> None:
    assert route_question("What is the average basket value?").tool_id == "TOOL_OFFICIAL_ANSWERS"
    assert route_question("Show Bangalore night profitability").params["city"] == "Bengaluru"
    assert route_question("Show Bombay night margin").params["city"] == "Mumbai"

    bad_city = validate_parameters("TOOL_CITY_PROFITABILITY", {"city": "Delhi"})
    assert not bad_city.valid

    bad_wk = validate_parameters("TOOL_FILTERED_CUBE", {"week_num": 99})
    assert not bad_wk.valid

    bad_close = validate_parameters("TOOL_SCENARIO_SIM", {"store_count": 0, "volume_change_pct": 0.0})
    assert not bad_close.valid


def test_unsupported_filter_combination_not_dropped() -> None:
    res = execute_tool("TOOL_CUSTOMER_REPEAT", {"city": "Hyderabad", "experiment_group": "free_delivery", "week_num": 10}, mode="public")
    assert not res["ok"]
    assert "not precomputed" in res["error"]


def test_scenario_simulation_and_negative_discount_rejection() -> None:
    cop = NightOwlCopilot(mode="public")
    ok_res = cop.answer("What happens if night orders increase by 20%?", allow_llm=False)
    assert ok_res.execution_status == "ok"
    assert "-345,656" in ok_res.answer_summary

    bad_disc = cop.answer("What if discounts decrease by INR 15?", allow_llm=False)
    assert bad_disc.execution_status == "error"
    assert "between 0 and AOV" in bad_disc.answer_summary


def test_multi_turn_followup_and_reset() -> None:
    cop = NightOwlCopilot(mode="public")
    ctx = SessionContext()
    r1 = cop.answer("Show Hyderabad night profitability.", ctx=ctx, allow_llm=False)
    r2 = cop.answer("Compare it with Bengaluru.", ctx=ctx, allow_llm=False)
    r3 = cop.answer("What if order volume increases by 20%?", ctx=ctx, allow_llm=False)
    assert r1.execution_status == "ok"
    assert r2.execution_status == "ok" and "Hyderabad" in r2.answer_summary and "Bengaluru" in r2.answer_summary
    assert r3.execution_status == "ok" and any("Hyderabad" in s for s in r3.inherited_context)

    ctx.reset()
    assert ctx.last_city is None and ctx.history == []


def test_missing_key_and_api_timeout_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    txt, status = explain_with_optional_llm("q", "facts")
    assert txt is None and status == "deterministic_fallback_no_api_key"

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fake-key-for-mock-only")
    with patch("urllib.request.urlopen", side_effect=TimeoutError("simulated timeout")):
        txt2, status2 = explain_with_optional_llm("q", "facts")
    assert txt2 is None and status2 == "deterministic_fallback_llm_error"


@pytest.mark.dataset
def test_public_local_duckdb_parity() -> None:
    if not is_local_warehouse_available():
        pytest.skip("Local DuckDB warehouse not present")
    for params in [
        {"day_night": "Both"},
        {"city": "Hyderabad", "day_night": "Night", "week_num": 12},
        {"city": "Bengaluru", "day_night": "Night", "week_num": 9, "experiment_group": "free_delivery"},
    ]:
        pub = execute_tool("TOOL_FILTERED_CUBE", params, mode="public")["summary_metrics"]
        loc = execute_tool("TOOL_FILTERED_CUBE", params, mode="local_duckdb")["summary_metrics"]
        assert pub == loc


def test_streamlit_all_9_pages_smoke() -> None:
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    app_path = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")
    pages = [
        "Executive Command Center",
        "Decision Intelligence Studio",
        "Financial Intelligence",
        "Experiment Intelligence Lab",
        "Customer Intelligence",
        "Operational Intelligence",
        "Verified Business Answers",
        "Data Trust Center",
        "Ask NightOwl",
    ]
    for p in pages:
        at = AppTest.from_file(app_path, default_timeout=25)
        at.run()
        at.sidebar.radio[0].set_value(p).run()
        assert not at.exception, f"Page {p!r} raised exception: {at.exception}"
