"""Centralized Verified Question Registry for Ask NightOwl.

Single source of truth for the Ask AI 'Explore Verified Business Questions' library
and unsupported-question fallback suggestions. Every entry here is verified by executing
the actual NightOwlCopilot pipeline (see tests/test_verified_question_library.py).

Note: This curated library of supported questions is NOT an independent generalization
benchmark and must never replace frozen held-out evaluation scores.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "outputs"


@dataclass(frozen=True)
class VerifiedQuestion:
    qid: str
    question: str
    category: str
    expected_intent: str
    expected_tool: str
    expected_substring: str
    verification_status: str
    req_ref: str
    source_ref: str
    featured: bool = False


def _load_official_questions() -> tuple[VerifiedQuestion, ...]:
    """Build Q01–Q12 entries directly from outputs/business_answers.csv (single source of truth)."""
    ba = pd.read_csv(OUT / "business_answers.csv")
    tool_map = {
        "Q01": ("TOOL_OFFICIAL_ANSWERS", "316,981", "M1, M3"),
        "Q02": ("TOOL_OFFICIAL_ANSWERS", "32,123,771.74", "M2, M3"),
        "Q03": ("TOOL_OFFICIAL_ANSWERS", "16.8904%", "M2, M3"),
        "Q04": ("TOOL_OFFICIAL_ANSWERS", "475.08", "M2, M3"),
        "Q05": ("TOOL_OFFICIAL_ANSWERS", "80.3122%", "M3, M5"),
        "Q06": ("TOOL_UNIT_ECONOMICS_ND", "-21.52", "M2, M3"),
        "Q07": ("TOOL_OFFICIAL_ANSWERS", "Hyderabad", "M2, M3"),
        "Q08": ("TOOL_CUSTOMER_REPEAT", "85.7159%", "M3, B1"),
        "Q09": ("TOOL_OFFICIAL_ANSWERS", "2.7188%", "M2, M3"),
        "Q10": ("TOOL_OFFICIAL_ANSWERS", "3,702", "M1, M3"),
        "Q11": ("TOOL_OFFICIAL_ANSWERS", "102,224", "M1, M3"),
        "Q12": ("TOOL_EXPERIMENT_FREQ", "14.86%", "M3, M4"),
    }
    items: list[VerifiedQuestion] = []
    for _, r in ba.iterrows():
        qid = str(r["question_id"])
        tool_id, expected_sub, req_ref = tool_map[qid]
        items.append(
            VerifiedQuestion(
                qid=f"LIB-{qid}",
                question=str(r["official_question"]),
                category="Official Business Questions (Q01–Q12)",
                expected_intent="numerical",
                expected_tool=tool_id,
                expected_substring=expected_sub,
                verification_status="VERIFIED",
                req_ref=req_ref,
                source_ref=str(r["sql_file"]),
                featured=False,
            )
        )
    return tuple(items)


_CURATED_QUESTIONS: tuple[VerifiedQuestion, ...] = (
    # --- Financial Performance ---
    VerifiedQuestion(
        qid="LIB-FIN-01",
        question="What is the night contribution per order?",
        category="Financial Performance",
        expected_intent="numerical",
        expected_tool="TOOL_UNIT_ECONOMICS_ND",
        expected_substring="-21.52",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="outputs/unit_economics_night_day.csv",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-FIN-02",
        question="Why is night delivery losing money?",
        category="Financial Performance",
        expected_intent="numerical",
        expected_tool="TOOL_UNIT_ECONOMICS_ND",
        expected_substring="48.71",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="outputs/unit_economics_night_day.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FIN-03",
        question="How much does each night-enabled store cost per night?",
        category="Financial Performance",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="2,300",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="docs/FINANCIAL_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-FIN-04",
        question="What is the financial impact of refunds?",
        category="Financial Performance",
        expected_intent="numerical",
        expected_tool="TOOL_REFUND_RATES",
        expected_substring="1,882,781.03",
        verification_status="VERIFIED",
        req_ref="M2, Q09",
        source_ref="outputs/unit_economics_night_day.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FIN-05",
        question="What is the average order value during night delivery?",
        category="Financial Performance",
        expected_intent="numerical",
        expected_tool="TOOL_OFFICIAL_ANSWERS",
        expected_substring="475.08",
        verification_status="VERIFIED",
        req_ref="M2, Q04",
        source_ref="sql/business_questions/Q04.sql",
    ),
    VerifiedQuestion(
        qid="LIB-FIN-06",
        question="How does night AOV compare with day AOV?",
        category="Financial Performance",
        expected_intent="numerical",
        expected_tool="TOOL_OFFICIAL_ANSWERS",
        expected_substring="575.30",
        verification_status="VERIFIED",
        req_ref="M2, Q04",
        source_ref="sql/business_questions/Q04.sql",
    ),
    # --- City & Store Performance ---
    VerifiedQuestion(
        qid="LIB-CITY-01",
        question="Which city has the worst night contribution?",
        category="City & Store Performance",
        expected_intent="numerical",
        expected_tool="TOOL_OFFICIAL_ANSWERS",
        expected_substring="Hyderabad",
        verification_status="VERIFIED",
        req_ref="M2, Q07",
        source_ref="sql/business_questions/Q07.sql",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-CITY-02",
        question="Which city is closest to break-even?",
        category="City & Store Performance",
        expected_intent="scenario",
        expected_tool="TOOL_BREAK_EVEN",
        expected_substring="Bengaluru",
        verification_status="VERIFIED",
        req_ref="M2",
        source_ref="outputs/break_even_summary.csv",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-03",
        question="Compare Bengaluru and Hyderabad night contribution.",
        category="City & Store Performance",
        expected_intent="numerical",
        expected_tool="TOOL_CITY_PROFITABILITY",
        expected_substring="Bengaluru",
        verification_status="VERIFIED",
        req_ref="M2, Q07",
        source_ref="outputs/unit_economics_by_city.csv",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-04",
        question="Compare Mumbai and Gurugram profitability.",
        category="City & Store Performance",
        expected_intent="numerical",
        expected_tool="TOOL_CITY_PROFITABILITY",
        expected_substring="Mumbai",
        verification_status="VERIFIED",
        req_ref="M2",
        source_ref="outputs/unit_economics_by_city.csv",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-05",
        question="How many additional orders does Bengaluru need to break even?",
        category="City & Store Performance",
        expected_intent="scenario",
        expected_tool="TOOL_BREAK_EVEN",
        expected_substring="361",
        verification_status="VERIFIED",
        req_ref="M2",
        source_ref="outputs/break_even_summary.csv",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-06",
        question="How many additional orders does Mumbai need to break even?",
        category="City & Store Performance",
        expected_intent="scenario",
        expected_tool="TOOL_BREAK_EVEN",
        expected_substring="1,759",
        verification_status="VERIFIED",
        req_ref="M2",
        source_ref="outputs/break_even_summary.csv",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-07",
        question="How many night-enabled stores are included?",
        category="City & Store Performance",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="16 night-enabled stores",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="docs/FINANCIAL_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-CITY-08",
        question="How many eligible store-nights are included?",
        category="City & Store Performance",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="896",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="docs/FINANCIAL_METHODOLOGY.md",
    ),
    # --- Free Delivery Experiment ---
    VerifiedQuestion(
        qid="LIB-EXP-01",
        question="What is the free-delivery frequency lift?",
        category="Free Delivery Experiment",
        expected_intent="numerical",
        expected_tool="TOOL_EXPERIMENT_FREQ",
        expected_substring="14.86%",
        verification_status="VERIFIED",
        req_ref="M4, Q12",
        source_ref="outputs/experiment_results.csv",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-EXP-02",
        question="Did free delivery increase night orders?",
        category="Free Delivery Experiment",
        expected_intent="numerical",
        expected_tool="TOOL_EXPERIMENT_FREQ",
        expected_substring="14.86%",
        verification_status="VERIFIED",
        req_ref="M4, Q12",
        source_ref="outputs/experiment_results.csv",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-03",
        question="How did free delivery affect contribution per customer?",
        category="Free Delivery Experiment",
        expected_intent="numerical",
        expected_tool="TOOL_EXPERIMENT_ECON",
        expected_substring="-12.48",
        verification_status="VERIFIED",
        req_ref="M4",
        source_ref="outputs/experiment_economic_impact.csv",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-04",
        question="What is the novelty effect?",
        category="Free Delivery Experiment",
        expected_intent="numerical",
        expected_tool="TOOL_EXPERIMENT_WEEKLY",
        expected_substring="-0.003375",
        verification_status="VERIFIED",
        req_ref="M4",
        source_ref="outputs/experiment_weekly_effects.csv",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-05",
        question="How many customers were assigned to each experiment group?",
        category="Free Delivery Experiment",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="21,098",
        verification_status="VERIFIED",
        req_ref="M4, Q12",
        source_ref="docs/EXPERIMENT_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-06",
        question="What is intention-to-treat analysis?",
        category="Free Delivery Experiment",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="42,000",
        verification_status="VERIFIED",
        req_ref="M4, Q12",
        source_ref="docs/EXPERIMENT_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-07",
        question="What is Holm adjustment?",
        category="Free Delivery Experiment",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="Holm",
        verification_status="VERIFIED",
        req_ref="M4",
        source_ref="docs/EXPERIMENT_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-EXP-08",
        question="What are the limitations of the free-delivery experiment?",
        category="Free Delivery Experiment",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="Observational",
        verification_status="VERIFIED",
        req_ref="M4",
        source_ref="docs/LIMITATIONS.md",
    ),
    # --- Customer Behaviour ---
    VerifiedQuestion(
        qid="LIB-CUST-01",
        question="What is the night customer repeat rate?",
        category="Customer Behaviour",
        expected_intent="numerical",
        expected_tool="TOOL_CUSTOMER_REPEAT",
        expected_substring="85.7159%",
        verification_status="VERIFIED",
        req_ref="Q08, B1",
        source_ref="outputs/customer_retention.csv",
        featured=True,
    ),
    # --- Operational Performance ---
    VerifiedQuestion(
        qid="LIB-OPS-01",
        question="Compare daytime and nighttime delivery speed.",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="median",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-OPS-02",
        question="What is the night-delivery on-time percentage?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="on-time",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-OPS-03",
        question="What is the daytime on-time percentage?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="on-time",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-OPS-04",
        question="Why does night delivery have a higher SLA success rate?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="15.0m",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-OPS-05",
        question="What is the median night-delivery time?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="13.0m",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-OPS-06",
        question="What is the median daytime delivery time?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_SLA_DELIVERY",
        expected_substring="9.0m",
        verification_status="VERIFIED",
        req_ref="M5, Q05",
        source_ref="outputs/delivery_sla_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-OPS-07",
        question="What is the night refund rate?",
        category="Operational Performance",
        expected_intent="numerical",
        expected_tool="TOOL_REFUND_RATES",
        expected_substring="2.7188%",
        verification_status="VERIFIED",
        req_ref="M2, Q09",
        source_ref="outputs/unit_economics_night_day.csv",
    ),
    # --- Forecasting ---
    VerifiedQuestion(
        qid="LIB-FC-01",
        question="What is the 28-day night-order forecast?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_SUMMARY",
        expected_substring="14,151.76",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_financial_scenarios.csv",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-FC-02",
        question="Which forecasting model was selected?",
        category="Forecasting",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="2026-11-23",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="docs/FORECASTING_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-FC-03",
        question="How was the forecast evaluated?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_MODELS",
        expected_substring="3.957%",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_model_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FC-04",
        question="What is the forecast WAPE?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_MODELS",
        expected_substring="4.507%",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_model_comparison.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FC-05",
        question="What is the forecast financial outlook?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_SUMMARY",
        expected_substring="2026-11-22",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_financial_scenarios.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FC-06",
        question="What are the limitations of the forecast?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_SUMMARY",
        expected_substring="2026-11-22",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_financial_scenarios.csv",
    ),
    VerifiedQuestion(
        qid="LIB-FC-07",
        question="What is the forecast observation period?",
        category="Forecasting",
        expected_intent="numerical",
        expected_tool="TOOL_FORECAST_SUMMARY",
        expected_substring="2026-11-23..2026-12-20",
        verification_status="VERIFIED",
        req_ref="B2",
        source_ref="outputs/forecast_metadata.json",
    ),
    # --- Data Quality & Verification ---
    VerifiedQuestion(
        qid="LIB-DQ-01",
        question="How many duplicate records were removed?",
        category="Data Quality",
        expected_intent="numerical",
        expected_tool="TOOL_OFFICIAL_ANSWERS",
        expected_substring="3,702",
        verification_status="VERIFIED",
        req_ref="M1, Q10",
        source_ref="sql/business_questions/Q10.sql",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-DQ-02",
        question="Why were test orders removed?",
        category="Data Quality",
        expected_intent="numerical",
        expected_tool="TOOL_DATA_QUALITY",
        expected_substring="900",
        verification_status="VERIFIED",
        req_ref="M1",
        source_ref="outputs/cleaning_reconciliation.json",
    ),
    VerifiedQuestion(
        qid="LIB-DQ-03",
        question="Why are zero-order store-nights included?",
        category="Data Quality",
        expected_intent="knowledge",
        expected_tool="BM25_RETRIEVAL",
        expected_substring="896",
        verification_status="VERIFIED",
        req_ref="M2, Q06",
        source_ref="docs/FINANCIAL_METHODOLOGY.md",
    ),
    VerifiedQuestion(
        qid="LIB-DQ-04",
        question="What are the reconciliation checks?",
        category="Data Quality",
        expected_intent="numerical",
        expected_tool="TOOL_DATA_QUALITY",
        expected_substring="340,249",
        verification_status="VERIFIED",
        req_ref="M1",
        source_ref="outputs/cleaning_reconciliation.json",
    ),
    # --- Management Decisions ---
    VerifiedQuestion(
        qid="LIB-MD-01",
        question="What is the primary management recommendation?",
        category="Management Decisions",
        expected_intent="numerical",
        expected_tool="TOOL_RECOMMENDATIONS",
        expected_substring="RESTRUCTURE",
        verification_status="VERIFIED",
        req_ref="M6",
        source_ref="outputs/strategic_recommendations.json",
        featured=True,
    ),
    VerifiedQuestion(
        qid="LIB-MD-02",
        question="Explain the primary suggestion",
        category="Management Decisions",
        expected_intent="numerical",
        expected_tool="TOOL_RECOMMENDATIONS",
        expected_substring="RESTRUCTURE",
        verification_status="VERIFIED",
        req_ref="M6",
        source_ref="outputs/strategic_recommendations.json",
    ),
    VerifiedQuestion(
        qid="LIB-MD-03",
        question="Should Zippto continue night delivery?",
        category="Management Decisions",
        expected_intent="numerical",
        expected_tool="TOOL_RECOMMENDATIONS",
        expected_substring="Restructure",
        verification_status="VERIFIED",
        req_ref="M6",
        source_ref="outputs/strategic_recommendations.json",
    ),
    VerifiedQuestion(
        qid="LIB-MD-04",
        question="Can we shutdown the night store",
        category="Management Decisions",
        expected_intent="numerical",
        expected_tool="TOOL_RECOMMENDATIONS",
        expected_substring="Restructure",
        verification_status="VERIFIED",
        req_ref="M6",
        source_ref="outputs/strategic_recommendations.json",
    ),
    # --- Financial What-If Questions (Hypothetical estimates only) ---
    VerifiedQuestion(
        qid="LIB-WI-01",
        question="What if the delivery fee increases by ₹10?",
        category="Financial What-If Questions",
        expected_intent="scenario",
        expected_tool="TOOL_SCENARIO_SIM",
        expected_substring="Hypothetical scenario",
        verification_status="VERIFIED",
        req_ref="M2 (hypothetical)",
        source_ref="src/decision_engine/simulator.py",
    ),
    VerifiedQuestion(
        qid="LIB-WI-02",
        question="What if night orders increase by 20%?",
        category="Financial What-If Questions",
        expected_intent="scenario",
        expected_tool="TOOL_SCENARIO_SIM",
        expected_substring="Hypothetical scenario",
        verification_status="VERIFIED",
        req_ref="M2 (hypothetical)",
        source_ref="src/decision_engine/simulator.py",
    ),
    VerifiedQuestion(
        qid="LIB-WI-03",
        question="What if rider costs decrease by 5%?",
        category="Financial What-If Questions",
        expected_intent="scenario",
        expected_tool="TOOL_SCENARIO_SIM",
        expected_substring="Hypothetical scenario",
        verification_status="VERIFIED",
        req_ref="M2 (hypothetical)",
        source_ref="src/decision_engine/simulator.py",
    ),
)

VERIFIED_QUESTIONS: tuple[VerifiedQuestion, ...] = _load_official_questions() + _CURATED_QUESTIONS

CATEGORY_ORDER: tuple[str, ...] = (
    "Official Business Questions (Q01–Q12)",
    "Financial Performance",
    "City & Store Performance",
    "Free Delivery Experiment",
    "Customer Behaviour",
    "Operational Performance",
    "Forecasting",
    "Data Quality",
    "Management Decisions",
    "Financial What-If Questions",
)


def get_featured_questions() -> list[VerifiedQuestion]:
    return [q for q in VERIFIED_QUESTIONS if q.featured]


def get_grouped_questions() -> dict[str, list[VerifiedQuestion]]:
    grouped: dict[str, list[VerifiedQuestion]] = {}
    for cat in CATEGORY_ORDER:
        items = [q for q in VERIFIED_QUESTIONS if q.category == cat]
        if items:
            grouped[cat] = items
    return grouped


def suggest_related_questions(user_query: str, limit: int = 3) -> list[str]:
    """Select up to `limit` verified questions most lexically relevant to an unsupported query."""
    tokens = {t for t in re.findall(r"[a-z0-9]+", (user_query or "").lower()) if len(t) >= 3}
    scored: list[tuple[int, int, str]] = []
    for idx, vq in enumerate(VERIFIED_QUESTIONS):
        q_tokens = set(re.findall(r"[a-z0-9]+", f"{vq.question} {vq.category}".lower()))
        overlap = len(tokens & q_tokens)
        if overlap > 0:
            scored.append((overlap, -idx, vq.question))
    if scored:
        scored.sort(reverse=True)
        seen: list[str] = []
        for _, _, q_txt in scored:
            if q_txt not in seen:
                seen.append(q_txt)
            if len(seen) >= limit:
                return seen
    return [vq.question for vq in get_featured_questions()[:limit]]
