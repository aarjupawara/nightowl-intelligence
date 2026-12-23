"""NightOwl Intelligence V7.0 — Phase 0 Streamlit Foundation Skeleton.

This skeleton verifies branding, midnight-navy theme, navigation structure,
configuration loading, and local raw data availability. It intentionally displays
NO fabricated analytical KPIs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

# Ensure repository root is importable when invoked via `streamlit run dashboard/app.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.components.ask_nightowl import render_ask_nightowl  # noqa: E402
from dashboard.components.business_answers import render_business_answers  # noqa: E402
from dashboard.components.customer_intelligence import render_customer_intelligence  # noqa: E402
from dashboard.components.data_trust_center import render_data_trust_center  # noqa: E402
from dashboard.components.decision_studio import render_decision_studio  # noqa: E402
from dashboard.components.executive_overview import render_executive_overview  # noqa: E402
from dashboard.components.experiment_intelligence import render_experiment_intelligence  # noqa: E402
from dashboard.components.financial_intelligence import render_financial_intelligence  # noqa: E402
from dashboard.components.operational_intelligence import render_operational_intelligence  # noqa: E402
from src.config_loader import (  # noqa: E402
    get_cost_policies_config,
    get_data_sources_config,
    get_project_config,
)

PAGES = [
    ("Executive Command Center", "Phase 5 (LIVE)", "Cross-functional executive summary and evidence-backed business alerts."),
    ("Decision Intelligence Studio", "Phase 5 (LIVE)", "28-day demand forecast, profitability simulator, break-even, fee & store scenarios, recommendations."),
    ("Financial Intelligence", "Phase 3 (LIVE)", "Unit economics by city and hour band, waterfalls, break-even, promos & sensitivity."),
    ("Experiment Intelligence Lab", "Phase 4 (LIVE)", "Free-delivery vs. control significance, CIs, novelty evidence, break-even & spillover."),
    ("Customer Intelligence", "Phase 4 (LIVE)", "Night repeat rates, cohort retention, segmentation, promos & daytime behavior."),
    ("Operational Intelligence", "Phase 4 (LIVE)", "Cancellations, SLA vs. actual speed, observed rider workload & refund-delay associations."),
    ("Verified Business Answers", "Phase 3 (LIVE)", "All 12 official business questions with reproducible SQL & independent verification."),
    ("Data Trust Center", "Phase 2 (LIVE)", "Production cleaning audit, reconciliation, lineage metrics, and M1 answers."),
    ("Ask NightOwl", "Phase 6 (LIVE)", "Grounded hybrid AI copilot with 26 allowlisted tools, BM25 retrieval & guardrails."),
]


def check_data_availability() -> tuple[bool, int, int, str]:
    """Return (manifest_exists, present_count, total_expected, dataset_version)."""
    sources_cfg = get_data_sources_config()
    files = sources_cfg.get("files", {})
    present = sum(1 for spec in files.values() if (REPO_ROOT / spec["path"]).exists())
    manifest_exists = (REPO_ROOT / "data" / "raw" / "download_manifest.json").exists()
    return manifest_exists, present, len(files), sources_cfg["dataset"]["version"]


def inject_theme_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0B1120;
            color: #F8FAFC;
        }
        [data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        .no-card {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 1.15rem 1.35rem;
            margin-bottom: 1rem;
        }
        .no-badge {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: rgba(99, 102, 241, 0.18);
            color: #A5B4FC;
            border: 1px solid rgba(99, 102, 241, 0.35);
        }
        .no-badge-ok {
            background: rgba(16, 185, 129, 0.16);
            color: #6EE7B7;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }
        .no-badge-warn {
            background: rgba(245, 158, 11, 0.16);
            color: #FCD34D;
            border: 1px solid rgba(245, 158, 11, 0.35);
        }
        .no-hero-title {
            font-size: 2rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            background: linear-gradient(90deg, #F8FAFC 0%, #06B6D4 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.2rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    cfg = get_project_config()
    cost_cfg = get_cost_policies_config()

    st.set_page_config(
        page_title=cfg["app"]["page_title"],
        page_icon="🦉",
        layout=cfg["app"]["layout"],
    )
    inject_theme_css()

    manifest_ok, present_files, total_files, dataset_version = check_data_availability()

    with st.sidebar:
        st.markdown("### 🦉 NightOwl Intelligence")
        st.caption(f"V{cfg['project']['version']} · Phase 6 Complete")
        st.divider()
        selected_page = st.radio(
            "Navigation (Planned Modules)",
            [p[0] for p in PAGES],
            index=0,
        )
        st.divider()
        badge_cls = "no-badge-ok" if present_files == total_files else "no-badge-warn"
        status_label = "Raw Data Ready" if present_files == total_files else "Raw Data Missing"
        st.markdown(
            f'<span class="no-badge {badge_cls}">{status_label} ({present_files}/{total_files})</span>',
            unsafe_allow_html=True,
        )
        st.caption(f"Dataset: Zippto Night Owl {dataset_version}")
        st.caption(f"Timezone: {cfg['time']['timezone']} ({cfg['time']['timezone_abbr']})")

    st.markdown('<div class="no-hero-title">NightOwl Intelligence V7.0</div>', unsafe_allow_html=True)
    st.markdown(f"*{cfg['project']['tagline']}*")
    st.markdown(
        '<span class="no-badge no-badge-ok">PHASE 6 — 9/9 ENTERPRISE PAGES LIVE</span> '
        '<span class="no-badge">ASK NIGHTOWL + M1–M4 + BONUSES 1–3</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    if selected_page == "Executive Command Center":
        render_executive_overview()
        return
    if selected_page == "Decision Intelligence Studio":
        render_decision_studio()
        return
    if selected_page == "Financial Intelligence":
        render_financial_intelligence()
        return
    if selected_page == "Experiment Intelligence Lab":
        render_experiment_intelligence()
        return
    if selected_page == "Customer Intelligence":
        render_customer_intelligence()
        return
    if selected_page == "Operational Intelligence":
        render_operational_intelligence()
        return
    if selected_page == "Verified Business Answers":
        render_business_answers()
        return
    if selected_page == "Data Trust Center":
        render_data_trust_center()
        return
    if selected_page == "Ask NightOwl":
        render_ask_nightowl()
        return

    page_info = next(p for p in PAGES if p[0] == selected_page)
    st.markdown(
        f"""
        <div class="no-card">
            <h3 style="margin-top:0;color:#F8FAFC;">{page_info[0]}</h3>
            <p style="color:#94A3B8;margin-bottom:0.5rem;">{page_info[2]}</p>
            <span class="no-badge">Target: {page_info[1]}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.info(
        "This analytical module is scheduled for a subsequent phase. "
        "Switch to **Data Trust Center** in the sidebar to inspect live Phase 2 production audit metrics."
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Data Availability Status")
        st.write(f"- **Dataset version:** Zippto Night Owl `{dataset_version}`")
        st.write(f"- **Local source files present:** `{present_files} / {total_files}`")
        st.write(f"- **Download manifest verified:** `{'Yes' if manifest_ok else 'No'}`")
        if manifest_ok:
            manifest = json.loads((REPO_ROOT / "data" / "raw" / "download_manifest.json").read_text(encoding="utf-8"))
            st.write(f"- **Archive SHA-256:** `{manifest['archive_sha256'][:16]}...`")
        st.write(f"- **DuckDB warehouse:** `Pending (Phase 1)`")

    with col2:
        st.markdown("#### Verified Official Configuration")
        params = cost_cfg["parameters"]
        st.write(f"- **Night window:** `00:00` inclusive to `04:00` exclusive `{cfg['time']['timezone_abbr']}`")
        st.write(f"- **Launch date:** `{cfg['time']['launch_date_ist']}` (Week `{cfg['time']['launch_week_number']}`)")
        st.write(f"- **Goods gross margin:** `{params['gross_margin_on_goods']}`")
        st.write(f"- **Packaging cost / order:** `INR {params['packaging_cost_per_order']:.2f}`")
        st.write(f"- **Night-store cost / store-night:** `INR {params['night_store_cost_per_store_per_night_inr']:,.2f}`")
        st.write(f"- **Experiment groups:** `{', '.join(cfg['entities']['experiment_groups'])}`")


if __name__ == "__main__":
    main()
