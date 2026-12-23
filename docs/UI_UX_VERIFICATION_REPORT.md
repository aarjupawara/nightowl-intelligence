# UI/UX Verification Report (Phase 8.5)

## Summary of Table Reduction (Task H)
| Page | Always-Visible Tables Before | Always-Visible Tables After | Where Exact Data Lives |
|---|---:|---:|---|
| Financial Intelligence | 2 | **0** | Expandable *View underlying data* + CSV download |
| Experiment Intelligence | 3 | **0** | Expandable *View complete ITT results* + JSON diagnostics |
| Customer Intelligence | 3 | **0** | Expandable *View lifecycle/promo/retention tables* |
| Operational Intelligence | 2 | **0** | Expandable *View operational summary / reorder tables* |
| Decision Studio | 5 | **0** | Expandable *View policy/fee/break-even/store tables* |
| Business Answers | 1 | **0** (hero card + chart!) | Expandable *View SQL + all 12 index* + CSV download |
| Data Trust Center | 4 | **0** | Expandable *View audit/assertions/store-night tables* |
| **TOTAL** | **20** | **0 clutter tables** | **100% preserved behind progressive disclosure!** |

## Live Browser DOM & Screenshot Audit (Header, Navigation & Layout Correction)
Verified in an actual headless Chromium browser against `http://localhost:8501` (**Streamlit `1.69.0`**) before and after CSS/layout fixes (not `AppTest` alone).

### Root Causes Found & Fixed
| # | Issue Found (Baseline Browser Audit) | Measured Before | Fix Applied | Measured After |
|---|---|---|---|---|
| 1 | Native `stHeader` overlapped custom brand header | `stHeader` `0–60px`; `.no-brand-bar` started `38.4px` (**`−21.6px` overlap**; 83% of title & half of `Quick Jump` occluded) | Slimmed `stHeader`/`stToolbar` to `2.75rem` (`44px`) opaque white bar; set `.block-container` `padding-top: 3.75rem`; restored Row 1 badges (`Public Aggregate Mode · Zero API Key`, `Zippto v1.1 · IST`) | `stHeader` `0–44px`; `.no-brand-bar` `82.6–125.4px` (**`+38.6px` clear gap**); logo, title, subtitle, badges & `Quick Jump` 100% unclipped |
| 2 | Horizontal nav showed circular radio dots & boxed `Time Window` widget label | Streamlit `1.69.0` React Aria circle sat at `label[data-testid="stRadioOption"] > div > div:first-child`; bare `label` CSS boxed widget title | Scoped CSS strictly to `label[data-testid="stRadioOption"]`; hid inner circle `> div > div:first-child` + visually-hidden `<input>`; built 3-row SaaS hierarchy (`no_row_brand` → `no_row_primary_nav` underline tabs → `no_row_sub_nav` segmented pills) | **0 visible radio circles** across all 7 top tabs, sub-navs & filter radios; active tab displays lavender tint + `2.5px` `#6250A5` underline; `Time Window` renders as plain text label |
| 3 | **Waterfall chart baseline bug** (Overview, Financial Intelligence, Story Mode) | Slicing `financial_waterfall.csv` at `Official Net Revenue` left `measure="total"`, plotting `+₹33.37L` downward from `0` to `−3.97M` | Set `wf_measures[0] = "absolute"` after slicing + explicit y-axis ranges + `cliponaxis=False` | Rises cleanly from `0` to **`+₹33.37L`**, drops through Rider/Packaging to **`+₹14.29L`**, drops via Fixed Cost to **`−₹6.32L`** |
| 4 | Left-clipped horizontal bar labels (Overview Chart 02) | Hyderabad/Gurugram labels truncated (`4L (₹-52.14/ord)`) | Widened `xaxis.range` to `[-465000, 40000]` + `cliponaxis=False` (and applied matching padding on Story Mode & Business Answers horizontal bars) | Full `₹-2.64L (₹-52.14/ord)` and `₹-2.65L (₹-50.65/ord)` sit cleanly inside plot region |
| 5 | Legend collided with x-axis title & angled store ticks (Financial Chart 4) | Bottom legend (`y=-0.22`) overlapped `Night-Enabled Store` & `SMUM02`..`SMUM03` | Moved horizontal legends **above plot area** globally in `dashboard/styles/chart_theme.py` (`y=1.02, yanchor="bottom"`, `t=68`, `automargin=True`); rotated store ticks `-40°` | Clean ~`8.7px` vertical gap between ticks & axis title; legend sits cleanly above bars with zero collision |
| 6 | Multiselect filter chips clipped mid-word (`Hyd...`, `12–17 Afternoon (₹34...`) | Long `HOUR_BAND_LABELS` + narrow single-line chips | Abbreviated `HOUR_BAND_LABELS`, allowed flex-wrapping on `stMultiSelect`, aligned columns with `vertical_alignment="bottom"`, widened `Cities` column (`3.25` ratio post-screenshot polish) | All 6 `Hour Bands` chips and all 4 `Cities` chips render completely legible |

### Responsive Viewport Verification Matrix (Overview, Post-Fix)
| Viewport | `html`/`app` Width | `stHeader` Bottom | `.no-brand-bar` Top | Clearance | Primary Nav Layout | Horizontal Overflow / Clipping |
|---|---:|---:|---:|---:|---|---|
| **1920 × 1080** | `1920px` | `44px` | `83px` | **`+39px`** | Single row (`maxRight=1027px`) | **None** |
| **1440 × 900** | `1440px` | `44px` | `82.6px` | **`+38.6px`** | Single row (`maxRight=787px`) | **None** |
| **1366 × 768** | `1366px` | `44px` | `83px` | **`+39px`** | Single row (`maxRight=750px`) | **None** |
| **Tablet (768 × 1024)** | `768px` | `44px` | `83px` | **`+39px`** | Single row (`h=50px`, `maxRight=639px`) | **None** |
| **Mobile (390 × 844)** | `390px` | `44px` | `73px` | **`+29px`** | Clean 2-row wrap (`h=81px`, `maxRight=359px`) | **None** |

### Multi-Page Smoke Check (1440 × 900)
Verified live with zero exceptions (`errCount=0`), zero horizontal overflow, and zero circular radio dots across:
- `Overview` (top + Charts 01–02 + scroll)
- `Business Answers`
- `Analytics` → `Financial Intelligence` (top + filters + all 4 charts), `City Intelligence`, `Experiment Intelligence`
- `Decision Studio`
- `Bonus Insights`
- `Ask AI`
- `Reports`

### Remaining Honest Notes
- **Minor cosmetic tweak applied after screenshot capture:** Widened the `Cities` multiselect column from `2.8` to `3.25` in `dashboard/components/filters.py` so the `×` close button on the rightmost `Hyderabad` chip clears Streamlit's fade mask at `1440×900`.
- **Not yet tested in an external public browser:** Browser zoom levels (`80%` / `100%` / `125%`) were not programmatically simulated in headless Chromium, and the **public Streamlit Community Cloud URL** remains pending user connection at `https://share.streamlit.io`.
