"""Lightweight centralized requirement registry for NightOwl Intelligence (Phase 8.6).

Single source of truth for:
- Official mandatory requirements (M1-M7, totaling 100 official points)
- Official 12 direct business questions (Q01-Q12)
- Official bonus requirements (internal navigation IDs B1-B3; up to 30 points collectively)
- Existing additional intelligence features beyond the original problem statement

Reused by Quick Find in dashboard/app.py and subtle requirement labels across page headers.
Do not invent individual bonus point allocations or list unimplemented features.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RequirementEntry:
    req_id: str
    group: str  # "A", "B", "C", "D"
    title: str
    classification: str  # "Mandatory" | "Business Question" | "Bonus" | "Additional Intelligence"
    top_nav: str
    sub_nav: str | None = None
    points: int | None = None
    question_id: str | None = None
    supporting: str | None = None
    eyebrow: str | None = None
    keywords: tuple[str, ...] = ()

    @property
    def quick_find_label(self) -> str:
        pts_suffix = f" · {self.points} pts" if self.points is not None else ""
        return f"{self.req_id} — {self.title}{pts_suffix}" if self.group in {"A", "B", "C"} else self.title


GROUP_TITLES: dict[str, str] = {
    "A": "Group A · Mandatory Requirements (100 pts)",
    "B": "Group B · Direct Business Questions (Q01–Q12)",
    "C": "Group C · Bonus Requirements (up to 30 pts total)",
    "D": "Group D · Additional Intelligence",
}

REQUIREMENT_ENTRIES: tuple[RequirementEntry, ...] = (
    # --- Group A: Official Mandatory Requirements (100 points total) ---
    RequirementEntry(
        req_id="M1",
        group="A",
        title="Data Quality",
        classification="Mandatory",
        points=12,
        top_nav="Reports",
        sub_nav="Data Trust Center",
        supporting="Supports Q01, Q10, Q11 · Cleaning, reconciliation, refunds & UTC→IST",
        eyebrow="Mandatory · M1 — Data Quality (12 pts) · Supports Q01, Q10, Q11",
        keywords=("m1", "data quality", "cleaning", "audit", "reconciliation", "duplicate", "refund", "utc", "ist", "trust", "q01", "q1", "q10", "q11"),
    ),
    RequirementEntry(
        req_id="M2",
        group="A",
        title="Unit Economics",
        classification="Mandatory",
        points=18,
        top_nav="Analytics",
        sub_nav="Financial Intelligence",
        supporting="Also City Intelligence · Contribution margin, day vs night, city & hour-band",
        eyebrow="Mandatory · M2 — Unit Economics (18 pts) · Also Supports M5, Q06, Q07",
        keywords=("m2", "unit economics", "financial", "margin", "contribution", "profitability", "loss", "cost", "waterfall", "hour band", "city", "q06", "q6", "q07", "q7"),
    ),
    RequirementEntry(
        req_id="M3",
        group="A",
        title="12 Business Questions",
        classification="Mandatory",
        points=20,
        top_nav="Business Answers",
        supporting="All verified SQL answers Q01–Q12 (0.0 diff vs Pandas)",
        eyebrow="Mandatory · M3 — 12 Business Questions (20 pts) · Locked to Source Definitions",
        keywords=("m3", "business questions", "12 questions", "official answers", "sql", "q01", "q12", "answers"),
    ),
    RequirementEntry(
        req_id="M4",
        group="A",
        title="Experiment Analysis",
        classification="Mandatory",
        points=20,
        top_nav="Analytics",
        sub_nav="Experiment Intelligence",
        supporting="Supports Q12 · SRM, balance, lift, CIs, novelty & limitations",
        eyebrow="Mandatory · M4 — Experiment Analysis (20 pts) · Supports Q12 (ITT = 42,000 Users)",
        keywords=("m4", "experiment", "free delivery", "a/b", "itt", "srm", "balance", "lift", "novelty", "bootstrap", "holm", "q12", "significance"),
    ),
    RequirementEntry(
        req_id="M5",
        group="A",
        title="Interactive Dashboard",
        classification="Mandatory",
        points=12,
        top_nav="Analytics",
        sub_nav="Financial Intelligence",
        supporting="Filters & drill-downs across Financial, City, Customer & Ops views",
        eyebrow="Mandatory · M5 — Interactive Dashboard (12 pts)",
        keywords=("m5", "dashboard", "interactive", "drill-down", "drilldown", "filters", "explore", "analytics"),
    ),
    RequirementEntry(
        req_id="M6",
        group="A",
        title="CFO Memo",
        classification="Mandatory",
        points=10,
        top_nav="Reports",
        sub_nav="CFO Memo & Downloads",
        supporting="One-page A4 CFO decision memo + 9-page analytical report",
        eyebrow="Mandatory · M6 — CFO Decision Memo (10 pts) · Official Reports & Artifacts",
        keywords=("m6", "cfo", "memo", "pdf", "one-page", "report", "executive", "decision", "download"),
    ),
    RequirementEntry(
        req_id="M7",
        group="A",
        title="AI Judgment",
        classification="Mandatory",
        points=8,
        top_nav="Reports",
        sub_nav="AI Judgment & Evaluation",
        supporting="22 logged catches (AJ-001..AJ-022) & multi-tier eval (not just chatbot)",
        eyebrow="Mandatory · M7 — AI Judgment (8 pts) & Multi-Tier Evaluation",
        keywords=("m7", "ai judgment", "judgment", "evaluation", "hallucination", "catches", "reliability", "aj-001", "held-out", "audit"),
    ),
    # --- Group B: Direct Business Questions (Q01–Q12) ---
    RequirementEntry(
        req_id="Q01",
        group="B",
        title="Cleaned delivered orders",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q01",
        keywords=("q1", "q01", "cleaned", "delivered orders", "316981", "316,981", "scale", "count"),
    ),
    RequirementEntry(
        req_id="Q02",
        group="B",
        title="Net GMV by city",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q02",
        keywords=("q2", "q02", "net gmv", "gmv", "city", "ranked", "revenue", "bengaluru", "mumbai", "gurugram", "hyderabad"),
    ),
    RequirementEntry(
        req_id="Q03",
        group="B",
        title="Night order share",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q03",
        keywords=("q3", "q03", "night share", "order share", "percentage", "16.89"),
    ),
    RequirementEntry(
        req_id="Q04",
        group="B",
        title="Night versus day AOV",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q04",
        keywords=("q4", "q04", "aov", "average order value", "basket", "night vs day", "475", "575"),
    ),
    RequirementEntry(
        req_id="Q05",
        group="B",
        title="On-time delivery",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q05",
        keywords=("q5", "q05", "on-time", "ontime", "sla", "delivery", "promised", "80.31", "66.58"),
    ),
    RequirementEntry(
        req_id="Q06",
        group="B",
        title="Contribution margin",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q06",
        keywords=("q6", "q06", "contribution margin", "contribution", "margin", "per order", "-21.52", "97.17", "store-night"),
    ),
    RequirementEntry(
        req_id="Q07",
        group="B",
        title="Worst-performing night city",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q07",
        keywords=("q7", "q07", "worst", "city", "hyderabad", "-52.14", "negative", "margin"),
    ),
    RequirementEntry(
        req_id="Q08",
        group="B",
        title="Night repeat rate",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q08",
        keywords=("q8", "q08", "repeat", "repeat rate", "retention", "85.72", "customers"),
    ),
    RequirementEntry(
        req_id="Q09",
        group="B",
        title="Refund rate",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q09",
        keywords=("q9", "q09", "refund", "refund rate", "2.72", "1.81", "gmv"),
    ),
    RequirementEntry(
        req_id="Q10",
        group="B",
        title="Duplicate rows removed",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q10",
        keywords=("q10", "duplicate", "duplicates", "removed", "3702", "3,702", "exact", "semantic"),
    ),
    RequirementEntry(
        req_id="Q11",
        group="B",
        title="Raw UTC timestamp rows",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q11",
        keywords=("q11", "utc", "timestamp", "timestamps", "ist", "timezone", "102224", "102,224"),
    ),
    RequirementEntry(
        req_id="Q12",
        group="B",
        title="Experiment lift",
        classification="Business Question",
        top_nav="Business Answers",
        question_id="Q12",
        keywords=("q12", "experiment", "lift", "free delivery", "control", "14.86", "itt", "frequency"),
    ),
    # --- Group C: Official Bonus Requirements (internal IDs B1-B3; collectively up to 30 pts) ---
    RequirementEntry(
        req_id="B1",
        group="C",
        title="Daytime ordering behaviour of night users",
        classification="Bonus",
        top_nav="Bonus Insights",
        supporting="Internal ID B1 · ITT spillover & observational adopter comparison",
        keywords=("b1", "bonus", "daytime", "spillover", "cannibalization", "day orders", "adopter", "behaviour", "behavior"),
    ),
    RequirementEntry(
        req_id="B2",
        group="C",
        title="Four-week night demand forecast",
        classification="Bonus",
        top_nav="Bonus Insights",
        supporting="Internal ID B2 · 28-day moving_avg_7 forecast, backtest & P10–P90 bands",
        keywords=("b2", "bonus", "forecast", "four-week", "4-week", "28-day", "28d", "demand", "projection", "moving_avg_7"),
    ),
    RequirementEntry(
        req_id="B3",
        group="C",
        title="Ask the Data",
        classification="Bonus",
        top_nav="Ask AI",
        supporting="Internal ID B3 · Hybrid copilot (26 tools, BM25); supports M7",
        eyebrow="Bonus · Ask the Data (Internal ID: B3) · Supports M7 AI Judgment",
        keywords=("b3", "bonus", "ask", "chat", "copilot", "ai", "assistant", "ask the data", "ask nightowl"),
    ),
    # --- Group D: Additional Intelligence (verified existing features only) ---
    RequirementEntry(
        req_id="EXT-CITY",
        group="D",
        title="City-Specific Strategy & Store Quadrant",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="City Intelligence",
        supporting="Extends M2 & M5 with city break-even plans & store drill-down",
        eyebrow="Mandatory · M2 & M5 (City Drill-Down) · + Additional City Strategy",
        keywords=("city", "strategy", "quadrant", "bengaluru", "mumbai", "gurugram", "hyderabad", "store drilldown", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-CMP",
        group="D",
        title="Comparison Workshop (Side-by-Side)",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Comparison Workspace",
        supporting="Extends M5 · Night vs Day, City vs City, ITT & Week vs Week",
        eyebrow="Additional Intelligence · Extends M5 — Interactive Analysis",
        keywords=("comparison", "compare", "workshop", "workspace", "side by side", "vs", "delta", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-STORE",
        group="D",
        title="Store-Level Profitability",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Financial Intelligence",
        supporting="Extends M2 · 16-store bubble chart & break-even gap",
        keywords=("store", "store-level", "profitability", "sben01", "bubble", "dark store", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-SEG",
        group="D",
        title="Customer Segmentation",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Customer Intelligence",
        supporting="Extends M5 · Lifecycle & overlapping behavioral segments",
        keywords=("segmentation", "segment", "lifecycle", "night-only", "mixed", "ltv", "customer", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-RET",
        group="D",
        title="Customer Retention Cohorts",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Customer Intelligence",
        supporting="Extends M5 & Q08 · 7/14/28-day eligible windows & weekly heatmap",
        keywords=("retention", "cohort", "cohorts", "heatmap", "28-day", "14-day", "7-day", "customer", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-PROMO",
        group="D",
        title="Promotion Retention Analysis",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Customer Intelligence",
        supporting="Extends M5 · NIGHT15 vs non-promo repeat behavior (non-causal)",
        keywords=("promotion", "promo", "night15", "retention", "discount", "non-promo", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-OPS",
        group="D",
        title="Operational Diagnostics & Rider Workload",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Operational Intelligence",
        supporting="Extends M5 · SLA threshold audit, cancel heatmap & rider workload",
        keywords=("operational", "diagnostics", "rider", "workload", "cancellation", "sla", "threshold", "speed", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-REFDEL",
        group="D",
        title="Refund-Delay Association",
        classification="Additional Intelligence",
        top_nav="Analytics",
        sub_nav="Operational Intelligence",
        supporting="Extends M5 & Q09 · Refund rate by delivery delay band (association)",
        keywords=("refund-delay", "delay", "lateness", "association", "reorder", "refund", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-BE",
        group="D",
        title="Break-Even Analysis",
        classification="Additional Intelligence",
        top_nav="Decision Studio",
        supporting="Tab: Sensitivity & Break-Even · City & company volume gaps",
        keywords=("break-even", "breakeven", "break even", "lift needed", "gap", "decision studio", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-SIM",
        group="D",
        title="Scenario Simulator",
        classification="Additional Intelligence",
        top_nav="Decision Studio",
        supporting="Tab: Profitability Simulator · Presets & A/B hypothetical models",
        keywords=("scenario", "simulator", "simulation", "what if", "presets", "levers", "decision studio", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-SENS",
        group="D",
        title="Sensitivity Analysis",
        classification="Additional Intelligence",
        top_nav="Decision Studio",
        supporting="Tab: Sensitivity & Break-Even · One-way tornado chart",
        keywords=("sensitivity", "tornado", "one-way", "swing", "decision studio", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-NET",
        group="D",
        title="Store-Network Scenarios",
        classification="Additional Intelligence",
        top_nav="Decision Studio",
        supporting="Tab: Store Network & Capacity · Closure & rider capacity helpers",
        keywords=("store-network", "store network", "closure", "capacity", "consolidation", "decision studio", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-FCBT",
        group="D",
        title="Forecast Model Comparison & Backtesting",
        classification="Additional Intelligence",
        top_nav="Bonus Insights",
        supporting="Tab: Bonus 2 · Expanding-window h=7/14/28 MAE, RMSE, WAPE, Bias",
        keywords=("backtest", "backtesting", "model comparison", "wape", "mae", "rmse", "ses", "ols", "forecast", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-DICT",
        group="D",
        title="Metric Dictionary",
        classification="Additional Intelligence",
        top_nav="Reports",
        sub_nav="Metric Dictionary",
        supporting="Unified formulas, denominators & caveats",
        keywords=("metric dictionary", "dictionary", "formula", "definitions", "denominator", "additional"),
    ),
    RequirementEntry(
        req_id="EXT-LIM",
        group="D",
        title="Limitations & Methodology",
        classification="Additional Intelligence",
        top_nav="Reports",
        sub_nav="Limitations & Methodology",
        supporting="Analytical boundaries & 20-minute walkthrough guide",
        keywords=("limitations", "methodology", "walkthrough", "boundaries", "caveats", "additional"),
    ),
)

_BY_ID: dict[str, RequirementEntry] = {entry.req_id: entry for entry in REQUIREMENT_ENTRIES}


def get_requirement(req_id: str) -> RequirementEntry:
    """Return a single requirement entry by canonical ID (e.g., 'M1', 'Q06', 'B2')."""
    return _BY_ID[req_id]


def _normalize_query(query: str) -> list[str]:
    q = query.strip().lower()
    if not q:
        return []
    variants = [q]
    # Normalize shorthand Q1..Q9 <-> Q01..Q09 so searching "Q6" finds "Q06"
    m = re.fullmatch(r"q([1-9])", q)
    if m:
        variants.append(f"q0{m.group(1)}")
    m0 = re.fullmatch(r"q0([1-9])", q)
    if m0:
        variants.append(f"q{m0.group(1)}")
    return variants


def search_requirements(query: str) -> dict[str, list[RequirementEntry]]:
    """Filter registry entries across Groups A–D matching ID, title, page, or keywords."""
    variants = _normalize_query(query)
    grouped: dict[str, list[RequirementEntry]] = {"A": [], "B": [], "C": [], "D": []}

    for entry in REQUIREMENT_ENTRIES:
        if not variants:
            grouped[entry.group].append(entry)
            continue
        haystack_parts = [
            entry.req_id.lower(),
            entry.title.lower(),
            entry.classification.lower(),
            entry.top_nav.lower(),
            (entry.sub_nav or "").lower(),
            (entry.supporting or "").lower(),
            *(k.lower() for k in entry.keywords),
        ]
        haystack = " ".join(haystack_parts)
        if any(v in haystack for v in variants):
            grouped[entry.group].append(entry)

    return grouped
