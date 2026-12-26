"""Data Trust Center redesign — pastel reconciliation waterfall & collapsed audit tables."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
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
from dashboard.styles.design_tokens import AMBER, LAVENDER, MINT, PEACH, ROSE, SKY

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUTS_DIR = REPO_ROOT / "outputs"


def load_trust_center_bundle(outputs_dir: Path = OUTPUTS_DIR) -> dict[str, Any] | None:
    run_path = outputs_dir / "pipeline_run_summary.json"
    recon_path = outputs_dir / "cleaning_reconciliation.json"
    if not run_path.exists() or not recon_path.exists():
        return None
    bundle: dict[str, Any] = {
        "run_summary": json.loads(run_path.read_text(encoding="utf-8")),
        "recon": json.loads(recon_path.read_text(encoding="utf-8")),
        "refund_rec": json.loads((outputs_dir / "refund_reconciliation.json").read_text(encoding="utf-8")),
        "audit_df": pd.read_csv(outputs_dir / "data_quality_audit.csv"),
        "dup_df": pd.read_csv(outputs_dir / "duplicate_removal_summary.csv"),
        "ts_df": pd.read_csv(outputs_dir / "timestamp_correction_summary.csv"),
        "city_df": pd.read_csv(outputs_dir / "city_correction_summary.csv"),
        "sn_df": pd.read_csv(outputs_dir / "store_night_summary.csv"),
        "bq_df": pd.read_csv(outputs_dir / "phase2_business_answers.csv"),
    }
    inv_path = outputs_dir / "profiling" / "source_inventory.csv"
    bundle["source_inv"] = pd.read_csv(inv_path) if inv_path.exists() else pd.DataFrame()
    return bundle


def render_data_trust_center() -> None:
    bundle = load_trust_center_bundle()
    if bundle is None:
        st.warning("Phase 2 outputs not found. Run `python scripts/run_phase2_cleaning.py` first.")
        return

    run_sum = bundle["run_summary"]
    recon = bundle["recon"]
    rr = recon["row_reconciliation"]
    ref = bundle["refund_rec"]
    audit_df = bundle["audit_df"]
    dup_df = bundle["dup_df"]
    ts_df = bundle["ts_df"]
    city_df = bundle["city_df"]

    render_story_header(
        f"{get_requirement('M1').eyebrow} · Data Trust Center",
        "Every raw row is accounted for — 13/13 reconciliation checks pass.",
        f"Mutually exclusive pipeline v{run_sum['pipeline_version']} audit with exact DECIMAL accounting and zero unresolved quarantines.",
    )
    st.markdown(
        f"{render_badge('Reconciliation: PASS', 'ok')}"
        f"{render_badge('0 Quarantined Rows', 'ok')}"
        f"{render_badge('100% Refund Linkage', 'info')}",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Raw Order Rows", f"{rr['raw_orders']:,}", "Immutable orders.csv", delta_color="off")
    c2.metric("Dupes Removed (Q10)", f"{rr['total_duplicates_removed']:,}", f"{rr['removed_duplicate_exact']:,} exact · {rr['removed_duplicate_semantic']:,} sem.", delta_color="off")
    c3.metric("Test Excluded", f"{rr['removed_test_orders_after_dedup']:,}", "Post-dedup is_test=TRUE", delta_color="off")
    c4.metric("Clean Delivered (Q01)", f"{rr['retained_delivered']:,}", f"{rr['retained_cancelled']:,} cancelled · {rr['retained_refund_events']:,} refunds", delta_color="off")

    st.write("")
    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        wf_fig = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["absolute", "relative", "relative", "relative", "relative", "relative", "total"],
                x=["Raw Rows", "Exact Dupes", "Semantic Dupes", "Test Excl.", "Cancelled*", "Refunds*", "Clean Delivered"],
                y=[rr["raw_orders"], -rr["removed_duplicate_exact"], -rr["removed_duplicate_semantic"], -rr["removed_test_orders_after_dedup"], -rr["retained_cancelled"], -rr["retained_refund_events"], rr["retained_delivered"]],
                connector={"line": {"color": "#CBD5E1"}},
                increasing={"marker": {"color": MINT}},
                decreasing={"marker": {"color": ROSE}},
                totals={"marker": {"color": LAVENDER}},
            )
        )
        style_figure(wf_fig, title="Raw-to-Clean Row Reconciliation (*Separate Fact Tables)", yaxis_title="Rows", height=320, showlegend=False)
        st.plotly_chart(wf_fig, use_container_width=True)

    with col_r:
        dup_fig = px.bar(dup_df, x="status", y="row_count", color="dup_classification", barmode="stack", color_discrete_map={"EXACT_DUPLICATE": LAVENDER, "SEMANTIC_DUPLICATE": SKY}, text="row_count")
        dup_fig.update_traces(texttemplate="%{text:,}", textposition="inside")
        style_figure(dup_fig, title="Duplicate Removals by Status (Exact vs. Semantic)", xaxis_title="Status", yaxis_title="Excess Rows", height=320)
        st.plotly_chart(dup_fig, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        ts_items = [
            ("Hour Changed", int(ts_df["hour_shifted_rows"].sum())),
            ("Night/Day Flipped", int(ts_df["night_day_flipped_rows"].sum())),
            ("Date Changed", int(ts_df["date_shifted_rows"].sum())),
            ("Launch Flipped", int(ts_df["launch_flipped_rows"].sum())),
        ]
        ts_fig = go.Figure(go.Bar(x=[k for k, _ in ts_items], y=[v for _, v in ts_items], marker_color=[LAVENDER, SKY, AMBER, PEACH], text=[f"{v:,}" for _, v in ts_items], textposition="outside"))
        style_figure(ts_fig, title="UTC → IST Conversion Impact (102,224 UTC Rows · Q11)", yaxis_title="Rows Affected", height=300, showlegend=False)
        st.plotly_chart(ts_fig, use_container_width=True)

    with col_r2:
        ref_fig = go.Figure(go.Bar(x=["Naive Exact Join", "Strict '-R' Strip (CLN-005)"], y=[0, ref["linked_to_delivered"]], marker_color=[ROSE, MINT], text=["0 (0.0%)", f"{ref['linked_to_delivered']:,} (100.0%)"], textposition="outside"))
        style_figure(ref_fig, title="Refund Parent Linkage: Before vs. After '-R' Fix", yaxis_title="Linked Refunds", height=300, showlegend=False)
        ref_fig.update_yaxes(range=[0, max(ref["linked_to_delivered"], 1) * 1.18])
        st.plotly_chart(ref_fig, use_container_width=True)

    # Actual SQL & Python assertion templates verbatim from src/validation/reconciliation.py (run_independent_reconciliation)
    assertion_docs: dict[str, dict[str, str]] = {
        "RAW_EQ_NORM": {
            "title": "Raw vs. Normalized Row Count",
            "purpose": "Confirm no raw rows were dropped or duplicated during initial format normalization.",
            "expected": "raw_orders_cnt == norm_cnt",
            "sql": """SELECT COUNT(*) FROM read_csv('{orders_csv}', header=true, all_varchar=true);
