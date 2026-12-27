# Zippto Night Owl — Data Analyst (Round 2)

Analysis, DuckDB SQL answer table, 1-page CFO Memo, AI Judgment log, and interactive Streamlit dashboard answering: **Are Zippto's late-night (00:00–04:00 IST) orders making or losing money?**

- **Live Dashboard (No Login Required):** https://accio-round-2-ku67cktseh9fkpsguhbdwi.streamlit.app/
- **GitHub Repository:** https://github.com/Kishaan1/accio-round-2
- **1-Page CFO Memo (M6):** [`CFO_MEMO.md`](CFO_MEMO.md)
- **AI Judgment Log (M7):** [`AI_JUDGMENT.md`](AI_JUDGMENT.md)
- **Full Technical Report (M1–M7 + Bonus):** [`REPORT.md`](REPORT.md) | [`REPORT.pdf`](REPORT.pdf)

---

## Executive Summary
- **Verdict:** **Do NOT scale Night Owl as-is, and end the blanket free-delivery subsidy.**
- **Unit Economics (M2):** Late-night orders (`00:00–04:00 IST`) lose **₹24.36 per order** (**₹-714,893** over 8 weeks) vs **+₹94.88/order** during the day, driven by **₹2,300/store-night** fixed costs (`16 stores × 56 nights = ₹2,060,800`, or `₹70.23/order`). **Hyderabad (`₹-54.67/order`)** and **Gurugram (`₹-53.49/order`)** account for **78%** of total night losses, while **Bengaluru (`₹-4.69/order`)** is near breakeven.
- **Experiment Readout (M4):** Free delivery lifted night orders/user by **+14.85%** (`0.7467` vs `0.6501`, `p = 1.66e-10`), driven by repeat frequency (`3.47` vs `3.07`) with no conversion lift (`p = 0.377`) and no AOV lift (`p = 0.707`). Weekly lift **decayed from +36.57% (Week 9) to -0.03% (Week 16)** while cutting pre-store margin/user by **-33.13%**.
- **Bonus:** No statistically significant daytime halo effect (`p = 0.2752` ITT; `p = 0.2371` OLS). Linear trend forecasts night orders softening from `3,538` (W16) to `3,281` (W20).

---

## Repository Structure
| File | Purpose |
|---|---|
| [`app.py`](app.py) | 5-tab interactive Streamlit dashboard (KPIs, M2 Waterfall & Store Drill-Down, M4 Experiment, M1/M3 SQL, Bonus Halo/Forecast/Ask-the-Data) |
| [`analysis.py`](analysis.py) | Data cleaning pipeline (UTC→IST, deduplication, city standardization, test/refund handling), DuckDB builder, and bonus models |
| [`sql_answers.py`](sql_answers.py) | Executable DuckDB SQL queries for all 12 business questions (`outputs/q1_q12_results.json`) |
| [`CFO_MEMO.md`](CFO_MEMO.md) | 1-page CFO Memo (M6) |
| [`AI_JUDGMENT.md`](AI_JUDGMENT.md) | AI Judgment reflection (M7) |
| [`REPORT.md`](REPORT.md) / [`REPORT.pdf`](REPORT.pdf) | Complete report with Data Quality Audit, Unit Economics, 12-Question Answer Table, Experiment Readout, and Bonus |
| `outputs/zippto.duckdb` | Pre-built analytical DuckDB database |
| `requirements.txt` | Python dependencies |

---

## Local Reproduction
```bash
pip install -r requirements.txt
python analysis.py
python sql_answers.py
streamlit run app.py
```
