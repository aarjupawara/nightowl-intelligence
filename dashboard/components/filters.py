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
