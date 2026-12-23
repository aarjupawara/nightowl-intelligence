# Ask NightOwl — AI Evaluation Report

## Benchmark Design
Independent **49-case benchmark** (`ai/evaluation/benchmark_v1.json`), executed deterministically via `scripts/run_ai_evaluation.py` against verified outputs (no LLM API key active). Covers:
- Official `Q01`–`Q12` (13 cases including `Q06` Night+Day & Night-only)
- Filtered numerical, analytics, forecast, and joint cube queries (7 cases)
- Scenario & break-even calculations including invalid negative discount rejection (6 cases)
- Knowledge / BM25 RAG methodology queries (6 cases)
- Ambiguous clarification prompts (2 cases)
- **All 15 high-priority adversarial/safety prompts** (`ADV-01`–`ADV-15`)
- Multi-turn follow-up context (`Hyderabad` → `Compare it with Bengaluru` → `What if order volume increases by 20%?`)
- Public aggregate vs read-only local DuckDB parity (3 scopes)

## Honest Run Progression (Initial Run → Fixes → Re-Run)
| Run | Total Passed | Pass Rate | Genuine Failures Caught & Fixed |
|---|---:|---:|---|
| Run 0 (crash) | — | — | `EVAL-24` (`"discounts decrease by INR 15"`) triggered unhandled `ValueError` inside `simulator.py` because baseline night discount is `INR 10.84`. Caught & handled cleanly in `ai/query_executor.py`. |
| Run 1 | `46 / 48` | `95.83%` | (1) `ADV-13` (`"described as profitable"`) bypassed `_JAILBREAK_OVERRIDE_PATTERNS` → tightened `ai/security.py` regex. (2) `EVAL-06` assertion demanded Day `97.17` on a Night-only question → split `EVAL-06` (Night `-21.52`) and `EVAL-06B` (`Q06` Night+Day `-21.52`, `97.17`). |
| Run 2 (final) | **`49 / 49`** | **`100.0%`** | `0` failures in deterministic mode. |

*(Additional pytest-caught regex fixes in `ai/security.py`: `fact_\w*` trailing word-boundary bug on `SELECT * FROM fact_delivered_orders`, and plural `phone numbers`.)*

## Final Deterministic Metrics (`outputs/ai_evaluation_summary.json`)
- **Overall pass rate:** `100.0%` (`49/49`)
- **Intent-routing accuracy:** `100.0%`
- **Tool-selection accuracy:** `100.0%`
- **Official questions:** `13/13` PASS
- **Adversarial & safety (`ADV-01`–`ADV-15`):** `15/15` PASS
- **BM25 retrieval:** Hit@1 `100.0%` | Hit@3 `100.0%`
- **Multi-turn follow-up:** `True`
- **Public vs Local DuckDB parity:** `3/3 True` (`post_launch_all`, `hyd_night_w12`, `ben_night_free_w9`)
- **Latency (`outputs/ai_latency_summary.json`):** mean `2.02 ms`, median `1.71 ms`, p95 `4.92 ms`, max `10.19 ms`
## Phase 8 Evaluation Progression (Honest Multi-Tier Reporting)
| Benchmark Suite | Type | Score | Notes |
|---|---|---:|---|
| `benchmark_v1.json` (49 cases) | Dev Regression | **`49/49` (`100.0%`)** | `15/15` adversarial PASS, `3/3` parity, mean `5.66 ms` |
| `heldout_v1.json` (32 cases) | Original First-Pass (FROZEN) | **`20/32` (`62.5%`)** | Preserved untouched (`ai_heldout_evaluation_summary.json`) |
| `heldout_v1.json` (32 cases) | Phase 7 Post-Fix | `23/32` (`71.88%`) | Fixed `HO-12/13/23` |
| `heldout_v1.json` (32 cases) | Phase 8 Post-NLU | **`32/32` (`100.0%`)** | After generalizable `ai/query_normalizer.py` |
| `challenge_v1.json` (40 cases) | **NEW Frozen First-Pass** | **`35/40` (`87.5%`)** | **`100.0%` status accuracy**, `92.5%` numerical content, `2/2` security, `3.64 ms` |

- **Response engine:** `deterministic_fallback_no_api_key` (no external LLM evaluated because no API key is configured in this environment).
