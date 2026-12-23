"""Reusable light pastel UI building blocks for 3-level progressive disclosure."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def render_badge(text: str, tone: str = "accent") -> str:
    cls_map = {
        "accent": "no-badge",
        "ok": "no-badge no-badge-ok",
        "warn": "no-badge no-badge-warn",
        "neg": "no-badge no-badge-neg",
        "info": "no-badge no-badge-info",
    }
    return f'<span class="{cls_map.get(tone, "no-badge")}">{text}</span>'


def render_kpi_card(label: str, value: str, sub: str = "", tone: str = "neutral") -> None:
    """Render an airy pastel KPI card with accessible dark semantic text."""
    val_cls = {"pos": "pos", "neg": "neg", "acc": "acc"}.get(tone, "")
    st.markdown(
        f"""
        <div class="no-kpi">
            <div class="no-kpi-label">{label}</div>
            <div class="no-kpi-val {val_cls}">{value}</div>
            <div class="no-kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_story_header(business_question: str, title: str, subtitle: str) -> None:
    """Follow Task G visualization storytelling header standard."""
    st.markdown(
        f"""
        <div class="no-q-label">{business_question}</div>
        <div class="no-q-title">{title}</div>
        <div class="no-q-sub">{subtitle}</div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_box(
    what_happened: str,
    why_it_matters: str | None = None,
    action: str | None = None,
    tone: str = "neutral",
) -> None:
    """Concise evidence-backed business insight card (no LLM required)."""
    cls = {
        "neutral": "no-insight-box",
        "pos": "no-insight-box no-insight-pos",
        "neg": "no-insight-box no-insight-neg",
        "warn": "no-insight-box no-insight-warn",
        "info": "no-insight-box no-insight-info",
    }.get(tone, "no-insight-box")
    parts = [f"<strong>What happened:</strong> {what_happened}"]
    if why_it_matters:
        parts.append(f"<strong>Why it matters:</strong> {why_it_matters}")
    if action:
        parts.append(f"<strong>Suggested action:</strong> {action}")
    st.markdown(f'<div class="{cls}">' + "<br/>".join(parts) + "</div>", unsafe_allow_html=True)


def render_evidence_expander(
    label: str,
    df: pd.DataFrame | None = None,
    filename: str = "nightowl_evidence.csv",
    methodology: str | None = None,
    sql_text: str | None = None,
    limitation: str | None = None,
    key_suffix: str = "ev",
) -> None:
    """Level-3 progressive disclosure: hide dense technical tables behind an accessible expander."""
    with st.expander(label):
        if methodology:
            st.markdown(f"**Methodology:** {methodology}")
        if sql_text:
            st.code(sql_text, language="sql")
        if df is not None and not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download underlying data (CSV)",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name=filename,
                mime="text/csv",
                key=f"dl_{key_suffix}",
            )
        if limitation:
            st.caption(f"**Limitation:** {limitation}")
