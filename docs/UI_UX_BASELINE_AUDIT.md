# NightOwl Intelligence — UI/UX Baseline Audit (Pre-Redesign, Phase 8.5 Task A)

**Inspected baseline:** Commit `1e2af7478d80329642f1b5091b27ae402e40b474` (9 Streamlit pages, dark `#0B1120` theme).

## Concrete Findings Identified
1. **Heavy dark aesthetic & low editorial warmth:** Midnight navy (`#0B1120`) + saturated indigo/cyan/red blocks felt like a technical monitoring console rather than a calm executive business intelligence platform.
2. **Flat cramped sidebar navigation:** Nine equally weighted technical labels inside `st.sidebar.radio("Navigation (Planned Modules)", ...)` — stale subtitle, no grouping between executive views, analytics, bonuses, and reports.
3. **Excessive always-visible tables (`20` tables across 9 pages):**
   - `Financial Intelligence`: 2 visible (`store_break_even`, `promotion_performance`)
   - `Experiment Intelligence Lab`: 3 visible (`results`, `econ`, `obs_spill`)
   - `Customer Intelligence`: 3 visible (`segs`, `promo_r`, `ret`)
   - `Operational Intelligence`: 2 visible (`op_sum`, `post_event_14d_reorder`)
   - `Decision Studio`: 5 visible (`comp_s`, `scenarios`, `be`, `fee`, `sn`)
   - `Verified Business Answers`: 1 dense table
   - `Data Trust Center`: 4 visible (`assert_df`, `bq_df`, `sn_df`, `audit_df`)
4. **Hover-only visualizations:** Charts lacked click-to-drill-down (`on_select="rerun"`) or paired selection drill-down panels for cities, weeks, heatmaps, cohorts, forecast, and experiment groups.
5. **Missing 3-level progressive disclosure & story headings:** Generic chart titles (`"City Operating Contribution..."`) lacked explicit *What happened? / Why it matters? / Recommended action / Evidence* structure.
6. **Missing dedicated `Bonus Insights` ("Beyond the Questions") page** & **unified `Reports & Evidence` hub** consolidating PDFs, Data Trust, AI Judgment & Limitations.
7. **Repeated inline Plotly layout dicts:** Dark `PLOTLY_LAYOUT` duplicated independently across 8 component files rather than centralized in a shared theme module.
8. **Stale/technical micro-copy:** Raw filenames and internal jargon surfaced prominently before plain-English business answers.

## Target Redesign Architecture (Phase 8.5)
- Clean light pastel SaaS theme (`#F7F8FC` canvas, `#FFFFFF` cards, `#263247` text, pastel series + accessible dark text).
- Functional horizontal top navigation: **Overview · Business Answers · Analytics · Decision Studio · Bonus Insights · Ask AI · Reports** (with crisp sub-navigation for Analytics & Reports).
- Consistent global filter toolbar beneath nav (`City`, `Hour band`, `Week`, `Experiment group`, active chips, Reset).
- Native Plotly `on_select="rerun"` drill-downs + explicit fallback selectors + reset selection.
- Target visible table reduction: **20 → ≤ 2** concise summary tables (keeping **100%** of exact numerical tables inside expandable *View underlying data* / *Download CSV* panels!).
