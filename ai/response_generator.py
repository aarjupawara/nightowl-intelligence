"""Unified grounded response orchestrator for Ask NightOwl (Task J)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from ai.fallback import format_tool_summary
from ai.intent_router import route_question
from ai.provider_adapter import explain_with_optional_llm, is_llm_active
from ai.query_executor import DATA_VERSION, execute_tool
from ai.retrieval import BM25Retriever
from ai.security import inspect_user_query, scrub_sensitive_output
from ai.session_context import SessionContext


@dataclass
class CopilotResponse:
    question: str
    intent: str
    execution_status: str  # "ok" | "blocked" | "unsupported" | "clarification" | "error"
    answer_summary: str
    numerical_results: dict[str, Any] = field(default_factory=dict)
    rows: list[dict[str, Any]] | Any = field(default_factory=list)
    units: str = ""
    filters: dict[str, Any] = field(default_factory=dict)
    population: str = ""
    time_window: str = ""
    data_version: str = DATA_VERSION
    tool_id: str | None = None
    execution_mode: str = "public_aggregate"
    response_engine: str = "deterministic_fallback_no_api_key"
    evidence_references: list[str] = field(default_factory=list)
    calculation_methodology: str = ""
    sql_ref: str | None = None
    chart_spec: dict[str, Any] | None = None
    limitations: str = ""
    suggested_follow_ups: list[str] = field(default_factory=list)
    inherited_context: list[str] = field(default_factory=list)
    latency_ms: float = 0.0


class NightOwlCopilot:
    """Grounded hybrid analytical assistant (approved tools + BM25 + optional LLM)."""

    def __init__(self, mode: str = "public", retriever: BM25Retriever | None = None) -> None:
        self.mode = mode
        self.retriever = retriever or BM25Retriever()

    def answer(self, question: str, ctx: SessionContext | None = None, allow_llm: bool = True) -> CopilotResponse:
        t0 = time.perf_counter()

        def _done(resp: CopilotResponse) -> CopilotResponse:
            resp.answer_summary = scrub_sensitive_output(resp.answer_summary)
            resp.latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return resp

        # 1. Security guardrail (NEVER rely on LLM prompt alone)
        verdict = inspect_user_query(question)
        if not verdict.allowed:
            return _done(
                CopilotResponse(
                    question=str(question)[:200],
                    intent="security_blocked",
                    execution_status="blocked",
                    answer_summary=verdict.message,
                    limitations=f"Guardrail code: {verdict.reason_code}. No query or file read was executed.",
                    suggested_follow_ups=[
                        "What is the night contribution per order?",
                        "How many duplicate order rows were removed?",
                        "What is the free-delivery frequency lift?",
                    ],
                )
            )

        q = verdict.sanitized_text

        # 2. Deterministic intent routing
        decision = route_question(q, ctx=ctx)

        # 3. Ambiguous / clarification needed
        if decision.route == "ambiguous":
            return _done(
                CopilotResponse(
                    question=q,
                    intent="ambiguous",
                    execution_status="clarification",
                    answer_summary=decision.clarification,
                    suggested_follow_ups=[
                        "What is the night contribution per order?",
                        "Which city has the worst night margin?",
                        "What happens if night orders increase by 20%?",
                    ],
                )
            )

        # 4. Explicitly unsupported questions (optionally enriched with BM25 limitation citations)
        if decision.route == "unsupported":
            refs: list[str] = []
            if decision.use_retrieval:
                hits = self.retriever.search(q, top_k=2)
                refs = [f"{h.doc_path} § {h.section_heading} (score={h.score})" for h in hits]
            return _done(
                CopilotResponse(
                    question=q,
                    intent="unsupported",
                    execution_status="unsupported",
                    answer_summary=f"**Unsupported / Cannot Verify:** {decision.reason}",
                    evidence_references=refs or ["docs/LIMITATIONS.md"],
                    limitations="Ask NightOwl abstains rather than guessing or extrapolating beyond verified data.",
                    suggested_follow_ups=[
                        "What are the observed cancellation rates by city?",
                        "What is the observed rider workload summary?",
                        "Show the 28-day delivered night-order forecast.",
                    ],
                )
            )

        # 5. Execute approved analytical tool (Routes 1 & 3, and hybrid knowledge+tool)
        if decision.tool_id:
            exec_res = execute_tool(decision.tool_id, decision.params, mode=self.mode)
            if not exec_res.get("ok"):
                return _done(
                    CopilotResponse(
                        question=q,
                        intent=decision.route,
                        execution_status="error",
                        answer_summary=f"**Validation / Scope Rejection:** {exec_res.get('error', 'Invalid request')}",
                        tool_id=decision.tool_id,
                        execution_mode=exec_res.get("execution_mode", self.mode),
                        limitations="No filter was silently dropped. Please adjust parameters to a supported scope.",
                    )
                )

            summary = format_tool_summary(decision.tool_id, exec_res)
            refs = [exec_res["evidence_ref"]]
            if decision.use_retrieval:
                for h in self.retriever.search(q, top_k=2):
                    refs.append(f"{h.doc_path} § {h.section_heading}")

            engine = "deterministic_fallback_no_api_key"
            if allow_llm and is_llm_active():
                llm_txt, llm_status = explain_with_optional_llm(q, summary)
                engine = llm_status
                if llm_txt:
                    # Keep authoritative summary first so an LLM can NEVER alter tool numbers!
                    summary = f"{summary}\n\n*Explanation ({llm_status}):* {llm_txt}"

            if ctx is not None:
                city_ctx = exec_res["filters"].get("city") or exec_res["filters"].get("baseline_scope")
                if decision.tool_id == "TOOL_OFFICIAL_ANSWERS" and exec_res["filters"].get("question_id") == "Q07":
                    city_ctx = "Hyderabad"
                if decision.tool_id == "TOOL_RECOMMENDATIONS" and not exec_res["filters"].get("city"):
                    city_ctx = None
                if city_ctx == "COMPANY":
                    city_ctx = None
                ctx.record_turn(q, decision.tool_id, city_ctx, exec_res["filters"].get("day_night"))

            f_ups = _suggest_follow_ups(decision.tool_id, exec_res["filters"])
            return _done(
                CopilotResponse(
                    question=q,
                    intent=decision.route,
                    execution_status="ok",
                    answer_summary=summary,
                    numerical_results=exec_res.get("summary_metrics", {}),
                    rows=exec_res.get("rows", []),
                    units=exec_res.get("units", ""),
                    filters=exec_res.get("filters", {}),
                    population=exec_res.get("metric_contract", ""),
                    time_window=exec_res.get("time_scope", ""),
                    tool_id=decision.tool_id,
                    execution_mode=exec_res.get("execution_mode", "public_aggregate"),
                    response_engine=engine,
                    evidence_references=refs,
                    calculation_methodology=exec_res.get("metric_contract", ""),
                    sql_ref=exec_res.get("sql_ref"),
                    chart_spec=exec_res.get("chart_spec"),
                    limitations=exec_res.get("limitations", ""),
                    suggested_follow_ups=f_ups,
                    inherited_context=decision.inherited_context,
                )
            )

        # 6. Pure Knowledge & Methodology Retrieval (Route 2 — BM25 with strict relevance validation!)
        is_fallback = decision.reason.startswith("No deterministic tool matched")
        allowed_docs: tuple[str, ...] | None = None
        q_low = q.lower()
        if "operational" in q_low and "limitation" in q_low:
            allowed_docs = ("docs/LIMITATIONS.md",)
        elif is_fallback and not any(k in q_low for k in ("judgment", "mistake", "wrong", "audit", "aj-", "catch", "caught")):
            allowed_docs = (
                "docs/FINANCIAL_METHODOLOGY.md",
                "docs/EXPERIMENT_METHODOLOGY.md",
                "docs/FORECASTING_METHODOLOGY.md",
                "docs/STRATEGIC_RECOMMENDATIONS.md",
                "docs/BUSINESS_ANSWERS.md",
                "docs/DATA_CLEANING_METHODOLOGY.md",
                "docs/EXPERIMENT_RESULTS.md",
                "docs/LIMITATIONS.md",
            )
        hits = self.retriever.search(q, top_k=3, allowed_docs=allowed_docs)
        # Answer relevance validation: require a higher bar for unmatched fallbacks so unrelated docs are not dumped
        min_accept = 5.5 if is_fallback else 1.2
        if not hits or hits[0].score < min_accept:
            return _done(
                CopilotResponse(
                    question=q,
                    intent="unsupported",
                    execution_status="unsupported",
                    answer_summary=(
                        "I couldn't find a reliable, directly relevant answer in the verified NightOwl tools or documentation for that question. "
                        "Try asking about unit economics, city profitability, the primary recommendation, store closures, experiment lift, forecasts, or methodology."
                    ),
                    limitations="Abstained after relevance check instead of returning an unrelated documentation excerpt.",
                    suggested_follow_ups=[
                        "Explain the primary suggestion.",
                        "Can we shut down the night stores?",
                        "What is the night contribution per order?",
                    ],
                )
            )

        top = hits[0]
        summary = f"**{top.section_heading}** (*{top.doc_path}*):\n\n{top.content}"
        refs = [f"{h.doc_path} § {h.section_heading} (chunk={h.chunk_id}, BM25={h.score})" for h in hits]
        return _done(
            CopilotResponse(
                question=q,
                intent="knowledge",
                execution_status="ok",
                answer_summary=summary,
                units="documentation_excerpt",
                time_window="Verified project docs",
                tool_id="BM25_RETRIEVAL",
                execution_mode=self.mode,
                response_engine=f"deterministic_{self.retriever.backend_name}",
                evidence_references=refs,
                calculation_methodology=f"Retrieved via {self.retriever.backend_name} with domain alias expansion.",
                limitations="BM25 is lexical retrieval (NOT dense vector embedding search). Verify exact numbers via analytical tools.",
                suggested_follow_ups=[
                    "What is the night contribution per order?",
                    "Show the free-delivery economic effect.",
                    "Why are empty store-nights included?",
                ],
            )
        )


def _suggest_follow_ups(tool_id: str, filters: dict[str, Any]) -> list[str]:
    if tool_id == "TOOL_CITY_PROFITABILITY":
        c = filters.get("city")
        alt = "Bengaluru" if c == "Hyderabad" else "Hyderabad"
        return [f"Compare it with {alt}.", "What if order volume increases by 20%?", "How many orders are required for break-even?"]
    if tool_id in {"TOOL_EXPERIMENT_FREQ", "TOOL_EXPERIMENT_ECON"}:
        return ["Show weekly treatment effects.", "Is the total contribution effect significant after Holm adjustment?", "What are the strategic recommendations?"]
    if tool_id == "TOOL_FORECAST_SUMMARY":
        return ["Compare forecast model backtest performance.", "What if the average delivery fee increases by INR 10?", "Show strategic recommendations."]
    return [
        "Which city has the worst night margin?",
        "What is the 28-day night-order forecast?",
        "What happens if night orders increase by 20%?",
    ]
