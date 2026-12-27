# NightOwl Intelligence

**Data-Driven Business Intelligence for Sustainable Night Delivery**

*India AI Open | Round 2 | Data Analyst (Gen AI)*

NightOwl Intelligence is an end-to-end business intelligence and decision-support platform developed to evaluate the financial sustainability, customer demand, operational reliability and growth potential of Zippto's night-delivery service.

The platform transforms raw transactional data into verified business insights through data engineering, SQL analytics, statistical experimentation, forecasting, interactive visualization and an evidence-based AI business assistant. Its primary objective is to help management determine whether night delivery should be expanded, restructured or discontinued.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69.0-FF4B4B?logo=streamlit&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-2.0.1-FFF000?logo=duckdb&logoColor=black)
![Plotly](https://img.shields.io/badge/Plotly-7.2.0-3F4F75?logo=plotly&logoColor=white)
[![GitHub Actions CI](https://github.com/aarjupawara/nightowl-intelligence/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aarjupawara/nightowl-intelligence/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/Tests-106%2F106%20passing-2E8B57)

---

## Live Application & Reports

| Resource | Link |
|---|---|
| Live Interactive Dashboard | [nightowl-intelligence-mzrpky2tenhu59qyday9gk.streamlit.app](https://nightowl-intelligence-mzrpky2tenhu59qyday9gk.streamlit.app/) |
| Analysis Report (25 pages, PDF) | [docs/ANALYSIS_REPORT.pdf](docs/ANALYSIS_REPORT.pdf) |
| CFO Decision Memo (1 page, PDF) | [docs/CFO_MEMO.pdf](docs/CFO_MEMO.pdf) |
| Official Business Answers — PDF (9 pages) | [docs/OFFICIAL_BUSINESS_ANSWERS.pdf](docs/OFFICIAL_BUSINESS_ANSWERS.pdf) |
| Official Business Answers — CSV | [outputs/business_answers.csv](outputs/business_answers.csv) |

![NightOwl Intelligence — Overview Dashboard](docs/assets/overview.png)

---

## Contents

1. [Business Problem](#1-business-problem)
2. [Proposed Solution](#2-proposed-solution)
3. [Executive Findings](#3-executive-findings)
4. [System Architecture](#4-system-architecture)
5. [Dataset & Data Quality](#5-dataset--data-quality)
6. [Financial Intelligence & Unit Economics](#6-financial-intelligence--unit-economics)
7. [Free Delivery Experiment](#7-free-delivery-experiment)
8. [Customer & Operational Intelligence](#8-customer--operational-intelligence)
9. [Forecasting & Decision Support](#9-forecasting--decision-support)
10. [Ask NightOwl — Evidence-Based Business Assistant](#10-ask-nightowl--evidence-based-business-assistant)
11. [Interactive Dashboard](#11-interactive-dashboard)
12. [Competition Requirement Coverage](#12-competition-requirement-coverage)
13. [Technology Stack](#13-technology-stack)
14. [Project Structure](#14-project-structure)
15. [Verification & Reliability](#15-verification--reliability)
16. [AI-Assisted Development & Human Judgment](#16-ai-assisted-development--human-judgment)
17. [Management Recommendation](#17-management-recommendation)
18. [Limitations](#18-limitations)
19. [Run Locally](#19-run-locally)
20. [Documentation & Reports](#20-documentation--reports)
21. [Author](#21-author)

---

## 1. Business Problem

Zippto introduced its Night Owl delivery service to fulfill customer orders between **midnight and 4:00 AM IST**. While late-night ordering creates convenience and incremental engagement, nighttime operations introduce material business challenges:

- Additional fixed store operating costs across night-enabled stores.
- Lower order density during late-night hours.
- Delivery efficiency and service-reliability trade-offs.
- Wide profitability differences across cities.
- Customer retention and repeat-purchasing dynamics.
- Margin erosion from blanket free-delivery incentives.
- Uncertainty regarding future demand and sustainable expansion.

The central business question is:

> **Can Zippto operate and expand its night-delivery service sustainably without compromising profitability, customer retention or service quality?**

---

## 2. Proposed Solution

NightOwl Intelligence integrates seven core capabilities inside one unified decision-support platform:

| Capability | Business Purpose |
|---|---|
| Data Quality & Validation | Establish a reliable, reconciled analytical foundation |
| Financial Intelligence | Identify profitability drivers, cost burdens and city-level losses |
| Customer Intelligence | Understand customer demand, lifecycle segments and repeat behaviour |
| Experiment Intelligence | Evaluate the causal impact of free delivery on orders and unit margin |
| Operational Intelligence | Analyze delivery SLA compliance, actual speed and refund patterns |
| Forecasting & Decision Support | Estimate near-term demand, break-even gaps and sensitivity |
| Ask NightOwl | Provide accessible, evidence-based answers with source citations |

Rather than presenting isolated metrics, the platform connects analytical findings to management decisions across five questions: **what happened**, **why it happened**, **what the financial or operational impact is**, **what management should do next** and **what evidence supports the recommendation**.

---

## 3. Executive Findings

All metrics below are verified against authoritative SQL outputs and analytical files (observation cutoff: **22 November 2026 IST**).

| Business Metric | Verified Finding |
|---|---|
| Raw transaction records | **340,249** |
| Clean delivered orders (16 weeks) | **316,981** |
| UTC timestamps converted to IST | **102,224** |
| Refund linkage | **10,005 / 10,005** |
| Data reconciliation checks | **13 / 13 passed** |
| Official SQL answers verified | **12 / 12 passed** |
| Night contribution before fixed costs | **+₹48.71 / order** |
| Night contribution after fixed costs | **−₹21.52 / order** |
| Day contribution per order | **+₹97.17 / order** |
| Total fixed night operating costs | **₹20.61 lakh** (`896` store-nights) |
| Total night operating contribution | **−₹6.32 lakh** |
| Night customer repeat rate | **85.72%** (`79.36%` 28-day eligible cohort) |
| Free-delivery night-order frequency lift (ITT) | **+14.86%** |
| Night variable contribution per assigned user (ITT) | **−30.96%** (`−₹12.48 / user`) |
| Experiment population | **42,000 customers** |
| Four-week forecasted night orders (historical origin) | **Approximately 14,152** (`14,151.76`) |

**Key Business Insight:** Night delivery generates positive contribution before fixed operating costs (**+₹48.71/order**), showing real customer demand. However, insufficient order density and **₹20.61 lakh** in fixed store-night operating costs turn that positive unit contribution into a **−₹6.32 lakh** operating loss. Operating contribution measures order- and store-night-level economics and excludes corporate overhead; it is **not** company-wide net profit.

---

## 4. System Architecture

The platform strictly separates **offline analytical processing** (executed locally against the source dataset) from the **online public application** (which serves only precomputed, privacy-safe aggregated outputs with zero raw data and zero paid API keys).

```mermaid
flowchart TD
    subgraph OFFLINE["Offline Analytical Pipeline (Local / Reproducible)"]
        A["Zippto Night Owl Dataset (v1.1)"] --> B["Data Ingestion & Validation"]
        B --> C["Data Cleaning & Standardization"]
        C --> C1["Duplicate Removal (3,702 rows)"]
        C --> C2["UTC to IST Conversion (102,224 rows)"]
        C --> C3["Refund Reconciliation (10,005 / 10,005)"]
        C --> C4["Test Order Exclusion (900 rows)"]
        C --> C5["Reconciliation Checks (13 / 13)"]
        C1 --> D["Clean Analytical Dataset"]
        C2 --> D
        C3 --> D
        C4 --> D
        C5 --> D
        D --> E["DuckDB Analytical Warehouse"]
        E --> F["SQL Business Analytics"]
        E --> G["Statistical Analysis"]
        E --> H["Forecasting & Decision Support"]
        F --> F1["Unit Economics"]
        F --> F2["Official Business Answers (Q01-Q12)"]
        F --> F3["City & Operational Analytics"]
        G --> G1["Randomized Experiment Analysis (M4)"]
        G --> G2["Customer Retention"]
        G --> G3["Daytime Behaviour"]
        H --> H1["Demand Forecasting"]
        H --> H2["Break-Even Analysis"]
        H --> H3["Sensitivity Analysis"]
        F1 --> I["Verified Analytical Outputs"]
        F2 --> I
        F3 --> I
        G1 --> I
        G2 --> I
        G3 --> I
        H1 --> I
        H2 --> I
        H3 --> I
        I --> K["ReportLab PDF Reports"]
    end

    subgraph ONLINE["Online Public Application (Zero Raw Data / Zero API Keys)"]
        I --> J["Public Aggregated Data Layer"]
        N["Verified Knowledge Base"] --> M["Ask NightOwl Assistant"]
        J --> L["Streamlit Dashboard"]
        J --> M
        M --> M1["Intent Routing"]
        M1 --> M2["Allowlisted Analytical Tools"]
        M1 --> M3["BM25 Document Retrieval"]
        M2 --> M4["Evidence-Based Response"]
        M3 --> M4
        M4 --> L
        L --> O["Streamlit Community Cloud"]
        K --> O
        O --> P["Business Stakeholders & Evaluators"]
    end
```

### Architecture Layers

- **Data Engineering Layer:** Ingests raw transactional and reference files, standardizes timestamps and city names, removes duplicates and test records, reconciles refunds and executes automated quality checks.
- **Analytical Warehouse Layer:** Uses DuckDB and SQL to organize cleaned facts and dimensions and calculate reproducible metrics (`Q01`–`Q12` and unit-economics marts).
- **Statistical Intelligence Layer:** Evaluates customer retention, randomized experiment outcomes, confidence intervals, Holm multiple-testing adjustments, novelty trends and operational relationships.
- **Forecasting & Decision Layer:** Produces historical-origin four-week demand forecasts, backtesting diagnostics, break-even thresholds and sensitivity analyses.
- **Public Analytical Data Layer:** Exports compact, privacy-safe aggregated CSV and JSON artifacts (including **85.8 KB** of public filter cubes) so the deployed app never requires raw customer-level datasets.
- **Application Layer:** Serves the interactive Streamlit dashboard with business answers, cross-filtered analytics, decision support, reports and Quick Jump navigation.
- **AI Assistance Layer:** Combines deterministic intent routing, allowlisted numerical tools and BM25 documentation retrieval to answer supported questions with source references and zero external LLM API keys.
- **Deployment Layer:** Runs on Streamlit Community Cloud from GitHub (`main`), backed by automated Linux CI via GitHub Actions.

---

## 5. Dataset & Data Quality

Analysis is based on the **Zippto Night Owl v1.1** dataset covering **16 weeks** (**3 August – 22 November 2026 IST**), including **56 post-launch nights** (**28 September – 22 November 2026 IST**) across **4 cities** (Bengaluru, Mumbai, Gurugram and Hyderabad), **28 stores** (**16 night-enabled**, 4 per city), **42,000 customers** and **240 riders**.

Core dataset entities include orders, customers, stores, experiment assignments, hourly rider costs and refund records.

### Data Cleaning & Reconciliation Summary

| Stage / Check | Verified Count | Impact |
|---|---:|---|
| Raw order rows | **340,249** | Complete starting ledger |
| Duplicate rows removed | **3,702** | `1,133` exact + `2,569` semantic duplicates (before test exclusion) |
| Test orders removed (post-dedup) | **900** | Excluded non-business transactions |
| Retained cancelled orders | **8,661** | Preserved separately for cancellation reporting |
| Retained refund events | **10,005** | **100%** linked to parent orders (zero over-refunds) |
| Clean delivered orders | **316,981** | Authoritative delivered-order basis (`Q01`) |
| Quarantined rows | **0** | Zero conflict or invalid records under implemented rules |
| UTC timestamps converted to IST | **102,224** | Ensures accurate day/night classification (`Q11`) |
| Eligible night store-nights | **896** | `16` night-enabled stores × `56` nights (trailing refund-only date excluded) |
| Independent SQL reconciliation checks | **13 / 13** | Exact row and financial reconciliation passed |

Every excluded row receives a mutually exclusive disposition so raw rows reconcile exactly to retained delivered, cancelled, refund and excluded records.

### Data Privacy

Raw, customer-level processed and quarantined datasets (`data/raw/*`, `data/processed/*`, `*.parquet`, `*.duckdb`) are excluded from Git and are not uploaded to Streamlit Community Cloud. Only permitted, privacy-safe aggregated analytical outputs are tracked in the public repository.

---

## 6. Financial Intelligence & Unit Economics

Profitability is evaluated using the verified cost configuration (`config/cost_policies.yaml`):

- **Gross margin on goods:** **22%**
- **Packaging cost:** **₹7** per delivered order
- **Hourly rider cost:** Lookup by IST hour (`₹58` night `00:00–03:59`, `₹42` shoulder, `₹34` day)
- **Fixed night operating cost:** **₹2,300** per eligible store-night across **16 night-enabled stores × 56 nights = 896 store-nights** (**₹20,60,800** total, including zero-order eligible store-nights)

### Core Formulas

- **Net GMV** = `GMV − Applicable Refunds`
- **Net Revenue** = `0.22 × (GMV − Discount) + Delivery Fee`
- **Variable Contribution** = `Net Revenue − Rider Cost − Packaging Cost`
- **Operating Contribution** = `Variable Contribution − Allocated Fixed Night Operating Cost`

**Metric Boundary:** *Variable contribution* reflects order-level unit margin before store-night fixed costs. *Operating contribution* deducts fixed night store operating costs (`₹2,300`/store-night). Neither figure includes corporate overhead, so operating contribution is **not** company-wide net profit.

### City-Level Break-Even Analysis (Post-Launch, 56 Nights)

| City | Night Orders | Operating Contribution | Additional Orders Needed | Required Increase |
|---|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | −₹17,815.72 | **361** | **3.58%** |
| **Mumbai** | 8,973 | −₹84,421.58 | **1,759** | **19.60%** |
| **Hyderabad** | 5,061 | −₹2,63,896.17 | **5,315** | **105.02%** |
| **Gurugram** | 5,239 | −₹2,65,379.95 | **5,566** | **106.24%** |
| **All Cities** | **29,343** | **−₹6,31,513.43** | **12,965** | **44.18%** |

Bengaluru is closest to break-even (**+1.61** orders per store-night), followed by Mumbai (**+7.85**). Under current unit-economics assumptions, Hyderabad and Gurugram would require more than double their observed night volume to break even. Break-even values indicate required thresholds under constant observed economics, not guaranteed future outcomes.

---

## 7. Free Delivery Experiment

A randomized controlled experiment assigned **42,000 customers** to evaluate the impact of waiving the **₹25** night delivery fee:

- **Control group:** `20,902` assigned users (`16,476` with zero night orders)
- **Free Delivery group:** `21,098` assigned users (`16,556` with zero night orders)
- **Sample Ratio Mismatch (SRM) check:** `χ² = 0.9147`, `p = 0.3389` (PASS)
- **Analysis level:** Intention-to-treat (ITT) at the assigned `customer_id` level, including zero-order users

### Key Experimental Results (ITT)

| Outcome | Control | Free Delivery | Relative Change | Holm-Adjusted Significance (α = 0.05) |
|---|---:|---:|---:|---|
| Night orders / assigned user (`Q12`) | `0.650129` | `0.746706` | **+14.86%** | Significant (`p = 1.66e-10`) |
| Night variable contribution / assigned user | `₹40.30` | `₹27.82` | **−30.96%** (`−₹12.48/user`) | Significant (`p = 1.10e-47`) |
| Night-order conversion rate | `21.18%` | `21.53%` | `+0.35 pp` (`+1.67%` rel.) | Not significant (`p = 0.3773`) |
| Day orders / assigned user | `3.4213` | `3.4539` | `+0.95%` | Not significant (`p = 0.3186`) |
| Total (Day + Night) orders / assigned user | `4.0714` | `4.2006` | **+3.17%** | Significant (`p = 0.0006`) |
| Total (Day + Night) variable contrib / user | `₹371.84` | `₹364.37` | `−2.01%` (`−₹7.47/user`) | Not significant (`raw p = 0.0204`, `Holm p = 0.0814`) |

- **Break-even lift required:** **+66.37%** under the observed group mix (**+67.59%** under a pure ₹25 fee-waiver model), leaving a **−51.51 pp** gap relative to the observed **+14.86%** lift.
- **Weekly persistence (novelty trend):** Observed ITT night-order lift declined from **+36.57%** (Week 9) to **+27.19%** (W10), **+12.05%** (W11), **+14.42%** (W12), **+10.19%** (W13), **+12.51%** (W14), **+7.47%** (W15) and **−0.03%** (W16) — customer-clustered OLS interaction slope `−0.003375/week` (`p < 0.0001`).

**Business Interpretation:** Higher order volume did not translate into higher profitability. While night-specific variable contribution fell significantly under free delivery, combined Day + Night contribution missed the 5% threshold after Holm correction (`p = 0.0814`). Results support piloting targeted minimum-basket or partial-fee offers rather than continuing blanket free delivery.

---

## 8. Customer & Operational Intelligence

### Customer Intelligence

- **Night customer base:** `8,968` unique post-launch night customers; `7,687` placed ≥ 2 night orders (**85.72%** official repeat rate, `Q08`; **79.36%** 28-day eligible cohort retention; median **10 days** to second order).
- **Lifecycle & buying behaviour:** Customers are grouped to distinguish new, repeat and retention-focus segments alongside city-level and experiment-group retention comparisons.
- **Promotion usage vs. causality:** Observational promotion comparisons show associated repeat patterns only and are explicitly separated from the randomized free-delivery experiment.

### Operational Intelligence

| Metric | Day | Night |
|---|---:|---:|
| Promised SLA threshold | 10 min | 15 min |
| On-time delivery rate (`Q05`) | **66.58%** | **80.31%** |
| Median actual delivery time | **9.0 min** | **13.0 min** |
| P90 actual delivery time | 14.0 min | 17.0 min |
| Delivered within 10 min (equal threshold) | **66.58%** | **28.35%** |
| Delivered within 15 min (equal threshold) | **96.79%** | **80.31%** |

**Interpretation:** Night delivery reports a higher on-time percentage **only because** its promised SLA window is 5 minutes longer (`15 min` vs. `10 min`). On identical time thresholds and median actual delivery time (`13 min` vs. `9 min`), daytime deliveries are faster. Operational telemetry does not include rider shift availability or dispatch queues, so rider waiting time is not inferred.

---

## 9. Forecasting & Decision Support

Demand forecasting uses a **historical-origin, bottom-up city sum** evaluated with rolling-origin backtesting (`min_train_days = 21`) over the 56-day post-launch history.

| Forecast Metric | Verified Result |
|---|---|
| Historical forecast origin | **22 November 2026** |
| Forecast horizon | **23 November – 20 December 2026** (28 days) |
| Base forecasted night orders | **14,151.76** (approx. **14,152**) |
| Empirical P10–P90 order range | **12,139 – 15,502** |
| Four-week fixed store-night cost | **₹10.30 lakh** (`16 × 28 × ₹2,300`) |
| Projected base operating contribution | **−₹3.41 lakh** (under constant observed economics) |
| Selected forecasting model | **Seven-day moving average (`moving_avg_7`)** |
| 7-day backtest WAPE | **3.93%** (`5` folds) |
| 14-day backtest WAPE | **3.96%** (`4` folds) |
| 28-day backtest WAPE | **4.51%** (`2` folds) |

*Caveat:* This is a **historical-origin forecast** evaluated on 56 post-launch days (insufficient for annual or festival seasonality). Empirical P10–P90 bands represent rolling-origin relative-error sensitivity ranges and are **not** calibrated 95% prediction intervals.

---

## 10. Ask NightOwl — Evidence-Based Business Assistant

Ask NightOwl helps stakeholders explore verified metrics, methodologies and strategic recommendations using natural-language questions. Instead of calling an unconstrained external LLM API, it routes queries deterministically to allowlisted analytical tools and a BM25-indexed knowledge base—preventing unsupported numerical claims and requiring **zero paid API keys**.

```mermaid
flowchart TD
    A["User Question"] --> B["Question Normalization"]
    B --> C["Intent Identification"]
    C --> D["Allowlisted Analytical Tools"]
    C --> E["BM25 Knowledge Retrieval"]
    C --> I["Unsupported Question Handling"]
    D --> F["Verified Numerical Evidence"]
    E --> G["Relevant Methodology & Sources"]
    F --> H["Evidence-Based Response"]
    G --> H
    I --> J["Answer with Sources / Safe Abstention"]
    H --> J
```

### Verified Evaluation Results (Reported Separately)

| Evaluation Suite | Result | What It Measures |
|---|---|---|
| Curated verified question library | **60 / 60** | Supported questions exposed inside the Ask AI library |
| Security evaluation | **15 / 15** | Prompt-injection defense, path safety and scope guardrails |
| Development evaluation | **49 / 49** | Regression suite across routing, official answers and retrieval |
| Frozen held-out evaluation (first-pass) | **20 / 32** (`62.5%`) | Unseen generalization (`93.75%` status accuracy) |
| Frozen challenge evaluation (first-pass) | **35 / 40** (`87.5%`) | Hard paraphrases and invalid scenarios (`100%` status accuracy) |

These suites are intentionally **not** combined into a single headline percentage: the curated library confirms supported questions work reliably, while the frozen held-out score transparently documents generalization limits on unfamiliar phrasing.

### Example Verified Questions

- *"What is the night contribution per order?"* (`M2, Q06`)
- *"Which city has the worst night contribution?"* (`M2, Q07`)
- *"What is the free-delivery frequency lift?"* (`M4, Q12`)
- *"What is the night customer repeat rate?"* (`Q08, B1`)
- *"Compare daytime and nighttime delivery speed."* (`M5, Q05`)
- *"What is the 28-day night-order forecast?"* (`B2`)
- *"Can we shutdown the night store"* (`M6` — strategic recommendation)

---

## 11. Interactive Dashboard

The Streamlit application is organized into **7 top-level destinations** with **35 Quick Jump shortcuts**:

1. **Overview:** Executive briefing with the `RESTRUCTURE` banner, 6 headline KPIs, interactive 8-slide Story Mode, and drill-down charts.
2. **Business Answers:** All 12 official SQL questions (`Q01`–`Q12`) with direct answers, Previous/Next navigation, charts and expandable SQL evidence.
3. **Analytics:** *Financial Intelligence* (5-filter cube with live `What Changed?` explanation and `Reset`), *City Intelligence*, *Comparison Workspace*, *Experiment Intelligence*, *Customer Intelligence* and *Operational Intelligence*.
4. **Decision Studio:** *Sensitivity & Break-Even* and *Store Network & Fixed Costs* analytical workspaces.
5. **Bonus Insights:** Dedicated showcase for *Daytime Behaviour*, *4-Week Demand Forecast* and *Ask the Data*.
6. **Ask AI:** *Ask NightOwl* interface with the 60-question *Explore Verified Business Questions* library, free-text input and source citations.
7. **Reports:** *CFO Memo & Downloads* (5 report downloads), *Data Trust Center* (`M1`), *AI Judgment & Evaluation* (`M7`) and *Limitations & Methodology*.

| Financial Intelligence | Experiment Intelligence |
|---|---|
| ![Financial Intelligence Dashboard](docs/assets/financial_intelligence.png) | ![Experiment Intelligence Dashboard](docs/assets/experiment_intelligence.png) |

| Ask NightOwl — Verified Strategic Answer |
|---|
| ![Ask NightOwl Assistant](docs/assets/ask_nightowl.png) |

---

## 12. Competition Requirement Coverage

| Requirement | Implementation in NightOwl Intelligence |
|---|---|
| **M1 — Data Quality** | Data Trust Center, cleaning pipeline, UTC→IST conversion, refund linkage and 13/13 reconciliation |
| **M2 — Unit Economics** | Financial Intelligence, cost ledger (incl. zero-order store-nights) and city break-even analysis |
| **M3 — Business Questions** | Twelve verified official SQL answers (`Q01`–`Q12`) across dashboard, CSV and PDF |
| **M4 — Experiment Analysis** | Randomized ITT evaluation (`42,000` users), SRM, balance, Holm adjustments and novelty decay |
| **M5 — Dashboard** | Interactive multi-view Streamlit app with filters, dynamic explanations, Quick Jump and drill-downs |
| **M6 — CFO Memo** | Standalone 1-page A4 executive decision memo (`docs/CFO_MEMO.pdf`) |
| **M7 — AI Judgment** | Documented human oversight, simplified error catches (`AJ-001`–`AJ-023`) and verification records |
| **Bonus — Daytime Behaviour** | Randomized ITT spillover analysis alongside clearly labeled observational comparisons |
| **Bonus — Forecasting** | Historical-origin 4-week forecast, rolling-origin backtesting and financial projection bands |
| **Bonus — Ask the Data** | Evidence-based deterministic assistant with 26 tools, BM25 retrieval and 15/15 security checks |

*Note: Table reflects implemented coverage verified internally against competition specifications, not official judge-awarded scores.*

---

## 13. Technology Stack

Verified against `requirements.txt`, `requirements-dev.txt` and `.github/workflows/ci.yml`:

| Technology | Version | Purpose |
|---|---|---|
| Python | `3.12` (CI) | Data processing, analytics and application logic |
| pandas | `3.1.2` | Data cleaning, transformation and aggregation |
| NumPy | `2.5.5` | Numerical computation |
| DuckDB | `2.0.1` | Embedded analytical warehouse and SQL execution |
| PyArrow | `26.0.1` | Columnar Parquet storage for processed tables |
| SciPy | `1.18.1` | Hypothesis testing and statistical inference |
| statsmodels | `0.15.0` | Clustered OLS and econometric diagnostics |
| Streamlit | `1.69.0` | Interactive business intelligence web application |
| Plotly | `7.2.0` | Interactive data visualizations |
| rank-bm25 | `0.2.2` | BM25 methodology and documentation retrieval |
| ReportLab | `5.2.0` | Vector PDF report generation (`CFO_MEMO`, `ANALYSIS_REPORT`, `OFFICIAL_BUSINESS_ANSWERS`) |
| Pydantic / PyYAML | `2.14.4` / `6.0.5` | Data validation and structured configuration policies |
| pytest | `9.2.0` | Automated unit, integration and regression testing |
| Git & GitHub / Actions | — | Version control and automated Linux CI |
| Streamlit Community Cloud | Free tier | Public HTTPS application hosting |

---

## 14. Project Structure

```text
nightowl-intelligence/
├── .github/workflows/       # GitHub Actions Linux CI (ci.yml)
├── .streamlit/              # Streamlit theme and server configuration
├── ai/                      # Intent router, tools, verified question library, BM25 KB & evals
├── config/                  # Cost policies, cleaning rules, data contracts & city mappings
├── dashboard/               # Streamlit app entry point (app.py), pages, components & styles
├── docs/                    # Final PDFs, methodology docs, AI judgment & screenshot assets
│   ├── assets/              # Optimized dashboard screenshots for documentation
│   ├── ANALYSIS_REPORT.pdf
│   ├── CFO_MEMO.pdf
│   └── OFFICIAL_BUSINESS_ANSWERS.pdf
├── notebooks/               # Supporting exploratory notebooks
├── outputs/                 # Verified public aggregated CSV/JSON outputs & manifest
├── scripts/                 # Reproducible pipeline, evaluation & report-generation scripts
├── sql/                     # Staging, dimensions, facts, marts & Q01–Q12 SQL files
├── src/                     # Cleaning, warehouse, metrics, analytics, forecasting & validation
├── tests/                   # Automated test suite (106 tests)
├── requirements.txt         # Cross-platform production dependencies
├── requirements-dev.txt     # Development & testing dependencies
└── README.md
```

*Restricted local data directories (`data/raw/`, `data/processed/`) and DuckDB binaries are excluded by `.gitignore`.*

---

## 15. Verification & Reliability

| Verification Area | Status | Notes |
|---|---|---|
| Data reconciliation | **13 / 13 PASS** | Row-disposition & financial parity assertions |
| Official SQL answers (`Q01`–`Q12`) | **12 / 12 PASS** | Verified against independent Python/Pandas checks |
| Automated test suite (`pytest`) | **106 / 106 PASS** | Full repository regression suite |
| Clean-checkout application views | **16 / 16 PASS** | Zero exceptions using public tracked artifacts only |
| Quick Jump navigation | **35 / 35 PASS** | All active destinations verified across Groups A–D |
| Report downloads | **5 / 5 PASS** | 3 PDFs + 2 CSVs verified downloadable |
| Verified AI question library | **60 / 60 PASS** | Every curated question executed through actual router |
| AI security evaluation | **15 / 15 PASS** | Guardrails & prompt-injection checks |
| Linux CI (`ubuntu-latest`, Python 3.12) | **PASS** | Automated `pip check` + `pytest -m "not dataset"` |
| Public Streamlit Cloud URL | **PASS (`200 ok`)** | Verified unauthenticated (`/_stcore/health` = `ok`) |

Interactive visual checks across all 11 areas (filters/Reset, Q01–Q12 Prev/Next, Ask NightOwl routing, M1/M7 content rules and Quick Jump) were verified at `1440×900` against the identical `main` application build with zero Python/Streamlit errors or tracebacks.

---

## 16. AI-Assisted Development & Human Judgment

NightOwl Intelligence was guided by human understanding of the business problem, solution planning, system architecture, analytical requirements and management objectives.

AI tools were used as supporting resources for website development, dashboard design, visualization, folder organization, selected analytical scripts, queries, debugging, testing and documentation. AI assistance also helped identify potential failure scenarios, overlooked edge cases and opportunities for improvement.

Suggested changes were evaluated against business requirements, analytical evidence and verification results before acceptance. The project prioritizes reliable calculations, transparent limitations and evidence-based business decisions over unsupported AI-generated conclusions.

See [docs/AI_JUDGMENT_SUMMARY.md](docs/AI_JUDGMENT_SUMMARY.md) and [docs/AI_JUDGMENT.md](docs/AI_JUDGMENT.md) for documented error catches, corrections and verification records.

---

## 17. Management Recommendation

### **RESTRUCTURE — Retain Core Night Delivery and Improve Profitability Before Expansion**

- **Retain core night delivery:** An **85.72%** repeat rate (`79.36%` 28-day cohort) demonstrates real customer demand.
- **Address fixed operating costs:** Positive variable contribution (**+₹48.71/order**) becomes a **−₹6.32 lakh** operating loss after **₹20.61 lakh** in fixed store-night costs.
- **Reconsider blanket free delivery:** The **+14.86%** night-order frequency lift came with a **−30.96%** decline in night variable contribution per assigned customer (far below the **+66.37%** break-even lift).
- **Prioritize near-break-even cities:** Bengaluru (**+3.58%**) and Mumbai (**+19.60%**) require comparatively modest demand improvements.
- **Restructure high-loss markets:** Hyderabad (**+105.02%**) and Gurugram (**+106.24%**) require deep operational, coverage and avoidable-cost reviews before expansion or selective closure.
- **Improve operational efficiency:** Compare delivery speed using equal time thresholds rather than differing SLA promises.

### Conditions Before Expansion

Before expanding night delivery to additional stores or cities, controlled pilots should demonstrate:

- **Improved customer-level profitability:** Night variable contribution per assigned customer improves versus control under ITT analysis.
- **Improved operating profitability:** Total operating contribution improves across piloted store-nights after variable and fixed costs.
- **Sustained customer retention:** Customer repeat rates remain close to baseline.
- **Maintained service quality:** Cancellation rates and delivery speed do not materially deteriorate on comparable time thresholds.

---

## 18. Limitations

- **Limited history:** Post-launch observation covers **56 nights** (`28 Sep – 22 Nov 2026`); annual and festival seasonality cannot be learned.
- **Forecast uncertainty:** Historical-origin backtesting has limited 28-day folds (`2` folds); empirical P10–P90 bands are **not** calibrated 95% prediction intervals.
- **Observational vs. causal:** Promotion usage and adopter comparisons describe associations, not causal effects.
- **Experiment interference:** Shared stores and riders mean SUTVA interference cannot be completely ruled out without dispatch/queue telemetry.
- **SLA comparability:** Day (`10 min`) and night (`15 min`) use different promised delivery windows.
- **Accounting boundary:** Operating contribution excludes corporate overhead and is not company-wide net profit.
- **Missing operational telemetry:** Live rider availability, waiting times, cancellation initiators, refund-recovery splits and lease avoidability are absent from source data.
- **AI assistant scope:** Ask NightOwl operates deterministically over verified tools and documentation for a bounded analytical scope (see frozen held-out score of `20/32`).
- **Free hosting:** Streamlit Community Cloud free tier is subject to inactivity hibernation (~12 hours without traffic) and shared resource limits; waking restores the same public URL.

---

## 19. Run Locally

### Public Dashboard (Immediate — Uses Tracked Aggregates)

No raw dataset or API key is required to run the interactive dashboard.

```bash
git clone https://github.com/aarjupawara/nightowl-intelligence.git
cd nightowl-intelligence
python -m venv .venv
```

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

**Linux / macOS**

```bash
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

### Run Automated Tests

Install development dependencies (includes `pytest==9.2.0`), then run the test suite:

```bash
pip install -r requirements-dev.txt
pytest -q
```

*Note: On a public clone without the external raw dataset, run `pytest -m "not dataset"` (the same command executed by GitHub Actions Linux CI).*

### Rebuild Full Analytical Pipeline (Requires External Dataset)

The restricted raw dataset is **not** stored in this repository. With authorized local access to the raw CSV/JSON inputs in `data/raw/`, the pipeline can be reproduced end-to-end via the scripts in `scripts/` (cleaning → DuckDB warehouse → business answers → experiment & forecasting analytics → public cube export → knowledge base → evaluations → PDF reports). See [docs/DEPLOYMENT_RUNBOOK.md](docs/DEPLOYMENT_RUNBOOK.md) for operational details.

---

## 20. Documentation & Reports

| Document | Description |
|---|---|
| [docs/ANALYSIS_REPORT.pdf](docs/ANALYSIS_REPORT.pdf) | Complete 25-page formatted analytical report with charts and SQL evidence |
| [docs/CFO_MEMO.pdf](docs/CFO_MEMO.pdf) | Standalone 1-page executive decision memo |
| [docs/OFFICIAL_BUSINESS_ANSWERS.pdf](docs/OFFICIAL_BUSINESS_ANSWERS.pdf) | 9-page formatted answers to official questions `Q01`–`Q12` |
| [outputs/business_answers.csv](outputs/business_answers.csv) | Machine-readable verified answers to `Q01`–`Q12` |
| [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md) | Data quality findings, cleaning rules and reconciliation evidence |
| [docs/EXPERIMENT_METHODOLOGY.md](docs/EXPERIMENT_METHODOLOGY.md) | Free-delivery experiment design, ITT, Holm adjustments and diagnostics |
| [docs/FORECASTING_METHODOLOGY.md](docs/FORECASTING_METHODOLOGY.md) | Demand forecasting approach, backtesting and uncertainty bands |
| [docs/AI_COPILOT_ARCHITECTURE.md](docs/AI_COPILOT_ARCHITECTURE.md) | Ask NightOwl routing, tool allowlist and BM25 retrieval design |
| [docs/AI_EVALUATION.md](docs/AI_EVALUATION.md) | Honest multi-suite evaluation results and failure analysis |
| [docs/AI_JUDGMENT_SUMMARY.md](docs/AI_JUDGMENT_SUMMARY.md) | Human oversight, documented mistakes and verification summary |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | Analytical, operational and redistribution limitations |
| [docs/REQUIREMENT_TRACEABILITY.md](docs/REQUIREMENT_TRACEABILITY.md) | Mapping from competition requirements to code, tests and reports |

---

## 21. Author

**Developed by Aarju Mahendra Pawara**  
Artificial Intelligence Student  
India AI Open — Round 2  
Data Analyst (Gen AI) Track  
GitHub: [aarjupawara](https://github.com/aarjupawara)

NightOwl Intelligence was developed as an individual project focused on applying data engineering, business analytics, statistical reasoning and AI-assisted decision support to a real-world business problem.
