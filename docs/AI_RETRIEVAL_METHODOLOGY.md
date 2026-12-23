# Ask NightOwl — BM25 Knowledge Retrieval Methodology

## Corpus
Built reproducibly via `scripts/build_knowledge_base.py` → `ai/knowledge_base/chunks.json`:
- **36 curated chunks** across **12 authoritative markdown documents** (`docs/METRIC_CATALOG.md`, `FINANCIAL_METHODOLOGY.md`, `EXPERIMENT_METHODOLOGY.md`, `EXPERIMENT_RESULTS.md`, `DATA_CLEANING_METHODOLOGY.md`, `CLEANING_DECISION_REGISTRY.md`, `FORECASTING_METHODOLOGY.md`, `STRATEGIC_RECOMMENDATIONS.md`, `BUSINESS_ANSWERS.md`, `LIMITATIONS.md`, `AI_JUDGMENT.md`, `WAREHOUSE_ARCHITECTURE.md`) plus **7 concise domain primer chunks**.
- Excludes raw data, `.env`, secrets, logs, and obsolete files.
- Section headings preserved alongside `chunk_id`, `doc_path`, `section_heading`, `data_version`, `metric_ids`, and `source_priority`.

## Retrieval Engine
- **Library:** `rank-bm25` (`BM25Okapi` for production corpus `N >= 5`; **`BM25Plus` small-corpus IDF safeguard** when `N < 5`, directly mitigating the Phase 0 finding `AJ-005` where standard `BM25Okapi` IDF collapsed to `0.0` on a 2-document corpus).
- **Important distinction:** BM25 is **lexical retrieval**, NOT dense vector embedding search.
- **Query processing:** Lowercase tokenization, stopword removal, domain synonym expansion (`itt`, `aov`, `sla`, `ci`, `margin`, `empty`, `novelty`, `wape`, `idle`, `refunds`, etc.).
- **Relevance gate:** Minimum score threshold (`1.2`) prevents returning irrelevant passages on out-of-domain queries.

## Retrieval Evaluation (`outputs/ai_retrieval_evaluation.csv`)
- **8 test queries** (7 methodology/limitation queries + 1 unrelated nonsense query):
- **Hit@1:** `100.0%` (`8/8`) | **Hit@3:** `100.0%` (`8/8`) | Unrelated query properly returned `0` hits (abstained).
