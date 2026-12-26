"""Decision Studio — Sensitivity Analysis & Store-Night Fixed-Cost Evidence (supports M2 & Q06)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import render_badge, render_story_header
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import CITY_COLORS, MINT, ROSE

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_decision_evidence() -> dict | None:
    req = [
        "sensitivity_analysis.csv",
        "break_even_summary.csv",
        "store_night_summary.csv",
        "store_profitability.csv",
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
    ]
    if not all((OUT / f).exists() for f in req):
        return None
    return {
        "sens": pd.read_csv(OUT / "sensitivity_analysis.csv"),
        "be": pd.read_csv(OUT / "break_even_summary.csv"),
        "sns": pd.read_csv(OUT / "store_night_summary.csv"),
        "sp": pd.read_csv(OUT / "store_profitability.csv"),
        "nd": pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label"),
        "city": pd.read_csv(OUT / "unit_economics_by_city.csv"),
    }


def _fmt_inr(val: float, signed: bool = False) -> str:
    sign = "+" if signed and val > 0 else ("−" if val < 0 else "")
    return f"{sign}₹{abs(val):,.0f}"


def _fmt_inr_lakh(val: float, signed: bool = False) -> str:
    sign = "+" if signed and val > 0 else ("−" if val < 0 else "")
    return f"{sign}₹{abs(val) / 1e5:.2f} L"


def render_decision_studio() -> None:
    d = _load_decision_evidence()
    if d is None:
        st.warning("Required analytical outputs are missing. Check `outputs/` files.")
        return

    render_story_header(
        "Additional Intelligence · Supports M2 (Unit Economics) & Q06 (Store-Night Fixed Costs)",
        "Sensitivity drivers and store-night fixed-cost density.",
        "Focused on verified analytical evidence: one-way profitability sensitivity, city break-even volume gaps, and eligible store-night fixed costs.",
    )
    st.markdown(
        f"{render_badge('Supports M2 & Q06', 'info')}"
        f"{render_badge('56 Post-Launch Nights', 'ok')}"
        f"{render_badge('Observed Baseline Locked', 'neutral')}",
        unsafe_allow_html=True,
    )
    st.write("")

    tabs = st.tabs(["Sensitivity & Break-Even", "Store Network & Fixed Costs"])

    # --- Tab 1: Sensitivity Analysis & Break-Even (Parts B1–B5) ---
    with tabs[0]:
        sens_df = d["sens"].copy()
        sens_sorted = sens_df.sort_values("swing_inr", ascending=True)
        sens_desc = sens_df.sort_values("swing_inr", ascending=False).reset_index(drop=True)
        baseline_op = float(sens_desc.iloc[0]["baseline_operating_inr"])
        be_co = d["be"][d["be"]["scope"] == "COMPANY"].iloc[0]

        st.markdown("#### What Is Sensitivity Analysis?")
        st.write(
            "Sensitivity analysis measures how changes in individual business factors affect nighttime profitability. "
            "It helps identify which factors have the greatest financial impact and which changes may be insufficient to eliminate existing losses."
        )

        c_l, c_r = st.columns(2, gap="large")
        with c_l:
            fig_t = go.Figure()
            fig_t.add_trace(go.Bar(y=sens_sorted["lever"], x=sens_sorted["low_delta_inr"], name="Low Case Δ", orientation="h", marker_color=ROSE))
            fig_t.add_trace(go.Bar(y=sens_sorted["lever"], x=sens_sorted["high_delta_inr"], name="High Case Δ", orientation="h", marker_color=MINT))
            fig_t.add_vline(x=0, line_color="#64748B")
            style_figure(fig_t, title="One-Way Sensitivity Tornado (Δ Operating Contrib)", xaxis_title="INR Change vs Baseline", height=340)
            fig_t.update_layout(barmode="overlay")
            st.plotly_chart(fig_t, use_container_width=True)

        with c_r:
            be_c = d["be"][d["be"]["scope"] != "COMPANY"]
            fig_be = px.bar(be_c, x="scope", y="required_volume_increase_pct", color="scope", color_discrete_map=CITY_COLORS, text="required_volume_increase_pct")
            fig_be.update_traces(texttemplate="+%{text:.1f}%", textposition="outside")
            style_figure(fig_be, title="Required Volume Lift to Break Even by City (%)", xaxis_title="City", yaxis_title="Lift Needed (%)", height=340, showlegend=False)
            st.plotly_chart(fig_be, use_container_width=True)

        st.markdown("#### Understanding the Graph")
        st.markdown(
            f"""