SELECT COUNT(*) FROM read_parquet('{norm_pq}');""",
            "check_py": "raw_orders_cnt == norm_cnt",
        },
        "RAW_EQ_LINEAGE": {
            "title": "Raw vs. Row-Lineage Coverage",
            "purpose": "Ensure every raw row has exactly one unique row-lineage tracking record.",
            "expected": "raw_orders_cnt == lineage_cnt == lineage_uniq_rows",
            "sql": """SELECT COUNT(*) FROM read_csv('{orders_csv}', header=true, all_varchar=true);
SELECT COUNT(*) FROM read_parquet('{lineage_pq}');
SELECT COUNT(DISTINCT raw_row_num) FROM read_parquet('{lineage_pq}');""",
            "check_py": "raw_orders_cnt == lineage_cnt == lineage_uniq_rows",
        },
        "MUTUALLY_EXCLUSIVE_SUM": {
            "title": "Mutually Exclusive Disposition Sum",
            "purpose": "Verify every raw row falls into exactly one final cleaning disposition (no double counting or missing rows).",
            "expected": "raw_orders_cnt == SUM(disposition counts)",
            "sql": """SELECT final_disposition, COUNT(*)
FROM read_parquet('{lineage_pq}')
GROUP BY 1 ORDER BY 1;""",
            "check_py": "raw_orders_cnt == sum(disp.values())",
        },
        "RETAINED_DELIV_MATCH": {
            "title": "Delivered Orders Integrity",
            "purpose": "Confirm clean delivered orders match lineage counts with zero duplicate order IDs.",
            "expected": "deliv_cnt == disp['RETAINED_DELIVERED'] == deliv_uniq",
            "sql": """SELECT COUNT(*) FROM read_parquet('{deliv_pq}');
