# NightOwl Intelligence V7.0 — Project Specification

- **Product:** NightOwl Intelligence
- **Version:** V7.0
- **Tagline:** *Turning Late-Night Orders into Sustainable Business Decisions.*
- **Competition:** India AI Open Round 2 — Data Analyst (Gen AI) Build
- **Repository:** https://github.com/aarjupawara/nightowl-intelligence

## 1. Product Vision & Scope

NightOwl Intelligence is an enterprise-grade, reproducible decision intelligence platform answering whether Zippto should scale, optimize, restrict, or redesign its late-night delivery service (`00:00`–`04:00` IST). Every KPI, SQL query, statistical test, recommendation, and AI copilot answer flows from a single DuckDB warehouse and central semantic metric layer.

## 2. Official Competition Alignment

### Mandatory Requirements (100 points)
| ID | Requirement | Points | Target Phase |
|---|---|---:|---|
| M1 | Data cleaning and quality audit | 12 | Phase 1 |
| M2 | Unit economics by city and hour band | 18 | Phase 2 |
| M3 | Twelve business questions with reproducible SQL | 20 | Phase 2 |
| M4 | Experiment analysis (significance, CIs, weekly novelty) | 20 | Phase 3 |
| M5 | Interactive dashboard | 12 | Phase 5 |
| M6 | One-page CFO memo | 10 | Phase 6 |
| M7 | AI judgment and verification | 8 | Continuous (Phase 0–7) |

### Available Bonuses (up to 30 points)
1. Daytime behaviour of night users (Phase 3–4)
2. Four-week night-order demand forecast (Phase 4)
3. Ask-the-data AI chat (Phase 6)

## 3. Official Analytical Definitions (Authoritative: `data/raw/questions.md` & `cost_sheet.json`)

- **Timezone:** `Asia/Kolkata` (IST)
- **Night window:** `00:00` inclusive to `04:00` exclusive IST
- **Day window:** All remaining hours (`04:00`–`23:59:59` IST)
- **Launch:** `2026-09-28 00:00:00` IST (week 9 of the 16-week dataset starting `2026-08-03`)
- **Official analytical population:** Cleaned `DELIVERED` orders (duplicates, test orders, city spellings fixed, timestamps converted to IST)
- **Refunds:** Separate negative rows (`status = REFUNDED`) linked by `order_id`
- **Experiment groups:** `free_delivery` and `control`
- **Official cost parameters (verified from source):**
  - `gross_margin_on_goods`: `0.22`
  - `packaging_cost_per_order`: INR `7.0`
  - `night_store_cost_per_store_per_night_inr`: INR `2300.0` (applies to `night_enabled = True` stores for every night since launch, **including zero-order store-nights**)
  - `rider_cost_per_order`: hourly lookup from `cost_rider_by_hour.csv` (`0–3`: ₹58, `4–5 & 22–23`: ₹42, `6–21`: ₹34)
  - `net_revenue = 0.22 * (GMV - discount) + delivery_fee`
- Refund-adjusted economics may be shown separately with explicit labeling, never silently replacing the official formula.

## 4. Official Twelve Business Questions

1. How many **delivered orders** are there after cleaning (all 16 weeks)?
2. What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.
3. What **share of orders** since launch are night orders (%)?
4. What is the **average order value** (GMV) of night orders and of day orders since launch?
5. What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?
6. What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?
7. Which **city** has the most negative contribution margin per night order?
8. What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?
9. What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?
10. How many **duplicate order rows** did you remove?
11. How many **raw rows** have timestamps stamped in UTC?
12. Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift? (Denominator includes assigned users with zero orders.)

## 5. Eight-Layer Logical Architecture

1. **Layer 1 — Raw Data Sources:** Official CSV/JSON/MD files in `data/raw/` (checksummed, immutable, git-ignored).
2. **Layer 2 — Data Trust Engine (`src/ingestion`, `src/cleaning`, `src/validation`):** Ingestion, profiling, cleaning, IST normalization, refund reconciliation, quarantine, quality checks.
3. **Layer 3 — DuckDB Analytical Warehouse (`src/warehouse`, `sql/`):** Cleaned delivered orders, refunds, order outcomes, eligible store-night ledger (incl. zero-order nights), experiment user spine, dimensions.
4. **Layer 4 — Central Semantic Metric Layer (`src/metrics`, `config/`):** Single source of truth for formulas, filters, financial definitions, SQL views, reconciliation checks.
5. **Layer 5 — Business Intelligence (`src/analytics`, `src/forecasting`):** Profitability, promotions, retention, experiment statistics, operations, 4-week forecasting.
6. **Layer 6 — Decision Intelligence (`src/decision_engine`):** Break-even levers, scenario simulations, automated alerts, evidence-backed recommendations.
7. **Layer 7 — Hybrid AI Copilot (`ai/`):** Approved SQL query tools, BM25 retrieval over verified docs/SQL, deterministic scenario tools, optional grounded LLM explanations.
8. **Layer 8 — Presentation & Reports (`dashboard/`, `outputs/`):** Multi-page Streamlit app, ReportLab PDF CFO memo, downloadable evidence packs.

## 6. Planned Product Modules (11)

1. Data Trust and Reliability Engine
2. Financial Intelligence Engine
3. Promotion and Revenue Leakage Intelligence
4. Operational Intelligence Engine
5. Customer Growth and Retention Intelligence
6. Experiment Intelligence Lab
7. Forecasting Intelligence
8. Decision Intelligence and Scenario Simulator
9. Strategic Recommendation Engine
10. Hybrid AI Business Copilot
11. Automated Insight and Business Alert Engine

## 7. Planned Dashboard Pages (9)

1. Executive Command Center
2. Financial Intelligence
3. Experiment Intelligence Lab
4. Customer Intelligence
5. Operational Intelligence
6. Decision Intelligence Studio
7. Ask NightOwl
8. Verified Business Answers
9. Data Trust Center

**Design System:** Midnight navy `#0B1120`, primary indigo `#6366F1`, cyan accent `#06B6D4`, positive `#10B981`, warning `#F59E0B`, negative `#EF4444`.

## 8. Implementation Phases

- **Phase 0 (Current):** Foundation, GitHub repo, `.venv`, dataset download & source verification, configs, docs, CI, Streamlit skeleton.
- **Phase 1:** Deep profiling, Data Trust Engine, cleaning, deduplication, UTC→IST conversion, quarantine, DuckDB warehouse, M1 audit.
- **Phase 2:** Central semantic metric layer, unit economics (M2), all 12 verified business questions with SQL (M3), reconciliation tests.
- **Phase 3:** Experiment Intelligence Lab (M4), weekly novelty, customer retention & daytime spillover analysis (Bonus 1).
- **Phase 4:** Operational Intelligence, Promotion Leakage, 4-week demand forecast (Bonus 2), Decision Intelligence Engine.
- **Phase 5:** Full 9-page premium Streamlit dashboard (M5) with evidence panels & exports.
- **Phase 6:** Hybrid AI Copilot `Ask NightOwl` (Bonus 3), automated insights, one-page PDF CFO memo (M6).
- **Phase 7:** Independent audit, end-to-end verification, deployment, public report, judge walkthrough readiness.

## 9. Known Data Constraints

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md). No microservices, Kafka, Spark, Kubernetes, vector databases, or deep-learning frameworks will be used; DuckDB + Parquet + Statsmodels is lightweight and ideal for ~340K rows on an 8 GB RAM workstation.
