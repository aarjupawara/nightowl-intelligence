"""Reusable dashboard filter controls with explicit scope & empty-state helpers."""

from __future__ import annotations

import streamlit as st

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def render_city_band_filters(key_prefix: str) -> tuple[list[str], str]:
    """Render compact City & Day/Night filter bar with Reset button."""
    c1, c2, c3 = st.columns([3, 2, 1])
    with c1:
        sel_cities = st.multiselect(
            "Cities",
            options=CITIES,
            default=st.session_state.get(f"{key_prefix}_cities", CITIES),
            key=f"{key_prefix}_cities",
            help="Direct store-night fixed-cost ledger aggregates cleanly by city.",
        )
    with c2:
        sel_band = st.radio(
            "Time Window",
            options=["Both", "Night", "Day"],
            horizontal=True,
            key=f"{key_prefix}_band",
            help="Night = 00:00–04:00 IST. Day = 04:00–24:00 IST.",
        )
    with c3:
        st.write("")
        if st.button("Reset", key=f"{key_prefix}_reset", use_container_width=True):
            st.session_state[f"{key_prefix}_cities"] = CITIES
            st.session_state[f"{key_prefix}_band"] = "Both"
            st.rerun()
    return sel_cities, sel_band


def render_full_m5_filters(key_prefix: str) -> tuple[list[str], str, tuple[int, int], list[str]]:
    """Render combined M5 filters (City, Time Window, Week 9–16, Experiment Group) with Reset."""
    c1, c2, c3, c4, c5 = st.columns([2.6, 1.8, 1.8, 2.2, 0.9])
    with c1:
        sel_cities = st.multiselect(
            "Cities",
            options=CITIES,
            default=st.session_state.get(f"{key_prefix}_cities", CITIES),
            key=f"{key_prefix}_cities",
        )
    with c2:
        sel_band = st.radio(
            "Time Window",
            options=["Both", "Night", "Day"],
            horizontal=True,
            key=f"{key_prefix}_band",
        )
    with c3:
        sel_weeks = st.slider(
            "Post-Launch Weeks",
            min_value=9,
            max_value=16,
            value=st.session_state.get(f"{key_prefix}_weeks", (9, 16)),
            key=f"{key_prefix}_weeks",
        )
    with c4:
        sel_groups = st.multiselect(
            "Experiment Group",
            options=["free_delivery", "control"],
            default=st.session_state.get(f"{key_prefix}_groups", ["free_delivery", "control"]),
            key=f"{key_prefix}_groups",
            help="When filtered to a single arm, shared fixed store-night costs are excluded (use variable contribution for causal comparisons).",
        )
    with c5:
        st.write("")
        if st.button("Reset", key=f"{key_prefix}_reset", use_container_width=True):
            st.session_state[f"{key_prefix}_cities"] = CITIES
            st.session_state[f"{key_prefix}_band"] = "Both"
            st.session_state[f"{key_prefix}_weeks"] = (9, 16)
            st.session_state[f"{key_prefix}_groups"] = ["free_delivery", "control"]
            st.rerun()
    return sel_cities, sel_band, sel_weeks, sel_groups