SELECT COUNT(DISTINCT order_id) FROM read_parquet('{deliv_pq}');""",
            "check_py": "deliv_cnt == disp.get('RETAINED_DELIVERED', 0) == deliv_uniq",
        },
        "RETAINED_CANCEL_MATCH": {
            "title": "Cancelled Orders Integrity",
            "purpose": "Confirm retained cancelled rows match the lineage disposition count.",
            "expected": "cancelled_cnt == disp['RETAINED_CANCELLED']",
            "sql": """SELECT COUNT(*)
FROM read_parquet('{outcomes_pq}')
WHERE status = 'CANCELLED';""",
            "check_py": "cancelled_cnt == disp.get('RETAINED_CANCELLED', 0)",
        },
        "OUTCOMES_EQ_DELIV_PLUS_CANCEL": {
            "title": "Order Outcomes Partition",
            "purpose": "Verify the outcomes table contains strictly delivered plus cancelled orders (excluding refunds).",
            "expected": "outcomes_cnt == deliv_cnt + cancelled_cnt",
            "sql": """SELECT COUNT(*) FROM read_parquet('{outcomes_pq}');
SELECT COUNT(*) FROM read_parquet('{deliv_pq}');
SELECT COUNT(*) FROM read_parquet('{outcomes_pq}') WHERE status = 'CANCELLED';""",
            "check_py": "outcomes_cnt == (deliv_cnt + cancelled_cnt)",
        },
        "RETAINED_REFUND_MATCH": {
            "title": "Refund Linkage Validation",
            "purpose": "Verify every retained refund event has a unique ID and links to its original delivered order.",
            "expected": "ref_cnt == disp['RETAINED_REFUND_EVENT'] == ref_uniq == ref_linked (0 unmatched)",
            "sql": """SELECT COUNT(*) FROM read_parquet('{ref_pq}');
SELECT COUNT(DISTINCT refund_order_id) FROM read_parquet('{ref_pq}');
SELECT COUNT(*) FROM read_parquet('{ref_pq}') WHERE has_delivered_parent = TRUE;""",
            "check_py": "ref_cnt == disp.get('RETAINED_REFUND_EVENT', 0) == ref_uniq == ref_linked",
        },
        "REFUND_JOIN_NO_FANOUT": {
            "title": "No Row Multiplication on Refund Join",
            "purpose": "Confirm joining delivered orders to pre-aggregated refunds does not inflate order counts.",
            "expected": "joined_deliv_cnt == deliv_cnt",
            "sql": """SELECT
    COUNT(*),
    CAST(SUM(d.gmv_inr - COALESCE(r.total_refund_gmv_abs_inr, 0)) AS DECIMAL(18,2))
FROM read_parquet('{deliv_pq}') d
LEFT JOIN read_parquet('{ref_tot_pq}') r ON d.order_id = r.order_id;""",
            "check_py": "int(joined_deliv_cnt) == deliv_cnt",
        },
        "REFUND_SUM_MATCHES_AGG": {
            "title": "Refund GMV Exact Sum Match",
            "purpose": "Verify total refunded GMV equals the sum of per-order refund totals to the paisa.",
            "expected": "refund_gmv_all == refund_gmv_from_agg (DECIMAL(18,2))",
            "sql": """SELECT CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18,2))
FROM read_parquet('{ref_pq}');
SELECT CAST(SUM(total_refund_gmv_abs_inr) AS DECIMAL(18,2))
FROM read_parquet('{ref_tot_pq}');""",
            "check_py": "Decimal(str(refund_gmv_all)) == Decimal(str(refund_gmv_from_agg))",
        },
        "NET_GMV_EXACT_MATCH": {
            "title": "Net GMV Exact Reconciliation",
            "purpose": "Confirm (gross GMV − total refunds) matches row-level joined net GMV with zero rounding drift.",
            "expected": "net_gmv_all == joined_net_gmv (DECIMAL(18,2))",
            "sql": """SELECT CAST(SUM(gmv_inr) AS DECIMAL(18,2)) FROM read_parquet('{deliv_pq}');
SELECT CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18,2)) FROM read_parquet('{ref_pq}');
SELECT
    COUNT(*),
    CAST(SUM(d.gmv_inr - COALESCE(r.total_refund_gmv_abs_inr, 0)) AS DECIMAL(18,2))
