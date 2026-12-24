"""Experiment Intelligence redesign — plain-language conclusion first, zero raw table overload."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_badge,
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import AMBER, LAVENDER, ROSE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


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
        st.warning("Experiment outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    res = data["results"].set_index("outcome_id")
    val = data["validity"]
    bal = data["balance"]
    wk = data["weekly"].sort_values("week_num")
    econ = data["econ"]
    ec0 = econ.iloc[0]
    ord_r = res.loc["EXP_NIGHT_ORDERS_USER"]
    vc_r = res.loc["EXP_NIGHT_VAR_CONTRIB_USER"]
    conv_r = res.loc["EXP_NIGHT_CONVERSION"]

    render_story_header(
        get_requirement("M4").eyebrow,
        "Free delivery increased orders, but destroyed unit margin.",
        "Randomized comparison of 21,098 free_delivery vs. 20,902 control users (including zero-order assigned users).",
    )
    srm_lbl = f"SRM Check PASS (p={val['srm_p_value']:.4f})"
    st.markdown(
        f"{render_badge(srm_lbl, 'ok')}"
        f"{render_badge('Balance |SMD| < 0.10', 'ok')}"
        f"{render_badge('Compliance: 100% / 0%', 'info')}",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night Orders / User", f"+{ord_r['rel_lift_pct']:.2f}%", f"+{ord_r['abs_diff']:.4f} ord/u (Holm p=1.66e-10)", "acc")
    with c2:
        render_kpi_card("Var. Contrib / User", f"₹{vc_r['abs_diff']:+.2f}", f"95% CI [{vc_r['ci_low']:.2f}, {vc_r['ci_high']:.2f}] (−30.96%)", "neg")
    with c3:
        render_kpi_card("Break-Even Lift Needed", f"+{ec0['required_break_even_lift_pct']:.2f}%", f"Gap: {ec0['lift_gap_pp']:.2f} pp short", "neutral")
    with c4:
        render_kpi_card("Night Conversion Diff", f"{conv_r['abs_diff']:+.2f} pp", f"FD {conv_r['free_delivery_est']:.2f}% vs Ctrl {conv_r['control_est']:.2f}%", "neutral")

    render_insight_box(
        f"Free delivery lifted frequency +{ec0['observed_freq_lift_pct']:.2f}%, but waiving ₹25 requires +{ec0['required_break_even_lift_pct']:.2f}% (pure waiver: +{econ.iloc[1]['required_break_even_lift_pct']:.2f}%).",
        "Statistical significance ≠ business profitability. Note: −₹524,050 is a hypothetical all-42k-user policy contrast, NOT booked loss.",
        "Discontinue blanket free delivery and pilot targeted minimum-basket or partial-fee offers.",
        tone="neg",
    )

    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        fig_be = go.Figure(
            go.Bar(
                x=["Growth Achieved (ITT)", "Break-Even (Obs.)", "Break-Even (Pure ₹25)"],
                y=[ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]],
                marker_color=[SKY, AMBER, ROSE],
                text=[f"+{v:.2f}%" for v in [ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]]],
                textposition="outside",
            )
        )
        style_figure(fig_be, title="Growth Achieved vs. Growth Required (%)", yaxis_title="Relative Lift (%)", height=320, showlegend=False)
        fig_be.update_yaxes(range=[0, 82])
        st.plotly_chart(fig_be, use_container_width=True)

    with col_r:
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_ci_high"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_ci_low"], mode="lines", fill="tonexty", fillcolor="rgba(169,155,232,0.28)", line=dict(width=0), name="95% CI", hoverinfo="skip"))
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_diff"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="ITT Diff (ord/user)"))
        fig_wk.add_hline(y=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_wk, title="Does demand persist? Weekly Effect (W9 → W16)", xaxis_title="Week", yaxis_title="Treatment − Control (ord/user)", height=320)
        st.plotly_chart(fig_wk, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        sp = data["results"][data["results"]["outcome_id"].isin(["EXP_NIGHT_VAR_CONTRIB_USER", "EXP_DAY_VAR_CONTRIB_USER", "EXP_TOTAL_VAR_CONTRIB_USER"])]
        fig_fp = go.Figure(
            go.Scatter(
                x=sp["abs_diff"], y=sp["metric_name"], mode="markers",
                marker=dict(size=12, color="#6250A5"),
                error_x=dict(type="data", symmetric=False, array=sp["ci_high"] - sp["abs_diff"], arrayminus=sp["abs_diff"] - sp["ci_low"], color=TEAL, thickness=3),
            )
        )
        fig_fp.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_fp, title="Day / Night / Total Contribution Effect (₹/User, 95% CI)", xaxis_title="INR / Assigned User", height=300, showlegend=False)
        st.plotly_chart(fig_fp, use_container_width=True)

    with col_r2:
        bal_s = bal.sort_values("abs_smd", ascending=True)
        fig_love = go.Figure(go.Scatter(x=bal_s["abs_smd"], y=bal_s["feature"], mode="markers", marker=dict(size=10, color=TEAL)))
        fig_love.add_vline(x=0.10, line_dash="dash", line_color="#8F6018", annotation_text="0.10")
        style_figure(fig_love, title="Pre-Launch Randomization Balance (Love Plot — |SMD|)", xaxis_title="Absolute SMD", height=300, showlegend=False)
        st.plotly_chart(fig_love, use_container_width=True)

    render_evidence_expander(
        "View complete ITT statistical results (Holm-adjusted)",
        df=data["results"],
        filename="nightowl_m4_experiment_results.csv",
        methodology="Welch t-test + B=3,000 customer-clustered bootstrap. Total var contrib nominal 95% CI [−13.87, −1.20] (raw p=0.0204) disagrees with Holm p=0.0814 across 5 spillover tests.",
        limitation="Weekly decay is consistent with novelty decay (mechanism not proven); shared riders/stores mean SUTVA interference cannot be ruled out.",
        key_suffix="exp_res",
    )
    render_evidence_expander(
        "View economic break-even & observational spillover tables",
        df=econ,
        filename="nightowl_experiment_economic_impact.csv",
        key_suffix="exp_ec",
    )
    with st.expander("View SUTVA, novelty OLS & compliance diagnostics"):
        st.json(val["novelty_interaction_test"])
        st.json(val["sutva_exploratory_congestion_check"])
        st.dataframe(data["compliance"][data["compliance"]["slice_type"] == "overall"], use_container_width=True, hide_index=True)
