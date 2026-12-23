"""Phase 1 forensic data profiling orchestrator and Plotly diagnostic generator."""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import psutil

from src.validation.integrity_checks import (
    run_experiment_assignment_diagnostics,
    run_foreign_key_checks,
    run_store_night_diagnostics,
)
from src.validation.profile_anomalies import (
    build_normalized_orders_temp_table,
    run_city_diagnostics,
    run_duplicate_diagnostics,
    run_financial_and_test_anomalies,
    run_issue_overlap_analysis,
    run_refund_diagnostics,
    run_status_diagnostics,
    run_timestamp_diagnostics,
)
from src.validation.schema_checks import (
    RAW_DIR,
    REPO_ROOT,
    TMP_SPILL_DIR,
    build_source_inventory,
    create_bounded_duckdb,
    load_raw_tables_as_varchar,
    profile_all_columns,
    profile_categorical_distributions,
)

OUTPUT_DIR = REPO_ROOT / "outputs" / "profiling"
CHARTS_DIR = OUTPUT_DIR / "charts"

NIGHTOWL_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=55, r=30, t=60, b=50),
)


def _write_diagnostic_charts(
    missing_df: pd.DataFrame,
    status_df: pd.DataFrame,
    dup_df: pd.DataFrame,
    city_df: pd.DataFrame,
    ts_diag: dict[str, Any],
    refund_diag: dict[str, Any],
    overlap_df: pd.DataFrame,
) -> list[str]:
    """Save 7 safe aggregate Plotly diagnostic HTML charts using the NightOwl palette."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    # 1. Missingness chart (non-zero or top columns)
    m_orders = missing_df[missing_df["table_name"] == "orders"].sort_values("missing_pct", ascending=True)
    fig1 = px.bar(
        m_orders,
        x="missing_pct",
        y="column_name",
        orientation="h",
        title="Orders Table: Missing & Blank Value Share (%)",
        color_discrete_sequence=["#6366F1"],
        text="missing_pct",
    )
    fig1.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
    fig1.update_layout(**NIGHTOWL_LAYOUT, xaxis_title="Missing / Blank (%)", yaxis_title="")
    p1 = CHARTS_DIR / "01_missingness.html"
    fig1.write_html(p1, include_plotlyjs="cdn")
    written.append(p1.relative_to(REPO_ROOT).as_posix())

    # 2. Raw status distribution
    st_agg = status_df.groupby("status", as_index=False)["raw_rows"].sum().sort_values("raw_rows", ascending=False)
    fig2 = px.bar(
        st_agg,
        x="status",
        y="raw_rows",
        title="Orders Table: Raw Status Distribution",
        color="status",
        color_discrete_sequence=["#10B981", "#EF4444", "#F59E0B", "#06B6D4"],
        text="raw_rows",
    )
    fig2.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig2.update_layout(**NIGHTOWL_LAYOUT, yaxis_title="Raw Rows", xaxis_title="Status", showlegend=False)
    p2 = CHARTS_DIR / "02_status_distribution.html"
    fig2.write_html(p2, include_plotlyjs="cdn")
    written.append(p2.relative_to(REPO_ROOT).as_posix())

    # 3. Duplicate-pattern comparison
    dup_sel = dup_df[dup_df["pattern_id"].isin(["EXACT_RAW_ALL_COLS", "DUP_ORDER_ID_ANY", "DUP_ORDER_ID_STATUS_RAW", "SEMANTIC_DUP_ALL_NORM_COLS", "SEMANTIC_DUP_DELIVERED"])]
    fig3 = px.bar(
        dup_sel,
        x="pattern_id",
        y="excess_duplicate_rows",
        title="Duplicate Pattern Comparison (Excess Rows — Do Not Sum)",
        color_discrete_sequence=["#06B6D4"],
        text="excess_duplicate_rows",
    )
    fig3.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig3.update_layout(**NIGHTOWL_LAYOUT, xaxis_title="Pattern", yaxis_title="Excess Duplicate Rows")
    p3 = CHARTS_DIR / "03_duplicate_patterns.html"
    fig3.write_html(p3, include_plotlyjs="cdn")
    written.append(p3.relative_to(REPO_ROOT).as_posix())

    # 4. City-variant comparison (orders table)
    c_ord = city_df[city_df["source_table"] == "orders"].sort_values("row_count", ascending=True)
    fig4 = px.bar(
        c_ord,
        x="row_count",
        y="original_city",
        orientation="h",
        color="is_exact_canonical",
        color_discrete_map={True: "#10B981", False: "#F59E0B"},
        title="Orders Table: Raw City Variants vs Canonical Names",
        text="row_count",
    )
    fig4.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig4.update_layout(**NIGHTOWL_LAYOUT, xaxis_title="Raw Order Rows", yaxis_title="Raw City String")
    p4 = CHARTS_DIR / "04_city_variants.html"
    fig4.write_html(p4, include_plotlyjs="cdn")
    written.append(p4.relative_to(REPO_ROOT).as_posix())

    # 5. Timestamp normalization impact
    shifts = ts_diag["raw_vs_normalized_shifts"]
    shift_items = [
        ("Date Changed", shifts["date_changed_rows"]),
        ("Hour Changed", shifts["hour_changed_rows"]),
        ("Night/Day Flipped", shifts["night_day_flipped_rows"]),
        ("Launch Flipped", shifts["launch_flipped_rows"]),
        ("Week Changed", shifts["week_changed_rows"]),
    ]
    fig5 = go.Figure(
        data=[
            go.Bar(
                x=[k for k, _ in shift_items],
                y=[v for _, v in shift_items],
                marker_color="#6366F1",
                text=[f"{v:,}" for _, v in shift_items],
                textposition="outside",
            )
        ]
    )
    fig5.update_layout(**NIGHTOWL_LAYOUT, title="UTC → IST Normalization Impact (Rows Changing Classification)", yaxis_title="Rows Affected")
    p5 = CHARTS_DIR / "05_timestamp_impact.html"
    fig5.write_html(p5, include_plotlyjs="cdn")
    written.append(p5.relative_to(REPO_ROOT).as_posix())

    # 6. Refund anomaly distribution
    pl = refund_diag["parent_linkage"]
    ref_items = [
        ("Linked to Delivered", pl["linked_to_delivered"]),
        ("Orphan (No Delivered)", pl["orphan_no_delivered_parent"]),
        ("Partial Refund Rows", pl["single_row_partial_refund"]),
        ("Full Refund Rows", pl["single_row_full_refund"]),
        ("Exceeds Parent GMV", pl["single_row_exceeds_gmv"]),
        ("Crosses Launch", pl["crosses_launch_boundary"]),
        ("Diff Date", pl["diff_calendar_date"]),
        ("Diff Night/Day", pl["diff_night_day_band"]),
    ]
    fig6 = go.Figure(
        data=[
            go.Bar(
                x=[k for k, _ in ref_items],
                y=[v for _, v in ref_items],
                marker_color=["#10B981", "#EF4444", "#06B6D4", "#6366F1", "#EF4444", "#F59E0B", "#F59E0B", "#F59E0B"],
                text=[f"{v:,}" for _, v in ref_items],
                textposition="outside",
            )
        ]
    )
    fig6.update_layout(**NIGHTOWL_LAYOUT, title="Refund Forensic Diagnostics (Row Counts)", yaxis_title="Refund Rows")
    p6 = CHARTS_DIR / "06_refund_diagnostics.html"
    fig6.write_html(p6, include_plotlyjs="cdn")
    written.append(p6.relative_to(REPO_ROOT).as_posix())

    # 7. Data quality issue ranking (non-additive)
    iss = overlap_df[(overlap_df["section"] == "single_issue") & (overlap_df["row_count"] > 0)].sort_values("row_count", ascending=True)
    fig7 = px.bar(
        iss,
        x="row_count",
        y="issue_a",
        orientation="h",
        color="category",
        title="Data Quality & Lifecycle Flag Ranking (Non-Additive / Overlapping)",
        color_discrete_sequence=["#6366F1", "#06B6D4", "#F59E0B", "#EF4444", "#10B981"],
        text="row_count",
    )
    fig7.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig7.update_layout(**NIGHTOWL_LAYOUT, xaxis_title="Rows Flagged", yaxis_title="")
    p7 = CHARTS_DIR / "07_issue_ranking.html"
    fig7.write_html(p7, include_plotlyjs="cdn")
    written.append(p7.relative_to(REPO_ROOT).as_posix())

    return written


def run_phase1_profiling(memory_limit: str = "512MB", threads: int = 2) -> dict[str, Any]:
    """Execute complete Phase 1 profiling pipeline and save all safe aggregate artifacts."""
    t0 = time.perf_counter()
    proc = psutil.Process()
    vm_before = psutil.virtual_memory()
    rss_start_mb = proc.memory_info().rss / (1024 ** 2)
    peak_rss_mb = rss_start_mb

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    con = create_bounded_duckdb(memory_limit=memory_limit, threads=threads)
    try:
        row_counts = load_raw_tables_as_varchar(con, RAW_DIR)
        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 ** 2))

        source_inv = build_source_inventory(RAW_DIR, row_counts)
        col_profiles, missing_df = profile_all_columns(con, list(row_counts.keys()))
        cat_dists = profile_categorical_distributions(con)

        # Build normalized diagnostic temp view (raw files untouched)
        build_normalized_orders_temp_table(con)
        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 ** 2))

        ts_diag = run_timestamp_diagnostics(con)
        dup_df = run_duplicate_diagnostics(con)
        city_df = run_city_diagnostics(con)
        status_df = run_status_diagnostics(con)
        refund_diag = run_refund_diagnostics(con)
        fin_anom_df = run_financial_and_test_anomalies(con)
        fk_df = run_foreign_key_checks(con)
        sn_df, sn_meta = run_store_night_diagnostics(con)
        ea_df, ea_meta = run_experiment_assignment_diagnostics(con)
        overlap_df = run_issue_overlap_analysis(con)
        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 ** 2))

        # Write all 14 required outputs
        source_inv.to_csv(OUTPUT_DIR / "source_inventory.csv", index=False)
        col_profiles.to_csv(OUTPUT_DIR / "column_profiles.csv", index=False)
        missing_df.to_csv(OUTPUT_DIR / "missing_values.csv", index=False)
        status_df.to_csv(OUTPUT_DIR / "status_distribution.csv", index=False)
        (OUTPUT_DIR / "timestamp_diagnostics.json").write_text(json.dumps(ts_diag, indent=2), encoding="utf-8")
        dup_df.to_csv(OUTPUT_DIR / "duplicate_summary.csv", index=False)
        city_df.to_csv(OUTPUT_DIR / "city_variants.csv", index=False)
        (OUTPUT_DIR / "refund_diagnostics.json").write_text(json.dumps(refund_diag, indent=2), encoding="utf-8")
        fin_anom_df.to_csv(OUTPUT_DIR / "financial_anomalies.csv", index=False)
        fk_df.to_csv(OUTPUT_DIR / "foreign_key_checks.csv", index=False)
        sn_df.to_csv(OUTPUT_DIR / "store_night_diagnostics.csv", index=False)
        ea_df.to_csv(OUTPUT_DIR / "experiment_assignment_summary.csv", index=False)
        overlap_df.to_csv(OUTPUT_DIR / "issue_overlap_summary.csv", index=False)

        charts_written = _write_diagnostic_charts(
            missing_df, status_df, dup_df, city_df, ts_diag, refund_diag, overlap_df
        )

        elapsed_s = round(time.perf_counter() - t0, 2)
        vm_after = psutil.virtual_memory()
        summary = {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "phase": "Phase 1 — Forensic Profiling (Diagnostic Only, No Production Cleaning)",
            "duckdb_settings": {"memory_limit": memory_limit, "threads": threads},
            "resources": {
                "runtime_seconds": elapsed_s,
                "system_total_ram_gb": round(vm_before.total / 1024**3, 2),
                "system_available_ram_start_gb": round(vm_before.available / 1024**3, 2),
                "system_available_ram_end_gb": round(vm_after.available / 1024**3, 2),
                "process_rss_start_mb": round(rss_start_mb, 2),
                "process_rss_peak_mb": round(peak_rss_mb, 2),
            },
            "row_counts": row_counts,
            "categorical_distributions": cat_dists,
            "store_night_meta": sn_meta,
            "experiment_assignment_meta": ea_meta,
            "timestamp_q11_candidates": ts_diag["q11_candidates"],
            "timestamp_shifts": ts_diag["raw_vs_normalized_shifts"],
            "refund_summary": refund_diag["row_counts_and_signs"],
            "refund_linkage": refund_diag["parent_linkage"],
            "charts_generated": charts_written,
        }
        (OUTPUT_DIR / "profile_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    finally:
        con.close()
        if TMP_SPILL_DIR.exists():
            shutil.rmtree(TMP_SPILL_DIR, ignore_errors=True)
