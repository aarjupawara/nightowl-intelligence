"""NightOwl Intelligence V7 — Clean Light Pastel Decision Intelligence Platform (Phase 8.5)."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.components.ask_nightowl import render_ask_nightowl  # noqa: E402
from dashboard.components.bonus_insights import render_bonus_insights  # noqa: E402
from dashboard.components.business_answers import render_business_answers  # noqa: E402
from dashboard.components.city_intelligence import render_city_intelligence  # noqa: E402
from dashboard.components.comparison_workspace import render_comparison_workspace  # noqa: E402
from dashboard.components.customer_intelligence import render_customer_intelligence  # noqa: E402
from dashboard.components.decision_studio import render_decision_studio  # noqa: E402
from dashboard.components.executive_overview import render_executive_overview  # noqa: E402
from dashboard.components.experiment_intelligence import render_experiment_intelligence  # noqa: E402
from dashboard.components.financial_intelligence import render_financial_intelligence  # noqa: E402
from dashboard.components.operational_intelligence import render_operational_intelligence  # noqa: E402
from dashboard.components.reports_hub import render_reports_hub  # noqa: E402
from dashboard.components.story_mode import render_story_mode  # noqa: E402
from dashboard.requirement_registry import GROUP_TITLES, REQUIREMENT_ENTRIES, search_requirements  # noqa: E402
from src.config_loader import get_data_sources_config, get_project_config  # noqa: E402

TOP_NAV = [
    "Overview",
    "Business Answers",
    "Analytics",
    "Decision Studio",
    "Bonus Insights",
    "Ask AI",
    "Reports",
]

ANALYTICS_SUB = [
    "Financial Intelligence",
    "City Intelligence",
    "Comparison Workspace",
    "Experiment Intelligence",
    "Customer Intelligence",
    "Operational Intelligence",
]

REPORTS_SUB = [
    "CFO Memo & Downloads",
    "Data Trust Center",
    "AI Judgment & Evaluation",
    "Metric Dictionary",
    "Limitations & Methodology",
]

QUICK_SEARCH_TARGETS: list[tuple[str, str, str | None, str | None]] = [
    (e.quick_find_label, e.top_nav, e.sub_nav, e.question_id) for e in REQUIREMENT_ENTRIES
]

# Legacy direct jump list (kept inside collapsed sidebar for power users & regression AppTest parity!)
LEGACY_MAP: dict[str, tuple[str, str | None]] = {
    "Executive Command Center": ("Overview", None),
    "Decision Intelligence Studio": ("Decision Studio", None),
    "Financial Intelligence": ("Analytics", "Financial Intelligence"),
    "Experiment Intelligence Lab": ("Analytics", "Experiment Intelligence"),
    "Customer Intelligence": ("Analytics", "Customer Intelligence"),
    "Operational Intelligence": ("Analytics", "Operational Intelligence"),
    "Verified Business Answers": ("Business Answers", None),
    "Data Trust Center": ("Reports", "Data Trust Center"),
    "Ask NightOwl": ("Ask AI", None),
}


def check_data_availability() -> tuple[bool, int, int, str]:
    sources_cfg = get_data_sources_config()
    files = sources_cfg.get("files", {})
    present = sum(1 for spec in files.values() if (REPO_ROOT / spec["path"]).exists())
    manifest_exists = (REPO_ROOT / "data" / "raw" / "download_manifest.json").exists()
    return manifest_exists, present, len(files), sources_cfg["dataset"]["version"]


def inject_theme_css() -> None:
    css_path = Path(__file__).resolve().parent / "styles" / "theme.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def main() -> None:
    cfg = get_project_config()
    st.set_page_config(
        page_title=cfg["app"]["page_title"],
        page_icon="🦉",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_theme_css()

    # Apply any pending navigation jump BEFORE widgets instantiate (avoids StreamlitAPIException)
    if "_pending_nav_top" in st.session_state:
        st.session_state["no_nav_top"] = st.session_state.pop("_pending_nav_top")
    if "_pending_nav_sub_analytics" in st.session_state:
        st.session_state["no_nav_sub_analytics"] = st.session_state.pop("_pending_nav_sub_analytics")
    if "_pending_nav_sub_reports" in st.session_state:
        st.session_state["no_nav_sub_reports"] = st.session_state.pop("_pending_nav_sub_reports")

    if "no_nav_top" not in st.session_state:
        st.session_state["no_nav_top"] = "Overview"
    if "no_nav_sub_analytics" not in st.session_state:
        st.session_state["no_nav_sub_analytics"] = "Financial Intelligence"
    if "no_nav_sub_reports" not in st.session_state:
        st.session_state["no_nav_sub_reports"] = "CFO Memo & Downloads"
    if "_last_legacy_sel" not in st.session_state:
        st.session_state["_last_legacy_sel"] = "Executive Command Center"

    _, present_files, total_files, dataset_version = check_data_availability()

    # Collapsed sidebar preserves direct legacy jump & dataset status without cluttering main view
    with st.sidebar:
        st.markdown("### 🦉 Quick Jump")
        st.caption(f"NightOwl V{cfg['project']['version']} · Public Aggregate Mode")
        legacy_sel = st.radio("Direct View", list(LEGACY_MAP.keys()), index=0, key="no_legacy_radio")
        if legacy_sel != st.session_state["_last_legacy_sel"]:
            st.session_state["_last_legacy_sel"] = legacy_sel
            top_t, sub_t = LEGACY_MAP[legacy_sel]
            st.session_state["_pending_nav_top"] = top_t
            if top_t == "Analytics" and sub_t:
                st.session_state["_pending_nav_sub_analytics"] = sub_t
            elif top_t == "Reports" and sub_t:
                st.session_state["_pending_nav_sub_reports"] = sub_t
            st.rerun()
        st.divider()
        st.caption(f"Dataset: Zippto Night Owl {dataset_version}")
        st.caption(f"Local raw files: {present_files}/{total_files} (not required in public mode)")
        st.caption(f"Timezone: {cfg['time']['timezone']} ({cfg['time']['timezone_abbr']})")

    # Distraction-free Executive Story Mode (reuses verified components, zero auto-advance)
    if st.session_state.get("no_story_active"):
        render_story_mode()
        return

    # --- 3-Row SaaS Header Hierarchy ---
    # Row 1: Application Branding + Operating Mode Badges + Quick Jump
    with st.container(key="no_row_brand"):
        br_l, br_m, br_r = st.columns([3.0, 2.0, 1.05], vertical_alignment="center")
        with br_l:
            st.markdown(
                """
                <div class="no-brand-bar">
                    <div class="no-brand-left">
                        <div class="no-logo-mark">NO</div>
                        <div>
                            <div class="no-brand-title">NightOwl Intelligence</div>
                            <div class="no-brand-sub">Turning Late-Night Orders into Sustainable Business Decisions</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with br_m:
            st.markdown(
                f"""
                <div class="no-brand-meta">
                    <span class="no-badge no-badge-ok">Public Aggregate Mode · Zero API Key</span>
                    <span class="no-badge no-badge-info">Zippto {dataset_version} · IST</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with br_r:
            with st.popover("⌕ Quick Jump", width="stretch"):
                qs = st.text_input(
                    "Find requirement, Q#, bonus, or topic",
                    placeholder="e.g. M2, Q6, B2, forecast, CFO, AI judgment...",
                    key="qj_in",
                ).strip()
                grouped = search_requirements(qs)
                total_matches = sum(len(v) for v in grouped.values())
                if total_matches == 0:
                    st.caption("No matching requirement or destination found.")
                else:
                    first_rendered = True
                    for g_key in ("A", "B", "C", "D"):
                        items = grouped[g_key]
                        if not items:
                            continue
                        cls = "no-qf-group no-qf-group-first" if first_rendered else "no-qf-group"
                        first_rendered = False
                        st.markdown(f'<div class="{cls}">{GROUP_TITLES[g_key]}</div>', unsafe_allow_html=True)
                        for entry in items:
                            if st.button(entry.quick_find_label, key=f"qj_{entry.req_id}", width="stretch"):
                                st.session_state["_pending_nav_top"] = entry.top_nav
                                if entry.top_nav == "Analytics" and entry.sub_nav:
                                    st.session_state["_pending_nav_sub_analytics"] = entry.sub_nav
                                elif entry.top_nav == "Reports" and entry.sub_nav:
                                    st.session_state["_pending_nav_sub_reports"] = entry.sub_nav
                                if entry.question_id:
                                    st.session_state["_pending_ba_q"] = entry.question_id
                                st.rerun()
                            if entry.supporting and (qs or g_key in {"A", "C"}):
                                st.markdown(f'<div class="no-qf-sub">{entry.supporting}</div>', unsafe_allow_html=True)

    # Row 2: Clean SaaS Primary Navigation Bar
    with st.container(key="no_row_primary_nav"):
        active_top = st.radio(
            "Primary Navigation",
            TOP_NAV,
            horizontal=True,
            key="no_nav_top",
            label_visibility="collapsed",
        )

    # --- Route cleanly to redesigned modules (Row 3 renders contextual sub-nav where relevant) ---
    if active_top == "Overview":
        render_executive_overview()
        return
    if active_top == "Business Answers":
        render_business_answers()
        return
    if active_top == "Analytics":
        with st.container(key="no_row_sub_nav"):
            sub = st.radio(
                "Analytics Section",
                ANALYTICS_SUB,
                horizontal=True,
                key="no_nav_sub_analytics",
                label_visibility="collapsed",
            )
        if sub == "Financial Intelligence":
            render_financial_intelligence()
        elif sub == "City Intelligence":
            render_city_intelligence()
        elif sub == "Comparison Workspace":
            render_comparison_workspace()
        elif sub == "Experiment Intelligence":
            render_experiment_intelligence()
        elif sub == "Customer Intelligence":
            render_customer_intelligence()
        else:
            render_operational_intelligence()
        return
    if active_top == "Decision Studio":
        render_decision_studio()
        return
    if active_top == "Bonus Insights":
        render_bonus_insights()
        return
    if active_top == "Ask AI":
        render_ask_nightowl()
        return
    if active_top == "Reports":
        with st.container(key="no_row_sub_nav"):
            sub_r = st.radio(
                "Reports Section",
                REPORTS_SUB,
                horizontal=True,
                key="no_nav_sub_reports",
                label_visibility="collapsed",
            )
        render_reports_hub(sub_r)


if __name__ == "__main__":
    main()
