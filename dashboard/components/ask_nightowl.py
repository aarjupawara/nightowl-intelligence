"""Ask NightOwl — 9th live enterprise dashboard page (Hybrid AI Copilot, Bonus 3)."""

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

LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=45, r=25, t=48, b=45),
)

SUGGESTED_QUESTIONS: dict[str, list[str]] = {
    "Executive & Financials": [
        "Give me an executive overview of night delivery.",
        "What is the night contribution per order?",
        "Which city has the worst night margin?",
        "What is the net GMV by city since launch?",
    ],
    "Experiment & Spillover": [
        "What is the free-delivery frequency lift?",
        "What is the free-delivery economic effect?",
        "Is the total contribution effect significant after Holm adjustment?",
        "Show weekly treatment effects.",
    ],
    "Forecast & Decisions": [
        "What is the 28-day night-order forecast?",
        "What happens if night orders increase by 20%?",
        "What if the average delivery fee increases by INR 10?",
        "How many orders are required for break-even?",
        "What happens if a Hyderabad store is disabled?",
    ],
    "Customers & Ops": [
        "What is the night repeat rate?",
        "What is the refund rate in Hyderabad?",
        "What are the observed cancellation rates?",
        "Compare night vs day on-time SLA.",
    ],
    "Data Quality & Methodology": [
        "How many duplicate order rows were removed?",
        "How many raw rows have timestamps stamped in UTC?",
        "Why did we use ITT?",
        "Why are empty store-nights included?",
        "Why did we choose moving average?",
    ],
}


def _render_chart(chart_spec: dict | None, rows: list | dict) -> None:
    if not chart_spec:
        return
    ctype = chart_spec.get("type")
    if ctype == "scenario_compare":
        fig = go.Figure(
            go.Bar(
                x=["Baseline (Observed)", "Modeled Scenario"],
                y=[chart_spec["baseline"], chart_spec["scenario"]],
                marker_color=["#6366F1", "#10B981" if chart_spec["scenario"] > chart_spec["baseline"] else "#EF4444"],
                text=[f"₹{chart_spec['baseline']:,.0f}", f"₹{chart_spec['scenario']:,.0f}"],
                textposition="outside",
            )
        )
        fig.update_layout(**LAYOUT, title=chart_spec["title"], yaxis_title="Operating Contribution (INR)")
        st.plotly_chart(fig, use_container_width=True)
        return

    if ctype == "forecast" and chart_spec.get("series"):
        df = pd.DataFrame(chart_spec["series"])
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(6,182,212,0.18)", line=dict(width=0), name="Empirical P10–P90"))
        fig.add_trace(go.Scatter(x=df["forecast_date"], y=df["forecast_base_orders"], mode="lines+markers", line=dict(color="#06B6D4", width=2.5), name="Base Forecast"))
        fig.update_layout(**LAYOUT, title=chart_spec["title"], xaxis_title="Forecast Date", yaxis_title="Daily Delivered Night Orders")
        st.plotly_chart(fig, use_container_width=True)
        return

    if not isinstance(rows, list) or not rows:
        return
    df = pd.DataFrame(rows)
    x_col, y_col = chart_spec.get("x"), chart_spec.get("y")
    if x_col not in df.columns or y_col not in df.columns:
        return
    if ctype == "hbar":
        fig = px.bar(df, x=x_col, y=y_col, orientation="h", title=chart_spec["title"], color_discrete_sequence=["#06B6D4"])
    elif ctype == "line":
        fig = px.line(df, x=x_col, y=y_col, markers=True, title=chart_spec["title"], color_discrete_sequence=["#6366F1"])
    else:
        fig = px.bar(df, x=x_col, y=y_col, color=chart_spec.get("color") if chart_spec.get("color") in df.columns else None, title=chart_spec["title"], barmode="group", color_discrete_sequence=["#6366F1", "#06B6D4"])
    fig.update_layout(**LAYOUT)
    st.plotly_chart(fig, use_container_width=True)


