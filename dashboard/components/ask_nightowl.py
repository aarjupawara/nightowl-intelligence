"""Ask NightOwl redesign — calm light pastel conversational analytics workspace (Task P)."""

from __future__ import annotations

import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ai.provider_adapter import detect_llm_provider
from ai.query_executor import is_local_warehouse_available
from ai.response_generator import CopilotResponse, NightOwlCopilot
from ai.session_context import SessionContext
from ai.verified_questions import get_featured_questions, get_grouped_questions
from dashboard.components.ui_components import render_badge, render_story_header
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import LAVENDER, MINT, ROSE, SKY

# Single source of truth pulled from the centralized Verified Question Registry.
SUGGESTED_GROUPS: dict[str, list[str]] = {
    cat: [vq.question for vq in items] for cat, items in get_grouped_questions().items()
}

# Flat list retained for simple reuse / regression checks
SUGGESTED_CARDS = [q for qs in SUGGESTED_GROUPS.values() for q in qs]


def _render_chart(chart_spec: dict | None, rows: list | dict) -> None:
    if not chart_spec:
        return
    ctype = chart_spec.get("type")
    if ctype == "scenario_compare":
        fig = go.Figure(
            go.Bar(
                x=["Baseline (Observed)", "Modeled Scenario"],
                y=[chart_spec["baseline"], chart_spec["scenario"]],
                marker_color=[SKY, MINT if chart_spec["scenario"] > chart_spec["baseline"] else ROSE],
                text=[f"₹{chart_spec['baseline']:,.0f}", f"₹{chart_spec['scenario']:,.0f}"],
                textposition="outside",
            )
        )
        style_figure(fig, title=chart_spec["title"], yaxis_title="Operating Contrib (INR)", height=280, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        return

    if ctype == "forecast" and chart_spec.get("series"):
        df = pd.DataFrame(chart_spec["series"])
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(169,155,232,0.28)", line=dict(width=0), name="Empirical P10–P90"))
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base Forecast"))
        style_figure(fig, title=chart_spec["title"], xaxis_title="Forecast Date", yaxis_title="Daily Orders", height=280)
        st.plotly_chart(fig, use_container_width=True)
        return

    if not isinstance(rows, list) or not rows:
        return
    df = pd.DataFrame(rows)
    x_col, y_col = chart_spec.get("x"), chart_spec.get("y")
    if x_col not in df.columns or y_col not in df.columns:
        return
    if ctype == "hbar":
        fig = px.bar(df, x=x_col, y=y_col, orientation="h", color_discrete_sequence=[LAVENDER])
    elif ctype == "line":
        fig = px.line(df, x=x_col, y=y_col, markers=True, color_discrete_sequence=["#6250A5"])
    else:
        fig = px.bar(df, x=x_col, y=y_col, color=chart_spec.get("color") if chart_spec.get("color") in df.columns else None, barmode="group", color_discrete_sequence=[LAVENDER, SKY])
    style_figure(fig, title=chart_spec["title"], height=280)
    st.plotly_chart(fig, use_container_width=True)


def _render_response_card(resp: CopilotResponse, idx: int) -> None:
    tone = {
        "ok": ("ok", "VERIFIED"),
        "blocked": ("neg", "SECURITY BLOCKED"),
        "unsupported": ("warn", "ABSTAINED / UNSUPPORTED"),
        "clarification": ("info", "CLARIFICATION"),
        "error": ("warn", "VALIDATION REJECTED"),
    }.get(resp.execution_status, ("accent", resp.execution_status.upper()))

    st.markdown(
        f"""
        <div class="no-card-tight" style="border-left:4px solid #A99BE8;">
            <div style="font-size:0.82rem;color:#64748B;margin-bottom:0.35rem;"><b>You asked:</b> {resp.question}</div>
            <div>{render_badge(tone[1], tone[0])}{render_badge(f'Route: {resp.intent}', 'info')}{render_badge(f'{resp.latency_ms:.1f} ms', 'accent')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(resp.answer_summary)
    if resp.inherited_context:
        st.caption(f"Inherited context: `{', '.join(resp.inherited_context)}`")
    if resp.chart_spec:
        _render_chart(resp.chart_spec, resp.rows)

    with st.expander("View evidence, SQL reference, methodology & limitations"):
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"- **Tool ID:** `{resp.tool_id or 'None'}`")
            st.write(f"- **Execution Mode:** `{resp.execution_mode}`")
            st.write(f"- **Engine:** `{resp.response_engine}`")
            if resp.sql_ref:
                st.write(f"- **SQL:** `{resp.sql_ref}`")
        with c2:
            st.write(f"- **Scope:** {resp.time_window or 'N/A'}")
            st.write(f"- **Evidence:** {', '.join(f'`{r}`' for r in resp.evidence_references) or 'None'}")
        if resp.limitations:
            st.caption(f"**Limitations:** {resp.limitations}")
        if isinstance(resp.rows, list) and resp.rows:
            try:
                rdf = pd.DataFrame(resp.rows)
                st.download_button("Download result (CSV)", data=rdf.to_csv(index=False).encode("utf-8"), file_name=f"ask_nightowl_{idx}.csv", mime="text/csv", key=f"dl_ans_{idx}")
            except Exception:
                pass
        if resp.numerical_results:
            st.code(json.dumps(resp.numerical_results, indent=2, default=str), language="json")


def render_ask_nightowl() -> None:
    if "no_copilot_ctx" not in st.session_state:
        st.session_state["no_copilot_ctx"] = SessionContext()
    if "no_copilot_turns" not in st.session_state:
        st.session_state["no_copilot_turns"] = []

    provider, model = detect_llm_provider()
    eng_txt = f"Optional LLM: {provider}:{model}" if provider else "API-Independent Deterministic Mode"
    wh_txt = "Local DuckDB Available" if is_local_warehouse_available() else "Public Aggregate Mode"

    render_story_header(
        get_requirement("B3").eyebrow,
        "Ask NightOwl",
        "Ask plain-English questions about unit economics, experiments, forecasts, scenarios, or methodology — zero hallucinated financial numbers.",
    )
    st.markdown(
        f"{render_badge(eng_txt, 'ok')}{render_badge(wh_txt, 'info')}{render_badge('26 Allowlisted Tools', 'accent')}{render_badge('No Arbitrary SQL', 'ok')}",
        unsafe_allow_html=True,
    )
    st.write("")

    with st.form("ask_form", clear_on_submit=True):
        c_in, c_btn = st.columns([5, 1])
        user_q = c_in.text_input("Ask a question:", placeholder="e.g., Compare Bengaluru and Hyderabad night profitability...", label_visibility="collapsed")
        submitted = c_btn.form_submit_button("Ask →", use_container_width=True, type="primary")

    st.markdown("#### Explore Verified Business Questions")
    st.caption(
        "Choose from the verified questions below to explore business performance, financial findings, "
        "customer behaviour, operational insights and analytical evidence. "
        "You can also enter your own question within the supported analytical scope."
    )

    featured_qs = get_featured_questions()
    if featured_qs:
        st.markdown('<div class="no-qf-group no-qf-group-first">Featured Verified Questions</div>', unsafe_allow_html=True)
        f_cols = st.columns(2)
        for fi, fq in enumerate(featured_qs):
            if f_cols[fi % 2].button(fq.question, key=f"feat_q_{fq.qid}", use_container_width=True):
                st.session_state["no_pending_q"] = fq.question

    grouped_qs = get_grouped_questions()
    for cat_name, items in grouped_qs.items():
        if not items:
            continue
        with st.expander(f"{cat_name} ({len(items)})", expanded=False):
            if cat_name == "Financial What-If Questions":
                st.caption("Scenario results are hypothetical estimates under constant baseline assumptions, not guaranteed outcomes.")
            n_cols = 2
            s_cols = st.columns(n_cols)
            for i, vq in enumerate(items):
                if s_cols[i % n_cols].button(vq.question, key=f"lib_q_{vq.qid}", use_container_width=True):
                    st.session_state["no_pending_q"] = vq.question

    st.caption(
        "*Ask NightOwl supports verified business questions and analytical explanations based on the available Zippto dataset. "
        "Questions outside the supported scope may require clarification or may not have sufficient evidence for a reliable answer.*"
    )

    _, c_clr = st.columns([5, 1])
    if c_clr.button("Clear Chat", use_container_width=True, key="ask_clear"):
        st.session_state["no_copilot_turns"] = []
        st.session_state["no_copilot_ctx"].reset()
        st.rerun()

    pending = st.session_state.pop("no_pending_q", None)
    active_q = pending or (user_q.strip() if submitted and user_q.strip() else None)
    if active_q:
        copilot = NightOwlCopilot(mode="public")
        with st.spinner("Validating, routing, and retrieving verified evidence..."):
            resp = copilot.answer(active_q, ctx=st.session_state["no_copilot_ctx"])
        st.session_state["no_copilot_turns"].append(resp)
        if len(st.session_state["no_copilot_turns"]) > 15:
            st.session_state["no_copilot_turns"] = st.session_state["no_copilot_turns"][-15:]

    turns: list[CopilotResponse] = st.session_state["no_copilot_turns"]
    if not turns:
        st.info("Pick a quick suggestion above or type any business question. Try a follow-up like *'Compare it with Bengaluru'* after asking about Hyderabad!")
        return

    st.divider()
    for idx, resp in enumerate(reversed(turns)):
        _render_response_card(resp, len(turns) - idx)
        if idx == 0 and resp.suggested_follow_ups:
            st.caption("Suggested follow-ups:")
            fcols = st.columns(len(resp.suggested_follow_ups))
            for fi, fq in enumerate(resp.suggested_follow_ups):
                if fcols[fi].button(fq, key=f"fu_{len(turns)}_{fi}", use_container_width=True):
                    st.session_state["no_pending_q"] = fq
                    st.rerun()
        st.divider()
