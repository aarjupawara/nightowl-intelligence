"""Complete Business Answers redesign — 3-level disclosure for Q01–Q12 (Task I)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_badge,
    render_evidence_expander,
    render_insight_box,
)
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import CITY_COLORS, LAVENDER, MINT, PEACH, ROSE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"

CATEGORIES: dict[str, list[str]] = {
    "Business Scale & Data Reliability": ["Q01", "Q10", "Q11"],
    "Revenue & Demand": ["Q02", "Q03", "Q04"],
    "Financial Sustainability": ["Q06", "Q07"],
    "Customer & Operational Performance": ["Q05", "Q08", "Q09"],
    "Experiment Effectiveness": ["Q12"],
}

QUESTION_INSIGHTS: dict[str, tuple[str, str, str]] = {
    "Q01": ("Cleaning retained 316,981 valid delivered orders from 340,249 raw rows (93.16%).", "Provides a rock-solid, deduplicated, test-free denominator for all downstream KPIs.", "Zero quarantined rows remain; 13/13 reconciliation assertions pass."),
    "Q02": ("Bengaluru (₹3.21 Cr) and Mumbai (₹2.92 Cr) generate 64.4% of post-launch net GMV.", "Top-line revenue concentration mirrors store-level night-order density.", "Treat Bengaluru & Mumbai differently from lower-density Gurugram & Hyderabad."),
    "Q03": ("Night orders represent 16.89% of all post-launch delivered orders (29,343 / 173,726).", "Late-night is already a meaningful demand slice (~1 in 6 orders).", "Prioritize making this 17% slice sustainable rather than blindly expanding or cutting."),
    "Q04": ("Night AOV (₹475.08) is ₹100.22 (17.4%) lower than Day AOV (₹575.30).", "Smaller baskets yield ~₹22 less gross margin per order before higher night rider fees.", "Test minimum-basket bundles / free-delivery thresholds to lift night AOV."),
    "Q05": ("Night on-time % (80.31%) exceeds Day (66.58%), but Night uses a 15m SLA vs. 10m Day.", "Day is actually faster at EVERY common absolute threshold (median 9.0m vs. 13.0m).", "Report both promised SLA % and absolute delivery-speed thresholds."),
    "Q06": ("Night loses −₹21.52/order (−₹6.32 L total) vs. Day +₹97.17/order (+₹1.40 Cr total).", "Night earns +₹48.71/order variable margin; the ₹20.61 L fixed ledger creates the loss.", "Contribution ≠ full accounting profit (overhead & refund recovery unavailable)."),
    "Q07": ("Hyderabad has the worst per-order night contribution (−₹52.14/order), just ahead of Gurugram (−₹50.65).", "Together they drive 83.8% of total night operating losses (−₹5.29 L of −₹6.32 L).", "Audit avoidable lease/shift costs and coverage before considering store consolidation."),
    "Q08": ("85.72% of post-launch night customers placed 2+ night orders.", "Complete-window retention is 34.95% (7d), 55.87% (14d), and 79.36% (28d).", "Strong repeat demand supports restructuring rather than blanket shutdown."),
    "Q09": ("Night refund rate (2.72%) is 0.91 pp higher than Day (1.81%) on parent-cohort GMV.", "Refund-adjusted sensitivity is kept separate because funding/recovery splits are missing.", "Monitor refund exposure alongside delivery lateness in night operations."),
    "Q10": ("3,702 excess duplicate rows removed (1,133 exact + 2,569 format-scrambled semantic).", "Deduplicating by order_id alone or DISTINCT * would miss scrambled duplicates or drop refunds.", "Semantic SHA-256 fingerprinting preserved all 10,005 valid refund events."),
    "Q11": ("102,224 raw rows carry explicit UTC timestamps (1:1 with source_system='legacy_pos').", "Converting UTC→IST shifts order dates, hours, night flags, and launch boundaries accurately.", "Prevents misclassifying pre-launch/daytime orders into post-launch night cohorts."),
    "Q12": ("Free delivery delivered 0.746706 vs. 0.650129 night orders/user (+14.86% lift, p=1.66e-10).", "Far below +66.37% break-even lift; variable contrib fell −₹12.48/user (−30.96%).", "End blanket ₹25 waiver and pilot targeted/threshold incentives instead."),
}


def _render_question_chart(qid: str) -> None:
    if qid == "Q02":
        df = pd.read_csv(OUT / "unit_economics_by_city.csv")
        g = df.groupby("city", as_index=False)["net_gmv_inr"].sum().sort_values("net_gmv_inr")
        fig = px.bar(g, x="net_gmv_inr", y="city", orientation="h", color="city", color_discrete_map=CITY_COLORS, text="net_gmv_inr")
        fig.update_traces(texttemplate="₹%{text:,.0f}", textposition="outside", cliponaxis=False)
        style_figure(fig, title="Post-Launch Net GMV by City (INR)", height=260, showlegend=False)
        fig.update_xaxes(range=[0, float(g["net_gmv_inr"].max()) * 1.24])
        st.plotly_chart(fig, width="stretch")
    elif qid == "Q03":
        wk = pd.read_csv(OUT / "weekly_business_trends.csv")
        wn = wk[(wk["is_post_launch_ist"] == True) & (wk["day_night_label"] == "Night")].sort_values("week_num")  # noqa: E712
        fig = px.bar(wn, x="week_num", y="delivered_orders", color_discrete_sequence=[LAVENDER], text="delivered_orders")
        fig.update_traces(texttemplate="%{text:,}", textposition="outside")
        style_figure(fig, title="Weekly Night Delivered Orders (Weeks 9–16)", xaxis_title="Week", yaxis_title="Orders", height=250, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q04":
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv")
        fig = px.bar(nd, x="day_night_label", y="aov_inr", color="day_night_label", color_discrete_map={"Night": LAVENDER, "Day": SKY}, text="aov_inr")
        fig.update_traces(texttemplate="₹%{text:,.2f}", textposition="outside")
        style_figure(fig, title="Average Order Value — Night vs. Day (Gross GMV)", yaxis_title="INR", height=240, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q05":
        sla = pd.read_csv(OUT / "delivery_sla_comparison.csv")
        sa = sla[sla["city"] == "ALL_CITIES"].set_index("day_night_label")
        tdf = pd.DataFrame([
            {"Threshold": "≤10 min", "Day": sa.loc["Day", "within_10m_pct"], "Night": sa.loc["Night", "within_10m_pct"]},
            {"Threshold": "≤15 min", "Day": sa.loc["Day", "within_15m_pct"], "Night": sa.loc["Night", "within_15m_pct"]},
            {"Threshold": "Vs SLA", "Day": sa.loc["Day", "on_time_vs_promised_pct"], "Night": sa.loc["Night", "on_time_vs_promised_pct"]},
        ]).melt(id_vars="Threshold", var_name="Window", value_name="Pct")
        fig = px.bar(tdf, x="Threshold", y="Pct", color="Window", barmode="group", color_discrete_map={"Day": SKY, "Night": LAVENDER}, text="Pct")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        style_figure(fig, title="Common-Threshold Speed vs. Promised SLA (%)", yaxis_title="% Delivered", height=260)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q06":
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv")
        fig = px.bar(nd, x="day_night_label", y="contribution_per_order_inr", color="day_night_label", color_discrete_map={"Night": ROSE, "Day": MINT}, text="contribution_per_order_inr")
        fig.update_traces(texttemplate="₹%{text:,.2f}", textposition="outside")
        fig.add_hline(y=0, line_dash="dash", line_color="#64748B")
        style_figure(fig, title="Official Contribution / Order — Night vs. Day (INR)", yaxis_title="INR / Order", height=250, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q07":
        cn = pd.read_csv(OUT / "unit_economics_by_city.csv")
        cn = cn[cn["day_night_label"] == "Night"].sort_values("contribution_per_order_inr")
        fig = px.bar(cn, x="contribution_per_order_inr", y="city", orientation="h", color="city", color_discrete_map=CITY_COLORS, text="contribution_per_order_inr")
        fig.update_traces(texttemplate="₹%{text:,.2f}/ord", textposition="outside", cliponaxis=False)
        fig.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig, title="Night Contribution per Order by City (INR)", height=260, showlegend=False)
        fig.update_xaxes(range=[-76, 10])
        st.plotly_chart(fig, width="stretch")
    elif qid == "Q08":
        ret = pd.read_csv(OUT / "customer_retention.csv")
        a = ret[ret["slice_type"] == "ALL"].iloc[0]
        rdf = pd.DataFrame({
            "Window": ["7-day eligible", "14-day eligible", "28-day eligible", "Official Q08"],
            "Pct": [a["retention_7d_pct"], a["retention_14d_pct"], a["retention_28d_pct"], a["official_repeat_rate_pct"]],
        })
        fig = px.bar(rdf, x="Window", y="Pct", color_discrete_sequence=[MINT], text="Pct")
        fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        style_figure(fig, title="Night Repeat Rate Across Eligible Observation Windows (%)", yaxis_title="%", height=250, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q09":
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv")
        fig = px.bar(nd, x="day_night_label", y="refund_rate_pct", color="day_night_label", color_discrete_map={"Night": PEACH, "Day": SKY}, text="refund_rate_pct")
        fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        style_figure(fig, title="Refunded GMV % of Gross GMV (Parent Cohort)", yaxis_title="%", height=240, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q10":
        dup = pd.read_csv(OUT / "duplicate_removal_summary.csv")
        fig = px.bar(dup, x="status", y="row_count", color="dup_classification", barmode="stack", color_discrete_map={"EXACT_DUPLICATE": LAVENDER, "SEMANTIC_DUPLICATE": SKY}, text="row_count")
        fig.update_traces(texttemplate="%{text:,}", textposition="inside")
        style_figure(fig, title="Excess Duplicates Removed by Status (Exact vs. Semantic)", height=250)
        st.plotly_chart(fig, use_container_width=True)
    elif qid == "Q12":
        wk = pd.read_csv(OUT / "experiment_weekly_effects.csv").sort_values("week_num")
        fig = go.Figure(go.Scatter(x=wk["week_num"], y=wk["orders_rel_lift_pct"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), text=[f"{v:+.1f}%" for v in wk["orders_rel_lift_pct"]]))
        fig.add_hline(y=0, line_dash="dash", line_color="#A63E45")
        style_figure(fig, title="Weekly Free-Delivery Lift (%) — W9 to W16", xaxis_title="Week", yaxis_title="Lift (%)", height=250, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)


def render_business_answers() -> None:
    ba_path = OUT / "business_answers.csv"
    ver_path = OUT / "business_answer_verification.csv"
    if not ba_path.exists() or not ver_path.exists():
        st.warning("Official business answers not found. Run `scripts/run_business_answers.py`.")
        return

    ba_df = pd.read_csv(ba_path)
    ver_df = pd.read_csv(ver_path)
    merged = ba_df.merge(ver_df[["question_id", "sql_numeric", "pandas_independent_numeric", "abs_diff", "tolerance"]], on="question_id", how="left")
    by_id = merged.set_index("question_id")

    st.markdown(
        f"""
        <div class="no-hero">
            <div style="font-size:0.75rem;font-weight:700;color:#6250A5;letter-spacing:0.08em;text-transform:uppercase;">
                {get_requirement('M3').eyebrow}
            </div>
            <h1 style="margin:0.15rem 0 0.3rem 0;font-size:1.7rem;font-weight:800;">Twelve Verified Business Answers</h1>
            <p style="margin:0;color:#64748B;font-size:0.9rem;">
                Direct answers are immediately visible below; SQL queries, methodology, and independent Pandas checks (0.0 diff on all 12) live inside expandable evidence panels.
            </p>
            <div style="margin-top:0.55rem;">{render_badge('12/12 Independent PASS', 'ok')}{render_badge('Exploratory Filters Do Not Alter Official Answers', 'info')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Apply direct Quick Find jump to a specific question BEFORE filter widgets instantiate
    if "_pending_ba_q" in st.session_state:
        target_q = st.session_state.pop("_pending_ba_q")
        st.session_state["ba_active_q"] = target_q
        st.session_state["ba_q_radio"] = target_q
        st.session_state["ba_cat"] = "All Categories"
        st.session_state["ba_search"] = ""

    c_cat, c_search = st.columns([2, 1.3])
    with c_cat:
        sel_cat = st.selectbox("Category", ["All Categories"] + list(CATEGORIES.keys()), key="ba_cat")
    with c_search:
        q_search = st.text_input("Search questions", placeholder="e.g., refund, UTC, lift, city...", key="ba_search").strip().lower()

    if sel_cat == "All Categories":
        q_pool = [f"Q{i:02d}" for i in range(1, 13)]
    else:
        q_pool = CATEGORIES[sel_cat]
    if q_search:
        q_pool = [
            qid for qid in q_pool
            if q_search in str(by_id.loc[qid, "official_question"]).lower()
            or q_search in str(by_id.loc[qid, "answer"]).lower()
            or q_search in qid.lower()
        ]
    if not q_pool:
        st.info("No official questions match your search. Clear search or choose All Categories.")
        return

    if st.session_state.get("ba_active_q") not in q_pool:
        st.session_state["ba_active_q"] = q_pool[0]

    sel_q = st.radio("Jump to question", q_pool, horizontal=True, index=q_pool.index(st.session_state["ba_active_q"]), key="ba_q_radio")
    st.session_state["ba_active_q"] = sel_q

    # Prev / Next navigation
    idx = q_pool.index(sel_q)
    nav_l, _, nav_r = st.columns([1, 4, 1])
    with nav_l:
        if idx > 0 and st.button(f"← {q_pool[idx-1]}", key="ba_prev"):
            st.session_state["ba_active_q"] = q_pool[idx - 1]
            st.rerun()
    with nav_r:
        if idx < len(q_pool) - 1 and st.button(f"{q_pool[idx+1]} →", key="ba_next"):
            st.session_state["ba_active_q"] = q_pool[idx + 1]
            st.rerun()

    row = by_id.loc[sel_q]
    what, why, action = QUESTION_INSIGHTS.get(sel_q, ("Verified directly from official SQL.", "", ""))

    st.markdown(
        f"""
        <div class="no-answer-hero">
            <div>{render_badge(sel_q, 'accent')}{render_badge(f"Verification: {row['verification_status']}", 'ok')}{render_badge(f"Unit: {row['unit']}", 'info')}</div>
            <div style="font-size:1.08rem;font-weight:700;color:#263247;margin-top:0.55rem;">{row['official_question']}</div>
            <div class="no-answer-big">{row['answer']}</div>
            <div style="font-size:0.8rem;color:#64748B;">Official scope: <strong>{row['scope']}</strong> · SQL: <code>{row['sql_file']}</code></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_question_chart(sel_q)
    render_insight_box(what, why, action, tone="neutral")

    # Related-question & deep-dive links (Task 15)
    rel_map = {
        "Q03": ("Compare night demand to profitability (Q06) →", "Q06"),
        "Q04": ("See how basket size impacts contribution (Q06) →", "Q06"),
        "Q05": ("Inspect refund rates alongside delivery (Q09) →", "Q09"),
        "Q06": ("Which city has the worst night margin? (Q07) →", "Q07"),
        "Q07": ("Open City Intelligence Workspace →", "CITY"),
        "Q08": ("Explore Customer Retention Cohorts →", "CUST"),
        "Q12": ("Open Experiment Intelligence Lab →", "EXP"),
    }
    if sel_q in rel_map:
        r_lbl, r_tgt = rel_map[sel_q]
        if st.button(r_lbl, key=f"ba_rel_{sel_q}"):
            if r_tgt.startswith("Q"):
                st.session_state["ba_active_q"] = r_tgt
            elif r_tgt == "CITY":
                st.session_state["_pending_nav_top"] = "Analytics"
                st.session_state["_pending_nav_sub_analytics"] = "City Intelligence"
            elif r_tgt == "CUST":
                st.session_state["_pending_nav_top"] = "Analytics"
                st.session_state["_pending_nav_sub_analytics"] = "Customer Intelligence"
            elif r_tgt == "EXP":
                st.session_state["_pending_nav_top"] = "Analytics"
                st.session_state["_pending_nav_sub_analytics"] = "Experiment Intelligence"
            st.rerun()

    sql_file = REPO_ROOT / str(row["sql_file"])
    sql_txt = sql_file.read_text(encoding="utf-8") if sql_file.exists() else None
    render_evidence_expander(
        f"View SQL query, calculation methodology & independent verification ({sel_q})",
        df=pd.DataFrame([row.to_dict()]),
        filename=f"nightowl_{sel_q}_evidence.csv",
        methodology=f"SQL numeric: `{row['sql_numeric']}` · Independent Pandas numeric: `{row['pandas_independent_numeric']}` · Abs diff: `{row['abs_diff']}` (tolerance ≤ `{row['tolerance']}`).",
        sql_text=sql_txt,
        limitation="Locked to official competition definition (`data/raw/questions.md`). Exploratory filters live under Analytics.",
        key_suffix=f"ba_{sel_q}",
    )

    with st.expander("View all 12 official answers index (compact summary + CSV download)"):
        st.dataframe(ba_df[["question_id", "official_question", "answer", "unit", "verification_status"]], use_container_width=True, hide_index=True)
        st.download_button(
            "Download All 12 Official Answers (CSV)",
            data=ba_df.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_official_12_business_answers.csv",
            mime="text/csv",
            key="ba_dl_all",
        )
