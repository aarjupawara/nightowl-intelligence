# NightOwl Intelligence V7.0 — Decisions Log

## Architecture & Engineering Decisions

### D001 — Single-Node DuckDB + Parquet Warehouse
- **Status:** Accepted (Phase 0)
- **Context:** Dataset `orders.csv` is ~36.9 MB (340,249 rows). Development machine has 7.65 GB total RAM (0.75 GB free during initial check).
- **Decision:** Use DuckDB (in-process SQL engine) + Parquet files instead of Postgres, Spark, or loading full redundant Pandas DataFrames.
- **Rationale:** Zero server setup, reproducible SQL matching M3 competition requirements, fast columnar aggregations, low memory footprint, easy for judges to run locally.

### D002 — Python 3.12 Local Virtual Environment (`.venv`) + `tzdata`
- **Status:** Accepted (Phase 0)
- **Context:** System has Python 3.12.4 at `C:\Program Files\Python312\python.exe`. Windows does not bundle IANA timezone data for Python's `zoneinfo`.
- **Decision:** Create `.venv` with Python 3.12.4 and include `tzdata` alongside core analytical packages (`pandas`, `numpy`, `duckdb`, `pyarrow`, `scipy`, `statsmodels`, `streamlit`, `plotly`, `pytest`, `pyyaml`, `pydantic`, `rank-bm25`, `jupyter`, `reportlab`).
- **Rationale:** Guarantees deterministic `Asia/Kolkata` timezone handling on Windows and reproducible environments across machines.

### D003 — Official Dataset Excluded from Git
- **Status:** Accepted (Phase 0)
- **Context:** Redistribution permissions for `zippto_night_owl_v1.1.zip` are not explicitly confirmed in the dataset README.
- **Decision:** Ignore `data/raw/*`, `data/processed/*`, `data/quarantine/*`, `*.duckdb`, and `*.parquet` in `.gitignore`. Provide reproducible `scripts/download_dataset.py` with SHA-256 checksum verification and safe ZIP extraction.
- **Rationale:** Prevents unauthorized raw/customer-level data commits while keeping full reproducibility.

### D004 — Lightweight Hybrid AI Architecture (Planned)
- **Status:** Accepted (Phase 0)
- **Decision:** Plan `Ask NightOwl` using approved SQL tools, `rank-bm25` retrieval over verified docs/SQL, deterministic scenario functions, and optional grounded LLM explanations (no vector DB, no separate backend API server, no deep learning).
- **Rationale:** Lower hallucination risk, auditable citations, zero extra infrastructure, runs comfortably within 8 GB RAM.

### D005 — CI Workflow Decoupled from Raw Data
- **Status:** Accepted (Phase 0)
- **Decision:** Mark dataset-dependent tests with `@pytest.mark.dataset` so GitHub Actions CI runs `pytest -m "not dataset"` cleanly without requiring raw datasets or secrets.
- **Rationale:** Keeps public CI green and honest without faking or bundling unauthorized data.

## Confirmed Official Definitions (Verified Against Source Files)

### A001 — Cost Sheet Verification
- **Source:** `data/raw/cost_sheet.json` (SHA-256 `fc6edd8559a59e517c8d1db386a632f9e3e6b2519b9c3c671a541ebe90a920e7`)
- Verified: `gross_margin_on_goods = 0.22`, `packaging_cost_per_order = 7.0`, `night_store_cost_per_store_per_night_inr = 2300.0`.
- Formula note: `Net revenue = 22% of (GMV - discount) + delivery fee`.

### A002 — Rider Cost Coverage Verification
- **Source:** `data/raw/cost_rider_by_hour.csv` (SHA-256 `4f8ba6517b8b0ee5b9c973fd2251528237cc6de68f49ccd79a35f2b010ec9340`)
- Verified: Complete 24-hour coverage (hours `0` through `23`). Hours `0–3` = ₹58.0, hours `4–5` & `22–23` = ₹42.0, hours `6–21` = ₹34.0.

### A003 — Zero-Order Store-Night Inclusion
- **Source:** `data/raw/questions.md` (Q6) vs `cost_sheet.json` notes
- Note: `cost_sheet.json` phrases cost as "spread over that store-night's orders," while `questions.md` Q6 explicitly specifies "including store-nights with no orders." We will allocate total fixed night-store cost across ALL eligible store-nights (`stores.csv` where `night_enabled = True`, every night `00:00–04:00` IST since `2026-09-28`), including zero-order store-nights, and document store-night grain vs order-level contribution reconciliation transparently in Phase 2.

### A004 — Store Count & Night Eligibility
- **Source:** `data/raw/stores.csv` (28 rows)
- Verified: 4 cities × 7 stores = 28 stores total; 4 `night_enabled = True` per city = 16 night-enabled stores.

