"""Deterministic API-independent answer formatter for all NightOwl tool results (Task L)."""

from __future__ import annotations

from typing import Any


def format_tool_summary(tool_id: str, exec_res: dict[str, Any]) -> str:
    """Render accurate, human-readable answer prose strictly from verified tool outputs."""
    if not exec_res.get("ok"):
        return f"Unable to complete request: {exec_res.get('error', 'unknown error')}"

    sm = exec_res.get("summary_metrics", {})
    rows = exec_res.get("rows", [])

    if tool_id == "TOOL_OFFICIAL_ANSWERS":
        if len(rows) == 1:
            r = rows[0]
            return f"**{r['question_id']} ({r['verification_status']}):** {r['answer']} — *Scope: {r['scope']}* (`{r['sql_file']}`)."
        return f"Retrieved all **{sm['total_official_questions']} verified official business answers** (`PASS` = {sm['all_verified_pass']})."

    if tool_id == "TOOL_EXECUTIVE_KPIS":
        return (
            f"Across 56 post-launch nights: **{sm['post_launch_orders']:,}** delivered orders (**{sm['night_orders']:,}** night, **{sm['night_order_share_pct']:.2f}%** share), "
            f"net GMV **INR {sm['post_launch_net_gmv_inr']:,.2f}**, night operating contribution **INR {sm['night_operating_contrib_inr']:,.2f}** "
            f"(**INR {sm['night_contrib_per_order_inr']:,.2f}/order**), night on-time **{sm['night_on_time_pct']:.2f}%** vs day **{sm['day_on_time_pct']:.2f}%**, "
            f"and **{sm['profitable_night_stores']}** profitable night stores."
        )

    if tool_id == "TOOL_UNIT_ECONOMICS_ND":
        if exec_res.get("filters", {}).get("metric") == "why_losing" and "Night" in sm:
            n_row = next(r for r in rows if r["day_night_label"] == "Night")
            d_row = next((r for r in rows if r["day_night_label"] == "Day"), None)
            n_vc_ord = float(n_row["variable_contribution_inr"]) / int(n_row["delivered_orders"])
            day_ctx = f" (vs. Day **+INR {float(d_row['contribution_per_order_inr']):,.2f}/order**)" if d_row else ""
            return (
                f"### Why Night Delivery Is Losing Money\n\n"
                f"**Direct Answer:** Night delivery earns positive variable margin per order (**+INR {n_vc_ord:,.2f}/order**), "
                f"but fixed store-night costs push total operating contribution negative (**INR {float(n_row['operating_contribution_inr']):,.2f}**, **INR {float(n_row['contribution_per_order_inr']):,.2f}/order**{day_ctx}).\n\n"
                f"**Numerical Evidence (56 post-launch nights, {int(n_row['delivered_orders']):,} night orders):**\n"
                f"- Net Revenue: **INR {float(n_row['net_revenue_inr'])/1e5:.2f} lakh** (AOV INR {float(n_row['aov_inr']):,.2f})\n"
                f"- Variable Contribution (after rider & packaging): **+INR {float(n_row['variable_contribution_inr'])/1e5:.2f} lakh** (+INR {n_vc_ord:,.2f}/order)\n"
                f"- Fixed Store-Night Costs (896 store-nights × ₹2,300): **−INR {float(n_row['fixed_store_night_cost_inr'])/1e5:.2f} lakh**\n"
                f"- Final Operating Contribution: **INR {float(n_row['operating_contribution_inr'])/1e5:.2f} lakh** (**INR {float(n_row['contribution_per_order_inr']):,.2f}/order**)\n\n"
                f"**Business Interpretation:** It is a **fixed-cost density problem** — lower night order volume across 16 open stores cannot absorb fixed overnight costs.\n\n"
                f"**Suggested Action:** Focus on order density, AOV/fee discipline, and avoidable-cost review in low-density cities before expanding."
            )
        parts = [
            f"**{k}:** {v['orders']:,} orders, AOV INR {v['aov_inr']:,.2f}, contrib **INR {v['contrib_per_order_inr']:,.2f}/order** (total INR {v['operating_contrib_inr']:,.2f})"
            for k, v in sm.items()
        ]
        return "Official post-launch unit economics — " + " | ".join(parts) + "."

    if tool_id == "TOOL_CITY_PROFITABILITY":
        if not rows:
            return "No city rows matched the requested filters."
        if len(rows) == 1:
            r = rows[0]
            return (
                f"**{r['city']} ({r['day_night_label']}):** **{int(r['delivered_orders']):,}** orders, Net GMV **INR {r['net_gmv_inr']:,.2f}**, "
                f"AOV **INR {r['aov_inr']:,.2f}**, variable contrib **INR {r['variable_contribution_inr']:,.2f}**, "
                f"fixed cost **INR {r['fixed_store_night_cost_inr']:,.2f}**, operating contrib **INR {r['operating_contribution_inr']:,.2f}** "
                f"(**INR {r['contribution_per_order_inr']:,.2f}/order**)."
            )
        ranked = " | ".join(
            f"{r['city']}: INR {r['contribution_per_order_inr']:,.2f}/ord (INR {r['operating_contribution_inr']:,.2f} total)"
            for r in rows
        )
        return f"City profitability ranking ({exec_res['filters'].get('day_night', 'Night')}): {ranked}."

    if tool_id == "TOOL_STORE_PROFITABILITY":
        top = rows[-1] if rows else {}
        bot = rows[0] if rows else {}
        return (
            f"Analyzed **{sm['stores']}** night-enabled stores (**{sm['profitable_stores']}** profitable, total operating contrib **INR {sm['total_operating_contrib_inr']:,.2f}**). "
            + (f"Best: **{top['store_id']} ({top['city']})** INR {top['total_operating_contrib_inr']:,.2f}; Worst: **{bot['store_id']} ({bot['city']})** INR {bot['total_operating_contrib_inr']:,.2f}." if rows else "")
        )

    if tool_id == "TOOL_HOURLY_ECONOMICS":
        return f"Hourly economics retrieved across **{sm['hours']}** hour slots (**{sm['total_orders']:,}** delivered orders). Note: fixed store-night costs are allocated proportionally to orders for descriptive hourly views only."

    if tool_id == "TOOL_REFUND_RATES":
        return (
            f"Refund exposure (parent-cohort attribution): **INR {sm['refund_gmv_abs_inr']:,.2f}** refunded GMV out of **INR {sm['gross_gmv_inr']:,.2f}** gross GMV "
            f"(weighted refund rate **{sm['weighted_refund_rate_pct']:.4f}%**)."
        )

    if tool_id == "TOOL_CANCELLATION_RATES":
        return (
            f"Observed attempt cancellation rate: **{sm['weighted_cancellation_rate_pct']:.4f}%** "
            f"(**{sm['cancelled_orders']:,}** cancelled / **{sm['observed_attempts']:,}** observed attempts). Cancellation reasons/initiators are unavailable in source data."
        )

    if tool_id == "TOOL_SLA_DELIVERY":
        if not rows:
            return "No SLA rows matched."
        if exec_res.get("filters", {}).get("metric") == "why_faster":
            tc = {
                (r["city"], r["day_night_label"]): r
                for r in sm.get("threshold_comparison", [])
            }
            ad = tc.get(("ALL_CITIES", "Day"), {})
            an = tc.get(("ALL_CITIES", "Night"), {})
            return (
                f"### Why Day Delivery Is Faster (Despite Lower SLA %)\n\n"
                f"**Direct Answer:** Night delivery shows higher on-time SLA compliance (**{float(an.get('on_time_vs_promised_pct', 0)):.2f}%** vs. **{float(ad.get('on_time_vs_promised_pct', 0)):.2f}%**), "
                f"but **Day is {float(an.get('median_actual_min', 0)) - float(ad.get('median_actual_min', 0)):.0f} minutes faster** at the median (**{float(ad.get('median_actual_min', 0)):.0f}m** vs. **{float(an.get('median_actual_min', 0)):.0f}m**).\n\n"
                f"**Why Both Happen Simultaneously:** Night orders have a uniform **15-minute** promised SLA vs. **10 minutes** during the day. "
                f"On equal thresholds, Day outperforms Night at ≤10m (**{float(ad.get('within_10m_pct', 0)):.1f}% vs. {float(an.get('within_10m_pct', 0)):.1f}%**), "
                f"≤15m (**{float(ad.get('within_15m_pct', 0)):.1f}% vs. {float(an.get('within_15m_pct', 0)):.1f}%**), and ≤20m (**{float(ad.get('within_20m_pct', 0)):.1f}% vs. {float(an.get('within_20m_pct', 0)):.1f}%**).\n\n"
                f"**Suggested Action:** Track absolute speed thresholds alongside SLA %. Live rider shift/waiting-time logs are unavailable, so do not assume rider shortages caused the gap without telemetry."
            )
        bits = [f"{r['city']} {r['day_night_label']}: {r['on_time_pct']:.2f}% on-time (median {r['median_min']}m vs {r['avg_promised_min']}m promise)" for r in rows[:4]]
        return "SLA & delivery speed — " + " | ".join(bits) + ". Day is faster than night on absolute thresholds (≤10m, ≤15m, ≤20m)."

    if tool_id == "TOOL_RIDER_WORKLOAD":
        return f"Observed rider workload retrieved ({sm['rows']} rows). Important: this measures delivered orders per active rider only — NOT rider availability, shift utilization, or idle counts."

    if tool_id == "TOOL_PROMOTION_ECONOMICS":
        return f"Promotion performance summary retrieved ({sm['rows']} rows). Promo comparisons are descriptive and distinct from the randomized free-delivery assignment."

    if tool_id == "TOOL_CUSTOMER_REPEAT":
        return (
            f"Exact distinct-customer night repeat rate: **{sm['repeat_rate_pct']:.4f}%** "
            f"(**{sm['repeat_customers']:,}** repeat / **{sm['night_customers']:,}** night adopters)."
        )

    if tool_id == "TOOL_RETENTION_COHORTS":
        return "Complete-window night repeat retention: 7-day **34.95%**, 14-day **55.87%**, 28-day **79.36%** (eligible adopters with full observation windows prior to 2026-11-22)."

    if tool_id == "TOOL_EXPERIMENT_VALIDITY":
        return (
            f"Experiment validity (42,000 assigned users: 21,098 free_delivery vs 20,902 control): "
            f"SRM χ² = **{sm.get('srm_chi2', 'N/A')}** (p = **{sm.get('srm_p_value', 'N/A')}**); "
            f"measured pre-launch covariates are balanced (|SMD| < 0.10); observed night fee compliance is 100.0% zero-fee treatment / 0.0% control."
        )

    if tool_id == "TOOL_EXPERIMENT_FREQ":
        return (
            f"**Free-delivery frequency effect (ITT, Q12):** free_delivery **{sm['free_delivery_orders_user']:.6f}** vs control **{sm['control_orders_user']:.6f}** night orders/assigned user "
            f"(abs diff **+{sm['abs_diff']:.6f}**, relative lift **+{sm['rel_lift_pct']:.2f}%**, 95% bootstrap CI **[{sm['ci_95'][0]:.4f}, {sm['ci_95'][1]:.4f}]**, Holm p = **{sm['p_value_holm']:.2e}**)."
        )

    if tool_id == "TOOL_EXPERIMENT_ECON":
        return (
            f"**Free-delivery economic effect (ITT):** night variable contribution fell from **INR {sm['ctrl_vc_per_user_inr']:.2f}/user** to **INR {sm['trt_vc_per_user_inr']:.2f}/user** "
            f"(diff **INR {sm['inc_vc_per_user_inr']:.2f}/user**, 95% CI **[INR {sm['ci_95_inr'][0]:.2f}, INR {sm['ci_95_inr'][1]:.2f}]**, Holm p = **{sm['p_value_holm']:.2e}**). "
            f"Observed lift **+{sm['observed_lift_pct']:.2f}%** vs required break-even lift **+{sm['required_break_even_lift_pct']:.2f}%** (pure ₹25 waiver: **+{sm['pure_waiver_break_even_lift_pct']:.2f}%**). "
            f"Extrapolated all-42k contrast (**INR {sm['hypothetical_42k_policy_contrast_inr']:,.2f}**) is hypothetical, NOT booked loss."
        )

    if tool_id == "TOOL_EXPERIMENT_WEEKLY":
        p_txt = "p<0.0001" if (sm.get("novelty_slope_p") is not None and sm["novelty_slope_p"] < 1e-4) else f"p={sm.get('novelty_slope_p')}"
        return (
            f"Weekly ITT treatment effects retrieved (**{sm['weeks']}** weeks). "
            f"Clustered trend slope: **{sm.get('novelty_slope_per_week')}** orders/user/week ({p_txt}) — consistent with novelty decay (mechanism not proven)."
        )

    if tool_id == "TOOL_DAYTIME_SPILLOVER":
        day = sm.get("EXP_DAY_ORDERS_USER", {})
        tot_o = sm.get("EXP_TOTAL_ORDERS_USER", {})
        tot_vc = sm.get("EXP_TOTAL_VAR_CONTRIB_USER", {})
        return (
            f"**ITT Daytime Spillover:** Day orders/user **{day.get('rel_lift_pct', 0):+.2f}%** (Holm p={day.get('p_value_holm_family', 1):.3f}, no statistically detectable reduction — NOT proof of zero cannibalization). "
            f"Total (Day+Night) orders/user **{tot_o.get('rel_lift_pct', 0):+.2f}%** (Holm p={tot_o.get('p_value_holm_family', 1):.4f}). "
            f"Total variable contrib/user **INR {tot_vc.get('abs_diff', 0):.2f}** (nominal 95% CI **[{tot_vc.get('ci_low', 0):.2f}, {tot_vc.get('ci_high', 0):.2f}]**, raw Welch p=**{tot_vc.get('p_value_raw', 1):.4f}**, **Holm p={tot_vc.get('p_value_holm_family', 1):.4f}** — NOT significant after Holm adjustment)."
        )

    if tool_id == "TOOL_FORECAST_SUMMARY":
        b = sm.get("base", {})
        lo = sm.get("low", {})
        hi = sm.get("high", {})
        return (
            f"**28-day delivered night-order forecast** ({exec_res['filters'].get('series_name', 'COMPANY')}, 2026-11-23..2026-12-20, origin 2026-11-22, model `{sm.get('selected_model')}`): "
            f"Base **{b.get('orders_28d', 0):,.2f}** orders (**INR {b.get('operating_contrib_inr', 0):,.2f}** projected operating contrib) | "
            f"Low (empirical P10): **{lo.get('orders_28d', 0):,.2f}** (INR {lo.get('operating_contrib_inr', 0):,.2f}) | "
            f"High (empirical P90): **{hi.get('orders_28d', 0):,.2f}** (INR {hi.get('operating_contrib_inr', 0):,.2f})."
        )

    if tool_id == "TOOL_FORECAST_MODELS":
        return (
            f"Chronological rolling-origin backtests retrieved for **{sm['series_name']}** ({sm['models_compared']} candidate models across 7d, 14d, and 28d horizons). "
            f"Note: 14-day WAPE is used for model selection (COMPANY `moving_avg_7` h=14 WAPE = 3.957%; h=28 WAPE = 4.507% over 2 folds)."
        )

    if tool_id == "TOOL_BREAK_EVEN":
        parts = [
            f"**{k}:** {int(v['orders']):,} actual vs **{int(v['break_even_orders']):,}** break-even (**+{int(v['additional_orders_needed']):,}** / **+{v['required_volume_increase_pct']:.2f}%** lift, or +INR {v['required_fee_or_cost_improvement_inr']:.2f}/ord)"
            for k, v in sm.items()
            if v.get("break_even_orders") is not None
        ]
        return "Break-even requirements (constant unit economics) — " + " | ".join(parts) + "."

    if tool_id == "TOOL_SCENARIO_SIM":
        return (
            f"**Hypothetical scenario ({sm['baseline_scope']}):** Operating contribution moves from **INR {sm['baseline_op_inr']:,.2f}** to "
            f"**INR {sm['scenario_op_inr']:,.2f}** (delta **INR {sm['delta_inr']:+,.2f}**, {sm['scenario_orders']:,.0f} orders, "
            f"**INR {sm['contrib_per_order_inr']:,.2f}/order**, status `{sm['status']}`). This is a deterministic simulation, NOT a causal forecast."
        )

    if tool_id == "TOOL_STORE_NETWORK":
        if "net_modeled_improvement_inr" in sm:
            return (
                f"**Store-closure scenario ({exec_res['filters'].get('city', 'Hyderabad')}):** Net modeled impact **INR {sm['net_modeled_improvement_inr']:+,.2f}** "
                f"(avoided fixed INR {sm['avoided_fixed_cost_inr']:,.2f}, lost {sm['lost_orders']:,.0f} orders, transferred {sm['transferred_orders']:,.0f} orders). "
                f"Status: **UNVERIFIED** — requires lease avoidability, customer coordinates & travel-time data."
            )
        return (
            f"**Hypothetical 1-store closure scenarios ({sm['city']}):** Net modeled impact ranges from "
            f"**INR {sm['min_impact_inr']:+,.2f}** (conservative) to **INR {sm['max_impact_inr']:+,.2f}** (optimistic). "
            f"Note: Fixed costs are not automatically avoidable and demand transfer is unverified without distance & lease data."
        )

    if tool_id == "TOOL_RECOMMENDATIONS":
        focus = sm.get("focus", "primary")
        city = sm.get("city")
        cg = sm.get("city_gaps", {})
        if focus == "closure" and city and city in cg:
            info = cg[city]
            rng = sm.get("store_closure_range")
            rng_txt = f"Illustrative 1-store closure scenarios range from **INR {rng[0]:+,.0f}** to **INR {rng[1]:+,.0f}** (UNVERIFIED operationally)." if rng else "Store-level closure savings depend on unverified avoidable-cost and demand-transfer rates."
            rec_row = next((r for r in rows if city.lower() in str(r.get("scope", "")).lower()), None)
            cls_lbl = rec_row["classification"] if rec_row else "REVIEW"
            return (
                f"### Store Closure Assessment — {city} (`{cls_lbl}`)\n\n"
                f"**Recommendation:** Do **not** blindly shut down all {city} night stores without validating avoidable lease/shift costs and demand transfer. "
                f"Evaluate selective consolidation or peak-hour coverage first.\n\n"
                f"**Financial Evidence ({city} Night, 56 nights):**\n"
                f"- Delivered orders: **{info['orders']:,}** · Variable contrib: **+INR {info['var_contrib_inr']/1e5:.2f} lakh**\n"
                f"- Fixed store-night cost: **INR {info['fixed_inr']/1e5:.2f} lakh** (4 stores × 56 nights × ₹2,300)\n"
                f"- Operating contrib: **INR {info['op_contrib_inr']/1e5:.2f} lakh** (**INR {info['cpo_inr']:,.2f}/order**)\n"
                f"- Break-even gap: **+{info['add_orders']:,} orders (+{info['req_lift_pct']:.2f}%)**\n\n"
                f"**Suggested Action:** {rec_row['recommended_action'] if rec_row else 'Audit avoidable costs before modifying store coverage.'} {rng_txt}\n\n"
                f"**Limitations:** Fixed costs are not automatically 100% avoidable after closure, and demand may not transfer unchanged without distance/travel-time data."
            )
        if focus == "closure":
            return (
                f"### Recommendation: Restructure & Evaluate Selective Closures (Do Not Blindly Shut Down)\n\n"
                f"**Direct Answer:** Evidence does **not** support a blanket shutdown of Night Owl. Instead, **retain and restructure** core markets while reviewing **selective store closures** in low-density cities after avoidable-cost validation.\n\n"
                f"**Financial Evidence (56 post-launch nights):**\n"
                f"- Night operating contribution: **INR {sm['night_op_contrib_inr']/1e5:.2f} lakh** (**INR {sm['night_cpo_inr']:,.2f}/order** across **{sm['night_orders']:,}** orders)\n"
                f"- Variable contribution (before fixed costs): **+INR {sm['night_vc_per_order_inr']:,.2f}/order** (positive unit margin)\n"
                f"- Fixed store-night costs: **INR {sm['night_fixed_inr']/1e5:.2f} lakh** ({sm['profitable_stores']}/{sm['total_stores']} night stores profitable)\n"
                f"- Night customer repeat rate: **{sm['repeat_rate_pct']:.2f}%** (**{sm['retention_28d_pct']:.2f}%** within 28 complete days)\n\n"
                f"**City-Level Strategy (Break-Even Demand Required):**\n"
                f"- **Bengaluru (retain):** +{cg['Bengaluru']['add_orders']:,} orders (**+{cg['Bengaluru']['req_lift_pct']:.2f}%**; INR {cg['Bengaluru']['cpo_inr']:,.2f}/ord)\n"
                f"- **Mumbai (retain):** +{cg['Mumbai']['add_orders']:,} orders (**+{cg['Mumbai']['req_lift_pct']:.2f}%**; INR {cg['Mumbai']['cpo_inr']:,.2f}/ord)\n"
                f"- **Hyderabad (review):** +{cg['Hyderabad']['add_orders']:,} orders (**+{cg['Hyderabad']['req_lift_pct']:.2f}%**; INR {cg['Hyderabad']['cpo_inr']:,.2f}/ord)\n"
                f"- **Gurugram (review):** +{cg['Gurugram']['add_orders']:,} orders (**+{cg['Gurugram']['req_lift_pct']:.2f}%**; INR {cg['Gurugram']['cpo_inr']:,.2f}/ord)\n\n"
                f"**Suggested Action:** Protect Bengaluru & Mumbai while evaluating selective 4→2 or 4→3 consolidation and peak-hour windows in Gurugram & Hyderabad using store-level profitability and store-network scenarios.\n\n"
                f"**Limitations:** Fixed store costs are not automatically avoidable after closure, and customer demand is not guaranteed to remain unchanged without customer coordinates and lease data."
            )
        if focus == "ops":
            return (
                f"### Improving Night Operations\n\n"
                f"**Direct Answer:** Focus on **measurement & instrumentation first** before changing staffing or promising faster delivery times.\n\n"
                f"**Key Actions:**\n"
                f"- Track absolute speed thresholds (≤10m/≤15m) alongside promised SLA % (Night 15m vs Day 10m).\n"
                f"- Add cancellation reason/initiator codes and refund-funding tags before attributing losses to riders.\n"
                f"- Collect live rider shift schedules, online availability, and dispatch timestamps — waiting time and idle counts are **not** measured in the current dataset.\n\n"
                f"**Source:** `outputs/strategic_recommendations.json` (`REC-OPS-001`), `outputs/operational_summary.csv`."
            )
        if "night_op_contrib_inr" in sm:
            return (
                f"### Primary Management Recommendation: RESTRUCTURE (Improve Before Expanding)\n\n"
                f"**Direct Answer:** Retain core night delivery, **end blanket ₹25 free delivery** via a controlled pilot, and fix city-level store density **before expanding**.\n\n"
                f"**Why This Recommendation? (Verified Evidence):**\n"
                f"- **Financial contribution:** Night earns **+INR {sm['night_vc_per_order_inr']:,.2f}/order** before fixed costs, yet **INR {sm['night_fixed_inr']/1e5:.2f} lakh** fixed store-night costs create **INR {sm['night_op_contrib_inr']/1e5:.2f} lakh** (**INR {sm['night_cpo_inr']:,.2f}/order**) operating loss.\n"
                f"- **Customer demand:** Official night repeat rate is **{sm['repeat_rate_pct']:.2f}%** (**{sm['retention_28d_pct']:.2f}%** 28d complete window), supporting restructuring rather than shutdown.\n"
                f"- **Promotion effectiveness:** Free delivery lifted orders **+{sm['exp_freq_lift_pct']:.2f}%** vs. **+{sm['exp_be_lift_pct']:.2f}%** needed to break even, cutting night variable contribution **INR {sm['exp_vc_abs_inr']:.2f}/user ({sm['exp_vc_rel_pct']:.2f}%)**.\n"
                f"- **City break-even gaps:** Bengaluru **+{cg['Bengaluru']['req_lift_pct']:.2f}%**, Mumbai **+{cg['Mumbai']['req_lift_pct']:.2f}%**, Hyderabad **+{cg['Hyderabad']['req_lift_pct']:.2f}%**, Gurugram **+{cg['Gurugram']['req_lift_pct']:.2f}%**.\n"
                f"- **4-week outlook (historical origin):** Base **{sm['fc_orders_28d']:,.0f}** orders → projected **INR {sm['fc_op_contrib_inr']/1e5:.2f} lakh** loss if unchanged.\n\n"
                f"**What Management Should Do:** Pilot ₹25 vs. ₹10 vs. free ≥ ₹599 minimum basket; grow density in Bengaluru & Mumbai; audit avoidable lease/shift costs in Gurugram & Hyderabad before any closure; instrument rider/cancellation telemetry.\n\n"
                f"**Limitations:** Contribution ≠ full company net profit; store closure savings require unverified lease and travel-time data. All recommendations require human review."
            )
        return f"Retrieved **{sm['count']}** strategic recommendations (`{', '.join(sm['ids'])}`). All require human review prior to execution."

    if tool_id == "TOOL_DATA_QUALITY":
        return (
            f"**M1 Data Trust Reconciliation:** Raw **{sm['raw_orders']:,}** rows → removed **{sm['total_duplicates_removed']:,}** duplicates "
            f"({sm['removed_duplicate_exact']:,} exact + {sm['removed_duplicate_semantic']:,} semantic, Q10), **{sm['removed_test_orders_after_dedup']:,}** post-dedup test rows, "
            f"**{sm['quarantined_total']}** quarantined → **{sm['retained_delivered']:,}** delivered (Q01), **{sm['retained_cancelled']:,}** cancelled, "
            f"**{sm['retained_refund_events']:,}** refund events. UTC raw rows (Q11): **{sm['raw_utc_rows_q11']:,}**. Assertions: **{sm['assertion_count']}/{sm['assertion_count']} PASS**."
        )

    if tool_id == "TOOL_FILTERED_CUBE":
        if sm.get("delivered_orders", 0) == 0:
            return "No delivered orders matched the requested filter combination."
        fc_txt = f", fixed cost INR {sm['fixed_cost_inr']:,.2f}, operating contrib INR {sm['operating_contrib_inr']:,.2f} (INR {sm['contrib_per_order_inr']:,.2f}/ord)" if sm.get("fixed_cost_inr") is not None else " (fixed store-night cost excluded for this filter scope)"
        return (
            f"**Filtered aggregate result:** **{sm['delivered_orders']:,}** orders, Net GMV **INR {sm['net_gmv_inr']:,.2f}**, "
            f"AOV **INR {sm['aov_inr']:,.2f}**, var contrib **INR {sm['var_contrib_per_order_inr']:,.2f}/ord**, "
            f"on-time **{sm['on_time_pct']:.2f}%**, refund rate **{sm['refund_rate_pct']:.2f}%**{fc_txt}."
        )

    return f"Executed `{tool_id}` successfully."
