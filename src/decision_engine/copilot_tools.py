"""Approved parameterized evidence-returning tools for Phase 6 Hybrid AI Copilot (no arbitrary SQL)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.config_loader import PROJECT_ROOT

OUT = PROJECT_ROOT / "outputs"


def _payload(tool_id: str, result: Any, units: str, scope: str, ref: str, limitations: str) -> dict[str, Any]:
    return {
        "tool_id": tool_id,
        "result": result,
        "units": units,
        "time_scope": scope,
        "data_version": "V7.0-Phase5",
        "evidence_ref": ref,
        "limitations": limitations,
    }


def tool_get_forecast_summary(series_name: str = "COMPANY") -> dict[str, Any]:
    """Return 28-day delivered night-order forecast & financial scenario for COMPANY or a city."""
    allowed = {"COMPANY", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    if series_name not in allowed:
        raise ValueError(f"Invalid series_name: {series_name!r}")
    fc = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
    sub = fc[fc["series_name"] == series_name].to_dict(orient="records")
    return _payload(
        "TOOL_FORECAST_SUMMARY",
        sub,
        "orders / INR",
        "2026-11-23..2026-12-20 (28 future days from 2026-11-22 cutoff)",
        "outputs/forecast_financial_scenarios.csv",
        "Constant observed unit economics; empirical P10/P90 rolling-origin sensitivity bands, NOT calibrated 95% PIs.",
    )


def tool_get_recommendations(classification: str | None = None) -> dict[str, Any]:
    """Return deterministic strategic recommendations optionally filtered by classification."""
    recs = json.loads((OUT / "strategic_recommendations.json").read_text(encoding="utf-8"))
    if classification:
        recs = [r for r in recs if r["classification"] == classification]
    return _payload(
        "TOOL_RECOMMENDATIONS",
        recs,
        "structured_recommendations",
        "Post-launch evidence + 28d forecast",
        "outputs/strategic_recommendations.json",
        "Requires human review; closure scenarios unverified without geographic/avoidable-cost data.",
    )


def tool_get_break_even_summary() -> dict[str, Any]:
    """Return advanced break-even summary across Company and 4 cities."""
    df = pd.read_csv(OUT / "break_even_summary.csv")
    return _payload(
        "TOOL_BREAK_EVEN",
        df.to_dict(orient="records"),
        "orders / INR",
        "Post-launch 56 nights (2026-09-28..2026-11-22)",
        "outputs/break_even_summary.csv",
        "Assumes constant observed average variable contribution per order.",
    )
