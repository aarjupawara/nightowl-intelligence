"""Coherent 28-day delivered night-order forecast & empirical uncertainty pipeline."""

from __future__ import annotations

from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.forecasting.backtesting import expanding_window_backtest
from src.forecasting.models import MODEL_REGISTRY

FORECAST_START = "2026-11-23"
FORECAST_HORIZON = 28


def extract_daily_night_series(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Build complete 56-day daily delivered night-order series (zero-order days preserved)."""
    return con.execute(
        """
        WITH dates AS (
            SELECT date_ist FROM dim_date WHERE is_post_launch = TRUE ORDER BY date_ist
        ),
        cities AS (
            SELECT canonical_city AS city FROM dim_city ORDER BY 1
        ),
        grid AS (
            SELECT d.date_ist, c.city FROM dates d CROSS JOIN cities c
        ),
        obs AS (
            SELECT ist_date AS date_ist, city, COUNT(*) AS night_orders
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1, 2
        )
        SELECT g.date_ist, g.city AS series_name, COALESCE(o.night_orders, 0) AS night_orders
        FROM grid g LEFT JOIN obs o ON g.date_ist = o.date_ist AND g.city = o.city
        UNION ALL
        SELECT d.date_ist, 'COMPANY' AS series_name, COALESCE(SUM(o.night_orders), 0) AS night_orders
        FROM dates d LEFT JOIN obs o ON d.date_ist = o.date_ist
        GROUP BY d.date_ist
        ORDER BY series_name, date_ist
        """
    ).df()


def run_forecast_pipeline(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Backtest candidates, select best interpretable model per city, and build coherent 28d forecast."""
    series_df = extract_daily_night_series(con)
    cities = sorted(s for s in series_df["series_name"].unique() if s != "COMPANY")

    fold_df, comp_df, rel_res = expanding_window_backtest(
        series_df, horizons=(7, 14, 28), min_train_days=21
    )

    # Select winning model per city based on h=14 WAPE (fallback h=7); prefer simpler model on ties (<0.5 pp)
    selected_models: dict[str, str] = {}
    daily_rows: list[dict[str, Any]] = []
    future_dates = pd.date_range(FORECAST_START, periods=FORECAST_HORIZON, freq="D")

    for city in cities:
        sub14 = comp_df[(comp_df["series_name"] == city) & (comp_df["horizon_days"] == 14)].sort_values(["mean_wape_pct", "complexity"])
        if sub14.empty:
            sub14 = comp_df[(comp_df["series_name"] == city) & (comp_df["horizon_days"] == 7)].sort_values(["mean_wape_pct", "complexity"])
        best_wape = float(sub14.iloc[0]["mean_wape_pct"])
        # Parsimony rule: pick simplest model within 0.5 pp of best WAPE
        within = sub14[sub14["mean_wape_pct"] <= best_wape + 0.5].sort_values(["complexity", "mean_wape_pct"])
        chosen = str(within.iloc[0]["model_name"])
        selected_models[city] = chosen

        g = series_df[series_df["series_name"] == city].sort_values("date_ist")
        y = g["night_orders"].to_numpy(dtype=np.float64)
        dates = pd.DatetimeIndex(g["date_ist"])
        preds = MODEL_REGISTRY[chosen][0](y, dates, FORECAST_HORIZON)

        # Empirical rolling-origin relative error quantiles (P10 / P90 — NOT calibrated 95% PI!)
        errs = rel_res.get(f"{city}__{chosen}", {}).get(14) or rel_res.get(f"{city}__{chosen}", {}).get(7) or [-0.15, 0.15]
        lo_mult = max(0.0, 1.0 + float(np.percentile(errs, 10)))
        hi_mult = max(1.0, 1.0 + float(np.percentile(errs, 90)))

        for i, dt in enumerate(future_dates):
            base_val = round(float(preds[i]), 2)
            daily_rows.append(
                {
                    "forecast_date": str(dt.date()),
                    "forecast_day": i + 1,
                    "forecast_week": (i // 7) + 1,
                    "series_name": city,
                    "model_name": chosen,
                    "forecast_base_orders": base_val,
                    "sensitivity_low_orders": round(max(0.0, base_val * lo_mult), 2),
                    "sensitivity_high_orders": round(base_val * hi_mult, 2),
                    "uncertainty_label": "empirical_p10_p90_rolling_origin_sensitivity",
                }
            )

    city_fc = pd.DataFrame(daily_rows)

    # Coherent bottom-up COMPANY forecast (sum of city base forecasts)
    # Company sensitivity bands come directly from COMPANY rolling-origin errors — NOT summed city endpoints!
    comp_sub = comp_df[(comp_df["series_name"] == "COMPANY") & (comp_df["horizon_days"] == 14)].sort_values(["mean_wape_pct", "complexity"])
    comp_best = str(comp_sub.iloc[0]["model_name"])
    comp_errs = rel_res.get(f"COMPANY__{comp_best}", {}).get(14) or [-0.12, 0.12]
    c_lo_mult = max(0.0, 1.0 + float(np.percentile(comp_errs, 10)))
    c_hi_mult = max(1.0, 1.0 + float(np.percentile(comp_errs, 90)))

    comp_daily = city_fc.groupby(["forecast_date", "forecast_day", "forecast_week"], as_index=False)["forecast_base_orders"].sum()
    comp_daily["series_name"] = "COMPANY"
    comp_daily["model_name"] = "bottom_up_sum_of_cities"
    comp_daily["sensitivity_low_orders"] = (comp_daily["forecast_base_orders"] * c_lo_mult).round(2)
    comp_daily["sensitivity_high_orders"] = (comp_daily["forecast_base_orders"] * c_hi_mult).round(2)
    comp_daily["uncertainty_label"] = "company_empirical_p10_p90_rolling_origin_sensitivity"

    daily_fc = pd.concat([city_fc, comp_daily[city_fc.columns]], ignore_index=True).sort_values(["series_name", "forecast_date"])

    # Weekly summary
    weekly_fc = daily_fc.groupby(["series_name", "forecast_week", "model_name"], as_index=False).agg(
        forecast_base_orders=("forecast_base_orders", "sum"),
        sensitivity_low_orders=("sensitivity_low_orders", "sum"),
        sensitivity_high_orders=("sensitivity_high_orders", "sum"),
    )
    for c in ["forecast_base_orders", "sensitivity_low_orders", "sensitivity_high_orders"]:
        weekly_fc[c] = weekly_fc[c].round(2)

    # Financial translation under explicit constant observed night unit economics
    city_ue = con.execute(
        """
        SELECT city,
               CAST(SUM(gmv_inr) AS DOUBLE) / COUNT(*) AS aov_inr,
               CAST(SUM(variable_contribution_inr) AS DOUBLE) / COUNT(*) AS var_contrib_per_order_inr,
               CAST(SUM(discount_inr) AS DOUBLE) / COUNT(*) AS avg_discount_inr,
               CAST(SUM(delivery_fee_inr) AS DOUBLE) / COUNT(*) AS avg_delivery_fee_inr
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
        GROUP BY 1
        """
    ).df().set_index("city")

    fin_rows = []
    for city in cities:
        sub = city_fc[city_fc["series_name"] == city]
        base_ord = float(sub["forecast_base_orders"].sum())
        lo_ord = float(sub["sensitivity_low_orders"].sum())
        hi_ord = float(sub["sensitivity_high_orders"].sum())
        aov = float(city_ue.loc[city, "aov_inr"])
        vc_ord = float(city_ue.loc[city, "var_contrib_per_order_inr"])
        fixed_28n = 4 * 28 * 2300.0  # 4 night-enabled stores x 28 nights x INR 2,300
        for band_name, ord_val in [("low", lo_ord), ("base", base_ord), ("high", hi_ord)]:
            gmv = ord_val * aov
            vc_tot = ord_val * vc_ord
            op_tot = vc_tot - fixed_28n
            fin_rows.append(
                {
                    "series_name": city,
                    "scenario_band": band_name,
                    "forecast_orders_28d": round(ord_val, 2),
                    "assumed_aov_inr": round(aov, 2),
                    "assumed_var_contrib_per_order_inr": round(vc_ord, 2),
                    "projected_gmv_inr": round(gmv, 2),
                    "projected_var_contrib_inr": round(vc_tot, 2),
                    "fixed_store_night_cost_28d_inr": round(fixed_28n, 2),
                    "projected_operating_contrib_inr": round(op_tot, 2),
                    "projected_contrib_per_order_inr": round(op_tot / ord_val, 2) if ord_val > 0 else None,
                    "note": "Constant observed unit economics applied to forecast orders; NOT an independently trained financial forecast.",
                }
            )
    # Coherent COMPANY 28d financial row
    for band_name in ["low", "base", "high"]:
        b_df = pd.DataFrame([r for r in fin_rows if r["scenario_band"] == band_name])
        tot_ord = float(b_df["forecast_orders_28d"].sum())
        tot_gmv = float(b_df["projected_gmv_inr"].sum())
        tot_vc = float(b_df["projected_var_contrib_inr"].sum())
        tot_fc = float(b_df["fixed_store_night_cost_28d_inr"].sum())
        tot_op = tot_vc - tot_fc
        fin_rows.append(
            {
                "series_name": "COMPANY",
                "scenario_band": band_name,
                "forecast_orders_28d": round(tot_ord, 2),
                "assumed_aov_inr": round(tot_gmv / tot_ord, 2) if tot_ord > 0 else None,
                "assumed_var_contrib_per_order_inr": round(tot_vc / tot_ord, 2) if tot_ord > 0 else None,
                "projected_gmv_inr": round(tot_gmv, 2),
                "projected_var_contrib_inr": round(tot_vc, 2),
                "fixed_store_night_cost_28d_inr": round(tot_fc, 2),
                "projected_operating_contrib_inr": round(tot_op, 2),
                "projected_contrib_per_order_inr": round(tot_op / tot_ord, 2) if tot_ord > 0 else None,
                "note": "Bottom-up sum of city constant-economics projections (16 stores x 28 nights x INR 2,300 = INR 1,030,400).",
            }
        )
    fin_fc_df = pd.DataFrame(fin_rows)

    meta = {
        "forecast_target": "daily_delivered_night_orders",
        "observation_start": "2026-09-28",
        "observation_cutoff": "2026-11-22",
        "history_days": 56,
        "forecast_origin": "2026-11-22",
        "forecast_start": FORECAST_START,
        "forecast_end": str(future_dates[-1].date()),
        "horizon_days": FORECAST_HORIZON,
        "selected_city_models": selected_models,
        "company_aggregation": "bottom_up_sum_of_city_base_forecasts",
        "company_band_source_model": comp_best,
        "uncertainty_method": "Empirical P10/P90 rolling-origin relative error sensitivity bands (NOT calibrated 95% PIs)",
        "limitations": [
            "Only 8 post-launch weeks (56 daily observations) — annual/festival seasonality cannot be learned.",
            "Forecast represents delivered night orders under observed conditions, NOT latent demand.",
            "28-day backtest has limited folds (2 non-overlapping weekly origins with min_train_days=21).",
        ],
    }

    return {
        "history_df": series_df,
        "fold_df": fold_df,
        "comp_df": comp_df,
        "daily_fc": daily_fc,
        "weekly_fc": weekly_fc,
        "fin_fc_df": fin_fc_df,
        "meta": meta,
    }
