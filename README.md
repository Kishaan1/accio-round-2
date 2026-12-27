# Zippto Night Owl — Data Analyst (Round 2)

Analysis, SQL answer table, and interactive Streamlit dashboard answering: **Are Zippto's late-night (00:00–04:00 IST) orders making or losing money?**

## Key Files
- [`REPORT.md`](REPORT.md) — Executive CFO Memo (M6), Data Quality Audit (M1), Unit Economics (M2), 12 Business Questions (M3), Experiment Readout (M4), AI Judgment (M7), and Bonus Analyses.
- [`analysis.py`](analysis.py) — Data cleaning pipeline, DuckDB database builder (`outputs/zippto.duckdb`), and bonus halo/forecast models.
- [`sql_answers.py`](sql_answers.py) — Executable DuckDB SQL queries for all 12 business questions (`outputs/q1_q12_results.json`).
- [`app.py`](app.py) — Interactive 5-tab Streamlit dashboard with filters (City, Hour Band, Week, Experiment Group), store drill-down, and "Ask the Data" DuckDB chat.

## Quickstart
```bash
pip install -r requirements.txt
python analysis.py
python sql_answers.py
streamlit run app.py
```
