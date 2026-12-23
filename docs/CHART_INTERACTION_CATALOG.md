# Chart Interaction Catalog (Phase 8.5)

| Page | Visualization | Question Title | Interaction Type | Action / Drill-Down |
|---|---|---|---|---|
| Overview | City Operating Contrib (H-bar) | *Which cities are closest to break-even?* | **Native click (`on_select="rerun"`)** + Hover | Click any city bar → shows selected city KPIs & break-even summary |
| Overview | Night Financial Bridge | *Why are night orders losing money?* | Hover tooltip (INR exact) + button | *Explore Financial Details →* jumps to Analytics → Financial |
| Overview | Lift vs. Break-Even (Bars) | *Is free delivery creating profitable growth?* | Hover + button | *Explore Experiment Lab →* |
| Overview | Common-Threshold SLA Bars | *Are night deliveries actually faster?* | Hover + button | *Explore Operations & Customers →* |
| Overview | 28d Forecast Line + Band | *What happens if current model continues?* | Hover + 3 action buttons | Jump to Business Answers / Bonus Insights / Ask AI |
| Business Answers | Custom chart per `Q02`–`Q10`, `Q12` | Matches official question | Category filter + Search + Radio + Prev/Next | Immediate answer + supporting visual + expandable SQL |
| Financial | Store Bubble (`orders` vs `op_contrib`) | *Which stores drive scale vs. profit?* | Hover (`store_id`, `GMV`, `₹/ord`) + global 5-filter bar | Dynamic recompute across City × Hour Band × Week × Group |
| Financial | City × IST Hour Heatmap | *Which hours earn or lose margin?* | Hover (`₹/ord`) + global filters | Filters dynamically across cities & Day/Night |
| Experiment | Growth vs. Required Bars | *Is lift enough to cover waived fees?* | Hover + expandable stats | Complete Holm/SUTVA details under Level-3 expanders |
| Experiment | Weekly Effect + 95% CI | *Does demand persist?* | Hover (W9–W16 exact diff) | Shows decay visually with zero line |
| Decision Studio | Two-column Scenario Bars | *What changes contribution fastest?* | **Live sliders + 5 preset buttons** | Instant deterministic recomputation vs. baseline |
| Bonus Insights | 28d Forecast Line | *Expected delivered night orders* | **Series radio switch** (`COMPANY` + 4 cities) | Updates chart & backtest expander dynamically |
| Ask AI | Contextual inline charts | Matches routed tool | **Prompt form + suggestion/follow-up pills** | Renders bar/hbar/line/forecast/scenario charts from tool data |
