"""Validated filter specifications & fixed-cost allocation rules."""

from __future__ import annotations

from dataclasses import dataclass, field

VALID_CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")
VALID_GROUPS = ("free_delivery", "control")
VALID_HOUR_BANDS = (
    "night_00_03",
    "early_morning_04_05",
    "morning_06_11",
    "afternoon_12_17",
    "evening_18_21",
    "late_evening_22_23",
)
VALID_PROMOS = ("NO_PROMO", "SAVE15", "NIGHT15")


@dataclass(frozen=True)
class MetricFilterSpec:
    """Validated analytical filter state shared by dashboards and future AI Copilot."""

    cities: tuple[str, ...] = field(default_factory=tuple)
    hour_bands: tuple[str, ...] = field(default_factory=tuple)
    weeks: tuple[int, ...] = field(default_factory=tuple)
    experiment_groups: tuple[str, ...] = field(default_factory=tuple)
    promo_codes: tuple[str, ...] = field(default_factory=tuple)
    post_launch_only: bool = True

    def __post_init__(self) -> None:
        for c in self.cities:
            if c not in VALID_CITIES:
                raise ValueError(f"Unsupported city filter: {c!r}")
        for g in self.experiment_groups:
            if g not in VALID_GROUPS:
                raise ValueError(f"Unsupported experiment_group filter: {g!r}")
        for h in self.hour_bands:
            if h not in VALID_HOUR_BANDS:
                raise ValueError(f"Unsupported hour_band filter: {h!r}")
        for p in self.promo_codes:
            if p not in VALID_PROMOS:
                raise ValueError(f"Unsupported promo_code filter: {p!r}")

    def uses_descriptive_fixed_cost_allocation(self) -> bool:
        """True when filtering by hour, experiment group, or promo requires proportional allocation."""
        return bool(self.hour_bands or self.experiment_groups or self.promo_codes)

    def to_sql_where(self, alias: str = "f") -> tuple[str, list]:
        """Return safe parameterized WHERE clause and bound parameter list."""
        clauses: list[str] = []
        params: list = []
        if self.post_launch_only:
            clauses.append(f"{alias}.is_post_launch_ist = TRUE")
        if self.cities:
            placeholders = ", ".join(["?"] * len(self.cities))
            clauses.append(f"{alias}.city IN ({placeholders})")
            params.extend(self.cities)
        if self.hour_bands:
            placeholders = ", ".join(["?"] * len(self.hour_bands))
            clauses.append(f"{alias}.hour_band IN ({placeholders})")
            params.extend(self.hour_bands)
        if self.weeks:
            placeholders = ", ".join(["?"] * len(self.weeks))
            clauses.append(f"{alias}.week_num IN ({placeholders})")
            params.extend(int(w) for w in self.weeks)
        if self.experiment_groups:
            placeholders = ", ".join(["?"] * len(self.experiment_groups))
            clauses.append(f"{alias}.experiment_group IN ({placeholders})")
            params.extend(self.experiment_groups)
        if self.promo_codes:
            placeholders = ", ".join(["?"] * len(self.promo_codes))
            clauses.append(f"{alias}.promo_code IN ({placeholders})")
            params.extend(self.promo_codes)
        return (" AND ".join(clauses) if clauses else "1=1"), params
