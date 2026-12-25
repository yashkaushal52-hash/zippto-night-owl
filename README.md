# Zippto Night Owl — End-to-End Data Analytics Project

Analytics pipeline, SQL audit suite, CFO executive memo, and interactive Streamlit dashboard for the **India AI Open Round 2 — Data Analyst (Build) Challenge**.

## Tech Stack
- **Python 3.14**, **Pandas**, **NumPy**, **SciPy**
- **DuckDB & SQL**
- **Pytest** (30 automated tests covering cleaning, economics, experiment inference, and dashboard startup)
- **Streamlit & Plotly** (executive dashboard backed by a compact `512 KB` pre-aggregated asset bundle)

## Key Deliverables
- **Executive Dashboard**: [`dashboard/app.py`](dashboard/app.py) — 7 interactive tabs (Executive Overview, Night vs Day, Unit Economics, City & Store, Free-Delivery Experiment, Refunds, Data Quality & Methods)
- **One-Page CFO Memo**: [`reports/cfo_memo.md`](reports/cfo_memo.md)
- **12 Business Questions (+ SQL & CSVs)**: [`reports/business_questions.md`](reports/business_questions.md) & [`sql/analysis/`](sql/analysis/)
- **Unit Economics Deep Dive**: [`reports/unit_economics.md`](reports/unit_economics.md)
- **Experiment Analysis (SRM, Bootstrap CIs, Novelty Decay)**: [`reports/experiment_analysis.md`](reports/experiment_analysis.md)
- **Independent Raw-Data Audit**: [`reports/phase3_final_audit.md`](reports/phase3_final_audit.md)
- **Data Quality Report**: [`reports/data_quality_report.md`](reports/data_quality_report.md)

## Repository Structure
```text
zippto-night-owl/
├── .streamlit/
│   └── config.toml                     # Light executive theme & server config
├── dashboard/
│   ├── app.py                          # Main Streamlit app entrypoint
│   ├── charts.py                       # Reusable Plotly chart builders
│   ├── data_loader.py                  # Path-portable loader, filters & KPI helpers
│   ├── requirements.txt                # Minimal runtime deps for Streamlit Cloud
│   └── data/                           # Compact (~512 KB) Parquet/JSON deployment bundle
├── data/
│   ├── raw/                            # Intentionally empty (raw files live at ZIPPTO_RAW_DATA_DIR)
│   └── processed/                      # Local DuckDB & Parquet outputs (gitignored)
├── src/
│   ├── config.py                       # Environment config & operational definitions
│   ├── ingestion.py                    # Read-only CSV/JSON loader + SHA-256 verification
│   ├── timezone.py                     # legacy_pos (UTC -> IST) & app (IST) normalization
│   ├── cleaning.py                     # City standardization, canonical dedup, test exclusion
│   ├── refunds.py                      # -R parent linkage & timing attribution
│   ├── economics.py                    # Dynamic costs, store_id x night_date spine, CM formulas
│   ├── validation.py                   # 16 programmatic data-quality checks
│   ├── pipeline.py                     # Phase 2 orchestrator
│   ├── report_dq.py                    # Data quality report generator
│   ├── business_questions.py           # Phase 3 Q1-Q12 runner
│   ├── unit_economics.py               # Phase 3 unit economics runner
│   ├── experiment_analysis.py          # Phase 3 SRM & customer-level inference runner
│   ├── phase3_audit.py                 # Independent raw-data recomputation audit
│   └── build_dashboard_assets.py       # Builds compact dashboard/data/ bundle
├── sql/
│   ├── 01_clean_pipeline.sql           # Standalone DuckDB cleaning reference
│   └── analysis/                       # 22 standalone SQL queries (Q1-Q12, UE, Experiment)
├── reports/
│   ├── cfo_memo.md                     # One-page CFO executive memo
│   ├── data_quality_report.md
│   ├── business_questions.md
│   ├── unit_economics.md
│   ├── experiment_analysis.md
│   ├── phase3_final_audit.md
│   ├── business_question_results/
│   ├── unit_economics_results/
│   └── experiment_results/             # Aggregated CSVs/JSON (8.7 MB customer CSV gitignored)
├── tests/
│   ├── test_cleaning_pipeline.py       # Phase 2 tests (15)
│   ├── test_phase3_analysis.py         # Phase 3 tests (8)
│   └── test_dashboard.py               # Phase 4 dashboard & reconciliation tests (7)
├── requirements.txt
├── pytest.ini
├── .env.example
└── .gitignore
```

## Raw Data Safety
Raw dataset files are **never modified** and **never committed**. To rebuild locally from raw data, copy `.env.example` to `.env` and set `ZIPPTO_RAW_DATA_DIR`.

## Reproducibility (Local)
```powershell
# Phase 2: Cleaning, Reconciliation & Validation
.\.venv\Scripts\python.exe -m src.pipeline
.\.venv\Scripts\python.exe -m src.report_dq

# Phase 3: Business Questions, Unit Economics, Experiment & Audit
.\.venv\Scripts\python.exe -m src.business_questions
.\.venv\Scripts\python.exe -m src.unit_economics
.\.venv\Scripts\python.exe -m src.experiment_analysis
.\.venv\Scripts\python.exe -m src.phase3_audit

# Phase 4: Build compact dashboard assets & launch locally
.\.venv\Scripts\python.exe -m src.build_dashboard_assets
.\.venv\Scripts\streamlit.exe run dashboard/app.py

# Run complete test suite
.\.venv\Scripts\pytest.exe -v
```

## Free Public Deployment (Streamlit Community Cloud)
The dashboard runs completely standalone from `dashboard/data/` (~512 KB) — no raw CSVs, DuckDB binaries, secrets, or login required.

1. Push the `zippto-night-owl/` folder as the root of a **public** GitHub repository (verify `.env`, `.venv/`, `data/processed/`, and `exp_customer_level.csv` remain gitignored).
2. Visit [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
3. Click **Create app → Yep, I have an app**:
   - **Repository**: `<your-username>/<your-repo>`
   - **Branch**: `main`
   - **Main file path**: `dashboard/app.py`
4. Under **Advanced settings**, select Python **`3.12`** (or `3.13`) and leave **Secrets** empty (no credentials needed).
5. Click **Deploy** — note that Streamlit Community Cloud reads root `requirements.txt` first when present (both root `requirements.txt` and `dashboard/requirements.txt` are compatible with Python `3.12+` and include all dashboard runtime packages).