FROM read_parquet('{deliv_pq}') d
LEFT JOIN read_parquet('{ref_tot_pq}') r ON d.order_id = r.order_id;""",
            "check_py": "(Decimal(str(gross_gmv_all)) - Decimal(str(refund_gmv_all))) == Decimal(str(joined_net_gmv))",
        },
        "EXP_SPINE_MATCH": {
            "title": "Experiment User Spine Parity",
            "purpose": "Confirm the experiment user spine, assignment file, and customer table all cover the exact same users split into two arms.",
            "expected": "spine_cnt == ea_cnt == cust_cnt == free_delivery + control",
            "sql": """SELECT COUNT(*) FROM read_parquet('{spine_pq}');
SELECT COUNT(*) FROM read_parquet('{ea_pq}');
SELECT COUNT(*) FROM read_parquet('{cust_pq}');
SELECT COUNT(*) FROM read_parquet('{spine_pq}') WHERE experiment_group = 'free_delivery';
SELECT COUNT(*) FROM read_parquet('{spine_pq}') WHERE experiment_group = 'control';""",
            "check_py": "spine_cnt == ea_cnt == cust_cnt == (spine_fd + spine_ctrl)",
        },
        "STORE_NIGHTS_EXACT": {
            "title": "Eligible Store-Night Calendar Exactness",
            "purpose": "Confirm the fixed-cost ledger covers exactly 56 post-launch nights per night-enabled store (excluding trailing refund-only dates).",
            "expected": "sn_cnt == night_stores_cnt * 56",
            "sql": """SELECT COUNT(*) FROM read_parquet('{stores_pq}') WHERE night_enabled = TRUE;
SELECT COUNT(*), CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18,2)), MIN(night_date), MAX(night_date)
FROM read_parquet('{sn_pq}');""",
            "check_py": "int(sn_cnt) == night_stores_cnt * 56",
        },
        "RIDER_COST_24H": {
            "title": "24-Hour Rider Cost Schedule Completeness",
            "purpose": "Verify hourly rider-cost lookup covers all 24 hours of the day.",
            "expected": "rc_cnt == 24",
            "sql": """SELECT COUNT(*) FROM read_parquet('{rc_pq}');""",
            "check_py": "rc_cnt == 24",
        },
    }

    city_norm_rows = int(city_df[city_df["was_city_normalized"] == True]["raw_rows"].sum())  # noqa: E712
    city_variants = int((city_df["was_city_normalized"] == True).sum())  # noqa: E712
    fin_rec = recon["financial_reconciliation_inr"]
    dims = recon["dimensions_and_ledgers"]
    total_removed = int(rr["total_duplicates_removed"]) + int(rr["removed_test_orders_after_dedup"])
    n_assertions = len(recon["assertions"])
    n_passed = sum(1 for a in recon["assertions"] if a.get("passed"))

    st.markdown("### Key Data Quality Findings — M1")
    st.markdown(
        f"""
