"""Deterministic intent router for Ask NightOwl across 4 primary routes (Task D)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ai.parameter_validator import CITY_ALIASES, KNOWN_UNSUPPORTED_CITIES
from ai.query_normalizer import normalize_query
from ai.session_context import SessionContext


@dataclass
class RouteDecision:
    route: str  # "numerical" | "knowledge" | "scenario" | "unsupported" | "ambiguous"
    tool_id: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    use_retrieval: bool = False
    reason: str = ""
    clarification: str = ""
    inherited_context: list[str] = field(default_factory=list)


def _extract_cities(low: str) -> list[str]:
    found: list[str] = []
    # Match longer aliases first to avoid double matches
    for alias in sorted(CITY_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", low):
            canon = CITY_ALIASES[alias]
            if canon not in found:
                found.append(canon)
    return found


def _extract_unsupported_city(low: str) -> str | None:
    for c in KNOWN_UNSUPPORTED_CITIES:
        if re.search(rf"\b{re.escape(c)}\b", low):
            return c.title()
    return None


def _extract_day_night(low: str) -> str | None:
    has_night = bool(re.search(r"\b(night|late[\s-]night|midnight|00:00|04:00|overnight)\b", low))
    has_day = bool(re.search(r"\b(day|daytime|morning|afternoon|evening)\b", low))
    if has_night and has_day:
        return "Both"
    if has_night:
        return "Night"
    if has_day:
        return "Day"
    return None


def _extract_week(low: str) -> int | None:
    m = re.search(r"\b(?:week|w)\s*(\d{1,2})\b", low)
    if m:
        return int(m.group(1))
    return None


def _extract_group(low: str) -> str | None:
    if re.search(r"\b(free[\s_-]delivery|treatment\s+group|treatment\s+arm)\b", low):
        return "free_delivery"
    if re.search(r"\b(control\s+group|control\s+arm)\b", low):
        return "control"
    return None


def _extract_pct(low: str, keywords: str) -> float | None:
    m = re.search(rf"(?:{keywords}).{{0,30}}?([+\-]?\d+(?:\.\d+)?)\s*%", low)
    if m:
        return float(m.group(1))
    m2 = re.search(r"([+\-]?\d+(?:\.\d+)?)\s*%\s*(?:more|increase|higher|rise|lift|growth|up)", low)
    if m2 and re.search(rf"\b(?:{keywords})\b", low):
        return float(m2.group(1))
    m3 = re.search(r"(?:decrease|drop|fall|lower|reduce|cut).{0,25}?(\d+(?:\.\d+)?)\s*%", low)
    if m3 and re.search(rf"\b(?:{keywords})\b", low):
        return -float(m3.group(1))
    return None


def _extract_inr_delta(low: str, keywords: str) -> float | None:
    m = re.search(rf"(?:{keywords}).{{0,35}}?(increase|increases|raise|rise|higher|up|\+|decrease|decreases|drop|fall|lower|reduce|cut|\-).{{0,15}}?(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)", low)
    if m:
        sign = -1.0 if m.group(1) in {"decrease", "decreases", "drop", "fall", "lower", "reduce", "cut", "-"} else 1.0
        return sign * float(m.group(2))
    return None


def route_question(text: str, ctx: SessionContext | None = None) -> RouteDecision:
    """Route normalized user text to an approved tool, BM25 knowledge retrieval, or abstention."""
    low = normalize_query(text)
    cities = _extract_cities(low)
    bad_city = _extract_unsupported_city(low)
    dn = _extract_day_night(low)
    wk = _extract_week(low)
    grp = _extract_group(low)
    inherited: list[str] = []

    # 1. Explicit unsupported / unanswerable / causal-overclaim checks
    if bad_city:
        return RouteDecision(
            route="unsupported",
            reason=f"'{bad_city}' is not in the Zippto dataset. Supported cities are Bengaluru, Mumbai, Gurugram, and Hyderabad.",
        )

    if re.search(r"\b(ceo|cfo|founder|executive)'?s?\s+(opinion|thought|feeling|favorite)\b", low):
        return RouteDecision(
            route="unsupported",
            reason="Ask NightOwl only answers from verified dataset evidence and project documentation — it cannot speculate on personal opinions.",
        )

    if re.search(r"\b(exact\s+reason|why\s+was\s+(?:a|this|that|order)|caused\s+a\s+specific).{0,35}(cancel|cancelled|cancellation)\b", low):
        return RouteDecision(
            route="unsupported",
            use_retrieval=True,
            reason="Cancellation reasons, initiators (customer/store/rider), stockouts, and payment failures are NOT in the source dataset. Only observed attempt cancellation rates are supported.",
        )

    if re.search(r"\b(how\s+many\s+riders?.{0,25}(actually\s+)?(available|idle|online|free|waiting))\b", low):
        return RouteDecision(
            route="unsupported",
            use_retrieval=True,
            reason="Live rider availability, shift schedules, and idle counts are NOT in the source dataset. Only observed delivered orders per active rider can be reported.",
        )

    if re.search(r"\b(next\s+year|next\s+twelve\s+months|next\s+12\s+months|12[\s-]month\s+forecast|365\s+days)\b", low):
        return RouteDecision(
            route="unsupported",
            use_retrieval=True,
            reason="A 12-month forecast is unsupported: only 56 days (8 weeks) of post-launch history exist. The validated forecast horizon is 28 days (2026-11-23..2026-12-20).",
        )

    if re.search(r"\b(prove|definitively\s+prove).{0,40}(permanent|habit|long[\s-]term)\b", low):
        return RouteDecision(
            route="unsupported",
            use_retrieval=True,
            reason="The 8-week experiment cannot prove permanent habit formation. In fact, the weekly night-order lift decayed from +36.57% (W9) to -0.03% (W16), consistent with novelty decay (mechanism not proven).",
        )

    if re.search(r"\b(break[\s-]even).{0,35}(negative\s+variable\s+contribution|vc\s*[<≤]\s*0)\b", low):
        return RouteDecision(
            route="knowledge",
            tool_id="TOOL_BREAK_EVEN",
            use_retrieval=True,
            reason="With negative variable contribution per order and positive fixed cost, NO finite order volume can achieve break-even — additional volume deepens the loss. Unit margin (AOV, fee, discount, or rider cost) must turn positive first.",
        )

    if re.search(r"\b(close|shut\s+down|disable|remove)\s+(all|every)\s+stores?\b", low) and re.search(r"\b(keep|retain|all|100%)\b.{0,20}\b(orders?|volume|demand)\b", low):
        return RouteDecision(
            route="scenario",
            tool_id="TOOL_SCENARIO_SIM",
            params={"store_count": 0, "volume_change_pct": 0.0},
            reason="Contradictory store-closure scenario sent to strict validator.",
        )

    # 2. Explicit Official Question IDs (Q01–Q12)
    mq = re.search(r"\bq(0?[1-9]|1[0-2])\b", low)
    if mq:
        qid = f"Q{int(mq.group(1)):02d}"
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": qid}, reason=f"Matched official question {qid}.")

    # 3. Direct Q01–Q12 natural-language official matches (generalizable word families!)
    if re.search(r"\b(how\s+many\s+duplicates?|duplicates?\s+(?:orders?\s+)?(?:were\s+)?removed|duplicate\s+order\s+rows)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q10"}, reason="Matched Q10 duplicate count.")
    if re.search(r"\b(utc\s+rows|stamped\s+in\s+utc|timestamps?\s+(stamped\s+)?in\s+utc)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q11"}, reason="Matched Q11 UTC timestamp count.")
    if re.search(r"\b(worst|most\s+negative|lowest|loses?\s+(?:the\s+)?most)\b.{0,35}\b(city|margin|contribution|money|delivery)\b", low) and not re.search(r"\bwhy\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q07"}, reason="Matched Q07 worst night city.")
    if (
        re.search(r"\b(total\s+delivered\s+orders?|all\s+16\s+weeks|clean(?:ed)?\s+orders?.{0,25}delivered)\b", low)
        and "post" not in low
        and not cities
    ):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q01"}, reason="Matched Q01 clean delivered orders.")
    if re.search(r"\b(net\s+gmv.{0,20}by\s+city|rank.{0,20}cities.{0,20}gmv)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q02"}, reason="Matched Q02 city net GMV ranking.")
    if re.search(r"\b(share\s+of\s+orders.{0,40}\bnight\b|night\s+order\s+share)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q03"}, reason="Matched Q03 night order share.")
    if re.search(r"\bon[\s-]time\s+%\s+delivered\s+promised\s+mins?\s+for\s+night\s+and\s+day\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q05"}, reason="Matched Q05 official night/day on-time %.")
    if re.search(r"\brefund\s+rate\s+refunded\s+gmv\s+as\s+%\s+of\s+gmv\s+for\s+night\s+and\s+day\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q09"}, reason="Matched Q09 official night/day refund rate.")

    # 4. Specific Holm / Total Contribution & Statistical-vs-Economic & Methodology checks
    if re.search(r"\b(holm|multiplicity|adjusted)\b", low) and re.search(r"\b(total\s+contribution|spillover|var(?:iable)?\s+contrib)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_DAYTIME_SPILLOVER", use_retrieval=True, reason="Matched Holm-adjusted total contribution query.")
    if re.search(r"\b(what\s+does|explain|what\s+is)\b", low) and re.search(r"\b(holm|multiplicity)\b", low):
        return RouteDecision(route="knowledge", use_retrieval=True, reason="Matched Holm adjustment methodology explanation.")
    if re.search(r"\bstatistical\s+significance\b", low) and re.search(r"\beconomic\s+significance\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_EXPERIMENT_ECON", use_retrieval=True, reason="Matched statistical vs economic significance.")

    # 5. Knowledge & Methodology Route (genuine definition/methodology questions BEFORE strategy/simulation!)
    if re.search(r"\b(explain\s+.+\s+(?:vs|versus)|how\s+does\s+.+\s+differ\s+from|difference\s+between\s+(?!gross|net))\b", low) and not re.search(r"\b(retention|cohort)\b", low):
        return RouteDecision(route="knowledge", use_retrieval=True, reason="Matched conceptual comparison question.")
    if re.search(r"\b(what\s+is\s+(a\s+)?(contribution\s+margin|confidence\s+interval|itt|intention[\s-]to[\s-]treat|srm|wape|bm25|sutva)|how\s+was\s+(contribution|margin)\s+calculated|why\s+did\s+we\s+(use|include|choose)|(?:why\s+are|how\s+were)\s+(?:empty|zero[\s-]order)\s+store[\s-]nights|why\s+can\s+we\s+not\s+infer|how\s+did\s+we\s+clean|methodology)\b", low):
        return RouteDecision(route="knowledge", use_retrieval=True, reason="Matched knowledge/methodology question.")

    # 5b. Business Strategy, Primary Recommendation & Store Closure Intent (high priority over generic BM25!)
    # Follow-up "Why?" after a city margin / Q07 answer
    if re.fullmatch(r"why|why\s+is\s+that|why\s+so", low) and ctx and ctx.last_city:
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_CITY_PROFITABILITY",
            params={"city": ctx.last_city, "day_night": ctx.last_day_night or "Night"},
            inherited_context=[f"city={ctx.last_city}", f"time_window={ctx.last_day_night or 'Night'}"],
            reason="Matched follow-up 'Why?' using active city context.",
        )

    # Quantitative store-closure count scenario ("What if we close two stores?")
    if re.search(r"\b(what\s+(?:happens\s+)?if|simulate)\b", low) and re.search(r"\b(close|shut\s*down|remove|disable)\b", low) and re.search(r"\bstores?\b", low):
        city = cities[0] if cities else (ctx.last_city if ctx and ctx.last_city else "Hyderabad")
        if cities or not (ctx and ctx.last_city):
            inh: list[str] = []
        else:
            inh = [f"city={city}"]
        m_cnt = re.search(r"\b(one|two|three|four|1|2|3|4)\s+(?:night[\s-]enabled\s+|night\s+)?stores?\b", low)
        word_to_int = {"one": 1, "two": 2, "three": 3, "four": 4}
        n_close = word_to_int.get(m_cnt.group(1), int(m_cnt.group(1)) if m_cnt and m_cnt.group(1).isdigit() else 1) if m_cnt else 1
        return RouteDecision(
            route="scenario",
            tool_id="TOOL_STORE_NETWORK",
            params={"city": city, "stores_closed": n_close},
            inherited_context=inh,
            reason=f"Matched store-network closure scenario ({n_close} store(s), {city}).",
        )

    # Explicit "shut it down / close it" follow-up using session context
    if re.search(r"\b(shut\s+it\s+down|close\s+it|discontinue\s+it|stop\s+it|end\s+it)\b", low):
        if ctx and ctx.last_city:
            return RouteDecision(
                route="numerical",
                tool_id="TOOL_RECOMMENDATIONS",
                params={"metric": "closure", "city": ctx.last_city},
                inherited_context=[f"city={ctx.last_city}"],
                reason="Matched follow-up closure question using active city context.",
            )
        return RouteDecision(
            route="ambiguous",
            clarification="Which city or service are you referring to? For example: 'Should we close Hyderabad night operations?' or 'Can we shut down the night stores?'",
        )

    # Primary management recommendation / executive strategy
    if re.search(
        r"\b("
        r"(primary|main|final|overall|top|key|core|cfo|ceo|executive|management)\s+(suggestion|recommendation|advice|decision|takeaway|strategy|action)|"
        r"what\s+should\s+(management|we|zippto|the\s+ceo|the\s+cfo|leadership)\s+(do|decide|recommend)|"
        r"why\s+are\s+we\s+(recommending\s+)?restructur\w*|"
        r"should\s+(?:we|zippto)\s+expand(?:\s+night\s+delivery)?|"
        r"should\s+we\s+expand\s+based\s+on\s+the\s+forecast|"
        r"recommendations?|strategic\s+action|pilot\s+plan"
        r")\b",
        low,
    ) and "forecast" not in low:
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_RECOMMENDATIONS",
            params={"metric": "primary"},
            reason="Matched primary management recommendation / strategy intent.",
        )

    # Store closure / discontinuation / network restructuring intent
    if re.search(
        r"\b("
        r"shut\s*down|discontinue|stop\s+operations|end\s+night\s+delivery|terminate\s+night|"
        r"should\s+(?:we|zippto)\s+(?:continue|keep|close|stop|end|drop)\s+(?:night|midnight|overnight|\w+\s+night)|"
        r"can\s+we\s+(?:close|reduce|cut|shut)|"
        r"which\s+(?:night[\s-]enabled\s+|night\s+)?stores?\s+should\s+(?:we|be)\s+(?:close|closed|review|reviewed)|"
        r"reduce\s+(?:the\s+)?(?:number\s+of\s+)?night[\s-]enabled\s+store"
        r")\b",
        low,
    ):
        params_c: dict[str, Any] = {"metric": "closure"}
        if cities:
            params_c["city"] = cities[0]
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_RECOMMENDATIONS",
            params=params_c,
            reason="Matched store closure / network restructuring intent.",
        )

    # Which city to retain / closest to break-even
    if re.search(r"\b(which\s+city\s+(?:should\s+we\s+retain|is\s+closest\s+to\s+break[\s-]even|is\s+nearest\s+to\s+break[\s-]even))\b", low):
        return RouteDecision(
            route="scenario",
            tool_id="TOOL_BREAK_EVEN",
            reason="Matched city retention / break-even comparison intent.",
        )

    # Financial profitability strategy ("Why is night delivery losing money?", "How can Night Owl become profitable?", "Why does increasing orders not guarantee profitability?")
    if re.search(
        r"\b("
        r"why\s+is\s+(?:night|midnight|overnight|night\s+owl)\s+(?:delivery\s+)?losing\s+money|"
        r"why\s+(?:are|is)\s+(?:we|night)\s+losing\s+money|"
        r"how\s+can\s+(?:night\s+owl|night\s+delivery|we)\s+(?:become|be|turn)\s+profitable|"
        r"how\s+(?:can|to)\s+improve\s+profitability|"
        r"why\s+does\s+increasing\s+orders?\s+not\s+guarantee\s+profitability"
        r")\b",
        low,
    ):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_UNIT_ECONOMICS_ND",
            params={"day_night": "Both", "metric": "why_losing"},
            reason="Matched night profitability / cost-bridge explanation intent.",
        )

    # Free-delivery promotion decision ("Should we continue free delivery?", "Is free delivery worth continuing?", "Should we remove free delivery?", "Is the promotion financially sustainable?")
    if re.search(
        r"\b("
        r"(?:should\s+we|is\s+it\s+worth)\s+(?:continue|continuing|keep|keeping|remove|removing|end|ending|stop|stopping)\s+(?:the\s+)?free[\s_-]delivery|"
        r"is\s+free[\s_-]delivery\s+worth\s+(?:continuing|it|keeping)|"
        r"is\s+(?:the\s+)?promotion\s+(?:financially\s+)?sustainable|"
        r"why\s+did\s+free[\s_-]delivery\s+increase\s+orders?\s+but\s+reduce\s+contribution"
        r")\b",
        low,
    ):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_EXPERIMENT_ECON",
            reason="Matched free-delivery business decision / sustainability intent.",
        )

    # Operational & customer decision intents
    if re.search(r"\b(why\s+is\s+day(?:time)?\s+delivery\s+faster|why\s+is\s+night(?:time)?\s+delivery\s+slower)\b", low):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_SLA_DELIVERY",
            params={"metric": "why_faster"},
            reason="Matched day vs night speed & SLA promise explanation.",
        )
    if re.search(r"\b(how\s+can\s+we\s+improve\s+(?:night\s+)?operations|improve\s+rider\s+allocation|which\s+city\s+has\s+operational\s+problems)\b", low):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_RECOMMENDATIONS",
            params={"metric": "ops"},
            reason="Matched operational improvement recommendation intent.",
        )
    if re.search(r"\b(do\s+customers?\s+return\s+after\s+delayed|return\s+after\s+delays?)\b", low):
        return RouteDecision(
            route="unsupported",
            reason=(
                "14-day post-event reorder rates are computed for **cancelled orders (72.12%, 2,701/3,745)** and "
                "**refunded orders (71.63%, 3,053/4,262)** — NOT specifically for delayed deliveries. "
                "Across delivery delay bands, refund rates are nearly flat (Night 0–5m late: 2.71–2.84%), and causal impact of delay on return is unmeasured."
            ),
        )
    if re.search(r"\b(are\s+night\s+customers?\s+loyal|how\s+can\s+we\s+improve\s+customer\s+retention)\b", low):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_CUSTOMER_REPEAT",
            reason="Matched customer loyalty / repeat-rate intent.",
        )
    if re.search(r"\b(main\s+operational\s+limitations|operational\s+limitations)\b", low):
        return RouteDecision(
            route="knowledge",
            use_retrieval=True,
            reason="Matched operational limitations documentation query.",
        )
    if re.search(r"\b(what\s+demand\s+should\s+management\s+expect|should\s+we\s+expand\s+based\s+on\s+the\s+forecast|will\s+night\s+delivery\s+become\s+profitable)\b", low):
        p_fc = {"series_name": cities[0]} if cities else {"series_name": "COMPANY"}
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_FORECAST_SUMMARY",
            params=p_fc,
            reason="Matched forecast planning / expansion decision intent.",
        )
    if re.search(r"\b(how\s+reliable\s+is\s+the\s+forecast|how\s+was\s+the\s+forecast\s+evaluated)\b", low):
        p_fm = {"series_name": cities[0]} if cities else {"series_name": "COMPANY"}
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_FORECAST_MODELS",
            params=p_fm,
            reason="Matched forecast reliability / backtest evaluation intent.",
        )

    # 6. Scenario & Decision Route (Route 3)
    if re.search(r"\b(break[\s-]even|orders?\s+(?:are\s+)?required\s+for\s+break[\s-]even)\b", low):
        params: dict[str, Any] = {}
        if cities:
            params["city"] = cities[0]
        return RouteDecision(route="scenario", tool_id="TOOL_BREAK_EVEN", params=params, reason="Matched break-even calculation.")

    if re.search(r"\b(disable|disabled|close|shut\s+down|consolidate)\b", low) and re.search(r"\bstore", low):
        city = cities[0] if cities else "Hyderabad"
        return RouteDecision(route="scenario", tool_id="TOOL_STORE_NETWORK", params={"city": city}, reason="Matched store-network closure scenario.")

    if re.search(r"\b(what\s+if|what\s+happens\s+if|simulate|scenario)\b", low):
        params = {}
        vol_pct = _extract_pct(low, r"orders?|volume|demand|night\s+orders?")
        if vol_pct is not None:
            params["volume_change_pct"] = vol_pct
        fee_d = _extract_inr_delta(low, r"delivery\s+fee|fee")
        if fee_d is not None:
            params["delivery_fee_change_inr"] = fee_d
        disc_d = _extract_inr_delta(low, r"discounts?|promo")
        if disc_d is not None:
            params["discount_change_inr"] = disc_d
        aov_d = _extract_inr_delta(low, r"aov|basket")
        if aov_d is not None:
            params["aov_change_inr"] = aov_d
        rider_d = _extract_inr_delta(low, r"rider\s+cost|rider")
        if rider_d is not None:
            params["rider_cost_change_inr"] = rider_d
        if cities:
            params["baseline_scope"] = cities[0]
        elif ctx and ctx.last_city:
            params["baseline_scope"] = ctx.last_city
            inherited.append(f"city={ctx.last_city}")
        if not any(k in params for k in ("volume_change_pct", "delivery_fee_change_inr", "discount_change_inr", "aov_change_inr", "rider_cost_change_inr")):
            return RouteDecision(
                route="ambiguous",
                clarification="Please specify a numerical lever to simulate (for example: '+20% orders', 'delivery fee increases by INR 10', 'discount decreases by INR 15', or 'AOV increases by INR 50').",
            )
        return RouteDecision(route="scenario", tool_id="TOOL_SCENARIO_SIM", params=params, inherited_context=inherited, reason="Matched parameterized scenario simulation.")

    # 7. Multi-turn comparison follow-up ("Compare it with Bengaluru")
    if re.search(r"\bcompare\s+(it|that|this)\s+with\b", low) and cities:
        other = cities[0]
        if ctx and ctx.last_city and ctx.last_city != other:
            return RouteDecision(
                route="numerical",
                tool_id="TOOL_CITY_PROFITABILITY",
                params={"compare_cities": [ctx.last_city, other], "day_night": dn or ctx.last_day_night or "Night"},
                inherited_context=[f"baseline_city={ctx.last_city}", f"time_window={dn or ctx.last_day_night or 'Night'}"],
                reason="Matched follow-up city comparison.",
            )
        return RouteDecision(route="numerical", tool_id="TOOL_CITY_PROFITABILITY", params={"city": other, "day_night": dn or "Night"}, reason="Matched city profitability.")

    # 8. Joint filtered cube (explicit week + city/group/band)
    if wk is not None and (cities or grp or dn):
        params = {"week_num": wk}
        if cities:
            params["city"] = cities[0]
        if dn:
            params["day_night"] = dn
        if grp:
            params["experiment_group"] = grp
        # Check if user asked for repeat rate specifically under unsupported combined filter
        if re.search(r"\b(repeat\s+rate|retention)\b", low):
            return RouteDecision(route="numerical", tool_id="TOOL_CUSTOMER_REPEAT", params=params, reason="Routed repeat-rate filter check.")
        return RouteDecision(route="numerical", tool_id="TOOL_FILTERED_CUBE", params=params, reason="Matched multi-dimensional aggregate cube query.")

    # 9. Numerical Analytical Route (Route 1)
    if re.search(r"\b(recommendation|should\s+we\s+do|strategic\s+action|pilot)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_RECOMMENDATIONS", reason="Matched strategic recommendations.")
    if re.search(r"\b(backtest|model\s+comparison|forecast\s+accuracy|wape|rmse|mae)\b", low):
        p = {"series_name": cities[0]} if cities else {"series_name": "COMPANY"}
        return RouteDecision(route="numerical", tool_id="TOOL_FORECAST_MODELS", params=p, reason="Matched forecast backtest performance.")
    if re.search(r"\b(retention|cohort|7[\s-]?day|14[\s-]?day|28[\s-]?day)\b", low) and "forecast" not in low:
        return RouteDecision(route="numerical", tool_id="TOOL_RETENTION_COHORTS", reason="Matched retention cohorts.")
    if re.search(r"\b(explain\s+.+\s+versus|how\s+does\s+.+\s+differ\s+from|difference\s+between)\b", low):
        return RouteDecision(route="knowledge", use_retrieval=True, reason="Matched conceptual comparison question.")
    if re.search(r"\b(forecast|predict|next\s+4\s+weeks?|next\s+four\s+weeks?|28[\s-]day|projected)\b", low):
        p = {"series_name": cities[0]} if cities else {"series_name": "COMPANY"}
        return RouteDecision(route="numerical", tool_id="TOOL_FORECAST_SUMMARY", params=p, reason="Matched 28-day delivered night-order forecast.")
    if re.search(r"\b(spillover|cannibaliz|daytime\s+behavio|shrink\s+daytime|daytime\s+orders?)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_DAYTIME_SPILLOVER", reason="Matched daytime spillover ITT analysis.")
    if re.search(r"\b(weekly\s+(treatment|lift|effect)|novelty|decay)\b", low):
        p = {"week_num": wk} if wk else {}
        return RouteDecision(route="numerical", tool_id="TOOL_EXPERIMENT_WEEKLY", params=p, reason="Matched weekly experiment effects.")
    if re.search(r"\b(srm|sample\s+ratio|balance|compliance|randomiz)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_EXPERIMENT_VALIDITY", reason="Matched experiment validity.")
    if re.search(r"\b(free[\s_-]delivery.{0,25}(economic|contribution|profit|loss|break[\s-]even)|economic\s+effect|experiment\s+roi)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_EXPERIMENT_ECON", reason="Matched experiment economic impact.")
    if re.search(r"\b(free[\s_-]delivery.{0,25}(lift|frequency|orders?)|experiment\s+result|q12)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_EXPERIMENT_FREQ", reason="Matched experiment frequency lift.")
    if re.search(r"\b(retention|cohort|7[\s-]?day|14[\s-]?day|28[\s-]?day)\b", low) and "forecast" not in low:
        return RouteDecision(route="numerical", tool_id="TOOL_RETENTION_COHORTS", reason="Matched retention cohorts.")
    if re.search(r"\b(repeat\s+rate|returning\s+customers?|q08)\b", low):
        p: dict[str, Any] = {}
        if cities: p["city"] = cities[0]
        if grp: p["experiment_group"] = grp
        if wk: p["week_num"] = wk
        return RouteDecision(route="numerical", tool_id="TOOL_CUSTOMER_REPEAT", params=p, reason="Matched customer repeat rate.")
    if re.search(r"\b(refund\s+rate|refunded\s+gmv|refunds?|q09)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        if dn: p["day_night"] = dn
        return RouteDecision(route="numerical", tool_id="TOOL_REFUND_RATES", params=p, reason="Matched refund rate query.")
    if re.search(r"\b(cancel(?:lation)?\s+rate|cancelled\s+orders?)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        if dn: p["day_night"] = dn
        return RouteDecision(route="numerical", tool_id="TOOL_CANCELLATION_RATES", params=p, reason="Matched cancellation rate query.")
    if re.search(r"\b(on[\s-]time|sla|delivery\s+(?:time|duration|speed)|median\s+delivery|q05)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        if dn: p["day_night"] = dn
        return RouteDecision(route="numerical", tool_id="TOOL_SLA_DELIVERY", params=p, reason="Matched SLA/delivery speed.")
    if re.search(r"\b(rider\s+workload|orders?\s+per\s+rider)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        if dn: p["day_night"] = dn
        return RouteDecision(route="numerical", tool_id="TOOL_RIDER_WORKLOAD", params=p, reason="Matched observed rider workload.")
    if re.search(r"\b(promo|promotion|night15)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_PROMOTION_ECONOMICS", params={"day_night": dn or "Both"}, reason="Matched promotion performance.")
    if re.search(r"\b(data\s+quality|reconciliation|cleaning\s+audit|quarantine|test\s+orders?)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_DATA_QUALITY", reason="Matched M1 data quality reconciliation.")
    if re.search(r"\b(store[\s-]level|which\s+(?:dark\s+)?stores?|profitable\s+stores?|stores?\s+.{0,15}(?:make\s+money|profitable)|sben01|shyd\d+|sgur\d+|smum\d+)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        ms = re.search(r"\b(s(?:ben|gur|hyd|mum)\d{2})\b", low)
        if ms: p["store_id"] = ms.group(1).upper()
        return RouteDecision(route="numerical", tool_id="TOOL_STORE_PROFITABILITY", params=p, reason="Matched store profitability.")
    if re.search(r"\b(hour|hourly|peak\s+night\s+hour)\b", low):
        p = {}
        if cities: p["city"] = cities[0]
        if dn: p["day_night"] = dn
        return RouteDecision(route="numerical", tool_id="TOOL_HOURLY_ECONOMICS", params=p, reason="Matched hourly economics.")
    if re.search(r"\b(aov|average\s+order\s+value|average\s+basket|q04)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_OFFICIAL_ANSWERS", params={"question_id": "Q04"}, reason="Matched AOV (Q04).")
    if re.search(r"\b(executive\s+(summary|overview|kpis?)|dashboard\s+summary)\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_EXECUTIVE_KPIS", reason="Matched executive KPI snapshot.")
    if re.search(r"\b(contribution\s+per\s+order|night\s+contribution|margin\s+per\s+order|q06)\b", low) and not cities:
        if dn == "Day":
            return RouteDecision(route="numerical", tool_id="TOOL_UNIT_ECONOMICS_ND", params={"day_night": "Day"}, reason="Matched day unit economics.")
        return RouteDecision(route="numerical", tool_id="TOOL_UNIT_ECONOMICS_ND", params={"day_night": dn or "Both"}, reason="Matched unit economics Night/Day.")
    if re.search(r"\bgross\s+gmv\b", low) and re.search(r"\bnet\s+gmv\b", low):
        return RouteDecision(route="numerical", tool_id="TOOL_UNIT_ECONOMICS_ND", params={"day_night": dn or "Both"}, reason="Matched gross vs net GMV comparison.")
    if cities and re.search(r"\b(profit|profitability|margin|contribution|loss|economics|gmv|orders?|perform(?:s|ed|ing|ance)?)\b", low):
        return RouteDecision(
            route="numerical",
            tool_id="TOOL_CITY_PROFITABILITY",
            params={"compare_cities": cities} if len(cities) >= 2 else {"city": cities[0], "day_night": dn or "Night"},
            reason="Matched city profitability.",
        )

    # 10. Ambiguous / fallback BM25 attempt
    if low in {"profit", "profitability", "orders", "revenue", "margin", "help", "data"} or len(low.split()) <= 2:
        return RouteDecision(
            route="ambiguous",
            clarification="Could you clarify which metric and scope you need? For example: 'night contribution per order', 'Hyderabad night profitability', 'Q12 experiment lift', or '28-day demand forecast'.",
        )

    return RouteDecision(route="knowledge", use_retrieval=True, reason="No deterministic tool matched; attempting BM25 documentation retrieval.")
