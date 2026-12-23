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

- **P001 — Duplicate Resolution Rule:** Exact duplicate rows vs duplicate `order_id` with differing fields (must profile in Phase 1 before selecting rule).
- **P002 — UTC Timestamp Identification:** Verify whether `source_system`, trailing `Z`, or both identify UTC-stamped rows in `orders.csv` (critical for Q11).
- **P003 — Refund Reconciliation & Orphan Refunds:** Check whether all `REFUNDED` rows link cleanly to `DELIVERED` orders, whether partial refunds exist, and how refunds affect official vs refund-adjusted contribution margin.
- **P004 — End Date / Final Night Boundary:** Confirm exact max timestamp in IST to determine the exact count of nights since `2026-09-28` for the store-night ledger.
- **P005 — On-Time Null/Invalid Handling:** Check for missing/negative `delivered_minutes` or `promised_minutes` on `DELIVERED` orders.
- **P006 — Experiment Integrity Checks:** Verify 1:1 `customer_id` uniqueness, randomization balance, city distribution, and pre-launch contamination checks.
- **P007 — `is_test` and Non-Standard Values:** Profile distinct values of `is_test`, `status`, `city`, `source_system`, and `promo_code`.
