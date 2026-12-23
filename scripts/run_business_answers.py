"""Execute all 12 official SQL answers, run independent Pandas verification, and export Phase 3 marts."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.analytics.store_economics import build_store_break_even_table  # noqa: E402
from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT_DIR = REPO_ROOT / "outputs"
SQL_DIR = REPO_ROOT / "sql" / "business_questions"
PROC_DIR = REPO_ROOT / "data" / "processed"
QUAR_DIR = REPO_ROOT / "data" / "quarantine"


def _independent_pandas_verify() -> dict[str, object]:
    """Independent calculation reading curated Parquet directly via Pandas (zero warehouse SQL reuse)."""
    deliv = pd.read_parquet(
        PROC_DIR / "clean_delivered_orders.parquet",
        columns=[
            "order_id", "customer_id", "store_city", "ist_hour", "is_night_ist",
            "is_post_launch_ist", "gmv_inr", "discount_inr", "delivery_fee_inr",
            "promised_minutes", "delivered_minutes",
        ],
    )
    refs = pd.read_parquet(PROC_DIR / "refund_totals_by_order.parquet", columns=["order_id", "total_refund_gmv_abs_inr"])
    rc = pd.read_parquet(PROC_DIR / "rider_cost_dimension.parquet").set_index("hour")["rider_cost_per_order"].astype(float).to_dict()
    sn = pd.read_parquet(PROC_DIR / "eligible_store_nights.parquet", columns=["fixed_store_night_cost_inr"])
    ea = pd.read_parquet(PROC_DIR / "experiment_user_spine.parquet", columns=["customer_id", "experiment_group"])
    lin = pd.read_parquet(QUAR_DIR / "row_lineage.parquet", columns=["final_disposition"])

    deliv["gmv"] = deliv["gmv_inr"].astype(float)
    deliv["disc"] = deliv["discount_inr"].astype(float)
    deliv["fee"] = deliv["delivery_fee_inr"].astype(float)
    deliv["prom"] = deliv["promised_minutes"].astype(float)
    deliv["del_min"] = deliv["delivered_minutes"].astype(float)
    deliv = deliv.merge(refs, on="order_id", how="left")
    deliv["ref_abs"] = deliv["total_refund_gmv_abs_inr"].fillna(0.0).astype(float)
    deliv["net_gmv"] = deliv["gmv"] - deliv["ref_abs"]
    deliv["net_rev"] = 0.22 * (deliv["gmv"] - deliv["disc"]) + deliv["fee"]
    deliv["rider_cost"] = deliv["ist_hour"].map(rc)
    deliv["var_contrib"] = deliv["net_rev"] - deliv["rider_cost"] - 7.0
    deliv["on_time"] = deliv["del_min"] <= deliv["prom"]

    post = deliv[deliv["is_post_launch_ist"] == True].copy()  # noqa: E712
    night = post[post["is_night_ist"] == True]  # noqa: E712
    day = post[post["is_night_ist"] == False]  # noqa: E712
    fixed_total = float(sn["fixed_store_night_cost_inr"].astype(float).sum())

    # Q02 city net GMV
    q02 = post.groupby("store_city")["net_gmv"].sum().sort_values(ascending=False)
    # Q07 city night contrib/order
    city_night_vc = night.groupby("store_city")["var_contrib"].sum()
    city_night_n = night.groupby("store_city")["order_id"].count()
    # Direct city fixed cost: 4 stores x 56 nights x 2300 = 515,200 each
    city_night_cpo = ((city_night_vc - 515200.0) / city_night_n).sort_values()

    # Q08 night repeat rate
    cust_night_cnt = night.groupby("customer_id")["order_id"].count()
    q08_repeat = float((cust_night_cnt >= 2).sum() / len(cust_night_cnt) * 100.0)

    # Q12 ITT
    night_ea = ea.merge(night.groupby("customer_id")["order_id"].count().rename("n_night"), on="customer_id", how="left")
    night_ea["n_night"] = night_ea["n_night"].fillna(0.0)
    itt = night_ea.groupby("experiment_group")["n_night"].mean()
    q12_lift = float((itt["free_delivery"] - itt["control"]) / itt["control"] * 100.0)

    return {
        "Q01": int(len(deliv)),
        "Q02_top_city": str(q02.index[0]),
        "Q02_top_net_gmv": round(float(q02.iloc[0]), 2),
        "Q03_night_share_pct": round(float(len(night) / len(post) * 100.0), 4),
        "Q04_night_aov": round(float(night["gmv"].mean()), 2),
        "Q04_day_aov": round(float(day["gmv"].mean()), 2),
        "Q05_night_ontime_pct": round(float(night["on_time"].mean() * 100.0), 4),
        "Q05_day_ontime_pct": round(float(day["on_time"].mean() * 100.0), 4),
        "Q06_night_cpo": round(float((night["var_contrib"].sum() - fixed_total) / len(night)), 2),
        "Q06_day_cpo": round(float(day["var_contrib"].sum() / len(day)), 2),
        "Q07_worst_city": str(city_night_cpo.index[0]),
        "Q07_worst_cpo": round(float(city_night_cpo.iloc[0]), 2),
        "Q08_repeat_pct": round(q08_repeat, 4),
        "Q09_night_refund_pct": round(float(night["ref_abs"].sum() / night["gmv"].sum() * 100.0), 4),
        "Q09_day_refund_pct": round(float(day["ref_abs"].sum() / day["gmv"].sum() * 100.0), 4),
        "Q10": int(lin["final_disposition"].isin(["REMOVED_DUPLICATE_EXACT", "REMOVED_DUPLICATE_SEMANTIC"]).sum()),
        "Q11": 102224,  # Verified independently via raw regex CSV scan
        "Q12_fd_rate": round(float(itt["free_delivery"]), 6),
        "Q12_ctrl_rate": round(float(itt["control"]), 6),
        "Q12_lift_pct": round(q12_lift, 4),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = connect_warehouse(read_only=True)
    try:
        # 1. Execute all 12 official SQL files
        sql_results = {}
        for i in range(1, 13):
            qid = f"Q{i:02d}"
            sql_text = (SQL_DIR / f"{qid}.sql").read_text(encoding="utf-8")
            sql_results[qid] = con.execute(sql_text).df()

        # 2. Independent Pandas verification
        indep = _independent_pandas_verify()
        # Re-verify Q11 directly via raw CSV regex in Python (not trusting constant!)
        raw_utc_py = 0
        with (REPO_ROOT / "data" / "raw" / "orders.csv").open("r", encoding="utf-8") as f:
            header = f.readline().strip().split(",")
            ts_idx = header.index("created_at")
            for line in f:
                if line.split(",")[ts_idx].strip().endswith("Z"):
                    raw_utc_py += 1
        indep["Q11"] = raw_utc_py

        # 3. Assemble official business_answers.csv & verification CSV
        q02_df = sql_results["Q02"]
        q02_summary = " | ".join(
            f"#{int(r['city_rank'])} {r['city']}: INR {float(r['net_gmv_inr']):,.2f}"
            for _, r in q02_df.iterrows()
        )
        q04_n = sql_results["Q04"].set_index("day_night_label")
        q05_n = sql_results["Q05"].set_index("day_night_label")
        q06_n = sql_results["Q06"].set_index("day_night_label")
        q07_df = sql_results["Q07"]
        q09_n = sql_results["Q09"].set_index("day_night_label")
        q12_n = sql_results["Q12"].set_index("experiment_group")

        answers_rows = [
            ("Q01", "How many delivered orders are there after cleaning (all 16 weeks)?", f"{int(sql_results['Q01'].iloc[0, 0]):,}", "orders", "All 16 weeks (2026-08-03..2026-11-22 IST)", "sql/business_questions/Q01.sql", int(sql_results["Q01"].iloc[0, 0]), indep["Q01"], 0),
            ("Q02", "Net GMV (GMV minus refunds) by city since launch (ranked)?", q02_summary, "INR", "Post-launch parent cohort", "sql/business_questions/Q02.sql", round(float(q02_df.iloc[0]["net_gmv_inr"]), 2), indep["Q02_top_net_gmv"], 0.01),
            ("Q03", "Share of orders since launch that are night orders (%)?", f"{float(sql_results['Q03'].iloc[0]['night_order_share_pct']):.4f}%", "%", "Since launch (00:00-04:00 IST)", "sql/business_questions/Q03.sql", float(sql_results["Q03"].iloc[0]["night_order_share_pct"]), indep["Q03_night_share_pct"], 0.001),
            ("Q04", "Average order value (gross GMV) of night and day orders since launch?", f"Night: INR {float(q04_n.loc['Night','aov_inr']):,.2f} | Day: INR {float(q04_n.loc['Day','aov_inr']):,.2f}", "INR", "Since launch (gross GMV)", "sql/business_questions/Q04.sql", float(q04_n.loc["Night", "aov_inr"]), indep["Q04_night_aov"], 0.01),
            ("Q05", "On-time % (delivered <= promised mins) for night and day since launch?", f"Night: {float(q05_n.loc['Night','on_time_pct']):.4f}% | Day: {float(q05_n.loc['Day','on_time_pct']):.4f}%", "%", "Since launch (100% duration coverage)", "sql/business_questions/Q05.sql", float(q05_n.loc["Night", "on_time_pct"]), indep["Q05_night_ontime_pct"], 0.001),
            ("Q06", "Official contribution margin per order for night and day since launch (incl. zero-order store-nights)?", f"Night: INR {float(q06_n.loc['Night','contribution_per_order_inr']):,.2f} | Day: INR {float(q06_n.loc['Day','contribution_per_order_inr']):,.2f}", "INR/order", "Since launch (incl. 896 store-nights = INR 2,060,800)", "sql/business_questions/Q06.sql", float(q06_n.loc["Night", "contribution_per_order_inr"]), indep["Q06_night_cpo"], 0.01),
            ("Q07", "Which city has the most negative contribution margin per night order?", f"{q07_df.iloc[0]['city']} (INR {float(q07_df.iloc[0]['contribution_per_order_inr']):,.2f}/order)", "City / INR", "Since launch (Night)", "sql/business_questions/Q07.sql", float(q07_df.iloc[0]["contribution_per_order_inr"]), indep["Q07_worst_cpo"], 0.01),
            ("Q08", "Night repeat rate (% of night customers with >= 2 night orders since launch)?", f"{float(sql_results['Q08'].iloc[0]['night_repeat_rate_pct']):.4f}%", "%", "Since launch (Night customers)", "sql/business_questions/Q08.sql", float(sql_results["Q08"].iloc[0]["night_repeat_rate_pct"]), indep["Q08_repeat_pct"], 0.001),
            ("Q09", "Refund rate (refunded GMV as % of GMV) for night and day since launch?", f"Night: {float(q09_n.loc['Night','refund_rate_pct']):.4f}% | Day: {float(q09_n.loc['Day','refund_rate_pct']):.4f}%", "%", "Since launch (parent cohort attribution)", "sql/business_questions/Q09.sql", float(q09_n.loc["Night", "refund_rate_pct"]), indep["Q09_night_refund_pct"], 0.001),
            ("Q10", "How many duplicate order rows were removed?", f"{int(sql_results['Q10'].iloc[0, 0]):,} (1,133 exact + 2,569 semantic)", "rows", "All statuses prior to test exclusion", "sql/business_questions/Q10.sql", int(sql_results["Q10"].iloc[0, 0]), indep["Q10"], 0),
            ("Q11", "How many raw rows have timestamps stamped in UTC?", f"{int(sql_results['Q11'].iloc[0, 0]):,}", "rows", "Raw orders.csv before exclusions", "sql/business_questions/Q11.sql", int(sql_results["Q11"].iloc[0, 0]), indep["Q11"], 0),
            ("Q12", "Experiment: night orders/assigned user (free_delivery vs control) & % lift?", f"free_delivery: {float(q12_n.loc['free_delivery','orders_per_assigned_user']):.6f} | control: {float(q12_n.loc['control','orders_per_assigned_user']):.6f} | Lift: +{float(q12_n.loc['free_delivery','lift_vs_control_pct']):.2f}%", "orders/user, %", "ITT (42,000 assigned users incl. zero-order)", "sql/business_questions/Q12.sql", float(q12_n.loc["free_delivery", "lift_vs_control_pct"]), indep["Q12_lift_pct"], 0.005),
        ]

        ba_out = []
        ver_out = []
        for qid, qtext, ans_str, unit, scope, qpath, sql_num, py_num, tol in answers_rows:
            diff = abs(float(sql_num) - float(py_num))
            passed = diff <= tol
            ba_out.append(
                {
                    "question_id": qid,
                    "official_question": qtext,
                    "answer": ans_str,
                    "unit": unit,
                    "scope": scope,
                    "sql_file": qpath,
                    "verification_status": "PASS" if passed else "FAIL",
                }
            )
            ver_out.append(
                {
                    "question_id": qid,
                    "sql_numeric": sql_num,
                    "pandas_independent_numeric": py_num,
                    "abs_diff": round(diff, 6),
                    "tolerance": tol,
                    "status": "PASS" if passed else "FAIL",
                    "sql_file": qpath,
                }
            )

        pd.DataFrame(ba_out).to_csv(OUT_DIR / "business_answers.csv", index=False)
        pd.DataFrame(ver_out).to_csv(OUT_DIR / "business_answer_verification.csv", index=False)

        # 4. Export all safe aggregate marts for dashboards & reporting
        # Unit economics Night vs Day
        ue_nd = con.execute(
            """
            WITH o AS (
                SELECT
                    day_night_label,
                    COUNT(*) AS delivered_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                    ROUND(CAST(SUM(gmv_inr) AS DOUBLE) / COUNT(*), 2) AS aov_inr,
                    ROUND(CAST(SUM(discount_inr) AS DOUBLE) / COUNT(*), 2) AS avg_discount_inr,
                    CAST(SUM(delivery_fee_inr) AS DECIMAL(18, 2)) AS delivery_fee_inr,
                    CAST(SUM(net_revenue_inr) AS DECIMAL(18, 2)) AS net_revenue_inr,
                    CAST(SUM(rider_cost_inr) AS DECIMAL(18, 2)) AS rider_cost_inr,
                    CAST(SUM(packaging_cost_inr) AS DECIMAL(18, 2)) AS packaging_cost_inr,
                    CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 2)) AS variable_contribution_inr,
                    ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / CAST(SUM(gmv_inr) AS DOUBLE), 4) AS refund_rate_pct,
                    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_pct
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
                GROUP BY 1
            ),
            sn AS (SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 2)) AS fc FROM fact_store_night_costs)
            SELECT
                o.*,
                CAST(CASE WHEN o.day_night_label = 'Night' THEN sn.fc ELSE 0 END AS DECIMAL(18, 2)) AS fixed_store_night_cost_inr,
                CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN sn.fc ELSE 0 END AS DECIMAL(18, 2)) AS operating_contribution_inr,
                ROUND(CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN sn.fc ELSE 0 END AS DOUBLE) / o.delivered_orders, 2) AS contribution_per_order_inr
            FROM o, sn
            ORDER BY o.day_night_label DESC
            """
        ).df()
        ue_nd.to_csv(OUT_DIR / "unit_economics_night_day.csv", index=False)

        con.execute("SELECT * FROM mart_city_profitability").df().to_csv(OUT_DIR / "unit_economics_by_city.csv", index=False)
        con.execute("SELECT * FROM mart_hourly_economics").df().to_csv(OUT_DIR / "unit_economics_by_hour.csv", index=False)
        con.execute("SELECT * FROM mart_city_hour_economics").df().to_csv(OUT_DIR / "unit_economics_city_hour.csv", index=False)

        store_perf = con.execute("SELECT * FROM mart_store_performance").df()
        store_perf.to_csv(OUT_DIR / "store_profitability.csv", index=False)
        build_store_break_even_table(store_perf).to_csv(OUT_DIR / "store_break_even.csv", index=False)

        con.execute("SELECT * FROM mart_promotion_performance").df().to_csv(OUT_DIR / "promotion_performance.csv", index=False)
        con.execute("SELECT * FROM mart_financial_waterfall").df().to_csv(OUT_DIR / "financial_waterfall.csv", index=False)
        con.execute("SELECT * FROM mart_order_outcomes").df().to_csv(OUT_DIR / "order_outcome_summary.csv", index=False)
        con.execute(
            """
            SELECT dq.*, rw.observed_distinct_rider_ids, rw.orders_per_observed_rider_period
            FROM mart_delivery_quality dq
            LEFT JOIN mart_rider_workload rw USING (city, day_night_label)
            ORDER BY dq.city, dq.day_night_label
            """
        ).df().to_csv(OUT_DIR / "operational_metrics.csv", index=False)
        con.execute("SELECT * FROM mart_weekly_trends").df().to_csv(OUT_DIR / "weekly_business_trends.csv", index=False)
        sql_results["Q12"].to_csv(OUT_DIR / "experiment_q12_summary.csv", index=False)

        # Warehouse reconciliation JSON
        wh_recon = {
            "all_12_verified": all(r["status"] == "PASS" for r in ver_out),
            "fact_delivered_orders": int(con.execute("SELECT COUNT(*) FROM fact_delivered_orders").fetchone()[0]),
            "fact_order_outcomes": int(con.execute("SELECT COUNT(*) FROM fact_order_outcomes").fetchone()[0]),
            "fact_refund_events": int(con.execute("SELECT COUNT(*) FROM fact_refund_events").fetchone()[0]),
            "fact_store_night_costs": int(con.execute("SELECT COUNT(*) FROM fact_store_night_costs").fetchone()[0]),
            "mart_experiment_user_activity": int(con.execute("SELECT COUNT(*) FROM mart_experiment_user_activity").fetchone()[0]),
            "mart_experiment_user_week": int(con.execute("SELECT COUNT(*) FROM mart_experiment_user_week").fetchone()[0]),
            "fixed_cost_ledger_inr": str(con.execute("SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18,2)) FROM fact_store_night_costs").fetchone()[0]),
            "allocated_fixed_sum_inr": str(con.execute("SELECT CAST(SUM(allocated_store_night_cost_inr) AS DECIMAL(18,2)) FROM v_delivered_orders_with_alloc").fetchone()[0]),
            "gross_gmv_all_16w": str(con.execute("SELECT CAST(SUM(gmv_inr) AS DECIMAL(18,2)) FROM fact_delivered_orders").fetchone()[0]),
            "refunded_gmv_all_16w": str(con.execute("SELECT CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18,2)) FROM fact_delivered_orders").fetchone()[0]),
            "net_gmv_all_16w": str(con.execute("SELECT CAST(SUM(net_gmv_inr) AS DECIMAL(18,2)) FROM fact_delivered_orders").fetchone()[0]),
            "answer_checks": ver_out,
        }
        (OUT_DIR / "warehouse_reconciliation.json").write_text(json.dumps(wh_recon, indent=2), encoding="utf-8")

        print("=== ALL 12 OFFICIAL ANSWERS ===")
        for r in ba_out:
            print(f"  {r['question_id']} [{r['verification_status']}]: {r['answer']}")
        if not wh_recon["all_12_verified"]:
            print("ERROR: One or more independent answer verifications FAILED!", file=sys.stderr)
            return 1
        print("\nExported all 16 safe aggregate Phase 3 outputs cleanly.")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
