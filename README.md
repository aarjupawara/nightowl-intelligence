# NightOwl Intelligence V7.0

> **Turning Late-Night Orders into Sustainable Business Decisions.**

AI-powered quick-commerce profitability, experimentation, forecasting, and strategic decision intelligence platform built for **India AI Open Round 2 — Data Analyst (Gen AI) Build**.

**Executive Recommendation:** **RESTRUCTURE** — Retain core night delivery (`00:00–04:00` IST), end blanket `₹25` free delivery via a controlled pilot, close near-break-even gaps in Bengaluru (`+361` orders / `+1.61` per store-night) & Mumbai (`+1,759` / `+7.85`), and investigate avoidable-cost & coverage economics in Gurugram & Hyderabad before any store closure.

## Key Documents & Deliverables
- **One-Page CFO Decision Memo (M6):** [docs/CFO_MEMO.pdf](docs/CFO_MEMO.pdf) *(verified 1 page, A4)*
- **Final Analytical Report (9 pages):** [docs/ANALYSIS_REPORT.pdf](docs/ANALYSIS_REPORT.pdf) *(includes vector charts & Appendix A SQL `Q01`–`Q12`)*
- **20-Minute Judge Walkthrough Guide:** [docs/WALKTHROUGH_GUIDE.md](docs/WALKTHROUGH_GUIDE.md)
- **AI Judgment Summary (M7):** [docs/AI_JUDGMENT_SUMMARY.md](docs/AI_JUDGMENT_SUMMARY.md) *(20 genuine entries `AJ-001`–`AJ-021`)*
- **Requirement Traceability:** [docs/REQUIREMENT_TRACEABILITY.md](docs/REQUIREMENT_TRACEABILITY.md)
- **Live Public Dashboard URL:** *Pending user connection at [share.streamlit.io](https://share.streamlit.io)* (`aarjupawara/nightowl-intelligence`, branch `main`, entry point `dashboard/app.py`). Zero raw data or API keys required.

## Verified Headline Findings (Data Cutoff: 22 Nov 2026 IST)
| Metric | Verified Result | Source |
|---|---|---|
| Clean delivered orders (16 weeks) | **316,981** (`Q01`) | `sql/business_questions/Q01.sql` |
| Duplicate rows removed / UTC raw rows | **3,702** (`Q10`) / **102,224** (`Q11`) | `outputs/cleaning_reconciliation.json` |
| Night variable contribution (56 nights) | **+INR 1,429,286.57** (`+₹48.71/ord`) | `outputs/unit_economics_night_day.csv` |
| Fixed night-store cost (896 store-nights) | **INR 2,060,800.00** (`16 × 56 × ₹2,300`) | `fact_store_night_costs` |
| Night operating contribution (`Q06`) | **-INR 631,513.43** (`-₹21.52/ord`) | `sql/business_questions/Q06.sql` |
| Worst night city (`Q07`) | **Hyderabad (`-₹52.14/ord`)** | `sql/business_questions/Q07.sql` |
| Official night repeat rate (`Q08`) | **85.7159%** (`79.36%` 28d complete window) | `outputs/customer_retention.csv` |
| Free-delivery ITT lift (`Q12`) | **+14.86%** (`0.746706` vs `0.650129`) | `sql/business_questions/Q12.sql` |
| Experiment economic effect (ITT) | **-₹12.48/user (`-30.96%`, p=1.10e-47)** | `outputs/experiment_economic_impact.csv` |
| Required break-even lift (free delivery) | **+66.37%** (pure ₹25 waiver: `+67.59%`) | `outputs/experiment_economic_impact.csv` |
| 28-day base forecast (`2026-11-23..12-20`) | **14,151.76 orders → -INR 341,174.01** | `outputs/forecast_financial_scenarios.csv` |

## Architecture
```mermaid
flowchart LR
    RAW["Raw CSVs (git-ignored)"] --> CLN["Data Trust Engine<br/>src/cleaning/ (M1)"]
    CLN --> WH["DuckDB Warehouse<br/>nightowl.duckdb (M2/M3)"]
    WH --> ANA["Analytics & Inference<br/>M4 + B1 + B2"]
    WH --> EXP["Safe Public Cubes<br/>outputs/public_*.csv (576 rows)"]
    ANA --> EXP
    EXP --> UI["Streamlit App (9/9 Pages)<br/>dashboard/app.py"]
    EXP --> AI["Ask NightOwl Copilot<br/>26 Tools + BM25 (B3)"]
    AI --> UI
    EXP --> PDF["ReportLab Vector PDFs<br/>CFO_MEMO + ANALYSIS_REPORT"]
```

## Nine Live Dashboard Pages (Zero Raw Data Required)
1. **Executive Command Center** — `RESTRUCTURE` decision headline, KPIs, waterfall, city chart, experiment & novelty, forecast, action cards.
2. **Decision Intelligence Studio** — 7 tabs: 28d forecast, profitability simulator, break-even, fee strategy, store network, capacity, recommendations.
3. **Financial Intelligence** — Combined **City × 5 Active Hour Bands × Weeks 9–16 × Experiment Group** filters (`14/14` DuckDB parity), waterfalls, heatmaps, promos.
4. **Experiment Intelligence Lab** — ITT outcomes, SRM, balance SMDs, `B=3,000` bootstrap CIs, Holm adj., weekly decay, break-even lift.
5. **Customer Intelligence** — Repeat rates, 7/14/28d complete-window cohorts, segments, daytime spillover.
6. **Operational Intelligence** — Cancellations, SLA promise confounder (`15m` vs `10m`), observed rider workload, refund-delay association.
7. **Verified Business Answers** — All 12 locked official SQL questions (`0.0` abs_diff vs independent Pandas).
8. **Data Trust Center** — M1 cleaning audit, mutually exclusive reconciliation (`13/13` PASS), duplicate/city/UTC/refund evidence.
9. **Ask NightOwl** — Hybrid AI copilot in transparent **API-independent deterministic mode** (`26` tools + `36` BM25 chunks + security guardrails).

## AI Evaluation Summary (Honest Separation)
- **Dev regression benchmark (49 cases):** `49/49` (`100.0%`), `15/15` adversarial PASS, `13/13` official answers PASS, mean latency `2.26 ms`.
- **Unseen held-out benchmark (32 new cases, first-pass):** **`20/32 (62.5%)`** — status accuracy `93.75%`, `4/4` prompt injections blocked, `3/3` unsupported abstained. Post-fix regression after `HO-12/13/15/23` fixes: `23/32 (71.88%)`.

## Local Setup & Full Reproduction
```powershell
git clone https://github.com/aarjupawara/nightowl-intelligence.git
cd nightowl-intelligence
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Run dashboard immediately using committed safe outputs (no raw data or API key needed):
streamlit run dashboard/app.py

# Full reproduction from official dataset:
python scripts/download_dataset.py
python scripts/run_phase1_profiling.py
python scripts/run_phase2_cleaning.py
python scripts/run_phase3_warehouse.py
python scripts/run_business_answers.py
python scripts/run_phase4_analytics.py
python scripts/run_phase5_analytics.py
python scripts/export_public_aggregates.py
python scripts/build_knowledge_base.py
python scripts/run_ai_evaluation.py
python scripts/run_heldout_ai_eval.py
python scripts/run_phase7_audit.py
python scripts/generate_reports.py
pytest
```

## Known Limitations & Redistribution Policy
Raw, processed customer-level, and quarantined datasets (`data/raw/*`, `data/processed/*`, `*.parquet`, `*.duckdb`) are strictly excluded from Git. Source data lacks live rider shift/availability logs, cancellation reasons/initiators, refund recovery splits, lease avoidability, customer coordinates, and corporate overhead; only 56 post-launch days exist. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
