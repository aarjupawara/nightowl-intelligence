"""Experiment Intelligence Lab (M4) — statistical & economic inference on free_delivery vs control."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"

LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=50, r=25, t=48, b=45),
)


@st.cache_data(show_spinner=False)
def _load_exp() -> dict | None:
    req = ["experiment_results.csv", "experiment_balance.csv", "experiment_compliance.csv", "experiment_economic_impact.csv", "experiment_weekly_effects.csv", "experiment_validity.json", "daytime_spillover.csv"]
    if not all((OUT / f).exists() for f in req):
        return None
    return {
        "results": pd.read_csv(OUT / "experiment_results.csv"),
        "balance": pd.read_csv(OUT / "experiment_balance.csv"),
        "compliance": pd.read_csv(OUT / "experiment_compliance.csv"),
        "econ": pd.read_csv(OUT / "experiment_economic_impact.csv"),
        "weekly": pd.read_csv(OUT / "experiment_weekly_effects.csv"),
        "validity": json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8")),
        "obs_spill": pd.read_csv(OUT / "daytime_spillover.csv"),
    }


def render_experiment_intelligence() -> None:
    data = _load_exp()
    if data is None:
        st.warning("Phase 4 experiment outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    res = data["results"].set_index("outcome_id")
    val = data["validity"]
    bal = data["balance"]
    wk = data["weekly"]
    econ = data["econ"]

    srm_ok = not val["srm_flag_p_lt_0_01"]
    st.markdown(
        f'<span class="no-badge {"no-badge-ok" if srm_ok else "no-badge-warn"}">SRM CHECK: {"PASS" if srm_ok else "FLAG"} (p={val["srm_p_value"]:.4f})</span> '
        '<span class="no-badge">ITT POPULATION: 42,000 USERS</span> '
        '<span class="no-badge">CUSTOMER-LEVEL INFERENCE</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    ord_r = res.loc["EXP_NIGHT_ORDERS_USER"]
    vc_r = res.loc["EXP_NIGHT_VAR_CONTRIB_USER"]
    conv_r = res.loc["EXP_NIGHT_CONVERSION"]
    ec0 = econ.iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Assigned Users (FD / Ctrl)", f"{val['free_delivery_users']:,} / {val['control_users']:,}", f"50.23% / 49.77%", delta_color="off")
    c2.metric("Night Orders / User Lift", f"+{ord_r['rel_lift_pct']:.2f}%", f"+{ord_r['abs_diff']:.4f} ord/user (p={ord_r['p_value_holm_family']:.2e})", delta_color="off")
    c3.metric("Night Var. Contrib / User", f"₹{vc_r['abs_diff']:+.2f}/user", f"95% CI [{vc_r['ci_low']:.2f}, {vc_r['ci_high']:.2f}]", delta_color="normal" if vc_r["abs_diff"] >= 0 else "inverse")
    c4.metric("Night Conversion Diff", f"{conv_r['abs_diff']:+.2f} pp", f"FD {conv_r['free_delivery_est']:.2f}% vs Ctrl {conv_r['control_est']:.2f}%", delta_color="off")

    st.info(
        f"**Economic Significance vs. Statistical Significance:** Free delivery significantly lifted night order frequency by **+{ec0['observed_freq_lift_pct']:.2f}%**, "
        f"but required break-even lift to offset waived delivery fees is **+{ec0['required_break_even_lift_pct']:.2f}%** (gap: **{ec0['lift_gap_pp']:.2f} pp**). "
        "Frequency lift alone does **not** guarantee profitability!"
    )

    col_l, col_r = st.columns(2)
    with col_l:
        # Love plot for baseline SMDs
        bal_s = bal.sort_values("abs_smd", ascending=True)
        fig_love = go.Figure()
        fig_love.add_trace(go.Scatter(x=bal_s["abs_smd"], y=bal_s["feature"], mode="markers", marker=dict(size=10, color="#06B6D4"), name="|SMD|"))
        fig_love.add_vline(x=0.10, line_dash="dash", line_color="#F59E0B", annotation_text="0.10 Threshold")
        fig_love.update_layout(**LAYOUT, title="Baseline Randomization Balance (Love Plot — |SMD|)", xaxis_title="Absolute Standardized Mean Difference", yaxis_title="")
        st.plotly_chart(fig_love, use_container_width=True)

    with col_r:
        # Observed vs required break-even lift bar chart
        fig_be = go.Figure(
            data=[
                go.Bar(
                    x=["Observed ITT Lift", "Required Break-Even (Obs.)", "Required (Pure ₹25 Waiver)"],
                    y=[ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]],
                    marker_color=["#6366F1", "#F59E0B", "#EF4444"],
                    text=[f"+{v:.2f}%" for v in [ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]]],
                    textposition="outside",
                )
            ]
        )
        fig_be.update_layout(**LAYOUT, title="Observed Frequency Lift vs. Economic Break-Even Lift (%)", yaxis_title="Relative Order Lift (%)")
        st.plotly_chart(fig_be, use_container_width=True)

    col_l2, col_r2 = st.columns(2)
    with col_l2:
        # Weekly treatment effect with 95% CI error band
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Scatter(
            x=wk["week_num"], y=wk["orders_ci_high"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"
        ))
        fig_wk.add_trace(go.Scatter(
            x=wk["week_num"], y=wk["orders_ci_low"], mode="lines", line=dict(width=0), fill="tonexty",
            fillcolor="rgba(99, 102, 241, 0.25)", name="95% CI", hoverinfo="skip"
        ))
        fig_wk.add_trace(go.Scatter(
            x=wk["week_num"], y=wk["orders_diff"], mode="lines+markers",
            line=dict(color="#06B6D4", width=3), name="ITT Diff (ord/user)"
        ))
        fig_wk.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
        nov = val["novelty_interaction_test"]
        fig_wk.update_layout(
            **LAYOUT,
            title=f"Weekly Night Order Effect & 95% CI (Slope p={nov['trt_x_week_p_value']:.4f})",
            xaxis_title="Dataset Week (Weeks 9–16)",
            yaxis_title="Treatment − Control (Orders / User)",
        )
        st.plotly_chart(fig_wk, use_container_width=True)

    with col_r2:
        # Daytime / Night / Total spillover forest plot
        sp = data["results"][data["results"]["outcome_id"].isin(["EXP_NIGHT_VAR_CONTRIB_USER", "EXP_DAY_VAR_CONTRIB_USER", "EXP_TOTAL_VAR_CONTRIB_USER"])].copy()
        fig_fp = go.Figure()
        fig_fp.add_trace(go.Scatter(
            x=sp["abs_diff"],
            y=sp["metric_name"],
            mode="markers",
            marker=dict(size=12, color="#6366F1"),
            error_x=dict(
                type="data",
                symmetric=False,
                array=sp["ci_high"] - sp["abs_diff"],
                arrayminus=sp["abs_diff"] - sp["ci_low"],
                color="#06B6D4",
                thickness=2.5,
            ),
            name="ITT Diff + 95% Bootstrap CI",
        ))
        fig_fp.add_vline(x=0, line_dash="dash", line_color="#F59E0B")
        fig_fp.update_layout(**LAYOUT, title="Day / Night / Total Contribution Effect (INR / User, 95% CI)", xaxis_title="Free Delivery − Control (INR / Assigned User)", yaxis_title="")
        st.plotly_chart(fig_fp, use_container_width=True)

    st.markdown("#### Complete ITT & Conditional Outcome Table (Holm-Adjusted Within Family)")
    st.dataframe(data["results"], use_container_width=True, hide_index=True)

    st.markdown("#### Economic Impact & Pure Fee-Waiver Break-Even Comparison")
    st.dataframe(econ, use_container_width=True, hide_index=True)

    st.markdown("#### Daytime Spillover — Observational Night Adopters vs Non-Adopters (Non-Causal)")
    st.dataframe(data["obs_spill"], use_container_width=True, hide_index=True)

    with st.expander("SUTVA, Novelty Interaction & Compliance Details"):
        st.json(val["novelty_interaction_test"])
        st.json(val["sutva_exploratory_congestion_check"])
        st.dataframe(data["compliance"][data["compliance"]["slice_type"] == "overall"], use_container_width=True, hide_index=True)

    st.download_button(
        "Download Experiment Results (CSV)",
        data=data["results"].to_csv(index=False).encode("utf-8"),
        file_name="nightowl_m4_experiment_results.csv",
        mime="text/csv",
    )
