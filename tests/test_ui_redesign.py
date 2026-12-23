"""Phase 8.5 UI/UX redesign navigation, progressive disclosure & pastel theme checks."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")


def test_top_navigation_and_all_subpages() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=25).run()
    assert not at.exception

    for top_page in ["Overview", "Business Answers", "Decision Studio", "Bonus Insights", "Ask AI", "Reports", "Analytics"]:
        at.radio(key="no_nav_top").set_value(top_page).run(timeout=25)
        assert not at.exception, f"Top nav {top_page!r} raised: {at.exception}"

    # Verify Analytics sub-navigation (incl. new City Intelligence & Comparison Workspace!)
    at.radio(key="no_nav_top").set_value("Analytics").run(timeout=25)
    for sub in ["Financial Intelligence", "City Intelligence", "Comparison Workspace", "Experiment Intelligence", "Customer Intelligence", "Operational Intelligence"]:
        at.radio(key="no_nav_sub_analytics").set_value(sub).run(timeout=25)
        assert not at.exception, f"Analytics sub {sub!r} raised: {at.exception}"

    # Verify Reports sub-navigation (incl. new Metric Dictionary!)
    at.radio(key="no_nav_top").set_value("Reports").run(timeout=25)
    for sub in ["CFO Memo & Downloads", "Data Trust Center", "AI Judgment & Evaluation", "Metric Dictionary", "Limitations & Methodology"]:
        at.radio(key="no_nav_sub_reports").set_value(sub).run(timeout=25)
        assert not at.exception, f"Reports sub {sub!r} raised: {at.exception}"

    # Verify Executive Story Mode launch & exit
    at.radio(key="no_nav_top").set_value("Overview").run(timeout=25)
    at.button(key="ov_launch_story").click().run(timeout=25)
    assert not at.exception
    at.button(key="sm_next").click().run(timeout=25)
    assert not at.exception
    at.button(key="sm_exit").click().run(timeout=25)
    assert not at.exception


def test_design_system_files_and_theme() -> None:
    root = Path(__file__).resolve().parent.parent
    for rel in [
        "dashboard/styles/design_tokens.py",
        "dashboard/styles/theme.css",
        "dashboard/styles/chart_theme.py",
        "dashboard/components/ui_components.py",
        "dashboard/components/bonus_insights.py",
        "dashboard/components/reports_hub.py",
    ]:
        assert (root / rel).exists(), f"Missing {rel}"
    cfg = (root / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert 'base = "light"' in cfg
    assert "#6250A5" in cfg
