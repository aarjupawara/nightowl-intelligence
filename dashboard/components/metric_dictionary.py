"""Reusable Contextual Metric Dictionary (aligned with official definitions & METRIC_CATALOG)."""

from __future__ import annotations

import streamlit as st

METRIC_DEFINITIONS: dict[str, dict[str, str]] = {
    "GMV": {"def": "Gross Merchandise Value of delivered orders before refunds.", "formula": "SUM(gmv_inr)", "limit": "Does not subtract discounts or refunds."},
    "Net GMV": {"def": "Gross GMV minus valid parent-cohort refunded GMV.", "formula": "GMV − refund_gmv_abs_inr", "limit": "Refund recovery/funding split unavailable."},
    "AOV": {"def": "Average Order Value (gross GMV per delivered order).", "formula": "SUM(gmv_inr) / COUNT(delivered_orders)", "limit": "Always weighted numerator/denominator; never averaged across cities."},
    "Variable Contribution": {"def": "Order-level surplus after variable delivery & packaging costs.", "formula": "0.22 × (GMV − discount) + delivery_fee − rider_cost − ₹7", "limit": "Excludes fixed store-night costs and corporate overhead."},
    "Operating Contribution": {"def": "Variable contribution minus eligible fixed store-night operating costs.", "formula": "Variable Contrib − (eligible store-nights × ₹2,300)", "limit": "NOT complete accounting profit (overhead/CAC unavailable)."},
    "Contribution per Order": {"def": "Operating contribution divided by delivered orders.", "formula": "Operating Contribution / delivered_orders", "limit": "Undefined (N/A) when delivered orders = 0."},
    "Fixed Store-Night Cost": {"def": "INR 2,300 per eligible open night-enabled store per night.", "formula": "16 night stores × 56 nights × ₹2,300 = ₹2,060,800", "limit": "Incurred even on zero-order nights; never attributed causally to an experiment arm."},
    "Break-Even": {"def": "Minimum order volume where variable contribution covers fixed cost.", "formula": "ceil(fixed_cost / var_contrib_per_order)", "limit": "Unreachable by volume alone if var_contrib_per_order ≤ 0."},
    "Repeat Rate": {"def": "Share of post-launch night adopters placing ≥2 night orders (Q08).", "formula": "customers_with_2plus_night / unique_night_customers", "limit": "Conditional on adopting; non-additive across arbitrary subsets."},
    "Retention": {"def": "Complete-window share returning within 7, 14, or 28 days.", "formula": "retained_within_N_days / eligible_full_window_customers", "limit": "Excludes right-censored adopters whose window extends past 22 Nov 2026."},
    "ITT": {"def": "Intention-to-Treat: analyze all 42,000 assigned users in original arms.", "formula": "mean(outcome | free_delivery) − mean(outcome | control)", "limit": "Includes zero-order assigned users to prevent selection bias."},
    "Confidence Interval": {"def": "95% estimation-uncertainty interval under repeated sampling.", "formula": "B=3,000 customer-clustered bootstrap percentile CI", "limit": "Does NOT guarantee future results; nominal CI may differ from Holm-adjusted p."},
    "Statistical Significance": {"def": "Low compatibility of observed data with a zero-effect null hypothesis.", "formula": "Welch t-test / clustered bootstrap p < 0.05", "limit": "Statistical significance ≠ commercial profitability."},
    "Holm Correction": {"def": "Step-down multiplicity adjustment controlling family-wise error rate.", "formula": "Holm-Bonferroni across outcome family", "limit": "Non-significant result ≠ proof of zero effect."},
    "SRM": {"def": "Sample Ratio Mismatch test checking observed vs. 50:50 split.", "formula": "χ² = 0.9147, p = 0.3389 (21,098 vs 20,902)", "limit": "Supports split integrity; cannot detect post-assignment interference."},
    "WAPE": {"def": "Weighted Absolute Percentage Error for demand forecasts.", "formula": "SUM(|actual − forecast|) / SUM(|actual|)", "limit": "h=14 WAPE (3.96%) must NOT be described as 28-day accuracy (4.51%)."},
    "Forecast Sensitivity": {"def": "Empirical P10/P90 rolling-origin error bands around base forecast.", "formula": "Base × (1 + empirical quantile error)", "limit": "Sensitivity bounds, NOT calibrated 95% prediction intervals."},
}


def metric_popover(term: str, label: str | None = None) -> None:
    """Render compact inline popover explaining a metric term using unified definitions."""
    info = METRIC_DEFINITIONS.get(term)
    if not info:
        return
    with st.popover(label or f"ⓘ {term}"):
        st.markdown(f"**{term}** — {info['def']}")
        st.markdown(f"**Formula:** `{info['formula']}`")
        st.caption(f"**Limitation:** {info['limit']}")


def render_metric_dictionary_panel() -> None:
    """Searchable full metric dictionary for Reports & quick reference."""
    q = st.text_input("Search metric dictionary", placeholder="e.g., ITT, WAPE, repeat, contribution...", key="md_search").strip().lower()
    items = [(k, v) for k, v in METRIC_DEFINITIONS.items() if not q or q in k.lower() or q in v["def"].lower() or q in v["formula"].lower()]
    if not items:
        st.info("No metrics matched your search.")
        return
    cols = st.columns(2)
    for idx, (term, info) in enumerate(items):
        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="no-card-tight">
                    <div style="font-weight:700;color:#6250A5;font-size:0.92rem;">{term}</div>
                    <div style="font-size:0.83rem;color:#263247;margin:0.18rem 0;">{info['def']}</div>
                    <div style="font-size:0.76rem;color:#64748B;"><code>{info['formula']}</code></div>
                    <div style="font-size:0.74rem;color:#7B89A1;margin-top:0.2rem;">{info['limit']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
