"""Interpretable, nonnegative daily delivered night-order forecast models (56-day horizon)."""

from __future__ import annotations

import warnings
from typing import Callable

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

ForecastFn = Callable[[np.ndarray, pd.DatetimeIndex, int], np.ndarray]


def forecast_naive_last(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    """Repeat the last observed value."""
    val = float(y[-1]) if len(y) > 0 else 0.0
    return np.maximum(0.0, np.full(horizon, val, dtype=np.float64))


def forecast_seasonal_naive_7(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    """Repeat the last 7-day weekly pattern cyclically."""
    if len(y) < 7:
        return forecast_naive_last(y, dates, horizon)
    pattern = y[-7:]
    preds = np.array([pattern[i % 7] for i in range(horizon)], dtype=np.float64)
    return np.maximum(0.0, preds)


def forecast_moving_avg_7(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    """Constant forecast equal to the trailing 7-day mean."""
    window = y[-7:] if len(y) >= 7 else y
    val = float(np.mean(window)) if len(window) > 0 else 0.0
    return np.maximum(0.0, np.full(horizon, val, dtype=np.float64))


def forecast_ses(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    """Simple Exponential Smoothing with safe fallback to 7-day moving average."""
    if len(y) < 7 or np.allclose(y, y[0]):
        return forecast_moving_avg_7(y, dates, horizon)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = SimpleExpSmoothing(y.astype(np.float64), initialization_method="estimated").fit(optimized=True)
            preds = fit.forecast(horizon)
        preds = np.asarray(preds, dtype=np.float64)
        if np.any(~np.isfinite(preds)):
            return forecast_moving_avg_7(y, dates, horizon)
        return np.maximum(0.0, preds)
    except Exception:
        return forecast_moving_avg_7(y, dates, horizon)


def forecast_trend_weekday_ols(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    """Restrained linear trend + day-of-week dummy OLS (falls back safely if underdetermined)."""
    if len(y) < 14:
        return forecast_seasonal_naive_7(y, dates, horizon)
    try:
        t_train = np.arange(len(y), dtype=np.float64)
        dow_train = np.asarray(dates.day_of_week, dtype=int)
        # Design matrix: intercept + trend + 6 weekday dummies (Mon=0 reference)
        X_train = np.column_stack(
            [np.ones(len(y)), t_train] + [(dow_train == d).astype(np.float64) for d in range(1, 7)]
        )
        # Small ridge stabilization (1e-2 on slopes) to keep estimates restrained
        reg = np.eye(X_train.shape[1]) * 1e-2
        reg[0, 0] = 0.0
        beta = np.linalg.solve(X_train.T @ X_train + reg, X_train.T @ y.astype(np.float64))

        future_dates = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
        t_fut = np.arange(len(y), len(y) + horizon, dtype=np.float64)
        dow_fut = np.asarray(future_dates.day_of_week, dtype=int)
        X_fut = np.column_stack(
            [np.ones(horizon), t_fut] + [(dow_fut == d).astype(np.float64) for d in range(1, 7)]
        )
        preds = X_fut @ beta
        if np.any(~np.isfinite(preds)):
            return forecast_seasonal_naive_7(y, dates, horizon)
        return np.maximum(0.0, preds)
    except Exception:
        return forecast_seasonal_naive_7(y, dates, horizon)


MODEL_REGISTRY: dict[str, tuple[ForecastFn, int, str]] = {
    "naive_last": (forecast_naive_last, 1, "Repeats last observed daily night orders"),
    "seasonal_naive_7": (forecast_seasonal_naive_7, 2, "Repeats prior 7-day weekly pattern"),
    "moving_avg_7": (forecast_moving_avg_7, 2, "Trailing 7-day moving average"),
    "ses": (forecast_ses, 3, "Simple Exponential Smoothing (statsmodels)"),
    "trend_weekday_ols": (forecast_trend_weekday_ols, 4, "Restrained ridge-stabilized linear trend + day-of-week OLS"),
}