def _render_response_card(resp: CopilotResponse, idx: int) -> None:
    status_badge = {
        "ok": ("no-badge-ok", "VERIFIED"),
        "blocked": ("no-badge-warn", "SECURITY BLOCKED"),
        "unsupported": ("no-badge-warn", "ABSTAINED / UNSUPPORTED"),
        "clarification": ("no-badge", "CLARIFICATION"),
        "error": ("no-badge-warn", "VALIDATION REJECTED"),
    }.get(resp.execution_status, ("no-badge", resp.execution_status.upper()))

    st.markdown(
        f'<div class="no-card"><div style="font-size:0.85rem;color:#94A3B8;margin-bottom:0.35rem;">'
        f'<strong>Q:</strong> {resp.question}</div>'
        f'<span class="no-badge {status_badge[0]}">{status_badge[1]}</span> '
        f'<span class="no-badge">Route: {resp.intent}</span> '
        f'<span class="no-badge">{resp.latency_ms:.1f} ms</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown(resp.answer_summary)

    if resp.inherited_context:
        st.caption(f"Inherited follow-up context: `{', '.join(resp.inherited_context)}`")

    if resp.chart_spec:
        _render_chart(resp.chart_spec, resp.rows)

    with st.expander("Evidence, Methodology, SQL Reference & Limitations"):
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"- **Tool ID:** `{resp.tool_id or 'None'}`")
            st.write(f"- **Execution Mode:** `{resp.execution_mode}`")
            st.write(f"- **Response Engine:** `{resp.response_engine}`")
            st.write(f"- **Data Version:** `{resp.data_version}`")
            if resp.sql_ref:
                st.write(f"- **SQL Reference:** `{resp.sql_ref}`")
        with c2:
            st.write(f"- **Time Scope:** {resp.time_window or 'N/A'}")
            st.write(f"- **Units:** `{resp.units or 'N/A'}`")
            st.write(f"- **Evidence Sources:** {', '.join(f'`{r}`' for r in resp.evidence_references) or 'None'}")
        if resp.calculation_methodology:
            st.write(f"**Contract:** {resp.calculation_methodology}")
        if resp.limitations:
            st.caption(f"**Limitations:** {resp.limitations}")
        if isinstance(resp.rows, list) and resp.rows:
            try:
                rdf = pd.DataFrame(resp.rows)
                st.download_button(
                    "Download Aggregate Result (CSV)",
                    data=rdf.to_csv(index=False).encode("utf-8"),
                    file_name=f"ask_nightowl_result_{idx}.csv",
                    mime="text/csv",
                    key=f"dl_ans_{idx}",
                )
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
    engine_badge = (
        f"OPTIONAL LLM CONNECTED ({provider}:{model})"
        if provider
        else "API-INDEPENDENT DETERMINISTIC MODE (NO KEY REQUIRED)"
    )
    wh_badge = "LOCAL DUCKDB AVAILABLE" if is_local_warehouse_available() else "PUBLIC AGGREGATE MODE"

    st.markdown(
        f'<span class="no-badge no-badge-ok">ASK NIGHTOWL LIVE (9/9)</span> '
        f'<span class="no-badge">{engine_badge}</span> '
        f'<span class="no-badge">{wh_badge}</span>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Grounded hybrid assistant: **26 allowlisted analytical tools** + **BM25 documentation retrieval** + "
        "**deterministic scenario simulator** + **strict security & privacy guardrails**. "
        "Zero arbitrary SQL execution. All official numbers come directly from verified outputs."
    )

    with st.expander("Suggested Business Questions by Category", expanded=(len(st.session_state["no_copilot_turns"]) == 0)):
        cat = st.selectbox("Category", list(SUGGESTED_QUESTIONS.keys()), key="ask_cat")
        cols = st.columns(2)
        for i, q_txt in enumerate(SUGGESTED_QUESTIONS[cat]):
            with cols[i % 2]:
                if st.button(q_txt, key=f"sug_{cat}_{i}", use_container_width=True):
                    st.session_state["no_pending_q"] = q_txt

    with st.form("ask_form", clear_on_submit=True):
        c_in, c_btn = st.columns([5, 1])
        user_q = c_in.text_input(
            "Ask NightOwl a question about unit economics, experiments, forecasting, scenarios, or methodology:",
            placeholder="e.g., What is the night contribution per order? Or: What if delivery fee increases by INR 10?",
        )
        submitted = c_btn.form_submit_button("Ask", use_container_width=True)

    c_r1, c_r2 = st.columns([5, 1])
    with c_r2:
        if st.button("Clear Chat", use_container_width=True, key="ask_clear"):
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
        # Keep bounded UI history
        if len(st.session_state["no_copilot_turns"]) > 15:
            st.session_state["no_copilot_turns"] = st.session_state["no_copilot_turns"][-15:]

    turns: list[CopilotResponse] = st.session_state["no_copilot_turns"]
    if not turns:
        st.info("Select a suggested question above or type your own business question. Try asking a follow-up like *'Compare it with Bengaluru'* after asking about Hyderabad!")
        return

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