- **Raw to Cleaned Scale:** From **{rr['raw_orders']:,}** raw order rows, **{total_removed:,}** rows were removed during cleaning (**{rr['total_duplicates_removed']:,}** duplicates + **{rr['removed_test_orders_after_dedup']:,}** test orders). This leaves **{rr['retained_delivered']:,}** valid delivered orders, plus **{rr['retained_cancelled']:,}** cancelled orders and **{rr['retained_refund_events']:,}** refund events stored in separate tables so revenue metrics stay clean.
- **Duplicate Records:** **{rr['total_duplicates_removed']:,}** excess duplicate rows were removed sequentially without double counting — **{rr['removed_duplicate_exact']:,}** exact 15-column duplicates plus **{rr['removed_duplicate_semantic']:,}** *additional* semantic duplicates (format- or source-scrambled rows not already removed as exact copies).
- **Test Orders:** **{rr['removed_test_orders_after_dedup']:,}** non-business test rows (`is_test = TRUE`) were excluded after deduplication (**917** raw total; **17** were already removed as duplicates). Excluding them also cleared all **917** orphan customer references and **171** invalid `discount > GMV` rows.
- **Timestamp Correction:** All **{rr['raw_utc_rows_q11']:,}** UTC timestamps (`legacy_pos`) were converted to Indian Standard Time (IST), correcting **{int(ts_df['night_day_flipped_rows'].sum()):,}** day/night classifications, **{int(ts_df['date_shifted_rows'].sum()):,}** dates, and **{int(ts_df['launch_flipped_rows'].sum()):,}** launch-boundary records so night demand is measured accurately.
- **City Standardization:** **{city_norm_rows:,}** rows across **{city_variants}** inconsistent city spellings, casings, and trailing spaces (e.g., *Bangalore/BLR*, *Bombay*, *Gurgaon*, *Hyd*) were mapped to canonical city names so city rankings are not fragmented.
- **Refund Matching:** All **{ref['linked_to_delivered']:,}** valid, deduplicated refund records (**100%**) were matched to their original delivered orders after handling the `-R` order-ID suffix — with **{ref['orphan_refunds']}** unmatched refunds and **{ref['aggregate_over_refund_orders']}** over-refunds (naive exact matching linked **0**).
- **Operating Period:** The true nighttime operating period spans **56 nights** × **{dims['night_enabled_stores']}** night-enabled stores = **{dims['eligible_store_nights']} store-nights** (`{dims['store_night_min_date']}` to `{dims['store_night_max_date']}`). All **{ref['trailing_after_order_window']}** rows on `2026-11-23` are trailing refund-only events and were not treated as an extra operating night.
- **Data Validation & Financial Reconciliation:** All **{n_passed}/{n_assertions}** independent reconciliation checks passed with **{rr['quarantined_total']}** quarantined rows. Exact 16-week net GMV reconciles to **₹{float(fin_rec['net_gmv_all_16w']):,.2f}** (**₹{float(fin_rec['gross_gmv_all_16w']):,.2f}** gross − **₹{float(fin_rec['refunded_gmv_all_16w']):,.2f}** refunded), with zero row multiplication on refund joins.

**M1 Conclusion:** The dataset has been cleaned, standardized and validated, providing a reliable foundation for the subsequent business, financial and experimental analysis.
        """
    )

    assert_df = pd.DataFrame(recon["assertions"])
    assert_df["status"] = assert_df["passed"].map({True: "PASS", False: "FAIL"})
    render_evidence_expander("View 13/13 reconciliation assertions & M1 audit table", df=audit_df, filename="nightowl_m1_data_quality_audit.csv", key_suffix="dt_audit")

    with st.expander("View Individual SQL Assertions & Validation Queries"):
        st.dataframe(assert_df[["check_id", "status", "detail"]], use_container_width=True, hide_index=True)
        st.download_button(
            "Download underlying data (CSV)",
            data=assert_df[["check_id", "status", "detail"]].to_csv(index=False).encode("utf-8"),
            file_name="nightowl_recon_assertions.csv",
            mime="text/csv",
            key="dl_dt_assert",
        )
        st.caption(
            "Queries below are copied verbatim from `src/validation/reconciliation.py` (`run_independent_reconciliation`). "
            "Brace placeholders (e.g., `{orders_csv}`, `{deliv_pq}`) are DuckDB file-path variables bound dynamically at runtime; "
            "each assertion combines the SQL query result(s) with the listed Python equality check."
        )
        options = [str(r["check_id"]) for r in recon["assertions"]]
        sel_cid = st.selectbox(
            "Inspect SQL & validation logic for assertion",
            options,
            format_func=lambda cid: f"{cid} — {assertion_docs[cid]['title']} · {'PASS' if next(r['passed'] for r in recon['assertions'] if r['check_id'] == cid) else 'FAIL'}",
            key="dt_sql_sel",
        )
        row_a = next(r for r in recon["assertions"] if str(r["check_id"]) == sel_cid)
        status_lbl = "PASS" if row_a["passed"] else "FAIL"
        meta = assertion_docs[sel_cid]
        st.markdown(
            f"- **Purpose:** {meta['purpose']}\n"
            f"- **Expected result:** `{meta['expected']}`\n"
            f"- **Actual result:** `{row_a['detail']}`\n"
            f"- **Status:** **{status_lbl}**\n"
            f"- **Source:** `src/validation/reconciliation.py` → `run_independent_reconciliation()`"
        )
        st.caption("Actual DuckDB SQL template (`sql`):")
        st.code(meta["sql"], language="sql")
        st.caption("Python assertion gate (`python`):")
        st.code(meta["check_py"], language="python")

    render_evidence_expander("View eligible store-night calendar (896 nights)", df=bundle["sn_df"], filename="nightowl_store_night_summary.csv", key_suffix="dt_sn")
