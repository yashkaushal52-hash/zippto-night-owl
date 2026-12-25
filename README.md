# Zippto Night Owl — End-to-End Data Analytics Project

Analytics pipeline, SQL audit suite, one-page CFO memo and interactive Streamlit dashboard for the **India AI Open Round 2 — Data Analyst (Build) Challenge**.

**[Open the live dashboard](https://zippto-night-owl-eclc3yvqiedrmsz2uv5vol.streamlit.app/)** (no login needed)

**The question:** is Zippto's night delivery (00:00–03:59 IST) profitable, and does free delivery help?

**The answer:** not yet, and no.
- Night delivery loses **₹21.52 per order** after store costs, against a **₹97.17** profit per day order.
- Free delivery raised night orders by **14.85%**, but the lift had gone by week 16 and margin fell by **₹12.48 per user**.
- **Recommendation:** stop blanket free night delivery and keep the ₹25 fee.

## Where to Find Each Requirement

| Requirement | Where |
|---|---|
| M1 Data quality | [Data quality report](reports/data_quality_report.md); dashboard tab *Data Quality & Methods* |
| M2 Unit economics by hour band and city | [Unit economics](reports/unit_economics.md); dashboard tab *Unit Economics* |
| M3 The 12 questions with queries | [Answers](reports/business_questions.md); [queries](sql/analysis/) |
| M4 Experiment readout | [Experiment analysis](reports/experiment_analysis.md); dashboard tab *Free-Delivery Experiment* |
| M5 Dashboard | [Live dashboard](https://zippto-night-owl-eclc3yvqiedrmsz2uv5vol.streamlit.app/) |
| M6 CFO memo | [CFO memo](reports/cfo_memo.md) |
| M7 AI judgment | [AI judgment](reports/ai_judgment.md) |
| Bonus: day orders of night users, 4-week forecast | [Bonus analysis](reports/bonus_analysis.md); dashboard tab *Habit & Forecast* |

## Tech Stack
- **Python 3.14**, **Pandas**, **NumPy**, **SciPy**
- **DuckDB & SQL**
- **Pytest** (85 automated tests covering cleaning, economics, experiment results, reports and the dashboard)
- **Streamlit & Plotly** (executive dashboard backed by a compact, pre-aggregated data bundle of about 1.3 MB)

## Key Deliverables
- **Executive Dashboard**: [`dashboard/app.py`](dashboard/app.py) — 8 interactive tabs (Executive Overview, Night vs Day, Unit Economics, City & Store, Free-Delivery Experiment, Refunds, Habit & Forecast, Data Quality & Methods)
- **Project Report (PDF)**: [`reports/zippto_night_owl_report.pdf`](reports/zippto_night_owl_report.pdf) — all 12 answers, the CFO memo and the queries in one document
- **One-Page CFO Memo**: [`reports/cfo_memo.md`](reports/cfo_memo.md)
- **12 Business Questions (+ SQL & CSVs)**: [`reports/business_questions.md`](reports/business_questions.md) & [`sql/analysis/`](sql/analysis/)
- **Unit Economics Deep Dive**: [`reports/unit_economics.md`](reports/unit_economics.md)
- **Experiment Analysis (SRM, Bootstrap CIs, Novelty Decay)**: [`reports/experiment_analysis.md`](reports/experiment_analysis.md)
- **Submission Readiness Report**: [`reports/final_submission_readiness.md`](reports/final_submission_readiness.md)
- **Project Audit (findings and fixes)**: [`reports/independent_project_audit.md`](reports/independent_project_audit.md)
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
│   ├── formatting.py                   # Rupee and number formatting
│   ├── requirements.txt                # Minimal runtime deps for Streamlit Cloud
│   └── data/                           # Compact (~1.3 MB) Parquet/JSON deployment bundle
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
│   ├── bonus_analysis.py               # Day orders of night users and 4-week forecast
│   ├── phase3_audit.py                 # Independent raw-data recomputation audit
│   └── build_dashboard_assets.py       # Builds compact dashboard/data/ bundle
├── sql/
│   ├── 01_clean_pipeline.sql           # Standalone DuckDB cleaning reference
│   └── analysis/                       # 25 standalone SQL queries (Q1-Q12, UE, Experiment, Bonus)
├── reports/
│   ├── cfo_memo.md                     # One-page CFO executive memo
│   ├── data_quality_report.md
│   ├── business_questions.md
│   ├── unit_economics.md
│   ├── experiment_analysis.md
│   ├── phase3_final_audit.md
│   ├── ai_judgment.md                  # Where AI helped, how it was checked, where it was wrong
│   ├── bonus_analysis.md
│   ├── independent_project_audit.md    # Audit findings
│   ├── final_submission_readiness.md   # Final checks and known limitations
│   ├── deployment_readiness.md
│   ├── business_question_results/
│   ├── unit_economics_results/
│   └── experiment_results/             # Aggregated CSVs/JSON (8.7 MB customer CSV gitignored)
├── tests/
│   ├── test_cleaning_pipeline.py       # Phase 2 tests
│   ├── test_phase3_analysis.py         # Phase 3 tests
│   └── test_dashboard.py               # Dashboard & reconciliation tests
├── requirements.txt
├── pytest.ini
├── .env.example
└── .gitignore
```

## Setup
You need Python 3.12 or newer. The project was tested on Python 3.14.

**1. Create an environment and install the packages** (run from the `zippto-night-owl` folder):

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope Process Bypass` first.

**2. See the dashboard.** This works straight away, without the raw data:

```bash
streamlit run dashboard/app.py
```

**3. Point to the raw data.** You only need this to rebuild results or run the tests. The raw files are not in this repository. Either place this folder inside the organisers' dataset folder, or copy `.env.example` to `.env` and set `ZIPPTO_RAW_DATA_DIR` to that folder.

Raw files are only ever read. The pipeline compares their checksums before and after each run.

## Rebuild Everything
With the environment active, run these in order:

```bash
# Clean the data and check it
python -m src.pipeline
python -m src.report_dq

# Answer the business questions, then recheck them from the raw files
python -m src.business_questions
python -m src.unit_economics
python -m src.experiment_analysis
python -m src.bonus_analysis
python -m src.phase3_audit

# Rebuild the dashboard data
python -m src.build_dashboard_assets
```

`src.phase3_audit` recalculates the results separately and stops with an error if any value differs from the saved reports.

## Run the Tests
```bash
python -m pytest -v
```

The tests need the raw data and the saved reports. They also rebuild the local database in `data/processed/`.

## Deploy on Streamlit Community Cloud
The dashboard only needs `dashboard/data/`. It uses no raw data, database, secrets or login.

1. Push this folder as the root of a GitHub repository. Check that `.env`, `.venv/`, `data/processed/` and `exp_customer_level.csv` stay ignored.
2. Sign in at [share.streamlit.io](https://share.streamlit.io/) with GitHub and choose **Create app**.
3. Select the repository and the `main` branch, and set the main file path to `dashboard/app.py`.
4. Under **Advanced settings**, choose Python 3.12 or newer and leave **Secrets** empty.
5. Click **Deploy**.

Streamlit Cloud looks for a requirements file in the app's own folder first, so it installs `dashboard/requirements.txt` rather than the root `requirements.txt`.
