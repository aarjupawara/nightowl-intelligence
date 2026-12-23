# NightOwl Intelligence V7.0 — Phase 0 Implementation Report

**Status:** Phase 0 Completed — Stopped awaiting user approval to begin Phase 1.  
**Date:** 2026-12-23 (IST)

---

## A. Executive Summary

Phase 0 successfully established the engineering, analytical, repository, environment, dataset, configuration, documentation, testing, CI, and UI skeleton foundation for **NightOwl Intelligence V7.0** (`Turning Late-Night Orders into Sustainable Business Decisions.`).

- Public GitHub repository created and connected (`main` branch).
- Local Python 3.12.4 virtual environment (`.venv`) configured with 128 pinned packages (`requirements.txt`), passing `pip check` with zero broken dependencies.
- Official **Zippto Night Owl v1.1** dataset downloaded cleanly, integrity-checked (CRC + SHA-256), safely extracted to git-ignored `data/raw/`, and verified against `README.md`, `questions.md`, `cost_sheet.json`, `cost_rider_by_hour.csv`, and `stores.csv`.
- No data cleaning, deduplication, financial modeling, or experiment analysis was executed in Phase 0.
- All 7 foundation `pytest` checks passed (`7 passed in 7.71s`).
- Streamlit application skeleton passed both `AppTest` (`0` exceptions, `9` navigation pages) and a live HTTP health probe (`200 ok`).

## B. Actual Workspace Path

- `C:\NightOwl-Intelligence` (initially empty before Phase 0 setup).

## C. Hardware and Software Environment

| Component | Verified Value |
|---|---|
| Operating System | Microsoft Windows 11 Home Single Language, v10.0.26300 (64-bit) |
| CPU | 12th Gen Intel(R) Core(TM) i5-12450H (8 cores, 12 logical processors) |
| Total / Free RAM | **7.65 GB total / 0.75 GB free at inspection time** |
| Disk (`C:`) | 180.41 GB used / 295.11 GB free |
| Python | 3.12.4 (`C:\Program Files\Python312\python.exe`) |
| Virtual Environment | `C:\NightOwl-Intelligence\.venv` (Python 3.12.4, pip 26.3.1) |
| Git | `2.47.1.windows.2` (`user.name=Aarju SVNIT`, `user.email=aarjupawara1125@gmail.com`) |
| GitHub CLI | `gh 2.108.0` (authenticated as `aarjupawara`, scopes: `gist`, `read:org`, `repo`, `workflow`; tokens never printed) |

**Hardware constraint identified:** Only 0.75 GB of free RAM was available during inspection on a 7.65 GB machine. The architecture strictly uses DuckDB + Parquet (avoiding redundant full Pandas copies, heavy ML/DL frameworks, and local servers).

## D. GitHub Repository

- **Repository URL:** https://github.com/aarjupawara/nightowl-intelligence
- **Visibility:** `PUBLIC`
- **Created At (UTC):** `2026-12-23T07:19:07Z`
- **Default Branch:** `main`
- **Remote (`origin`):** `https://github.com/aarjupawara/nightowl-intelligence.git`
- **Commit Hash:** Generated and pushed in Task L (reported in final response and verifiable via `git log -1` / GitHub `main`).

## E. Created Project Directory Tree

```text
C:\NightOwl-Intelligence\
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml
├── .streamlit/config.toml
├── DECISIONS.md
├── PROGRESS.md
├── PROJECT_SPEC.md
├── README.md
├── pyproject.toml
├── requirements.txt
├── ai/
│   ├── __init__.py
│   ├── evaluation/.gitkeep
│   └── knowledge_base/.gitkeep
├── config/
│   ├── cost_policies.yaml
│   ├── data_sources.yaml
│   ├── metric_definitions.yaml
│   └── project.yaml
├── dashboard/
│   ├── __init__.py
│   ├── app.py
│   ├── assets/.gitkeep
│   ├── components/__init__.py
│   ├── pages/.gitkeep
│   └── styles/.gitkeep
├── data/
│   ├── processed/.gitkeep          (contents ignored)
│   ├── quarantine/.gitkeep         (contents ignored)
│   ├── raw/.gitkeep                (official dataset extracted locally, ignored)
│   └── sample/.gitkeep
├── docs/
│   ├── AI_JUDGMENT.md
│   ├── LIMITATIONS.md
│   ├── PHASE0_IMPLEMENTATION_REPORT.md
│   └── REQUIREMENT_TRACEABILITY.md
├── notebooks/.gitkeep
├── outputs/.gitkeep
├── scripts/
│   ├── download_dataset.py
│   └── inspect_sources.py
├── sql/
│   ├── business_questions/.gitkeep
│   ├── dimensions/.gitkeep
│   ├── facts/.gitkeep
│   ├── marts/.gitkeep
│   └── staging/.gitkeep
├── src/
│   ├── __init__.py
│   ├── config_loader.py
│   ├── analytics/__init__.py
│   ├── cleaning/__init__.py
│   ├── decision_engine/__init__.py
│   ├── forecasting/__init__.py
│   ├── ingestion/__init__.py
│   ├── metrics/__init__.py
│   ├── validation/__init__.py
│   └── warehouse/__init__.py
└── tests/
    └── test_foundation.py
```

