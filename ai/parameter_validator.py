"""Strict parameter and scope validation for Ask NightOwl tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CANONICAL_CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")
CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "ben": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "bom": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "gur": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

KNOWN_UNSUPPORTED_CITIES = (
    "delhi", "new delhi", "noida", "pune", "chennai", "kolkata", "calcutta",
    "ahmedabad", "jaipur", "lucknow", "kochi", "chandigarh", "indore", "surat",
    "london", "new york", "singapore", "dubai",
)

VALID_DAY_NIGHT = ("Night", "Day", "Both")
VALID_EXPERIMENT_GROUPS = ("free_delivery", "control")
VALID_NIGHT_STORES = (
    "SBEN00", "SBEN01", "SBEN02", "SBEN03",
    "SGUR00", "SGUR01", "SGUR02", "SGUR03",
    "SHYD00", "SHYD01", "SHYD02", "SHYD03",
    "SMUM00", "SMUM01", "SMUM02", "SMUM03",
)
VALID_OFFICIAL_QIDS = tuple(f"Q{i:02d}" for i in range(1, 13))


@dataclass
class ValidationResult:
    valid: bool
    normalized: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_city(city: str | None) -> tuple[str | None, str | None]:
    if city is None or city == "" or str(city).upper() in {"ALL", "COMPANY"}:
        return None, None
    key = str(city).strip().lower()
    if key in CITY_ALIASES:
        return CITY_ALIASES[key], None
    return None, f"Unsupported city '{city}'. Valid dataset cities are: {', '.join(CANONICAL_CITIES)}."


def validate_parameters(tool_id: str, params: dict[str, Any]) -> ValidationResult:
    """Validate and normalize tool arguments strictly before execution."""
    norm: dict[str, Any] = {}
    errors: list[str] = []
    warnings: list[str] = []

    if "city" in params and params["city"] is not None:
        c_val, c_err = validate_city(params["city"])
        if c_err:
            errors.append(c_err)
        elif c_val is not None:
            norm["city"] = c_val

    if "cities" in params and params["cities"] is not None:
        clean_cities: list[str] = []
        for raw_c in params["cities"]:
            c_val, c_err = validate_city(raw_c)
            if c_err:
                errors.append(c_err)
            elif c_val and c_val not in clean_cities:
                clean_cities.append(c_val)
        if clean_cities:
            norm["cities"] = clean_cities

    if "series_name" in params and params["series_name"] is not None:
        s_raw = str(params["series_name"]).strip()
        if s_raw.upper() in {"COMPANY", "ALL"}:
            norm["series_name"] = "COMPANY"
        else:
            c_val, c_err = validate_city(s_raw)
            if c_err:
                errors.append(c_err)
            else:
                norm["series_name"] = c_val

    if "day_night" in params and params["day_night"] is not None:
        dn = str(params["day_night"]).strip().capitalize()
        if dn not in VALID_DAY_NIGHT:
            errors.append(f"Invalid time window '{params['day_night']}'. Use Night, Day, or Both.")
        else:
            norm["day_night"] = dn

    if "experiment_group" in params and params["experiment_group"] is not None:
        eg = str(params["experiment_group"]).strip().lower().replace(" ", "_").replace("-", "_")
        if eg in {"treatment", "free"}:
            eg = "free_delivery"
        if eg not in VALID_EXPERIMENT_GROUPS:
            errors.append(f"Invalid experiment_group '{params['experiment_group']}'. Use free_delivery or control.")
        else:
            norm["experiment_group"] = eg

    if "week_num" in params and params["week_num"] is not None:
        try:
            wk = int(params["week_num"])
        except (TypeError, ValueError):
            errors.append(f"Invalid week_num '{params['week_num']}'. Must be an integer 1–16.")
        else:
            if not (1 <= wk <= 16):
                errors.append(f"week_num {wk} is out of dataset range (1–16; post-launch weeks are 9–16).")
            else:
                norm["week_num"] = wk

    if "hour" in params and params["hour"] is not None:
        try:
            hr = int(params["hour"])
        except (TypeError, ValueError):
            errors.append(f"Invalid hour '{params['hour']}'. Must be an integer 0–23.")
        else:
            if not (0 <= hr <= 23):
                errors.append(f"hour {hr} is out of range (0–23 IST).")
            else:
                norm["hour"] = hr

    if "store_id" in params and params["store_id"] is not None:
        sid = str(params["store_id"]).strip().upper()
        if sid not in VALID_NIGHT_STORES:
            errors.append(f"Store '{sid}' is not a valid night-enabled store ({len(VALID_NIGHT_STORES)} stores in 4 cities).")
        else:
            norm["store_id"] = sid

    if "question_id" in params and params["question_id"] is not None:
        qid = str(params["question_id"]).strip().upper()
        if re_match_q := (len(qid) == 2 and qid.startswith("Q") and qid[1].isdigit()):
            qid = f"Q0{qid[1]}"
        _ = re_match_q
        if qid not in VALID_OFFICIAL_QIDS:
            errors.append(f"Invalid official question ID '{params['question_id']}'. Valid IDs: Q01–Q12.")
        else:
            norm["question_id"] = qid

    # Scenario numeric parameter validation
    numeric_bounds = {
        "volume_change_pct": (-100.0, 300.0),
        "aov_change_inr": (-400.0, 1000.0),
        "discount_change_inr": (-100.0, 300.0),
        "delivery_fee_change_inr": (-50.0, 150.0),
        "rider_cost_change_inr": (-58.0, 100.0),
        "packaging_cost_change_inr": (-7.0, 50.0),
        "fixed_per_store_night_inr": (0.0, 20000.0),
        "avoidable_fixed_fraction": (0.0, 1.0),
        "demand_transfer_fraction": (0.0, 1.0),
        "extra_rider_cost_per_transferred_order_inr": (0.0, 200.0),
        "store_count": (0, 28),
        "stores_closed": (0, 4),
    }
    for key, (lo, hi) in numeric_bounds.items():
        if key in params and params[key] is not None:
            try:
                val = float(params[key])
            except (TypeError, ValueError):
                errors.append(f"Invalid numeric value for {key}: {params[key]!r}.")
                continue
            if not (lo <= val <= hi):
                errors.append(f"Parameter {key}={val} out of allowed range [{lo}, {hi}].")
            else:
                norm[key] = int(val) if key in {"store_count", "stores_closed"} else val

    # Logical contradiction guardrail: closing all stores while retaining all volume
    if norm.get("store_count") == 0 and norm.get("volume_change_pct", 0.0) >= -0.01:
        if tool_id == "TOOL_SCENARIO_SIM":
            errors.append(
                "Invalid scenario: cannot close all stores (store_count=0) while retaining delivered order volume. "
                "With 0 operating stores, delivered night orders must drop by 100% (volume_change_pct=-100)."
            )

    if "metric" in params and params["metric"] is not None:
        norm["metric"] = str(params["metric"])

    if "horizon_days" in params and params["horizon_days"] is not None:
        try:
            hd = int(params["horizon_days"])
        except (TypeError, ValueError):
            errors.append("horizon_days must be an integer.")
        else:
            if hd > 28:
                errors.append(
                    f"Requested forecast horizon ({hd} days) exceeds the validated 28-day horizon. "
                    "With only 56 days of post-launch history, forecasting beyond 4 weeks (e.g., 12 months) is unsupported."
                )
            elif hd < 1:
                errors.append("horizon_days must be at least 1.")
            else:
                norm["horizon_days"] = hd

    if "classification" in params and params["classification"] is not None:
        cls = str(params["classification"]).strip().upper()
        allowed_cls = {"FIX", "KEEP", "EXPANSION CANDIDATE", "REVIEW", "INSUFFICIENT EVIDENCE"}
        if cls not in allowed_cls:
            errors.append(f"Invalid classification '{params['classification']}'.")
        else:
            norm["classification"] = cls

    if "compare_cities" in params and params["compare_cities"] is not None:
        cc: list[str] = []
        for raw_c in params["compare_cities"]:
            c_val, c_err = validate_city(raw_c)
            if c_err:
                errors.append(c_err)
            elif c_val and c_val not in cc:
                cc.append(c_val)
        if cc:
            norm["compare_cities"] = cc

    if "baseline_scope" in params and params["baseline_scope"] is not None:
        bs = str(params["baseline_scope"]).strip()
        if bs.upper() in {"COMPANY", "ALL"}:
            norm["baseline_scope"] = "COMPANY"
        else:
            c_val, c_err = validate_city(bs)
            if c_err:
                errors.append(c_err)
            else:
                norm["baseline_scope"] = c_val

    if "raw_scope_warning" in params and params["raw_scope_warning"]:
        warnings.append(str(params["raw_scope_warning"]))

    return ValidationResult(valid=(len(errors) == 0), normalized=norm, errors=errors, warnings=warnings)
