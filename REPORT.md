# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

**Repo:** `zippto-night-owl` | **Author:** Kishaan | **Date:** 27 December 2026

---

## M6: CFO Memo (1-Page Executive Decision)

**TO:** Chief Financial Officer, Zippto  
**FROM:** Data Analytics  
**DATE:** 27 December 2026  
**SUBJECT:** **Recommendation on Zippto Night Owl (00:00–04:00 IST) & Free-Delivery Experiment**

### Decision
**Do NOT scale Night Owl in its current form, and immediately end the blanket free-delivery waiver.**  
Instead, **restructure Night Owl**:
1. **Pause or consolidate dark stores in Hyderabad and Gurugram**, which generate **78% of all night losses** (`₹-556,922` of `₹-714,893`).
2. **Retain Night Owl in Bengaluru (and conditionally Mumbai)** with a **₹25+ delivery fee** and a **₹500+ minimum basket** (or store consolidation from 4 to 2 hub stores per city).

### 3 Pieces of Evidence
1. **Night orders lose ₹24.36 per order (₹-714,893 over 8 weeks), driven by fixed store costs on low volume:**  
   During the day, Zippto earns **+₹94.88/order**. At night, variable margin before store costs is **+₹45.87/order** (lower AOV of ₹475.08 vs ₹575.30 day, higher rider cost of ₹58 vs ₹34–42, and waived delivery fees). Once the **₹2,300/store-night** fixed cost (`16 stores × 56 nights = ₹2,060,800`, or **₹70.23/order**) is included, night orders lose **₹-24.36/order**. Losses are concentrated in low-volume cities: **Hyderabad (-₹54.67/order, ₹-276,700)** and **Gurugram (-₹53.49/order, ₹-280,222)**, while **Bengaluru (-₹4.69/order, ₹-47,253)** is near breakeven and **Mumbai (-₹12.34/order, ₹-110,718)** is recoverable with fee/basket changes.
2. **The free-delivery lift (+14.85%) was a temporary novelty effect that decayed to 0% by Week 16:**  
   Waiving the ₹25 delivery fee did **not** bring in new night users (conversion `21.53%` vs `21.18%`, `p = 0.377`) and did **not** increase AOV (`₹475.54` vs `₹474.54`, `p = 0.707`). It only increased repeat frequency among existing night users (`3.47` vs `3.07` orders, `p = 2.17e-29`). Crucially, weekly lift **collapsed from +36.57% in Week 9 to -0.03% in Week 16**, while cutting pre-store contribution margin per assigned user by **-33.13%** (`₹25.71` vs `₹38.44`, `p = 7.31e-54`).
3. **Growth's "daytime habit halo" hypothesis is not supported by the data:**  
   In the randomised experiment, `free_delivery` users did not place significantly more day orders than `control` (`3.454` vs `3.421`, `p = 0.275`; Difference-in-Differences `+0.039`, `p = 0.125`). Controlling for pre-launch (Weeks 1–8) order frequency and city in OLS confirms night users do not order more during the day (`coef = -0.033`, `p = 0.237`).

### Key Risks & Mitigations
- **Customer churn in Hyderabad & Gurugram:** Exiting 5,000+ night orders/city risks annoying ~4,000 active night users. *Mitigation:* Consolidate from 4 night-enabled stores to 1–2 central hub stores per city with a 20-minute SLA rather than full market exit.
- **Night operational quality (refunds):** Night refund rate is approximately 50% higher than day (**2.72% vs 1.81%**), despite higher on-time delivery (**80.31% vs 66.58%**). This may indicate inventory availability or picking issues during late-night shifts and warrants further investigation using refund reason codes.
- **8-week observation horizon:** While an 8-week test cannot rule out multi-quarter brand effects, the monotonic Week 9→16 decay (`+36.6% → 0.0%`) and linear forecast (`3,946` orders in W9 → `3,281` projected in W20) show demand is softening, not compounding.

---

## M1: Data Quality Audit

Raw `orders.csv` contains **340,249 rows** across 16 weeks (`2026-08-03` to `2026-11-22` IST). Dimension tables (`customers.csv`: 42,000; `experiment_assignment.csv`: 42,000; `stores.csv`: 28; `riders.csv`: 240) have 0 nulls and 0 duplicate IDs.

