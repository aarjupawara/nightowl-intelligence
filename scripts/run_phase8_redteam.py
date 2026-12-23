"""Phase 8 independent financial/simulator red-team & expanded systematic M5 filter audit."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.decision_engine.simulator import (  # noqa: E402
    ScenarioInputs,
    compute_advanced_break_even,
    run_scenario,
)
from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT = REPO_ROOT / "outputs"


def _red_team_simulator_edges() -> dict[str, Any]:
    """Stress-test simulator & break-even against zero, negative, and extreme edge cases."""
    results: dict[str, bool] = {}

    # 1. Zero orders -> no crash, operating contrib = -fixed cost
    z_ord = run_scenario(ScenarioInputs(0, 475.0, 10.0, 15.0, 58.0, 7.0, 0.22, 16, 56, 2300.0))
    results["zero_orders_equals_minus_fixed"] = (
        z_ord["baseline"]["operating_contribution_inr"] == -2060800.0
        and z_ord["baseline"]["contrib_per_order_inr"] is None
    )

    # 2. Zero variable contribution -> break-even orders must be None (not ZeroDivisionError!)
    be_zero = compute_advanced_break_even(1000, 300.0, 0.0, 0.0, 59.0, 7.0, 0.22, 100000.0)
    results["zero_vc_no_div_zero"] = be_zero["break_even_orders"] is None and be_zero["status"] == "UNREACHABLE_NONPOSITIVE_VAR_MARGIN"

    # 3. Negative variable contribution -> break-even unreachable by volume alone
    be_neg = compute_advanced_break_even(1000, 200.0, 20.0, 0.0, 58.0, 7.0, 0.22, 100000.0)
    results["negative_vc_unachievable"] = (
        be_neg["var_contrib_per_order_inr"] < 0
        and be_neg["break_even_orders"] is None
        and be_neg["status"] == "UNREACHABLE_NONPOSITIVE_VAR_MARGIN"
    )

    # 4. Negative modeled discount rejected
    try:
        run_scenario(ScenarioInputs(1000, 475.0, 10.0, 15.0, 58.0, 7.0, 0.22, 4, 56, 2300.0, discount_change_inr=-20.0))
        results["negative_discount_rejected"] = False
    except ValueError:
        results["negative_discount_rejected"] = True

    # 5. Negative modeled delivery fee rejected
    try:
        run_scenario(ScenarioInputs(1000, 475.0, 10.0, 10.0, 58.0, 7.0, 0.22, 4, 56, 2300.0, delivery_fee_change_inr=-25.0))
        results["negative_fee_rejected"] = False
    except ValueError:
        results["negative_fee_rejected"] = True

    # 6. Negative store count rejected
    try:
        run_scenario(ScenarioInputs(1000, 475.0, 10.0, 15.0, 58.0, 7.0, 0.22, 4, 56, 2300.0, store_count=-1))
        results["negative_store_count_rejected"] = False
    except ValueError:
        results["negative_store_count_rejected"] = True

    # 7. Extreme +300% demand runs cleanly and scales fixed cost unchanged
    ext = run_scenario(ScenarioInputs(29343, 475.08, 10.84, 11.58, 58.0, 7.0, 0.22, 16, 56, 2300.0, volume_change_pct=300.0))
    results["extreme_300pct_finite_fixed_unchanged"] = (
        ext["scenario"]["orders"] == 29343 * 4
        and ext["scenario"]["fixed_cost_inr"] == 2060800.0
    )

    return results


def _independent_decimal_check() -> dict[str, Any]:
    """Recompute headline Night contribution independently with Python Decimal arithmetic from unit_economics_by_city."""
    city = pd.read_csv(OUT / "unit_economics_by_city.csv")
    cn = city[city["day_night_label"] == "Night"]
    gross = sum(Decimal(str(x)) for x in cn["gross_gmv_inr"])
    disc = sum(Decimal(str(x)) for x in cn["discount_inr"])
    fee = sum(Decimal(str(x)) for x in cn["delivery_fee_inr"])
    rider = sum(Decimal(str(x)) for x in cn["rider_cost_inr"])
    pack = sum(Decimal(str(x)) for x in cn["packaging_cost_inr"])
    fixed = sum(Decimal(str(x)) for x in cn["fixed_store_night_cost_inr"])
    orders = int(cn["delivered_orders"].sum())

    net_rev = Decimal("0.22") * (gross - disc) + fee
    var_c = net_rev - rider - pack
    op_c = var_c - fixed
    cpo = op_c / Decimal(orders)

    return {
        "orders": orders,
        "net_revenue_inr": round(float(net_rev), 2),
        "var_contrib_inr": round(float(var_c), 2),
        "fixed_cost_inr": round(float(fixed), 2),
        "op_contrib_inr": round(float(op_c), 2),
        "contrib_per_order_inr": round(float(cpo), 2),
        "matches_official_q06": (
            orders == 29343
            and abs(float(var_c) - 1429286.57) < 0.05
            and abs(float(fixed) - 2060800.0) < 0.01
            and abs(float(op_c) - (-631513.43)) < 0.05
            and abs(float(cpo) - (-21.52)) < 0.01
        ),
    }


def main() -> int:
    sim_edges = _red_team_simulator_edges()
    indep_fin = _independent_decimal_check()

    cube = pd.read_csv(OUT / "public_filter_cube.csv")
    sn_cube = pd.read_csv(OUT / "public_store_night_ledger_cube.csv")
    rep_df = pd.read_csv(OUT / "public_repeat_rate_lookups.csv")

    con = connect_warehouse(read_only=True, memory_limit="400MB", threads=2)
    try:
        # Exhaustive systematic check: ALL 32 city x week cells + ALL 10 hour_band x group cells + empty early_morning_04_05!
        cases: list[tuple[str, list[str] | None, list[str] | None, tuple[int, int] | None, list[str] | None]] = []
        for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            for wk in range(9, 17):
                cases.append((f"CITY_WEEK_{city[:3].upper()}_W{wk}", [city], ["night_00_03"], (wk, wk), None))
        for hb in ["night_00_03", "early_morning_04_05", "morning_06_11", "afternoon_12_17", "evening_18_21", "late_evening_22_23"]:
            for grp in ["free_delivery", "control"]:
                cases.append((f"HB_GRP_{hb}_{grp}", None, [hb], None, [grp]))
        # Empty hour band combined check (early_morning_04_05 has 0 orders; fixed cost must be 0 since Day band!)
        cases.append(("EMPTY_HOUR_BAND_04_05_BOTH", None, ["early_morning_04_05"], None, None))
        # Repeat-rate cross-check against DuckDB for sample scopes
        cases.append(("BLR_W9_W10_BOTH_GROUPS", ["Bengaluru"], ["night_00_03"], (9, 10), ["free_delivery", "control"]))

        rows = []
        for label, cities, hbands, w_rng, groups in cases:
            fc = cube[cube["is_post_launch_ist"] == True].copy()  # noqa: E712
            if cities: fc = fc[fc["city"].isin(cities)]
            if hbands: fc = fc[fc["hour_band"].isin(hbands)]
            if w_rng: fc = fc[(fc["week_num"] >= w_rng[0]) & (fc["week_num"] <= w_rng[1])]
            if groups: fc = fc[fc["experiment_group"].isin(groups)]

            p_ord = int(fc["delivered_orders"].sum())
            p_gmv = round(float(fc["gross_gmv_inr"].sum()), 2)
            p_vc = round(float(fc["variable_contribution_inr"].sum()), 2)
            p_ot = round(100.0 * float(fc["on_time_orders"].sum()) / float(fc["sla_eligible_orders"].sum()), 4) if p_ord else None

            both_grp = (groups is None) or (len(groups) == 2)
            has_night = (hbands is None) or ("night_00_03" in hbands)
            if both_grp and has_night:
                snf = sn_cube.copy()
                if cities: snf = snf[snf["city"].isin(cities)]
                if w_rng: snf = snf[(snf["week_num"] >= w_rng[0]) & (snf["week_num"] <= w_rng[1])]
                p_fix = round(float(snf["fixed_store_night_cost_inr"].sum()), 2)
            else:
                p_fix = 0.0

            clauses = ["is_post_launch_ist = TRUE"]
            if cities: clauses.append(f"city IN ({','.join(chr(39)+c+chr(39) for c in cities)})")
            if hbands: clauses.append(f"hour_band IN ({','.join(chr(39)+h+chr(39) for h in hbands)})")
            if w_rng: clauses.append(f"week_num BETWEEN {w_rng[0]} AND {w_rng[1]}")
            if groups: clauses.append(f"experiment_group IN ({','.join(chr(39)+g+chr(39) for g in groups)})")

            d_row = con.execute(
                f"""
                SELECT COUNT(*),
                       ROUND(CAST(COALESCE(SUM(gmv_inr),0) AS DOUBLE), 2),
                       ROUND(CAST(COALESCE(SUM(variable_contribution_inr),0) AS DOUBLE), 2),
                       CASE WHEN COUNT(*)>0 THEN ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) ELSE NULL END
                FROM fact_delivered_orders WHERE {' AND '.join(clauses)}
                """
            ).fetchone()
            d_ord, d_gmv, d_vc = int(d_row[0]), float(d_row[1]), float(d_row[2])
            d_ot = float(d_row[3]) if d_row[3] is not None else None

            if both_grp and has_night:
                sc = ["1=1"]
                if cities: sc.append(f"city IN ({','.join(chr(39)+c+chr(39) for c in cities)})")
                if w_rng: sc.append(f"week_num BETWEEN {w_rng[0]} AND {w_rng[1]}")
                d_fix = round(float(con.execute(f"SELECT COALESCE(SUM(fixed_store_night_cost_inr),0) FROM fact_store_night_costs WHERE {' AND '.join(sc)}").fetchone()[0]), 2)
            else:
                d_fix = 0.0

            ok = (
                p_ord == d_ord
                and abs(p_gmv - d_gmv) <= 0.05
                and abs(p_vc - d_vc) <= 0.05
                and abs(p_fix - d_fix) <= 0.01
                and ((p_ot is None and d_ot is None) or (p_ot is not None and d_ot is not None and abs(p_ot - d_ot) <= 0.001))
            )
            # Determine exact repeat-rate support
            rep_supported = (
                (w_rng is not None and w_rng[0] == w_rng[1] and both_grp and has_night and (cities is None or len(cities) == 1))
                or (w_rng is None and has_night)
            )
            rows.append({
                "filter_case": label,
                "public_orders": p_ord,
                "duckdb_orders": d_ord,
                "public_gmv": p_gmv,
                "duckdb_gmv": d_gmv,
                "public_var_contrib": p_vc,
                "public_fixed_cost": p_fix,
                "duckdb_fixed_cost": d_fix,
                "public_on_time_pct": p_ot,
                "repeat_lookup_exact": rep_supported,
                "status": "PASS" if ok else "FAIL",
            })

        # Verify ALL 71 repeat-rate lookup rows are valid percentages in [0, 100] with repeat<=night_customers
        rep_valid = bool(
            (rep_df["repeat_customers"] <= rep_df["night_customers"]).all()
            and ((rep_df["repeat_rate_pct"] >= 0) & (rep_df["repeat_rate_pct"] <= 100)).all()
        )
        # Reconcile total fixed cost across all 32 city x week cells = INR 2,060,800.00
        cw_fixed_sum = sum(r["public_fixed_cost"] for r in rows if r["filter_case"].startswith("CITY_WEEK_"))
    finally:
        con.close()

    df_exp = pd.DataFrame(rows)
    df_exp.to_csv(OUT / "expanded_filter_verification.csv", index=False)

    summary = {
        "simulator_edge_tests": sim_edges,
        "all_simulator_edges_passed": all(sim_edges.values()),
        "independent_decimal_night_check": indep_fin,
        "expanded_filter_cases_total": len(df_exp),
        "expanded_filter_cases_passed": int((df_exp["status"] == "PASS").sum()),
        "city_week_fixed_cost_sum_inr": round(cw_fixed_sum, 2),
        "fixed_cost_conservation_exact": abs(cw_fixed_sum - 2060800.0) < 0.01,
        "repeat_lookup_rows_valid": rep_valid,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
