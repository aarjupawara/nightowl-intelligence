# Ask NightOwl — Hybrid AI Copilot Architecture (Bonus 3)

## Design Principle
**The AI is never the source of financial truth.** Every number comes from verified curated outputs, approved read-only analytical tools, or deterministic calculation engines (`src/decision_engine/simulator.py`, `src/decision_engine/strategy.py`, `src/decision_engine/copilot_tools.py`). No unrestricted text-to-SQL agent, vector DB, or separate backend API is used.

## Four Primary Routes
1. **Route 1 — Numerical Analytical Questions:** Deterministic routing to 26 allowlisted tools (`ai/tool_registry.py`), including locked official `Q01`–`Q12`.
2. **Route 2 — Knowledge & Methodology Questions:** `rank-bm25` lexical retrieval (`ai/retrieval.py`) over curated versioned documentation chunks (`ai/knowledge_base/chunks.json`).
3. **Route 3 — Scenario & Decision Questions:** Parameter extraction + strict validation → deterministic simulator, break-even, and store-closure engines.
4. **Route 4 — Unsupported, Ambiguous, or Blocked Questions:** Abstention with explanation, focused clarification, or hard security rejection.

## Execution Flow
`User Input` → `ai/security.py` (SQL/secret/PII/jailbreak gate) → `ai/intent_router.py` (aliases, entities, QIDs, follow-up context) → `ai/parameter_validator.py` (strict bounds & logical contradictions) → `ai/query_executor.py` (`public_aggregate` default or read-only `local_duckdb` parity) / `ai/retrieval.py` → `ai/fallback.py` (authoritative prose, zero API key required) + optional `ai/provider_adapter.py` (append-only explanation, never alters numbers) → `ai/security.py` output scrubber → `CopilotResponse` rendered in `dashboard/components/ask_nightowl.py`.

## Dual Execution Modes
- **Public Aggregate Mode (default):** Reads committed safe aggregate CSV/JSON files (`outputs/public_filter_cube.csv`, `outputs/public_store_night_ledger_cube.csv`, `outputs/public_repeat_rate_lookups.csv`, etc.). Zero dependency on git-ignored raw CSV, Parquet, or `.duckdb` files.
- **Local Warehouse Mode (optional):** Opens `data/processed/nightowl.duckdb` read-only with parameterized queries; parity verified against public mode across 3 test scopes (`outputs/ai_evaluation_summary.json`).

## Optional LLM Integration
`ai/provider_adapter.py` supports `OPENAI_API_KEY` or `GEMINI_API_KEY` via stdlib `urllib.request` with an 8-second timeout and graceful fallback. When absent (current environment: **no API key configured**), Ask NightOwl runs transparently in **API-Independent Deterministic Mode** — never pretending an LLM is active.
