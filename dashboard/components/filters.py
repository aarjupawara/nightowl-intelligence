"""Reusable dashboard filter controls with explicit scope & empty-state helpers."""

from __future__ import annotations

import streamlit as st

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
HOUR_BANDS = [
    "night_00_03",
    "early_morning_04_05",
    "morning_06_11",
    "afternoon_12_17",
    "evening_18_21",
    "late_evening_22_23",
]
HOUR_BAND_LABELS = {
    "night_00_03": "00–03 Night",
    "early_morning_04_05": "04–05 Early",
    "morning_06_11": "06–11 Morn.",
    "afternoon_12_17": "12–17 Aftn.",
    "evening_18_21": "18–21 Eve.",
    "late_evening_22_23": "22–23 Late",
}


def _reset_city_band_filters(key_prefix: str) -> None:
    st.session_state[f"{key_prefix}_cities"] = list(CITIES)
    st.session_state[f"{key_prefix}_band"] = "Both"


def _reset_full_m5_filters(key_prefix: str) -> None:
    st.session_state[f"{key_prefix}_cities"] = list(CITIES)
    st.session_state[f"{key_prefix}_band"] = "Both"
    st.session_state[f"{key_prefix}_groups"] = ["free_delivery", "control"]
    st.session_state[f"{key_prefix}_hbands"] = list(HOUR_BANDS)
    st.session_state[f"{key_prefix}_weeks"] = (9, 16)


def render_city_band_filters(key_prefix: str) -> tuple[list[str], str]:
    """Render compact City & Day/Night filter bar with callback-safe Reset button."""
    st.session_state.setdefault(f"{key_prefix}_cities", list(CITIES))
    st.session_state.setdefault(f"{key_prefix}_band", "Both")
    c1, c2, c3 = st.columns([3, 2, 1], vertical_alignment="bottom")
    with c1:
        sel_cities = st.multiselect(
            "Cities",
            options=CITIES,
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
        st.button(
            "Reset",
            key=f"{key_prefix}_reset",
            width="stretch",
            on_click=_reset_city_band_filters,
            args=(key_prefix,),
        )
    return sel_cities, sel_band


def render_full_m5_filters(key_prefix: str) -> tuple[list[str], str, list[str], tuple[int, int], list[str]]:
    """Render combined M5 filters (City, Time Window, Hour Band, Week 9–16, Experiment Group) with callback-safe Reset."""
    st.session_state.setdefault(f"{key_prefix}_cities", list(CITIES))
    st.session_state.setdefault(f"{key_prefix}_band", "Both")
    st.session_state.setdefault(f"{key_prefix}_groups", ["free_delivery", "control"])
    st.session_state.setdefault(f"{key_prefix}_hbands", list(HOUR_BANDS))
    st.session_state.setdefault(f"{key_prefix}_weeks", (9, 16))

    c1, c2, c3, c4 = st.columns([3.25, 1.55, 1.85, 0.75], vertical_alignment="bottom")
    with c1:
        sel_cities = st.multiselect(
            "Cities",
            options=CITIES,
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
        sel_groups = st.multiselect(
            "Experiment Group",
            options=["free_delivery", "control"],
            key=f"{key_prefix}_groups",
            help="When filtered to a single arm, shared fixed store-night costs are excluded (use variable contribution for causal comparisons).",
        )
    with c4:
        st.button(
            "Reset",
            key=f"{key_prefix}_reset",
            width="stretch",
            on_click=_reset_full_m5_filters,
            args=(key_prefix,),
        )

    d1, d2 = st.columns([3.7, 2.3], vertical_alignment="bottom")
    with d1:
        sel_hbands = st.multiselect(
            "Hour Bands (IST placement hour)",
            options=HOUR_BANDS,
            format_func=lambda x: HOUR_BAND_LABELS.get(x, x),
            key=f"{key_prefix}_hbands",
            help="Full 6-band IST placement hour filter (Night = night_00_03; ₹58/₹42/₹34 rider cost bands).",
        )
    with d2:
        sel_weeks = st.slider(
            "Post-Launch Weeks (W9 = 28 Sep .. W16 = 22 Nov)",
            min_value=9,
            max_value=16,
            key=f"{key_prefix}_weeks",
        )
    return sel_cities, sel_band, sel_hbands, sel_weeks, sel_groups
