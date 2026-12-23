"""Chronological expanding-window backtesting & accuracy metrics (zero leakage)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from src.forecasting.models import MODEL_REGISTRY


def compute_accuracy_metrics(actual: np.ndarray, pred: np.ndarray) -> dict[str, float | None]:
    """Compute MAE, RMSE, WAPE (None when sum(actual)=0), and Bias (mean(pred - actual))."""
    a = np.asarray(actual, dtype=np.float64)
    p = np.asarray(pred, dtype=np.float64)
    err = p - a
    mae = float(np.mean(np.abs(err)))
    rmse = float(math.sqrt(np.mean(err ** 2)))
    bias = float(np.mean(err))
    denom = float(np.sum(np.abs(a)))
    wape = float(100.0 * np.sum(np.abs(err)) / denom) if denom > 0 else None
    return {"mae": mae, "rmse": rmse, "wape_pct": wape, "bias": bias}


def expanding_window_backtest(
    series_df: pd.DataFrame,
    horizons: tuple[int, ...] = (7, 14, 28),
    min_train_days: int = 21,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, dict[int, list[float]]]]:
    """Run expanding-window chronological backtests with zero future-data leakage.

    series_df must have sorted columns ['date_ist', 'series_name', 'night_orders'].
    Returns (fold_results_df, summary_comparison_df, relative_residuals_by_series_model_horizon).
    """
    fold_rows: list[dict[str, Any]] = []
    rel_residuals: dict[str, dict[int, list[float]]] = {}

    for series_name, grp in series_df.groupby("series_name"):
        g = grp.sort_values("date_ist").reset_index(drop=True)
        y = g["night_orders"].to_numpy(dtype=np.float64)
        dates = pd.DatetimeIndex(g["date_ist"])
        n = len(y)

        for horizon in horizons:
            # Feasible expanding origins: step by 7 days to avoid overlapping identical starts
            origins = list(range(min_train_days, n - horizon + 1, 7))
            if not origins:
                continue
            for model_name, (fn, complexity, _) in MODEL_REGISTRY.items():
                all_a: list[float] = []
                all_p: list[float] = []
                key = f"{series_name}__{model_name}"
                rel_residuals.setdefault(key, {}).setdefault(horizon, [])
                for orig in origins:
                    y_tr = y[:orig]
                    d_tr = dates[:orig]
                    y_te = y[orig : orig + horizon]
                    preds = fn(y_tr, d_tr, horizon)
                    m = compute_accuracy_metrics(y_te, preds)
                    fold_rows.append(
                        {
                            "series_name": series_name,
                            "model_name": model_name,
                            "complexity": complexity,
                            "horizon_days": horizon,
                            "train_days": orig,
                            "origin_date": str(dates[orig - 1].date()),
                            "eval_end_date": str(dates[orig + horizon - 1].date()),
                            "mae": round(m["mae"], 3),
                            "rmse": round(m["rmse"], 3),
                            "wape_pct": round(m["wape_pct"], 3) if m["wape_pct"] is not None else None,
                            "bias": round(m["bias"], 3),
                            "n_eval_obs": horizon,
                        }
                    )
                    all_a.extend(y_te.tolist())
                    all_p.extend(preds.tolist())
                    # Store relative error (actual - pred) / max(pred, 1) for empirical uncertainty bands
                    for av, pv in zip(y_te, preds):
                        rel_residuals[key][horizon].append((float(av) - float(pv)) / max(float(pv), 1.0))

    fold_df = pd.DataFrame(fold_rows)
    if fold_df.empty:
        return fold_df, pd.DataFrame(), rel_residuals

    comp_rows = []
    for (s_name, m_name, h), sub in fold_df.groupby(["series_name", "model_name", "horizon_days"]):
        comp_rows.append(
            {
                "series_name": s_name,
                "model_name": m_name,
                "complexity": int(sub["complexity"].iloc[0]),
                "horizon_days": int(h),
                "n_folds": int(len(sub)),
                "n_eval_obs": int(sub["n_eval_obs"].sum()),
                "min_train_days": int(sub["train_days"].min()),
                "max_train_days": int(sub["train_days"].max()),
                "mean_mae": round(float(sub["mae"].mean()), 3),
                "mean_rmse": round(float(sub["rmse"].mean()), 3),
                "mean_wape_pct": round(float(sub["wape_pct"].mean()), 3) if sub["wape_pct"].notna().any() else None,
                "mean_bias": round(float(sub["bias"].mean()), 3),
            }
        )
    comp_df = pd.DataFrame(comp_rows).sort_values(["series_name", "horizon_days", "mean_wape_pct", "complexity"])
    return fold_df, comp_df, rel_residuals
