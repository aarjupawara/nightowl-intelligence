"""Enterprise Data Trust Center view powered solely by safe aggregate Phase 2 outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUTS_DIR = REPO_ROOT / "outputs"
PROF_DIR = OUTPUTS_DIR / "profiling"

PLOTLY_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=45, r=25, t=50, b=45),
)


def load_trust_center_bundle(outputs_dir: Path = OUTPUTS_DIR) -> dict[str, Any] | None:
    """Load all safe aggregate audit artifacts required by the Data Trust Center."""
    run_path = outputs_dir / "pipeline_run_summary.json"
    recon_path = outputs_dir / "cleaning_reconciliation.json"
    if not run_path.exists() or not recon_path.exists():
        return None
    bundle: dict[str, Any] = {
        "run_summary": json.loads(run_path.read_text(encoding="utf-8")),
        "recon": json.loads(recon_path.read_text(encoding="utf-8")),
        "refund_rec": json.loads((outputs_dir / "refund_reconciliation.json").read_text(encoding="utf-8")),
        "audit_df": pd.read_csv(outputs_dir / "data_quality_audit.csv"),
        "disp_df": pd.read_csv(outputs_dir / "row_disposition_summary.csv"),
        "dup_df": pd.read_csv(outputs_dir / "duplicate_removal_summary.csv"),
        "ts_df": pd.read_csv(outputs_dir / "timestamp_correction_summary.csv"),
        "city_df": pd.read_csv(outputs_dir / "city_correction_summary.csv"),
        "test_df": pd.read_csv(outputs_dir / "test_order_exclusion_summary.csv"),
        "sn_df": pd.read_csv(outputs_dir / "store_night_summary.csv"),
        "bq_df": pd.read_csv(outputs_dir / "phase2_business_answers.csv"),
    }
    inv_path = outputs_dir / "profiling" / "source_inventory.csv"
    bundle["source_inv"] = pd.read_csv(inv_path) if inv_path.exists() else pd.DataFrame()
    return bundle


def render_data_trust_center() -> None:
    """Render the complete interactive Data Trust Center page."""
    bundle = load_trust_center_bundle()
    if bundle is None:
        st.warning("Phase 2 aggregate outputs not found. Run `python scripts/run_phase2_cleaning.py` first.")
        return

    run_sum = bundle["run_summary"]
    recon = bundle["recon"]
    rr = recon["row_reconciliation"]
    ref = bundle["refund_rec"]
    audit_df: pd.DataFrame = bundle["audit_df"]
    dup_df: pd.DataFrame = bundle["dup_df"]
    ts_df: pd.DataFrame = bundle["ts_df"]
    city_df: pd.DataFrame = bundle["city_df"]
    sn_df: pd.DataFrame = bundle["sn_df"]
    bq_df: pd.DataFrame = bundle["bq_df"]
    source_inv: pd.DataFrame = bundle["source_inv"]

    rec_status = "PASS" if recon["all_assertions_passed"] else "FAIL"
    badge_cls = "no-badge-ok" if recon["all_assertions_passed"] else "no-badge-warn"
    st.markdown(
        f'<span class="no-badge {badge_cls}">RECONCILIATION: {rec_status}</span> '
        f'<span class="no-badge">PIPELINE v{run_sum["pipeline_version"]}</span> '
        f'<span class="no-badge">RUN: {run_sum["run_id"]}</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    # KPI Row 1
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Raw Order Rows", f"{rr['raw_orders']:,}", help="Total immutable rows in orders.csv")
    c2.metric("Clean Delivered Orders (Q01)", f"{rr['retained_delivered']:,}", help="Deduplicated non-test DELIVERED orders")
    c3.metric(
        "Duplicates Removed (Q10)",
        f"{rr['total_duplicates_removed']:,}",
        f"{rr['removed_duplicate_exact']:,} exact · {rr['removed_duplicate_semantic']:,} semantic",
        delta_color="off",
        help="Excess duplicate rows removed before test-order exclusion",
    )
    c4.metric(
        "Test Excluded (Post-Dedup)",
        f"{rr['removed_test_orders_after_dedup']:,}",
        help="Unique non-duplicate is_test=TRUE rows excluded sequentially",
    )

    # KPI Row 2
    c5, c6, c7, c8 = st.columns(4)
    utc_rows = int(ts_df["converted_utc_to_ist_rows"].sum())
    city_norm_rows = int(city_df[city_df["was_city_normalized"] == True]["raw_rows"].sum())  # noqa: E712
    c5.metric("Quarantined Rows", f"{rr['quarantined_total']:,}", help="Conflicting or invalid rows held out")
    c6.metric("UTC → IST Converted (Q11)", f"{utc_rows:,}", help="Raw legacy_pos ISO UTC rows normalized to IST")
    c7.metric("City Variants Normalized", f"{city_norm_rows:,}", help="Rows mapped via controlled dictionary")
    c8.metric(
        "Refund Linkage Success",
        f"{ref['linkage_success_pct']:.2f}%",
        f"{ref['linked_to_delivered']:,} / {ref['dedup_refund_events']:,} linked",
        delta_color="off",
        help="After stripping terminal '-R' suffix from REFUNDED order_id",
    )

    st.divider()

    # Row 1 Charts: Reconciliation Waterfall + Issue Ranking
    col_l, col_r = st.columns(2)
    with col_l:
        wf_fig = go.Figure(
            go.Waterfall(
                name="Row Flow",
                orientation="v",
                measure=["absolute", "relative", "relative", "relative", "relative", "relative", "relative", "total"],
                x=[
                    "Raw Rows",
                    "Exact Dupes",
                    "Semantic Dupes",
                    "Test Excl.",
                    "Quarantined",
                    "Cancelled*",
                    "Refunds*",
                    "Clean Delivered",
                ],
                y=[
                    rr["raw_orders"],
                    -rr["removed_duplicate_exact"],
                    -rr["removed_duplicate_semantic"],
                    -rr["removed_test_orders_after_dedup"],
                    -rr["quarantined_total"],
                    -rr["retained_cancelled"],
                    -rr["retained_refund_events"],
                    rr["retained_delivered"],
                ],
                connector={"line": {"color": "#334155"}},
                increasing={"marker": {"color": "#10B981"}},
                decreasing={"marker": {"color": "#EF4444"}},
                totals={"marker": {"color": "#6366F1"}},
            )
        )
        wf_fig.update_layout(
            **PLOTLY_LAYOUT,
            title="Raw-to-Clean Row Reconciliation Waterfall (*Separate Fact Tables)",
            yaxis_title="Row Count",
        )
        st.plotly_chart(wf_fig, use_container_width=True)

    with col_r:
        rank_df = audit_df[audit_df["rows_affected_before"] > 0].sort_values("rows_affected_before", ascending=True)
        iss_fig = px.bar(
            rank_df,
            x="rows_affected_before",
            y="issue_id",
            color="validation_status",
            orientation="h",
            title="M1 Data-Quality Issues (Pre-Clean Rows — Non-Additive)",
            color_discrete_map={"PASS": "#10B981", "INFO": "#06B6D4", "FAIL": "#EF4444"},
            hover_data=["description", "method"],
            text="rows_affected_before",
        )
        iss_fig.update_traces(texttemplate="%{text:,}", textposition="outside")
        iss_fig.update_layout(**PLOTLY_LAYOUT, xaxis_title="Rows Affected Before Cleaning", yaxis_title="")
        st.plotly_chart(iss_fig, use_container_width=True)

    # Row 2 Charts: Duplicate Breakdown + City Before/After
    col_l2, col_r2 = st.columns(2)
    with col_l2:
        dup_fig = px.bar(
            dup_df,
            x="status",
            y="row_count",
            color="dup_classification",
            barmode="stack",
            title="Duplicate Removals by Status (Exact vs. Semantic)",
            color_discrete_map={"EXACT_DUPLICATE": "#6366F1", "SEMANTIC_DUPLICATE": "#06B6D4"},
            text="row_count",
        )
        dup_fig.update_traces(texttemplate="%{text:,}", textposition="inside")
        dup_fig.update_layout(**PLOTLY_LAYOUT, yaxis_title="Excess Rows Removed", xaxis_title="Order Status")
        st.plotly_chart(dup_fig, use_container_width=True)

    with col_r2:
        city_before = city_df.groupby("canonical_city", as_index=False).apply(
            lambda g: pd.Series(
                {
                    "Canonical Raw": int(g.loc[g["was_city_normalized"] == False, "raw_rows"].sum()),  # noqa: E712
                    "Variant Mapped": int(g.loc[g["was_city_normalized"] == True, "raw_rows"].sum()),  # noqa: E712
                }
            ),
            include_groups=False,
        )
        city_melt = city_before.melt(id_vars="canonical_city", var_name="City Input", value_name="Rows")
        city_fig = px.bar(
            city_melt,
            x="canonical_city",
            y="Rows",
            color="City Input",
            barmode="stack",
            title="City Normalization: Canonical vs. Controlled Variants Mapped",
            color_discrete_map={"Canonical Raw": "#10B981", "Variant Mapped": "#F59E0B"},
            text="Rows",
        )
        city_fig.update_traces(texttemplate="%{text:,}", textposition="inside")
        city_fig.update_layout(**PLOTLY_LAYOUT, xaxis_title="Canonical City", yaxis_title="Raw Order Rows")
        st.plotly_chart(city_fig, use_container_width=True)

    # Row 3 Charts: Timestamp Impact + Refund Linkage Before/After
    col_l3, col_r3 = st.columns(2)
    with col_l3:
        ts_items = [
            ("Hour Changed", int(ts_df["hour_shifted_rows"].sum())),
            ("Night/Day Flipped", int(ts_df["night_day_flipped_rows"].sum())),
            ("Date Changed", int(ts_df["date_shifted_rows"].sum())),
            ("Launch Flipped", int(ts_df["launch_flipped_rows"].sum())),
        ]
        ts_fig = go.Figure(
            data=[
                go.Bar(
                    x=[k for k, _ in ts_items],
                    y=[v for _, v in ts_items],
                    marker_color=["#6366F1", "#06B6D4", "#F59E0B", "#EF4444"],
                    text=[f"{v:,}" for _, v in ts_items],
                    textposition="outside",
                )
            ]
        )
        ts_fig.update_layout(**PLOTLY_LAYOUT, title="UTC → IST Timestamp Classification Impact", yaxis_title="Rows Affected")
        st.plotly_chart(ts_fig, use_container_width=True)

    with col_r3:
        ref_fig = go.Figure(
            data=[
                go.Bar(
                    x=["Naive Exact Join (Raw order_id)", "Terminal '-R' Stripped (CLN-005)"],
                    y=[0, ref["linked_to_delivered"]],
                    marker_color=["#EF4444", "#10B981"],
                    text=["0 (0.0%)", f"{ref['linked_to_delivered']:,} ({ref['linkage_success_pct']:.1f}%)"],
                    textposition="outside",
                )
            ]
        )
        ref_fig.update_layout(
            **PLOTLY_LAYOUT,
            title="Refund Parent Linkage: Before vs. After '-R' Fix",
            yaxis_title="Linked Refund Events",
            yaxis_range=[0, max(ref["linked_to_delivered"], 1) * 1.18],
        )
        st.plotly_chart(ref_fig, use_container_width=True)

    # Validation Matrix & M1 Answers
    st.markdown("#### Independent Reconciliation Matrix")
    assert_df = pd.DataFrame(recon["assertions"])
    assert_df["status"] = assert_df["passed"].map({True: "PASS", False: "FAIL"})
    st.dataframe(assert_df[["check_id", "status", "detail"]], use_container_width=True, hide_index=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("#### Verified M1 Business Answers")
        st.dataframe(bq_df, use_container_width=True, hide_index=True)
    with col_b:
        st.markdown("#### Eligible Store-Night Calendar (56 Nights)")
        st.dataframe(sn_df, use_container_width=True, hide_index=True)

    st.markdown("#### M1 Data Quality Audit Table")
    st.dataframe(audit_df, use_container_width=True, hide_index=True)
    st.download_button(
        label="Download Aggregate Data Quality Audit (CSV)",
        data=audit_df.to_csv(index=False).encode("utf-8"),
        file_name="nightowl_m1_data_quality_audit.csv",
        mime="text/csv",
    )

    with st.expander("Source Inventory & Cleaning Methodology Evidence"):
        if not source_inv.empty:
            st.dataframe(source_inv, use_container_width=True, hide_index=True)
        st.markdown(
            """
            - **Zero PII exposed:** Only safe aggregate audit counts are loaded by this page.
            - **Atomic publication:** Outputs are staged, verified independently in a fresh DuckDB session, and atomically promoted.
            - **Official formula preserved (`CLN-008`):** Refund-adjusted contribution sensitivity will be reported separately in Phase 3+.
            - **Trailing refunds (`CLN-006`):** `36` refund events dated `2026-11-23` are preserved in `clean_refund_events` without adding a 57th operating store-night.
            """
        )
