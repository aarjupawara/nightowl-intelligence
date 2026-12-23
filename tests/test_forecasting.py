"""Phase 5 forecasting tests: calendar, leakage prevention, seasonal naive, nonnegativity, WAPE & coherence."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.config_loader import PROJECT_ROOT
from src.forecasting.backtesting import compute_accuracy_metrics, expanding_window_backtest
from src.forecasting.models import forecast_naive_last, forecast_seasonal_naive_7, forecast_ses, forecast_trend_weekday_ols

OUT = PROJECT_ROOT / "outputs"


def test_model_behaviors_and_nonnegativity_and_zero_wape() -> None:
    y = np.array([10, 20, 30, 40, 50, 60, 70, 12, 22, 32, 42, 52, 62, 72], dtype=float)
    d = pd.date_range("2026-09-28", periods=len(y), freq="D")

    assert list(forecast_naive_last(y, d, 3)) == [72.0, 72.0, 72.0]
    assert list(forecast_seasonal_naive_7(y, d, 7)) == [12.0, 22.0, 32.0, 42.0, 52.0, 62.0, 72.0]
    assert np.all(forecast_ses(y, d, 7) >= 0)
    assert np.all(forecast_trend_weekday_ols(np.array([5, 4, 3, 2, 1, 0, 0] * 3, dtype=float), pd.date_range("2026-09-28", periods=21), 14) >= 0)

    # Zero-denominator WAPE returns None (never inf/ZeroDivisionError)
    m_zero = compute_accuracy_metrics(np.array([0.0, 0.0]), np.array([1.0, 2.0]))
    assert m_zero["wape_pct"] is None
    assert m_zero["mae"] == 1.5


def test_chronological_backtest_no_leakage() -> None:
    dates = pd.date_range("2026-09-28", periods=42, freq="D")
    df = pd.DataFrame({"date_ist": dates, "series_name": "TEST", "night_orders": np.arange(1, 43, dtype=float)})
    folds, comp, _ = expanding_window_backtest(df, horizons=(7, 14), min_train_days=21)
    assert not folds.empty
    assert not comp.empty
    for _, r in folds.iterrows():
        assert pd.Timestamp(r["origin_date"]) < pd.Timestamp(r["eval_end_date"])


def test_published_forecast_coherence_horizon_and_cutoff() -> None:
    meta = json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8"))
    assert meta["observation_cutoff"] == "2026-11-22"
    assert meta["forecast_start"] == "2026-11-23"
    assert meta["forecast_end"] == "2026-12-20"
    assert meta["horizon_days"] == 28

    fc = pd.read_csv(OUT / "forecast_daily.csv")
    assert len(fc) == 5 * 28
    assert (fc["forecast_base_orders"] >= 0).all()

    # Coherent bottom-up reconciliation: sum of 4 cities == COMPANY for every single forecast date!
    cities_sum = fc[fc["series_name"] != "COMPANY"].groupby("forecast_date")["forecast_base_orders"].sum().round(2)
    comp = fc[fc["series_name"] == "COMPANY"].set_index("forecast_date")["forecast_base_orders"].round(2)
    assert np.allclose(cities_sum.sort_index().to_numpy(), comp.sort_index().to_numpy(), atol=0.05)

    fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
    assert float(fin[(fin["series_name"] == "COMPANY") & (fin["scenario_band"] == "base")]["fixed_store_night_cost_28d_inr"].iloc[0]) == 1030400.0