## F. Installed Core Dependencies & Verified Versions

Pinned full freeze saved to [requirements.txt](../requirements.txt) (128 packages). Key core packages:

| Package | Verified Version | Smoke Check Result |
|---|---|---|
| `pandas` | `3.1.2` | DataFrame sum = `15` |
| `numpy` | `2.5.5` | Mean = `20.0` |
| `duckdb` | `2.0.1` | In-memory SQL `SELECT 1 + 1` → `2` |
| `pyarrow` | `26.0.1` | Table created (`2` rows) |
| `scipy` | `1.18.1` | `ttest_ind` p-value = `0.2879` |
| `statsmodels` | `0.15.0` | Imported cleanly |
| `streamlit` | `1.69.0` | `AppTest` + HTTP `/_stcore/health` `200 ok` |
| `plotly` | `7.2.0` | `go.Figure` bar chart (`1` trace) |
| `pytest` | `9.2.0` | `7 passed in 7.71s` |
| `pyyaml` | `6.0.5` | YAML configs loaded cleanly |
| `pydantic` | `2.14.4` | Imported cleanly |
| `rank-bm25` | `0.2.2` | 3-doc query scores `[0.5108, 0.0, 0.0]` (`ok: True`) |
| `jupyter` / `jupyter_core` | `1.1.1` / `5.9.1` | Imported cleanly |
| `reportlab` | `5.2.0` | Imported cleanly |
| `tzdata` | `2026.6` | `ZoneInfo("Asia/Kolkata")` verified |

`pip check`: **No broken requirements found.**

## G. Dataset Download & Verification Status

- **Official URL:** `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip`
- **Status:** Downloaded, ZIP CRC check passed, safe path-traversal validation passed, extracted into `data/raw/` (git-ignored).
- **Archive size:** `9,098,609` bytes
- **Archive SHA-256:** `51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e`
- **Manifest:** `data/raw/download_manifest.json` (local, git-ignored).
- **Reproducible script:** [scripts/download_dataset.py](../scripts/download_dataset.py).

## H. Actual File Inventory, Sizes, Row Counts & Schema Headers

| File | Size (bytes) | Data Rows | Columns / Header | SHA-256 |
|---|---:|---:|---|---|
| `orders.csv` | 36,922,116 | 340,249 | `order_id, customer_id, store_id, rider_id, city, created_at, source_system, status, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes, is_test` | `edc4f4fe34450a0651fdc2e34a60a2aca5d440c7de36e5461391f58b191b643a` |
| `customers.csv` | 1,172,579 | 42,000 | `customer_id, city, signup_date` | `27f8a912c85715843d158ba13d9fd1bff4f69c5de262e88b216a5da3da02323a` |
| `experiment_assignment.csv` | 1,260,629 | 42,000 | `customer_id, experiment_group, assigned_at` | `93f293de82d980d78f0d2a9793a25604db3c3939819ba5575467c3433e50a721` |
| `riders.csv` | 4,094 | 240 | `rider_id, city` | `08f1467ad0ae74ebe0b993a83b5646badde1343a4dbf73bbf1af531f36f2bfa9` |
| `stores.csv` | 628 | 28 | `store_id, city, night_enabled` (4 cities × 7 stores; 16 `True`, 12 `False`) | `1cb786716e2d85a68eefa7f1b2af90df827f821b33f6dbe6423703759534adfc` |
| `cost_rider_by_hour.csv` | 208 | 24 | `hour, rider_cost_per_order` | `4f8ba6517b8b0ee5b9c973fd2251528237cc6de68f49ccd79a35f2b010ec9340` |
| `cost_sheet.json` | 324 | JSON | 4 keys (see Section I) | `fc6edd8559a59e517c8d1db386a632f9e3e6b2519b9c3c671a541ebe90a920e7` |
| `questions.md` | 1,811 | 22 lines | Official 12 business questions & definitions | `182127572eda790da460d73f006decd3d777f2bfa7633bf92853fa56c13bb916` |
| `README.md` | 810 | 11 lines | Official v1.1 dataset documentation | `a26302af0458a483b89f3dcfd8d970adb097de0d5f43f3168236ec2bae2c2107` |