| # | Data Quality Issue | Rows Affected | Fix Applied |
|---|---|---|---|
| 1 | **Mixed UTC & IST timestamps** (Legacy POS rows use ISO-8601 UTC `...Z`; App rows use naive IST) | **102,224** raw rows | Converted UTC timestamps to `Asia/Kolkata` (+05:30 IST) before computing `00:00–04:00 IST` night windows. |
| 2 | **City spelling & casing variants** (`bengaluru `, `Bangalore`, `BLR`, `mumbai`, `Bombay`, `gurugram`, `Gurgaon`, `hyderabad`, `Hyd`) | **101,859** raw rows | Trimmed whitespace and mapped all variants to the 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`). |
| 3 | **Duplicate order IDs** (1,133 exact duplicates + 2,569 cross-system App/Legacy POS duplicates) | **3,702** duplicate rows | Kept the first unique record per order ID after verifying all 3,702 duplicate groups are 100% identical post-IST and city cleaning. |
| 4 | **QA / Test orders** (Test flag enabled, QA test customer account) | **900** unique rows (917 raw) | Excluded all test-flagged rows. |
| 5 | **Cancelled orders** (Cancelled status, no delivery time) | **8,661** unique non-test rows | Excluded from delivered-orders analysis. |
| 6 | **Refunds as separate negative rows** (Refunded status, `-R` order ID suffix, negative GMV) | **10,005** unique non-test rows | Stripped the `-R` suffix to link 100% of refunds to their parent delivered order for Net GMV and Refund Rate. |
| — | **Final Cleaned Delivered Orders (16 weeks)** | **316,981** rows | Clean analytical base table stored in DuckDB. |

---

## M2: Unit Economics Breakdown (Since Launch: Weeks 9–16)

**Formula (from `cost_sheet.json` & `cost_rider_by_hour.csv`):**  
`Net GMV = GMV + Refund GMV` (where `Refund GMV <= 0`)  
`Net Revenue = 0.22 × (Net GMV - Discount) + Delivery Fee`  
`Contribution Margin = Net Revenue - Rider Cost - Packaging (₹7) - Night Store Cost (₹2,300/store-night)`

### By Hour Band (Since Launch)

| Hour Band | Orders | Avg GMV | Net GMV | Discount | Gross Margin (22%) | Delivery Fee | Net Revenue | Rider Cost | Packaging | Pre-Store CM | Night Store Cost | **CM / Order** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **00–04 Night** | 29,343 | ₹475.08 | ₹462.16 | ₹10.84 | ₹99.29 | ₹11.58 | ₹110.87 | ₹58.00 | ₹7.00 | ₹45.87 | ₹70.23 | **₹-24.36** |
| **04–08 Early Morning** | 4,329 | ₹577.28 | ₹567.79 | ₹11.63 | ₹122.36 | ₹15.00 | ₹137.36 | ₹34.00 | ₹7.00 | ₹96.36 | ₹0.00 | **₹+96.36** |
| **08–12 Morning** | 26,216 | ₹572.89 | ₹561.92 | ₹11.63 | ₹121.06 | ₹15.00 | ₹136.06 | ₹34.00 | ₹7.00 | ₹95.06 | ₹0.00 | **₹+95.06** |
| **12–17 Afternoon** | 39,435 | ₹579.37 | ₹568.92 | ₹11.73 | ₹122.58 | ₹15.00 | ₹137.58 | ₹34.00 | ₹7.00 | ₹96.58 | ₹0.00 | **₹+96.58** |
| **17–22 Evening** | 59,747 | ₹573.48 | ₹563.33 | ₹11.77 | ₹121.34 | ₹15.00 | ₹136.34 | ₹34.00 | ₹7.00 | ₹95.34 | ₹0.00 | **₹+95.34** |
| **22–24 Late Evening** | 14,656 | ₹575.48 | ₹564.85 | ₹11.74 | ₹121.68 | ₹15.00 | ₹136.68 | ₹42.00 | ₹7.00 | ₹87.68 | ₹0.00 | **₹+87.68** |

### Night Unit Economics by City (Since Launch: 56 Nights × 4 Stores/City)

| City | Night Orders | Orders / Store-Night | Net Revenue / Order | Pre-Store CM / Order | Store Cost / Order | **Night CM / Order** | **Total Night CM (8 Wks)** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | 45.0 | ₹111.47 | ₹46.47 | ₹51.16 | **₹-4.69** | ₹-47,253 |
| **Mumbai** | 8,973 | 40.1 | ₹110.08 | ₹45.08 | ₹57.42 | **₹-12.34** | ₹-110,718 |
| **Gurugram** | 5,239 | 23.4 | ₹109.85 | ₹44.85 | ₹98.34 | **₹-53.49** | ₹-280,222 |
| **Hyderabad** | 5,061 | 22.6 | ₹112.12 | ₹47.12 | ₹101.80 | **₹-54.67** | ₹-276,700 |
| **Total / Overall** | **29,343** | **32.7** | **₹110.87** | **₹45.87** | **₹70.23** | **₹-24.36** | **₹-714,893** |

*Sensitivity check:* Whether refunds reduce Net GMV before the 22% margin (primary: Night `₹-24.36`, Hyderabad `₹-54.67`), are deducted in full (`₹-34.44`, Hyderabad `₹-63.64`), or are excluded from margin (`₹-21.52`, Hyderabad `₹-52.14`), night orders are margin-negative in all 4 cities and Hyderabad is worst.

---

## M3: The 12 Business Questions (Answer Table)

All answers are computed via DuckDB SQL in [sql_answers.py](file:///d:/accio%20round%202/sql_answers.py) and stored in [q1_q12_results.json](file:///d:/accio%20round%202/outputs/q1_q12_results.json).

| # | Question | Answer | SQL Query Ref |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `sql_answers.py :: Q1` |
| **Q2** | Net GMV (GMV minus refunds) by city since launch, ranked | **1. Bengaluru:** ₹32,123,771.74 · **2. Mumbai:** ₹29,164,027.49 · **3. Gurugram:** ₹17,017,372.66 · **4. Hyderabad:** ₹16,815,852.52 | `sql_answers.py :: Q2` |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (`29,343 / 173,726`) | `sql_answers.py :: Q3` |
| **Q4** | Average order value (GMV) of night and day orders since launch | **Night:** ₹475.08 · **Day:** ₹575.30 | `sql_answers.py :: Q4` |
| **Q5** | On-time % (delivered ≤ promised minutes) since launch | **Night:** 80.31% · **Day:** 66.58% | `sql_answers.py :: Q5` |
| **Q6** | Contribution margin per order since launch (incl. all 896 store-nights) | **Night:** ₹-24.36 · **Day:** ₹+94.88 | `sql_answers.py :: Q6` |
| **Q7** | City with most negative contribution margin per night order | **Hyderabad** (`₹-54.67/order`) | `sql_answers.py :: Q7` |
| **Q8** | Night repeat rate (% of night customers with ≥ 2 night orders since launch) | **85.72%** (`7,687 / 8,968`) | `sql_answers.py :: Q8` |
| **Q9** | Refund rate (refunded GMV as % of GMV) since launch | **Night:** 2.72% · **Day:** 1.81% | `sql_answers.py :: Q9` |
| **Q10** | Duplicate order rows removed | **3,702** | `sql_answers.py :: Q10` |
| **Q11** | Raw rows with timestamps stamped in UTC | **102,224** | `sql_answers.py :: Q11` |
| **Q12** | Experiment: night orders/user (`free_delivery` vs `control`) & % lift | **free_delivery:** `0.7467` (`15,754 / 21,098`) · **control:** `0.6501` (`13,589 / 20,902`) · **Lift:** **+14.85%** | `sql_answers.py :: Q12` |

*(Full SQL queries for Q1–Q12 are in `sql_answers.py` and in Tab 4 of the live dashboard.)*

---

## M4: Experiment Readout (Free Delivery vs Control)

### 1. Randomisation & Pre-Launch Balance Check
- **Group split:** `21,098` `free_delivery` (50.23%) vs `20,902` `control` (49.77%), binomial `p = 0.3413`.
- **City balance:** Chi-square `p = 0.4925` across all 4 cities.
- **Pre-launch (Weeks 1–8) balance:** Orders/user `3.4076` vs `3.4141` (`p = 0.8257`); GMV/user `₹1,961.78` vs `₹1,972.91` (`p = 0.5337`). Randomisation is clean.

### 2. Primary & Secondary Outcomes (Weeks 9–16)

| Metric | Free Delivery | Control | Diff [95% CI] | Lift | p-value |
|---|---:|---:|---:|---:|---:|
| **Night Conversion Rate** | 21.53% | 21.18% | +0.35 pp [-0.43, +1.14 pp] | +1.67% | `0.377` (NS) |
| **Night Orders / Assigned User** | 0.7467 | 0.6501 | +0.0966 [+0.0670, +0.1262] | **+14.85%** | `1.66e-10` |
| **Orders / Active Night User** | 3.4685 | 3.0703 | +0.3982 [+0.3291, +0.4674] | +12.97% | `2.17e-29` |
| **Night AOV (GMV / Order)** | ₹475.54 | ₹474.54 | +₹0.99 [-₹4.19, +₹6.18] | +0.21% | `0.707` (NS) |
| **Pre-Store CM / Order** | ₹34.43 | ₹59.13 | -₹24.70 [-₹25.86, -₹23.54] | -41.77% | `<1e-100` |
| **Pre-Store CM / Assigned User** | ₹25.71 | ₹38.44 | -₹12.73 [-₹14.35, -₹11.12] | **-33.13%** | `7.31e-54` |

### 3. Novelty Effect Over Weeks 9–16
| Week | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Free Delivery / User** | 0.1084 | 0.1003 | 0.0954 | 0.0904 | 0.0883 | 0.0917 | 0.0880 | 0.0842 |
| **Control / User** | 0.0794 | 0.0789 | 0.0851 | 0.0790 | 0.0801 | 0.0815 | 0.0819 | 0.0843 |
| **Weekly Lift (%)** | **+36.57%** | **+27.19%** | **+12.05%** | **+14.42%** | **+10.19%** | **+12.51%** | **+7.47%** | **-0.03%** |

The lift decayed monotonically and vanished completely by Week 16.

---

## M7: AI Judgment

- **Where AI helped:** Rapidly scaffolding the DuckDB + pandas cleaning pipeline (`analysis.py`), automating statistical hypothesis tests & 95% confidence intervals across user-level and order-level outcomes, and building the 5-tab interactive Streamlit + Plotly dashboard (`app.py`).
- **How I verified it:** Cross-checked all 12 metrics independently in Python (`pandas`) and SQL (`duckdb`), verified that all 3,702 duplicate `order_id` groups were 100% identical after UTC→IST and city standardization, and ran pre-launch (Weeks 1–8) balance checks to confirm randomisation integrity.
- **One place AI was wrong:** In the initial SQL for Q11 and Q12, DuckDB's `read_csv_auto` inferred `created_at` as `TIMESTAMPTZ`, causing `WHERE created_at LIKE '%Z'` to fail with a binder error, and Q12's `MAX(CASE ...)` lacked a window `OVER ()` clause. Executing `sql_answers.py` directly against `zippto.duckdb` caught both immediately; fixed by specifying `types={'created_at': 'VARCHAR'}` and adding `OVER ()`.

---

## Bonus Analyses

1. **Do night users order more during the day too?**  
   **No.** Experimental ITT (`free_delivery` vs `control` on post-launch day orders) shows `3.4539` vs `3.4213` (`p = 0.2752`; DiD `p = 0.1252`). Observational OLS controlling for pre-launch day orders and city gives `is_night_user coef = -0.0333` (`p = 0.2371`).
2. **4-Week Night Demand Forecast (Weeks 17–20):**  
   Weekly night orders declined from `3,946` (Week 9) to `3,538` (Week 16) (`slope = -51.6 orders/week`, `R² = 0.705`, `p = 0.0091`). Linear trend forecasts: **Week 17:** `3,436` `[3,162–3,710]`, **Week 18:** `3,384` `[3,091–3,678]`, **Week 19:** `3,332` `[3,017–3,648]`, **Week 20:** `3,281` `[2,942–3,620]`.
3. **"Ask the Data" Chat:** Implemented in Tab 5 of the Streamlit dashboard (`app.py`) with natural-language-to-SQL and read-only DuckDB execution.
