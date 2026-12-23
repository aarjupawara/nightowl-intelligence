# Forecasting Methodology & Limitations (Bonus 2)

- **Target:** Daily delivered night-order count (`00:00–04:00` IST).
- **History:** `56` post-launch days (`2026-09-28..2026-11-22`, zero-order days preserved; trailing refund-only `2026-11-23` excluded).
- **Horizon:** `28` future days relative to dataset cutoff (`2026-11-23..2026-12-20`).
- **Candidates (`src/forecasting/models.py`):** `naive_last`, `seasonal_naive_7`, `moving_avg_7`, `ses` (`SimpleExpSmoothing`), `trend_weekday_ols` (ridge-stabilized). Nonnegative enforced; safe fallbacks on fit errors.
- **Validation (`src/forecasting/backtesting.py`):** Expanding-window chronological rolling-origin (`min_train_days=21`, step `7`, horizons `7/14/28`). Metrics: MAE, RMSE, WAPE (`None` if denominator = 0), Bias.
- **Model Selection (Parsimony Rule):** Simplest model within `0.5 pp` of lowest `h=14` WAPE → **`moving_avg_7`** selected for all 4 cities (`COMPANY` `h=14` WAPE = **`3.957%`**; cities `6.54%–8.46%`).
- **Coherence & Uncertainty:** Bottom-up sum of city forecasts equals Company base forecast (`14,151.76` orders / 28d). Sensitivity bands (`low`: `12,138.84`, `high`: `15,502.48`) use empirical `P10/P90` rolling-origin relative errors directly from Company residuals — **NOT calibrated 95% prediction intervals**.
- **Financial Translation:** Constant observed night unit economics applied to forecast orders (`16 × 28 × ₹2,300 = ₹1,030,400` fixed cost → `-₹341,174.01` base 28-day operating contribution).