**Raw sample observations (no cleaning performed yet):**
- `orders.csv` sample row 1 shows `city='Gurugram'`, `created_at='2026-08-24T13:17:47Z'`, `source_system='legacy_pos'`.
- `orders.csv` sample row 2 shows `city='mumbai'` (lowercase), `created_at='2026-11-10 18:02:19'`, `source_system='app'`.

## I. Actual `cost_sheet.json` & Rider Cost Table

```json
{
  "gross_margin_on_goods": 0.22,
  "packaging_cost_per_order": 7.0,
  "night_store_cost_per_store_per_night_inr": 2300.0,
  "notes": "Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."
}
```

`cost_rider_by_hour.csv` (24-hour coverage, hours `0–23`):
- Hours `0, 1, 2, 3`: **INR 58.00 / order**
- Hours `4, 5, 22, 23`: **INR 42.00 / order**
- Hours `6–21`: **INR 34.00 / order**

## J. Official Dataset Definitions & Discrepancies

- **Dataset version:** `v1.1` (README notes data files are unchanged from `v1`; adds `questions.md` and `README.md`).
- **Expected vs. actual costs:** Exact match (`0.22`, `7.0`, `2300.0`, full 24h rider table).
- **Wording nuance documented (`DECISIONS.md` A003):** `cost_sheet.json` notes say "spread over that store-night's orders," while `questions.md` Q6 explicitly specifies **"including store-nights with no orders."** Our architecture keeps all eligible store-nights (`night_enabled = True`, every night since `2026-09-28 00:00 IST`), including zero-order nights, per Q6.
- **Expected vs. actual raw row count:** Expected ~340,000; actual `orders.csv` has **340,249** data rows.

## K. Configuration Files Created

- `config/project.yaml` — Identity, timezone (`Asia/Kolkata`), launch date, night hours, entities, paths, theme palette.
- `config/data_sources.yaml` — Official URL, archive hash, per-file schema/row count/SHA-256 registry.
- `config/cost_policies.yaml` — Verified source cost parameters, rider cost band summary, night-store eligibility (`16` of `28` stores).
- `config/metric_definitions.yaml` — Confirmed formulas + explicitly marked `pending` edge-case policies awaiting Phase 1 profiling.
- `src/config_loader.py` — Minimal YAML loader utility.

## L. Documentation Created

- `README.md`
- `PROJECT_SPEC.md`
- `PROGRESS.md`
- `DECISIONS.md`
- `docs/AI_JUDGMENT.md` (real verification catches `AJ-001` through `AJ-005`; zero fabricated errors)
- `docs/REQUIREMENT_TRACEABILITY.md`
- `docs/LIMITATIONS.md`
- `docs/PHASE0_IMPLEMENTATION_REPORT.md` (this report)

## M. Test Execution Results

Command: `.venv\Scripts\python.exe -m pytest`

| Outcome | Count | Details |
|---|---:|---|
| Passed | **7** | `test_required_directories_exist`, `test_required_dependencies_importable`, `test_project_config_loads_and_matches_official_definitions`, `test_timezone_and_launch_timestamp_valid`, `test_cost_and_metric_configs_load`, `test_duckdb_in_memory_query`, `test_local_dataset_manifest_and_source_hashes` |
| Failed | 0 | — |
| Skipped | 0 | (CI workflow `.github/workflows/ci.yml` runs `pytest -m "not dataset"` without requiring raw data) |

Duration: `7.71s`.

## N. Streamlit Smoke-Test Result

- **`AppTest` smoke check:** `exception: 0`, `title_ok: True`, `radio_options: 9`.
- **Live HTTP health check (`/_stcore/health`):** `HTTP_HEALTH: 200 ok` on `http://127.0.0.1:8511` after adding `[browser] gatherUsageStats = false` to `.streamlit/config.toml` and isolating `USERPROFILE` during headless sandbox execution; server stopped cleanly afterwards.
- **No fabricated KPIs:** UI displays only verified configuration values, local raw-data availability (`9/9` files), and Phase 0 skeleton status.