- **Horizontal axis (X-axis):** Change in total 56-night operating contribution (**Δ INR**) compared with the observed baseline, **not** total operating contribution.
- **Vertical axis (Y-axis):** Individual business levers tested one at a time, ordered from smallest total swing (bottom) to largest total swing (top).
- **Bars (`Low Case Δ` vs. `High Case Δ`):** Coral bars show the financial change at the lower tested value of each factor, and green bars show the change at the higher tested value. For cost levers (fixed cost, rider cost, discount), the lower value improves contribution (appears to the right of `0`) while the higher value worsens it (appears to the left of `0`).
- **Baseline (`0` vertical line):** Represents the observed 56-night operating contribution of **{_fmt_inr(baseline_op)} ({_fmt_inr_lakh(baseline_op)})**.
- **Positive vs. negative values:** A positive value (**right of `0`**) means the change reduces the loss relative to baseline; a negative value (**left of `0`**) means the loss deepens. A positive improvement does **not** mean Night Owl becomes profitable unless the gain exceeds **{ _fmt_inr(abs(baseline_op)) }**.
- **Bar width / total swing:** Wider combined spans mean profitability is more sensitive to that factor under the tested range.
            """.strip()
        )

        st.markdown("#### What the Data Shows")
        nd_night = d["nd"].loc["Night"]
        baseline_notes = {
            "Delivery Fee (INR)": f"₹{float(nd_night['delivery_fee_inr']) / float(nd_night['delivered_orders']):.2f}/ord avg collected",
            "Fixed Cost / Store-Night (INR)": "₹2,300/store-night across 896 store-nights",
            "AOV (INR)": f"₹{float(nd_night['aov_inr']):.2f} gross GMV/ord",
            "Rider Cost (INR)": f"₹{float(nd_night['rider_cost_inr']) / float(nd_night['delivered_orders']):.2f}/ord night rate",
            "Order Volume": f"{int(nd_night['delivered_orders']):,} delivered night orders",
            "Avg Discount (INR)": f"₹{float(nd_night['avg_discount_inr']):.2f}/ord avg discount",
        }
        any_be = False
        bullet_lines: list[str] = []
        for idx, row in sens_desc.iterrows():
            lever = str(row["lever"])
            low_lbl = str(row["low_label"])
            high_lbl = str(row["high_label"])
            low_op = float(row["low_operating_inr"])
            high_op = float(row["high_operating_inr"])
            swing = float(row["swing_inr"])
            best_op = max(low_op, high_op)
            if best_op >= 0:
                any_be = True
            rank_note = " (**largest impact**)" if idx == 0 else (" (**smallest impact**)" if idx == len(sens_desc) - 1 else "")
            base_ref = baseline_notes.get(lever, "observed 56-night baseline")
            bullet_lines.append(
                f"- **{lever}**{rank_note} — baseline {base_ref}; tested `{low_lbl}` to `{high_lbl}` "
                f"(total swing **{_fmt_inr(swing)} / {_fmt_inr_lakh(swing)}**). "
                f"Resulting contribution spans **{_fmt_inr(low_op)}** to **{_fmt_inr(high_op)}** — "
                f"{'reaches break-even' if best_op >= 0 else 'still below break-even'}."
            )
        st.markdown("\n".join(bullet_lines))
        if not any_be:
            st.caption(
                f"**Break-even check:** None of the six tested single-factor changes eliminates the **{_fmt_inr(abs(baseline_op))}** loss on its own. "
                f"Under constant unit margins, company-wide volume alone would need to rise by **+{float(be_co['required_volume_increase_pct']):.2f}% (+{int(be_co['additional_orders_needed']):,} orders)** to break even."
            )

        st.markdown("#### Why This Analysis Matters")
        st.markdown(
            """