## Pending Analytical Decisions (To Resolve in Phase 1/2)

- **P001 — Duplicate Resolution Rule (APPROVED `CLN-004`):** Deduplicated within `(order_id, status, business_event_fingerprint)`, preferring `app` (native IST) → exact canonical city → lowest `raw_row_num`. Q10 official count = **`3,702`** (`1,133` exact + `2,569` additional semantic).
- **P002 — UTC Timestamp Identification (APPROVED `CLN-001`):** `ISO_UTC_Z` == `source_system = 'legacy_pos'` == **`102,224`** exact rows (`0` mismatches).
- **P003 — Refund Reconciliation & Orphan Refunds (APPROVED `CLN-005`):** Strict terminal `-R` strip links **`10,005 / 10,005` (100%)** deduped refund events cleanly to non-test `DELIVERED` parents (`0` orphans, `0` aggregate over-refunds). Deduped refund magnitude: **`INR 3,374,553.45`**. Official formula preserved unchanged; refund-adjusted sensitivity reported separately in Phase 3+ (`CLN-008`).
- **P004 — End Date / Final Night Boundary (CONFIRMED `CLN-006`):** `2026-11-23` holds **`36` refund-only rows** (`0` `DELIVERED`). True order window is `2026-08-03..2026-11-22` (`112` days; **`56` post-launch nights** × `16` stores = **`896` eligible store-nights** = `INR 2,060,800`).
- **P005 — On-Time Null/Invalid Handling (CONFIRMED):** `0` null or `<= 0` `promised_minutes` / `delivered_minutes` on `DELIVERED` orders.
- **P006 — Experiment Integrity Checks (CONFIRMED):** `42,000` unique customers (1:1 with `customers.csv`), all assigned `2026-09-28`. `free_delivery`: `21,098`, `control`: `20,902`. SRM `χ² = 0.9147, p = 0.3389` (no SRM). City balance `χ² = 2.4062, p = 0.4925`. Compliance proxy: `100%` zero fee in `free_delivery`, `0%` in `control`.
- **P007 — `is_test` and Non-Standard Values (CONFIRMED `CLN-003`):** `is_test` has only `True` (`917`: `886` DELIVERED, `31` CANCELLED) and `False` (`339,332`). `100%` of orphan `customer_id` (`917`) and `discount > gmv` (`171`) belong to `is_test = True`.

### D006 — Public-Compatible Joint Aggregate Cube for M5 Filtering & Ask NightOwl
- **Status:** Accepted (Phase 6; expanded to 5 active hour bands in Phase 7; 46/46 verified in Phase 8)
- **Decision:** Export a compact, privacy-safe 576-row cube (`city × day/night × hour_band × week × experiment_group`) plus 32-row store-night ledger cube and 71-row exact distinct-customer repeat-rate lookup table so all 6 mandatory M5 metrics and Ask NightOwl work in public aggregate mode without git-ignored raw/DuckDB files (`46/46` DuckDB parity PASS).
- **Rationale:** Satisfies public deployment requirements while preventing non-additive distortion of repeat rates or causal attribution of shared fixed store-night costs.

### D007 — Generalizable Query Normalizer Positioned Strictly After Security Gate
- **Status:** Accepted (Phase 8)
- **Decision:** Add `ai/query_normalizer.py` (unicode, currency, abbreviations, controlled `difflib` domain vocab with protected tokens & apostrophe preservation) executed *after* `ai/security.py` raw attack inspection.
- **Rationale:** Improved held-out regression from `23/32` to `32/32` and achieved `35/40 (87.5%)` first-pass on a brand-new frozen challenge set with zero heavy ML dependencies and zero security bypass risk.

### D008 — Light Pastel SaaS UI/UX Redesign with Horizontal Top Nav & Collapsed Legacy Jump
- **Status:** Accepted (Phase 8.5)
- **Decision:** Replace dark `#0B1120` layout and flat 9-item sidebar with a clean light pastel design system (`#F7F8FC`, `#FFFFFF`, `#A99BE8`/`#A8DCC9`/`#A7C7ED`/`#F2B8B5`/`#F5D6A0`), 7-item horizontal top nav (`Overview`, `Business Answers`, `Analytics`, `Decision Studio`, `Bonus Insights`, `Ask AI`, `Reports`), and 3-level progressive disclosure (`20 → 0` always-visible clutter tables). Retain a collapsed sidebar Quick Jump radio synced via pending session state to preserve 100% compatibility with existing `AppTest` checks.
- **Rationale:** Elevates executive clarity and first-minute judge comprehension without modifying a single analytical definition or breaking regression tests.
