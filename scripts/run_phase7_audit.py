"""Independent Phase 7 verification audit: Q01-Q12, unit economics, experiment, forecast, M5 filter matrix."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd
import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT = REPO_ROOT / "outputs"
SQL_DIR = REPO_ROOT / "sql" / "business_questions"


def _verify_raw_hashes() -> dict[str, Any]:
    manifest = json.loads((REPO_ROOT / "data" / "raw" / "download_manifest.json").read_text(encoding="utf-8"))
    ok = 0
    for f in manifest["extracted_files"]:
        digest = hashlib.sha256((REPO_ROOT / "data" / "raw" / f["path"]).read_bytes()).hexdigest()
        if digest == f["sha256"]:
            ok += 1
    return {"verified": ok, "total": len(manifest["extracted_files"]), "all_ok": ok == len(manifest["extracted_files"])}


def main() -> int:
    t0 = time.perf_counter()
    proc = psutil.Process()
    OUT.mkdir(parents=True, exist_ok=True)

    raw_hashes = _verify_raw_hashes()
    cube = pd.read_csv(OUT / "public_filter_cube.csv")
    sn_cube = pd.read_csv(OUT / "public_store_night_ledger_cube.csv")
    rep_df = pd.read_csv(OUT / "public_repeat_rate_lookups.csv")

    # 1. Grain & uniqueness audit on public cubes
    cube_dupes = int(cube.duplicated(subset=["city", "hour_band", "week_num", "experiment_group"]).sum())
    sn_dupes = int(sn_cube.duplicated(subset=["city", "week_num"]).sum())

    con = connect_warehouse(read_only=True, memory_limit="400MB", threads=2)
    try:
        # 2. Re-execute all 12 official SQL files directly against DuckDB warehouse
        ans_reg = pd.read_csv(OUT / "business_answers.csv").set_index("question_id")
        ver_rows = []
        for i in range(1, 13):
            qid = f"Q{i:02d}"
            sql_file = SQL_DIR / f"{qid}.sql"
            sql_text = sql_file.read_text(encoding="utf-8")
            df = con.execute(sql_text).df()
            ver_rows.append({
                "question_id": qid,
                "sql_file": f"sql/business_questions/{qid}.sql",
                "sql_rows_returned": len(df),
                "sql_executed_ok": True,
                "registry_answer": str(ans_reg.loc[qid, "answer"]),
                "registry_status": str(ans_reg.loc[qid, "verification_status"]),
                "unit": str(ans_reg.loc[qid, "unit"]),
                "sample_sql_result": " | ".join(str(v) for v in df.iloc[0].tolist()[:4]) if not df.empty else "",
            })
        pd.DataFrame(ver_rows).to_csv(OUT / "final_business_answer_verification.csv", index=False)

        # 3. Task G: Comprehensive M5 Mandatory Filter Matrix (Public Cube vs Read-Only DuckDB)
        filter_cases = [
            ("ALL_POST_LAUNCH", None, None, None, None),
            ("NIGHT_ONLY", None, ["night_00_03"], None, None),
            ("DAY_ONLY", None, ["early_morning_04_05", "morning_06_11", "afternoon_12_17", "evening_18_21", "late_evening_22_23"], None, None),
            ("EVENING_HOUR_BAND", None, ["evening_18_21"], None, None),
            ("SHOULDER_22_23", None, ["late_evening_22_23"], None, None),
            ("CITY_HYDERABAD_NIGHT", ["Hyderabad"], ["night_00_03"], None, None),
            ("CITY_BENGALURU_ALL", ["Bengaluru"], None, None, None),
            ("WEEK_9_NIGHT", None, ["night_00_03"], (9, 9), None),
            ("WEEK_12_TO_14_MUMBAI", ["Mumbai"], None, (12, 14), None),
            ("GROUP_FREE_DELIVERY_NIGHT", None, ["night_00_03"], None, ["free_delivery"]),
            ("GROUP_CONTROL_NIGHT", None, ["night_00_03"], None, ["control"]),
            ("COMBO_HYD_NIGHT_W12_FREE", ["Hyderabad"], ["night_00_03"], (12, 12), ["free_delivery"]),
            ("COMBO_BLR_MUM_EVE_W10_11_CTRL", ["Bengaluru", "Mumbai"], ["evening_18_21"], (10, 11), ["control"]),
            ("COMBO_GUR_NIGHT_W16_BOTH", ["Gurugram"], ["night_00_03"], (16, 16), ["free_delivery", "control"]),
        ]
        f_rows = []
        for label, cities, hbands, w_rng, groups in filter_cases:
            # Public cube calculation
            fc = cube[cube["is_post_launch_ist"] == True].copy()  # noqa: E712
            if cities: fc = fc[fc["city"].isin(cities)]
            if hbands: fc = fc[fc["hour_band"].isin(hbands)]
            if w_rng: fc = fc[(fc["week_num"] >= w_rng[0]) & (fc["week_num"] <= w_rng[1])]
            if groups: fc = fc[fc["experiment_group"].isin(groups)]

            p_ord = int(fc["delivered_orders"].sum())
            p_gmv = round(float(fc["gross_gmv_inr"].sum()), 2)
            p_net_gmv = round(float(fc["net_gmv_inr"].sum()), 2)
            p_aov = round(p_gmv / p_ord, 2) if p_ord else 0.0
            p_vc = round(float(fc["variable_contribution_inr"].sum()), 2)
            p_ot = round(100.0 * float(fc["on_time_orders"].sum()) / float(fc["sla_eligible_orders"].sum()), 4) if p_ord else 0.0

            both_grp = (groups is None) or (len(groups) == 2)
            has_night = (hbands is None) or ("night_00_03" in hbands)
            if both_grp and has_night:
                snf = sn_cube.copy()
                if cities: snf = snf[snf["city"].isin(cities)]
                if w_rng: snf = snf[(snf["week_num"] >= w_rng[0]) & (snf["week_num"] <= w_rng[1])]
                p_fix = round(float(snf["fixed_store_night_cost_inr"].sum()), 2)
            else:
                p_fix = 0.0

            # Independent DuckDB query
            clauses = ["is_post_launch_ist = TRUE"]
            if cities:
                c_list = ",".join(f"'{c}'" for c in cities)
                clauses.append(f"city IN ({c_list})")
            if hbands:
                h_list = ",".join(f"'{h}'" for h in hbands)
                clauses.append(f"hour_band IN ({h_list})")
            if w_rng:
                clauses.append(f"week_num BETWEEN {w_rng[0]} AND {w_rng[1]}")
            if groups:
                g_list = ",".join(f"'{g}'" for g in groups)
                clauses.append(f"experiment_group IN ({g_list})")
            d_row = con.execute(
                f"""
                SELECT COUNT(*),
                       ROUND(CAST(SUM(gmv_inr) AS DOUBLE), 2),
                       ROUND(CAST(SUM(net_gmv_inr) AS DOUBLE), 2),
                       ROUND(CAST(SUM(variable_contribution_inr) AS DOUBLE), 2),
                       ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4)
                FROM fact_delivered_orders WHERE {' AND '.join(clauses)}
                """
            ).fetchone()
            d_ord, d_gmv, d_net_gmv, d_vc, d_ot = int(d_row[0]), float(d_row[1]), float(d_row[2]), float(d_row[3]), float(d_row[4])
            d_aov = round(d_gmv / d_ord, 2) if d_ord else 0.0

            if both_grp and has_night:
                sc = ["1=1"]
                if cities:
                    sc.append(f"city IN ({','.join(chr(39)+c+chr(39) for c in cities)})")
                if w_rng:
                    sc.append(f"week_num BETWEEN {w_rng[0]} AND {w_rng[1]}")
                d_fix = round(float(con.execute(f"SELECT COALESCE(SUM(fixed_store_night_cost_inr),0) FROM fact_store_night_costs WHERE {' AND '.join(sc)}").fetchone()[0]), 2)
            else:
                d_fix = 0.0

            passed = (
                p_ord == d_ord
                and abs(p_gmv - d_gmv) <= 0.05
                and abs(p_net_gmv - d_net_gmv) <= 0.05
                and abs(p_vc - d_vc) <= 0.05
                and abs(p_fix - d_fix) <= 0.01
                and abs(p_ot - d_ot) <= 0.001
            )
            f_rows.append({
                "filter_case": label,
                "cities": "|".join(cities) if cities else "ALL",
                "hour_bands": "|".join(hbands) if hbands else "ALL",
                "weeks": f"{w_rng[0]}-{w_rng[1]}" if w_rng else "9-16",
                "groups": "|".join(groups) if groups else "BOTH",
                "public_orders": p_ord,
                "duckdb_orders": d_ord,
                "public_gross_gmv": p_gmv,
                "duckdb_gross_gmv": d_gmv,
                "public_aov": p_aov,
                "duckdb_aov": d_aov,
                "public_var_contrib": p_vc,
                "duckdb_var_contrib": d_vc,
                "public_fixed_cost": p_fix,
                "duckdb_fixed_cost": d_fix,
                "public_on_time_pct": p_ot,
                "duckdb_on_time_pct": d_ot,
                "status": "PASS" if passed else "FAIL",
            })
        df_f = pd.DataFrame(f_rows)
        df_f.to_csv(OUT / "final_filter_verification.csv", index=False)

        # 4. Unit economics & reconciliation summary checks
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
        rec = json.loads((OUT / "cleaning_reconciliation.json").read_text(encoding="utf-8"))
        fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
        comp_base = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]
        be = pd.read_csv(OUT / "break_even_summary.csv").set_index("scope")
        exp_ec = pd.read_csv(OUT / "experiment_economic_impact.csv")
        val_exp = json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8"))

        checks = {
            "raw_hashes_9_of_9": raw_hashes["all_ok"],
            "public_cube_no_dupes": cube_dupes == 0,
            "sn_cube_no_dupes": sn_dupes == 0,
            "q01_to_q12_sql_all_executed": len(ver_rows) == 12 and all(r["sql_executed_ok"] for r in ver_rows),
            "m5_filter_matrix_all_pass": bool((df_f["status"] == "PASS").all()),
            "night_orders_29343": int(nd.loc["Night", "delivered_orders"]) == 29343,
            "night_var_contrib_exact": abs(float(nd.loc["Night", "variable_contribution_inr"]) - 1429286.57) < 0.05,
            "night_fixed_cost_exact": abs(float(nd.loc["Night", "fixed_store_night_cost_inr"]) - 2060800.0) < 0.01,
            "night_op_contrib_exact": abs(float(nd.loc["Night", "operating_contribution_inr"]) - (-631513.43)) < 0.05,
            "day_op_contrib_exact": abs(float(nd.loc["Day", "operating_contribution_inr"]) - 14030313.76) < 0.05,
            "store_nights_896": int(rec["dimensions_and_ledgers"]["eligible_store_nights"]) == 896,
            "forecast_base_orders_14152": abs(float(comp_base["forecast_orders_28d"]) - 14151.76) < 0.5,
            "forecast_base_op_minus_341k": abs(float(comp_base["projected_operating_contrib_inr"]) - (-341174.01)) < 1.0,
            "be_blr_361": int(be.loc["Bengaluru", "additional_orders_needed"]) == 361,
            "be_mum_1759": int(be.loc["Mumbai", "additional_orders_needed"]) == 1759,
            "be_gur_5566": int(be.loc["Gurugram", "additional_orders_needed"]) == 5566,
            "be_hyd_5315": int(be.loc["Hyderabad", "additional_orders_needed"]) == 5315,
            "srm_no_mismatch": float(val_exp["srm_p_value"]) > 0.05,
            "exp_be_lift_66_37": abs(float(exp_ec.iloc[0]["required_break_even_lift_pct"]) - 66.366) < 0.05,
            "exp_pure_waiver_67_59": abs(float(exp_ec.iloc[1]["required_break_even_lift_pct"]) - 67.5945) < 0.05,
        }

        rep_summary = {
            "runtime_seconds": round(time.perf_counter() - t0, 2),
            "peak_rss_mb": round(proc.memory_info().rss / (1024 ** 2), 2),
            "ram_avail_gb": round(psutil.virtual_memory().available / 1024**3, 2),
            "raw_hashes": raw_hashes,
            "public_cube_rows": len(cube),
            "public_cube_post_launch_rows": int((cube["is_post_launch_ist"] == True).sum()),  # noqa: E712
            "public_cube_hour_bands": sorted(cube["hour_band"].unique().tolist()),
            "repeat_lookup_rows": len(rep_df),
            "m5_filter_cases_passed": f"{int((df_f['status']=='PASS').sum())}/{len(df_f)}",
            "all_audit_checks_passed": all(checks.values()),
            "checks": checks,
        }
        (OUT / "final_validation_report.json").write_text(json.dumps(rep_summary, indent=2), encoding="utf-8")
        print(json.dumps(rep_summary, indent=2))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