- Identifies which business factors drive the largest financial swings under the tested assumptions.
- Shows whether single-variable changes alone are sufficient to close the existing nighttime operating loss.
- Helps stakeholders understand the financial magnitude of fee, cost, basket, and volume shifts.
- Provides additional supporting evidence for **M2 — Unit Economics** (this sensitivity view is an **additional analytical feature** beyond the mandatory minimum).
            """.strip()
        )

        st.markdown("#### Important Assumptions")
        st.markdown(
            """
- **One factor at a time:** All other variables remain fixed at observed baseline values while one factor is varied.
- **No demand-elasticity feedback:** Raising delivery fees or cutting discounts is modeled without automatically reducing order volume.
- **Operational achievability:** Cost reductions (rider cost, fixed store-night cost) represent tested bounds, not verified operational savings.
- **Illustrative estimates:** Results show modeled financial outcomes under the defined contribution formula, not guaranteed future profits or company-wide net income.
            """.strip()
        )

    # --- Tab 2: Store Network & Fixed Costs (Parts C1–C5 — M2 & Q06 evidence only) ---
    with tabs[1]:
        sns_df = d["sns"]
        sp_df = d["sp"]
        be_df = d["be"].set_index("scope")
        city_night = d["city"][d["city"]["day_night_label"] == "Night"].set_index("city")

        total_stores = int(sns_df["night_enabled_stores"].sum())
        total_sn = int(sns_df["eligible_store_nights"].sum())
        zero_sn = int(sns_df["zero_order_store_nights"].sum())
        total_orders = int(sns_df["delivered_night_orders"].sum())
        total_fixed = float(sns_df["fixed_store_night_cost_inr"].sum())
        fixed_per_sn = total_fixed / total_sn if total_sn else 0.0
        nights_per_store = int(sp_df["active_store_nights"].max()) if not sp_df.empty else 56
        avg_ord_per_sn = total_orders / total_sn if total_sn else 0.0
        total_var = float(sp_df["total_var_contrib_inr"].sum())
        total_op = float(sp_df["total_operating_contrib_inr"].sum())
        avg_op_per_sn = total_op / total_sn if total_sn else 0.0
        profitable_stores = int((sp_df["total_operating_contrib_inr"] > 0).sum())
        best_store = sp_df.sort_values("total_operating_contrib_inr", ascending=False).iloc[0]
        worst_store = sp_df.sort_values("total_operating_contrib_inr", ascending=True).iloc[0]
        best_city = city_night.sort_values("operating_contribution_inr", ascending=False).index[0]
        worst_city = city_night.sort_values("contribution_per_order_inr", ascending=True).index[0]

        st.markdown("#### What Was Analysed?")
        st.markdown(
            f"""
- **Included stores:** All **{total_stores} night-enabled stores** across Bengaluru, Mumbai, Hyderabad, and Gurugram (`4` stores per city; daytime-only stores are excluded from night fixed costs).
- **Operating nights:** Determined from the official launch window (`2026-09-28` to `2026-11-22` IST, **{nights_per_store} nights**; trailing refund-only date `2026-11-23` is excluded).
- **Fixed cost basis:** Each eligible store-night carries **{_fmt_inr(fixed_per_sn)}** fixed operating cost regardless of order volume, directly supporting **M2** and **Q06**.
- **Density & profitability:** Measured using delivered night orders per eligible store-night, variable contribution before fixed costs, and operating contribution after subtracting fixed store-night costs.
            """.strip()
        )

        st.markdown("#### Key Findings")
        st.markdown(
            f"""