## O. Git Status & Push Result

- Executed in Task L; verified clean working tree, `main` branch tracking `origin/main`, and zero ignored/sensitive files staged. Exact commit hash and push output are reported in the final assistant response.

## P. Security & Data-Sharing Checks

- `git check-ignore -v` confirmed ignored: `data/raw/orders.csv`, `data/raw/zippto_night_owl_v1.1.zip`, `data/raw/download_manifest.json`, `.env`, `.venv/`, `.streamlit/secrets.toml`, `*.parquet`, `*.duckdb`.
- No API keys, tokens, credentials, raw CSVs, customer-level files, or local databases are staged or committed.
- `gh auth status` token was masked and never printed to logs or files.

## Q. Actual Blockers & Unresolved Issues

- **Blockers:** None for Phase 0 completion.
- **Operational note:** Free RAM was `0.75 GB / 7.65 GB` at inspection time; close heavy background apps before large profiling runs if needed, and keep DuckDB/Parquet as the primary engine.
- **Unresolved analytical policies (intentionally deferred to Phase 1/2):** `P001`–`P007` in `DECISIONS.md` (duplicate resolution rule, UTC row criterion for Q11, orphan/partial refund rules, final night boundary, on-time null handling, experiment integrity checks, distinct categorical anomaly profiling).

## R. Decisions Made & Reasons

See [DECISIONS.md](../DECISIONS.md) (`D001`–`D005`, `A001`–`A004`, `P001`–`P007`). Key decisions: DuckDB + Parquet for 8 GB RAM efficiency, Python 3.12 + `tzdata` for deterministic IST handling on Windows, excluding unverified raw data from Git, lightweight BM25/SQL hybrid AI design, and CI decoupled from raw data via `@pytest.mark.dataset`.

## S. Phase 0 Completion Checklist

- [x] Task A: System & workspace inspected
- [x] Task B: Git (`main`) & public GitHub repo created and verified
- [x] Task C: Clean modular directory structure created
- [x] Task D: Robust `.gitignore` & `.env.example` created and verified
- [x] Task E: `.venv` created, core packages installed, `pip check` & smoke checks passed
- [x] Task F: Official dataset downloaded, checksummed, safely extracted
- [x] Task G: Lightweight source verification completed (`README.md`, `questions.md`, cost files, `stores.csv` read)
- [x] Task H: Centralized YAML config system created
- [x] Task I: Initial documentation, AI judgment log, traceability, limitations created
- [x] Task J: Foundation pytest suite & GitHub Actions CI workflow created and passed
- [x] Task K: Minimal Streamlit skeleton created and smoke-tested (`HTTP 200 ok`)
- [x] Task L: Initial commit and push to GitHub `main` (executed immediately following report generation)

## T. Recommended Phase 1 Investigation Tasks

1. **Deep schema & anomaly profile of `orders.csv`:** Distinct values of `status`, `is_test`, `source_system`, `city` spellings, `promo_code`; null counts; negative/zero `gmv`, `discount`, `delivery_fee`, `promised_minutes`, `delivered_minutes`.
2. **Duplicate audit (Q10 foundation):** Separate exact full-row duplicates from duplicate `order_id` rows with differing columns; inspect `REFUNDED` rows sharing `order_id` with `DELIVERED` rows so refunds are NEVER wrongly dropped as duplicates!
3. **Timestamp & UTC audit (Q11 foundation):** Cross-tabulate `source_system` vs ISO `Z` suffix vs datetime format, verify min/max IST timestamps, and determine the exact post-launch night date spine (`2026-09-28` to max date).
4. **Refund linkage audit:** Check 1:1 / 1:many refund relationships, orphan refunds (no matching `DELIVERED` order), refund amounts vs original `gmv`, and partial vs full refunds.
5. **Dimension & experiment integrity audit:** PK uniqueness and FK coverage for `customers.csv`, `stores.csv`, `riders.csv`, and `experiment_assignment.csv` (including pre-launch balance & group counts).
6. **Build Data Trust Engine & DuckDB warehouse:** Quarantine table with explicit reason codes, cleaned fact tables, eligible store-night ledger (including zero-order nights), and M1 quality audit report.
