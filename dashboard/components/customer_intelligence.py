"""Customer Intelligence redesign — pastel cohorts, segment cards & hidden raw tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import LAVENDER, MINT, PASTEL_SEQUENCE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_cust() -> dict[str, pd.DataFrame] | None:
    files = ["customer_retention.csv", "customer_cohorts.csv", "customer_segments.csv", "customer_repeat_summary.csv", "promotion_retention.csv"]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_customer_intelligence() -> None:
    data = _load_cust()
    if data is None:
        st.warning("Customer outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    ret = data["customer_retention"]
    all_r = ret[ret["slice_type"] == "ALL"].iloc[0]
    cohorts = data["customer_cohorts"]
    segs = data["customer_segments"]
    rep = data["customer_repeat_summary"]
    promo_r = data["promotion_retention"]

    render_story_header(
        "Mandatory · M5 & Q08 (Night Repeat Rate) · + Bonus B1 & Additional Segmentation",
        "Are night customers returning — and are they profitable?",
        "Fixed-window retention includes ONLY customers whose full follow-up window ended on or before 22 Nov 2026. Segmentation & promo retention extend M5.",
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Unique Night Customers", f"{int(all_r['unique_night_customers']):,}", "Post-launch adopters", "neutral")
    with c2:
        render_kpi_card("Official Repeat (Q08)", f"{all_r['official_repeat_rate_pct']:.2f}%", f"{int(all_r['repeat_night_customers']):,} with ≥2 orders", "pos")
    with c3:
        render_kpi_card("14-Day Eligible Ret.", f"{all_r['retention_14d_pct']:.2f}%", f"n={int(all_r['eligible_14d']):,} eligible", "acc")
    with c4:
        render_kpi_card("28-Day Eligible Ret.", f"{all_r['retention_28d_pct']:.2f}%", f"n={int(all_r['eligible_28d']):,} eligible", "pos")

    st.write("")
    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        piv = cohorts.pivot(index="cohort_week", columns="week_offset", values="retention_pct")
        fig_hm = px.imshow(
            piv, text_auto=".1f", aspect="auto",
            color_continuous_scale=["#F7F8FC", "#C8B9E8", "#6250A5"],
            labels=dict(x="Weeks Since First Night Order", y="Cohort Week", color="Retained %"),
        )
        style_figure(fig_hm, title="Weekly Cohort Retention (% — Blank = Incomplete Window)", height=320, showlegend=False)
        st.plotly_chart(fig_hm, use_container_width=True)

    with col_r:
        wk_act = rep[rep["section"] == "weekly_active_vs_returning"].sort_values("week_num")
        fig_ar = go.Figure()
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["new_night_customers"], name="New Night Customers", marker_color=SKY))
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["returning_night_customers"], name="Returning Night Customers", marker_color=LAVENDER))
        style_figure(fig_ar, title="New vs. Returning Active Night Customers (Weekly)", xaxis_title="Week", yaxis_title="Customers", height=320)
        fig_ar.update_layout(barmode="stack")
        st.plotly_chart(fig_ar, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        freq = rep[rep["section"] == "frequency_distribution"]
        fig_f = px.bar(freq, x="frequency_bucket", y="customers", color_discrete_sequence=[TEAL], text="customers")
        fig_f.update_traces(texttemplate="%{text:,}", textposition="outside")
        style_figure(fig_f, title="Night Order Frequency Distribution", xaxis_title="Post-Launch Night Orders", yaxis_title="Customers", height=300, showlegend=False)
        st.plotly_chart(fig_f, use_container_width=True)

    with col_r2:
        lc = segs[segs["segment_type"] == "mutually_exclusive_lifecycle"]
        fig_seg = px.bar(lc, x="segment", y="var_contrib_per_customer", color="segment", color_discrete_sequence=PASTEL_SEQUENCE, text="var_contrib_per_customer")
        fig_seg.update_traces(texttemplate="₹%{text:,.0f}", textposition="outside")
        style_figure(fig_seg, title="Variable Contrib / Customer by Segment (INR)", xaxis_title="Segment", yaxis_title="Avg Variable Contrib (INR)", height=300, showlegend=False)
        st.plotly_chart(fig_seg, use_container_width=True)

    render_insight_box(
        "Most night customers return multiple times (79.36% within 28 complete days), and Mixed Day & Night customers contribute the highest per-user value.",
        "Prematurely shutting down night delivery risks losing high-LTV multi-daypart customers.",
        "Note: Adopter repeat rates and promo segments are descriptive (non-causal) and subject to post-treatment selection.",
        tone="pos",
    )

    # --- Expander 1: Customer Groups & Buying Behaviour ---
    with st.expander("Customer Groups & Buying Behaviour"):
        st.markdown(
            "Customers are grouped based on their ordering behaviour to understand who is new, who returns regularly "
            "and who may need encouragement to order again. This helps management develop targeted customer retention strategies."
        )
        lc_tbl = segs[segs["segment_type"] == "mutually_exclusive_lifecycle"].copy()
        fl_tbl = segs[segs["segment_type"] == "overlapping_behavioral_flag"].set_index("segment")
        total_lc_cust = int(lc_tbl["customers"].sum()) if not lc_tbl.empty else 0
        if total_lc_cust > 0:
            seg_notes = {
                "Day-Only": ("Orders only during daytime (04:00–24:00 IST).", "Introduce selective late-night awareness for relevant areas."),
                "Mixed Day & Night": ("Orders during both day and night.", "Protect experience — highest variable contribution per customer."),
                "Inactive Post-Launch": ("Placed no delivered orders after launch (28 Sep – 22 Nov 2026).", "Evaluate low-cost win-back outreach rather than heavy discounts."),
                "Night-Only": ("Orders only during nighttime (00:00–04:00 IST).", "Monitor unit economics and test basket-building bundles."),
            }
            group_lines = []
            for _, sr in lc_tbl.sort_values("customers", ascending=False).iterrows():
                sname = str(sr["segment"])
                scnt = int(sr["customers"])
                spct = 100.0 * scnt / total_lc_cust
                meaning, opp = seg_notes.get(sname, ("Existing lifecycle segment.", "Review ordering patterns."))
                group_lines.append(
                    f"- **{sname}:** **{scnt:,}** customers (**{spct:.2f}%** of {total_lc_cust:,} total) — {meaning} *{opp}*"
                )
            st.markdown("\n".join(group_lines))

            lc_largest = lc_tbl.loc[lc_tbl["customers"].idxmax()]
            lc_smallest = lc_tbl.loc[lc_tbl["customers"].idxmin()]
            night_total = int(all_r["unique_night_customers"])
            rep_n = int(fl_tbl.loc["Repeat Night (>=2 orders)", "customers"]) if "Repeat Night (>=2 orders)" in fl_tbl.index else int(all_r["repeat_night_customers"])
            inact_n = int(fl_tbl.loc["Recently Inactive Night (>=14d)", "customers"]) if "Recently Inactive Night (>=14d)" in fl_tbl.index else 0
            mixed_vc = float(lc_tbl[lc_tbl["segment"] == "Mixed Day & Night"]["var_contrib_per_customer"].iloc[0]) if not lc_tbl[lc_tbl["segment"] == "Mixed Day & Night"].empty else 0.0
            st.markdown("**Key Findings**")
            st.markdown(
                f"- **Largest customer group:** **{lc_largest['segment']}** (**{int(lc_largest['customers']):,}** customers, **{100.0 * int(lc_largest['customers']) / total_lc_cust:.2f}%**).\n"
                f"- **Smallest customer group:** **{lc_smallest['segment']}** (**{int(lc_smallest['customers']):,}** customers, **{100.0 * int(lc_smallest['customers']) / total_lc_cust:.2f}%**).\n"
                f"- **Repeat night customers:** **{rep_n:,}** of **{night_total:,}** post-launch night customers (**{100.0 * rep_n / night_total:.2f}%**) placed 2+ night orders.\n"
                f"- **Retention opportunity:** **{inact_n:,}** night customers (**{100.0 * inact_n / night_total:.2f}%** of night adopters) had not placed a night order in the last 14+ days; **{int(lc_tbl[lc_tbl['segment']=='Inactive Post-Launch']['customers'].sum()):,}** assigned customers were inactive post-launch.\n"
                f"- **Highest-value group:** **Mixed Day & Night** averages **₹{mixed_vc:,.2f}** variable contribution per customer — worth protecting before cutting night coverage."
            )
            st.caption("Note: The 4 lifecycle groups are mutually exclusive (sum = 42,000 assigned customers). Behavioural flags in the table below overlap.")
        else:
            st.info("No lifecycle segment data available.")
        st.dataframe(segs, use_container_width=True, hide_index=True)
        st.download_button(
            "Download underlying data (CSV)",
            data=segs.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_customer_segments.csv",
            mime="text/csv",
            key="dl_cust_seg",
        )

    # --- Expander 2: Promotions & Customer Repeat Behaviour ---
    with st.expander("Promotions & Customer Repeat Behaviour"):
        st.markdown(
            "This analysis compares how frequently customers return after using promotions with the behaviour of customers "
            "who do not use promotions. It helps identify purchasing patterns and opportunities for targeted incentives."
        )
        if not promo_r.empty:
            pm = promo_r.set_index("promo_usage_group")
            non_promo_cust = int(pm.loc["Never Used NIGHT15", "night_customers"]) if "Never Used NIGHT15" in pm.index else 0
            non_promo_rep = int(pm.loc["Never Used NIGHT15", "repeat_customers"]) if "Never Used NIGHT15" in pm.index else 0
            non_promo_rate = float(pm.loc["Never Used NIGHT15", "repeat_rate_pct"]) if "Never Used NIGHT15" in pm.index else 0.0

            promo_rows = promo_r[promo_r["promo_usage_group"] != "Never Used NIGHT15"]
            promo_cust = int(promo_rows["night_customers"].sum())
            promo_rep = int(promo_rows["repeat_customers"].sum())
            promo_rate = (100.0 * promo_rep / promo_cust) if promo_cust > 0 else 0.0
            rate_gap = promo_rate - non_promo_rate

            mixed_cnt = int(pm.loc["Mixed (NIGHT15 + Non-Promo)", "night_customers"]) if "Mixed (NIGHT15 + Non-Promo)" in pm.index else 0
            only_cnt = int(pm.loc["NIGHT15 Only", "night_customers"]) if "NIGHT15 Only" in pm.index else 0
            only_rate = float(pm.loc["NIGHT15 Only", "repeat_rate_pct"]) if "NIGHT15 Only" in pm.index else 0.0

            st.markdown("**What the Data Shows**")
            st.markdown(
                f"- **Promotion users (any `NIGHT15` order):** **{promo_cust:,}** customers (**{mixed_cnt:,}** mixed promo + non-promo; **{only_cnt:,}** `NIGHT15` only).\n"
                f"- **Non-promotion users (`Never Used NIGHT15`):** **{non_promo_cust:,}** customers.\n"
                f"- **Repeat rate (combined promotion users):** **{promo_rate:.2f}%** (**{promo_rep:,} / {promo_cust:,}**). *Important nuance:* the **Mixed** subgroup shows **100.00%** mechanically because using both `NIGHT15` and a non-promo order requires at least 2 orders; **NIGHT15 Only** users repeated at **{only_rate:.2f}%**.\n"
                f"- **Repeat rate (non-promotion users):** **{non_promo_rate:.2f}%** (**{non_promo_rep:,} / {non_promo_cust:,}**).\n"
                f"- **Observed difference (combined promo − non-promo):** **{rate_gap:+.2f} percentage points** — this descriptive pattern is separate from the randomized Free Delivery experiment.\n"
                f"- **Business implication:** Many repeat night customers (**{non_promo_rep:,}** non-promo + **{mixed_cnt:,}** mixed) already place full-price night orders, supporting selective/targeted incentives rather than blanket discounts."
            )
            st.info(
                "These results show an observed relationship between promotion usage and repeat behaviour. "
                "They do not prove that promotions caused customers to return."
            )
        else:
            st.info("No promotion retention data available.")
        st.dataframe(promo_r, use_container_width=True, hide_index=True)
        st.download_button(
            "Download underlying data (CSV)",
            data=promo_r.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_promo_retention.csv",
            mime="text/csv",
            key="dl_cust_promo",
        )

    # --- Expander 3: Customer Retention by City & Delivery Offer ---
    with st.expander("Customer Retention by City & Delivery Offer"):
        st.markdown(
            "This analysis compares customer repeat behaviour across cities and delivery-offer groups to identify "
            "where customer engagement is strongest and where retention may need improvement."
        )
        city_ret = ret[ret["slice_type"] == "city"].copy()
        arm_ret = ret[ret["slice_type"] == "experiment_group"].set_index("slice_value")
        if not city_ret.empty and {"free_delivery", "control"}.issubset(set(arm_ret.index)):
            c_hi = city_ret.loc[city_ret["official_repeat_rate_pct"].idxmax()]
            c_lo = city_ret.loc[city_ret["official_repeat_rate_pct"].idxmin()]
            c_gap = float(c_hi["official_repeat_rate_pct"]) - float(c_lo["official_repeat_rate_pct"])

            fd = arm_ret.loc["free_delivery"]
            ct = arm_ret.loc["control"]
            arm_gap = float(fd["official_repeat_rate_pct"]) - float(ct["official_repeat_rate_pct"])

            st.markdown("**Key Retention Findings**")
            st.markdown(
                f"1. **Highest city repeat rate:** **{c_hi['slice_value']}** at **{float(c_hi['official_repeat_rate_pct']):.2f}%** (**{int(c_hi['repeat_night_customers']):,} / {int(c_hi['unique_night_customers']):,}** night customers; Bengaluru is virtually tied at **85.95%**).\n"
                f"2. **Lowest city repeat rate:** **{c_lo['slice_value']}** at **{float(c_lo['official_repeat_rate_pct']):.2f}%** (**{int(c_lo['repeat_night_customers']):,} / {int(c_lo['unique_night_customers']):,}** night customers).\n"
                f"3. **City repeat-rate gap (highest − lowest):** **{c_gap:.2f} percentage points** — repeat engagement is consistently high across all 4 cities.\n"
                f"4. **Free Delivery group repeat rate (night adopters):** **{float(fd['official_repeat_rate_pct']):.2f}%** (**{int(fd['repeat_night_customers']):,} / {int(fd['unique_night_customers']):,}**).\n"
                f"5. **Control group repeat rate (night adopters):** **{float(ct['official_repeat_rate_pct']):.2f}%** (**{int(ct['repeat_night_customers']):,} / {int(ct['unique_night_customers']):,}**).\n"
                f"6. **Difference (Free Delivery − Control):** **{arm_gap:+.2f} percentage points** *(descriptive among adopters — post-treatment selection possible; see Experiment Intelligence for the randomized 42,000-user comparison)*.\n"
                f"7. **Focus areas:** **{c_lo['slice_value']}** has the lowest repeat rate (**{float(c_lo['official_repeat_rate_pct']):.2f}%**), while the **Control** group still shows strong baseline repeat behaviour (**{float(ct['official_repeat_rate_pct']):.2f}%**) without free delivery."
            )
            st.caption("Denominator: post-launch night adopters (≥1 night order). Repeat rate (≥2 orders across 56 nights) is NOT long-term customer retention.")

            st.markdown("**What Management Can Do**")
            st.markdown(
                f"- **Strengthen engagement in {c_lo['slice_value']}:** Review delivery speed, stock availability, and order experience to close the **{c_gap:.2f} pp** repeat-rate gap with leading cities.\n"
                f"- **Protect strong core markets:** Maintain reliable service in **{c_hi['slice_value']}** and **Bengaluru**, where repeat rates are already near **86%** without relying solely on blanket waivers.\n"
                "- **Use targeted retention offers carefully:** Because **Control** night adopters already repeat at **83.26%**, test selective offers (e.g., minimum-basket rewards or win-back prompts for 14+ day inactive adopters) instead of permanent free delivery."
            )
        else:
            st.info("No city or delivery-offer retention breakdown available.")
        st.dataframe(ret, use_container_width=True, hide_index=True)
        st.download_button(
            "Download underlying data (CSV)",
            data=ret.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_customer_retention.csv",
            mime="text/csv",
            key="dl_cust_ret",
        )