- **Eligible store-night ledger:** **{total_stores} stores × {nights_per_store} nights = {total_sn:,} eligible store-nights** (**{zero_sn}** zero-order store-nights observed).
- **Total fixed nighttime costs:** **{_fmt_inr(total_fixed)}** (**{_fmt_inr_lakh(total_fixed)}**) at **{_fmt_inr(fixed_per_sn)}/store-night**.
- **Delivered volume & network average:** **{total_orders:,}** delivered night orders — an average of **{avg_ord_per_sn:.2f} orders/store-night** and **{_fmt_inr(avg_op_per_sn)}/store-night** operating contribution.
- **Variable vs. operating total:** Stores generated **{_fmt_inr(total_var, signed=True)}** before fixed costs, leaving **{_fmt_inr(total_op)} ({_fmt_inr_lakh(total_op)})** after fixed costs.
- **Individual store variation (not equal to network average):** Only **{profitable_stores} of {total_stores}** night stores were profitable — best: **{best_store['store_id']} ({best_store['city']})** at **{_fmt_inr(float(best_store['total_operating_contrib_inr']), signed=True)}** (**{float(best_store['avg_orders_per_store_night']):.2f} ord/store-night**); lowest: **{worst_store['store_id']} ({worst_store['city']})** at **{_fmt_inr(float(worst_store['total_operating_contrib_inr']))}** (**{float(worst_store['avg_orders_per_store_night']):.2f} ord/store-night**).
- **City density & break-even pressure:** **{best_city}** is closest to break-even (**+{float(be_df.loc[best_city, 'required_volume_increase_pct']):.2f}%** additional orders needed), while **{worst_city}** has the most negative contribution per order (**−₹{abs(float(city_night.loc[worst_city, 'contribution_per_order_inr'])):.2f}/ord**, needing **+{float(be_df.loc[worst_city, 'required_volume_increase_pct']):.2f}%** more volume).
            """.strip()
        )

        # One compact 4-city summary table (essential columns only)
        summary_rows = []
        for city_name in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            sn_r = sns_df[sns_df["city"] == city_name].iloc[0]
            cn_r = city_night.loc[city_name]
            be_r = be_df.loc[city_name]
            summary_rows.append(
                {
                    "City": city_name,
                    "Night Stores": int(sn_r["night_enabled_stores"]),
                    "Avg Orders / Store-Night": round(float(sn_r["delivered_night_orders"]) / float(sn_r["eligible_store_nights"]), 2),
                    "Operating Contrib (INR)": round(float(cn_r["operating_contribution_inr"]), 2),
                    "Break-Even Volume Gap": f"+{float(be_r['required_volume_increase_pct']):.2f}%",
                }
            )
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)
        st.caption(
            "Compact city-level summary of the 896 store-night ledger (₹5,15,200 fixed cost per city). "
            "Detailed store-level figures remain available in Financial Intelligence and City Intelligence."
        )

        st.markdown("#### What These Findings Mean")
        st.markdown(
            """
- Fixed store-night expenses (**₹2,300/night**) apply whether a store delivers 22 orders or 46 orders, so low-volume nights carry a much higher fixed cost per order.
- Insufficient order density in Hyderabad and Gurugram explains why both cities record large operating losses despite earning positive variable contribution on every order.
- Positive contribution before fixed costs does **not** guarantee store-level profitability: a store must generate enough orders to cover its full nightly fixed cost.
- This store-night breakdown directly explains the **M2** and **Q06** unit economics findings alongside the city-level averages.
            """.strip()
        )

        st.markdown("#### Capacity & Network Limitations")
        st.markdown(
            """
The source dataset does **not** directly measure or verify any of the following:
- Actual available rider capacity or shift schedules.
- Rider waiting time or rider idle time.
- Store picking, packing, or order-processing capacity.
- Demand redistribution between stores after a hypothetical closure.
- Customer delivery coverage or travel-time impact after network restructuring.

*Hypothetical store-closure and rider-capacity simulators were removed from this page because these required operational inputs are absent from the source data.*
            """.strip()
        )
