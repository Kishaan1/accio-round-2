# AI Judgment Log (M7)

### 1. Where AI Accelerated the Build
- **Pipeline & Database Scaffolding:** Quickly structured the end-to-end cleaning pipeline (`analysis.py`) and persisted cleaned tables into DuckDB (`outputs/zippto.duckdb`) so all 12 questions (`sql_answers.py`) and the dashboard (`app.py`) share a single source of truth.
- **Statistical & Visual Iteration:** Generated vectorized Welch t-tests, 95% confidence intervals, OLS halo regressions, linear demand forecasts, and the 5-tab Streamlit + Plotly dashboard (including the M2 waterfall chart and dark-mode CSS fixes).

### 2. How I Manually Verified Key Calculations
- **UTC → IST Boundary Shift:** Audited `orders.csv` by `source_system` and confirmed all `102,224` `legacy_pos` rows end in `Z` (UTC) while all `238,025` `app` rows are naive IST. Converted `legacy_pos` to `Asia/Kolkata` *before* deriving `hour`, `is_night` (`00:00–04:00 IST`), and `week`, then verified that all `3,702` duplicate `order_id` rows (exact + cross-system) were 100% identical post-cleaning.
- **Zero-Order Store-Nights:** Verified `16` `night_enabled` stores × `56` post-launch nights (`2026-09-28` to `2026-11-22`) = `896` store-nights (`₹2,060,800` total fixed cost), and left-joined `stores` onto `store_orders` in the dashboard so zero-order store-nights are never dropped.
- **Repeat-Rate Denominator (Q8):** Cross-checked Q8 independently in pandas and DuckDB to ensure the denominator is unique customers with `>= 1` night order since launch (`7,687 / 8,968 = 85.72%`), not total night orders (`29,343`).

### 3. One Specific Bug AI Introduced That I Caught & Fixed
- **DuckDB SQL Binder & Window Errors (Q11 & Q12) + Dark-Mode KPI Contrast:**  
  1. In the initial `sql_answers.py`, DuckDB's `read_csv_auto` inferred `created_at` as `TIMESTAMPTZ`, causing `WHERE created_at LIKE '%Z'` (Q11) to fail with a binder error, and Q12's `MAX(CASE ...)` lacked a window `OVER ()` clause. Running `sql_answers.py` directly against `zippto.duckdb` caught both immediately; fixed by passing `types={'created_at': 'VARCHAR'}` and adding `OVER ()`.  
  2. In the first styled version of `app.py`, custom CSS hardcoded `background: #ffffff` on `stMetric` cards while Streamlit Cloud rendered in Dark Mode with light text—making KPI numbers nearly invisible. Caught via live screenshot inspection and fixed with explicit dark-mode surface/text tokens (`#111827` / `#f8fafc`).
