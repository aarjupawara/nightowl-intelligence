"""Tests for all 12 official business answers, privacy, and live dashboard rendering."""

from __future__ import annotations

import pandas as pd

from src.config_loader import PROJECT_ROOT

OUT = PROJECT_ROOT / "outputs"


def test_all_12_business_answers_verified_zero_diff() -> None:
    ba = pd.read_csv(OUT / "business_answers.csv")
    ver = pd.read_csv(OUT / "business_answer_verification.csv")
    assert len(ba) == 12
    assert len(ver) == 12
    assert (ba["verification_status"] == "PASS").all()
    assert (ver["status"] == "PASS").all()
    assert (ver["abs_diff"] == 0.0).all()
    for i in range(1, 13):
        assert (PROJECT_ROOT / "sql" / "business_questions" / f"Q{i:02d}.sql").exists()


def test_phase3_public_outputs_contain_no_pii() -> None:
    csv_files = [
        "business_answers.csv",
        "business_answer_verification.csv",
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
        "unit_economics_by_hour.csv",
        "unit_economics_city_hour.csv",
        "store_profitability.csv",
        "store_break_even.csv",
        "promotion_performance.csv",
        "financial_waterfall.csv",
        "order_outcome_summary.csv",
        "operational_metrics.csv",
        "weekly_business_trends.csv",
        "experiment_q12_summary.csv",
    ]
    for name in csv_files:
        p = OUT / name
        assert p.exists(), f"Missing Phase 3 output: {p}"
        df = pd.read_csv(p)
        for forbidden in ("customer_id", "order_id", "refund_order_id", "rider_id"):
            assert forbidden not in df.columns, f"PII/ID column {forbidden} leaked in {name}"


def test_dashboard_live_pages_render_without_exceptions() -> None:
    from streamlit.testing.v1 import AppTest

    app_file = str(PROJECT_ROOT / "dashboard" / "app.py")
    at = AppTest.from_file(app_file).run(timeout=20)
    assert len(at.exception) == 0
    for page_name in ["Executive Command Center", "Financial Intelligence", "Verified Business Answers", "Data Trust Center"]:
        at.sidebar.radio[0].set_value(page_name).run(timeout=20)
        assert len(at.exception) == 0, f"Exception on page {page_name}: {at.exception}"
