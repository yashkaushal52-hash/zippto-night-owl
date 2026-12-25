# Deployment Readiness & GitHub Security Audit — Zippto Night Owl

- **Audit Date (UTC)**: `2026-12-24`
- **Target Platform**: Streamlit Community Cloud (public, login-free) + public GitHub repository
- **Status**: This is the pre-publication check from 24 December 2026, kept as a record. File counts, sizes and test results below are from that date. For the current status, see [final_submission_readiness.md](final_submission_readiness.md).

---

## Executive Readiness Verdict

**READY FOR GITHUB & STREAMLIT COMMUNITY CLOUD** (zero security blockers, zero secrets, zero PII, zero local paths, `960 KB` total repository footprint, clean-checkout `AppTest` passed with all 7 tabs and 0 exceptions).

---

## 1. Files Intended for GitHub (106 files, ~960 KB total)

- **Configuration & Root**:
  - `.env.example` *(sanitized to `/path/to/1797833337810-zippto_night_owl_v1.1`)*
  - `.gitignore`
  - `.streamlit/config.toml`
  - `README.md`
  - `pytest.ini`
  - `requirements.txt`
- **Dashboard (`dashboard/`, ~573 KB)**:
  - `__init__.py`, `app.py`, `charts.py`, `data_loader.py`, `requirements.txt`, `.gitkeep`
  - `data/fact_daily_slice.parquet` (`437 KB`, 8,064 pre-aggregated rows)
  - `data/delivery_time_hist.parquet` (`6.9 KB`, 2,650 rows)
  - `data/night_store_spine.parquet` (`4.3 KB`, 896 rows)
  - `data/dim_stores.parquet` (`0.7 KB`, 28 rows)
  - `data/dashboard_summaries.json` (`67 KB`, sanitized `raw_data_dir`)
  - 8 aggregated summary CSVs (`exp_city_level.csv`, `exp_group_summary.csv`, `exp_order_level_aov_and_costs.csv`, `exp_pre_launch_balance.csv`, `exp_srm_by_city.csv`, `exp_treatment_effects.csv`, `exp_weekly_comparison.csv`, `q08_night_repeat_rate.csv`)
- **Pipeline & Analysis Code (`src/`)**: All 14 Python modules (`__init__.py`, `config.py`, `ingestion.py`, `timezone.py`, `cleaning.py`, `refunds.py`, `economics.py`, `validation.py`, `pipeline.py`, `report_dq.py`, `business_questions.py`, `unit_economics.py`, `experiment_analysis.py`, `phase3_audit.py`, `build_dashboard_assets.py`).
- **SQL Suite (`sql/`)**: `01_clean_pipeline.sql` + all 22 analysis scripts in `sql/analysis/` (`q01`–`q12`, `ue_*`, `exp_*`).
- **Reports & Judging Deliverables (`reports/`)**:
  - `cfo_memo.md`, `data_quality_report.md`, `business_questions.md`, `unit_economics.md`, `experiment_analysis.md`, `phase3_final_audit.md`, `deployment_readiness.md`, `phase3_audit_results.json`
  - `business_question_results/` (12 CSVs + `all_answers.json`)
  - `unit_economics_results/` (7 CSVs + `unit_economics_summary.json`)
  - `experiment_results/` (8 aggregated CSVs + `experiment_summary.json`)
- **Tests (`tests/`)**: `test_cleaning_pipeline.py`, `test_phase3_analysis.py`, `test_dashboard.py`.
- **Empty Placeholders**: `data/raw/.gitkeep`, `data/processed/.gitkeep`, `notebooks/.gitkeep`.

*(All runtime files required by `dashboard/app.py` are tracked and NOT ignored by `.gitignore`.)*

---

## 2. Files Intentionally Excluded (`.gitignore`)

| Item | Size | Reason Excluded |
|---|---:|---|
| `.env` | `188 B` | Local machine raw data directory config |
| `.venv/` | Large | Local Python 3.14 virtual environment |
| `.streamlit/secrets.toml` | — | Preventive secret exclusion |
| `data/raw/*.csv`, `*.json` | ~39 MB | Raw dataset never duplicated or committed |
| `data/processed/zippto_night_owl.duckdb` | `40.4 MB` | Oversized local binary (dashboard uses `dashboard/data/`) |
| `data/processed/*.parquet`, `*.csv`, `*.json` | ~17.6 MB | Order-level processed tables & local `pipeline_audit.json` (contains local path metadata) |
| `reports/experiment_results/exp_customer_level.csv` | `8.7 MB` | Customer-level 42k-row CSV (privacy & repo hygiene) |
| `__pycache__/`, `.pytest_cache/` | — | Python/pytest runtime caches |

---

## 3. Security, Local Path & Privacy Audit Findings

| Scan Category | Result | Details |
|---|---|---|
| API keys / AWS / GitHub / OpenAI tokens | **PASS (0 hits)** | None found in any committable file |
| Generic secrets / passwords | **PASS (0 hits)** | None found |
| Email addresses | **PASS (0 hits)** | None found |
| Customer IDs (`C000000`–`C041999`) | **PASS (0 hits)** | `exp_customer_level.csv` excluded; zero customer rows in `dashboard/data/` |
| Parquet PII columns (`dashboard/data/`) | **PASS** | Only aggregated dimensions (`city`, `store_id`, `day_night`, `experiment_group`, dates) and monetary sums (`rider_cost` is aggregate INR, not rider identity) |
| Local Windows paths (`E:\Coding`, `C:\Users`, `file:///e:`) | **PASS (fixed)** | Initially flagged in `.env.example`, `dashboard_summaries.json`, `data_quality_report.md`, `phase3_final_audit.md`, and `data/processed/pipeline_audit.json`. **All sanitized / gitignored** — only the negative-assertion test strings in `tests/test_dashboard.py` remain. |

---

## 4. Dependency Compatibility

| File | Dependencies | Streamlit Cloud Compatibility |
|---|---|---|
| `dashboard/requirements.txt` | `streamlit>=1.50,<2.0`, `pandas>=2.2,<4.0`, `plotly>=5.24,<7.0`, `pyarrow>=17.0,<27.0`, `numpy>=2.0,<3.0` | Compatible with Python **3.12, 3.13, and 3.14** on Linux (`manylinux` wheels). |
| Root `requirements.txt` | Same runtime stack + `duckdb>=1.1,<2.0`, `scipy>=1.14,<2.0`, `pytest>=8.0,<10.0` | Compatible with Python **3.12, 3.13, and 3.14**. Note: Streamlit Community Cloud checks the app's own folder first, so it uses `dashboard/requirements.txt`. The root file is for local development. |

- Updated `use_container_width=True` → `width="stretch"` across all 24 Streamlit UI calls in `dashboard/app.py` to remove Streamlit `1.69+` deprecation warnings.
- Updated `streamlit>=1.50,<2.0` minimum constraint so `width="stretch"` is guaranteed on any resolved install.
- README deployment instructions match actual repo layout (`Main file path: dashboard/app.py`, recommended Python `3.12` / `3.13`, empty Secrets).

---

## 5. Clean-Checkout Deployment Test Results

- **Isolated staging directory**: Copied **only** `dashboard/`, `.streamlit/config.toml`, `requirements.txt`, and `README.md` (zero `src/`, zero `data/`, zero `.env`, zero `reports/`).
- **Clean-checkout `AppTest` run**: **PASS (`exit code 0`, `7` tabs rendered, `0` exceptions)**.
- **Live HTTP server probe inside sandbox (`127.0.0.1:8599/_stcore/health`)**: Could not reach loopback port inside the isolated Windows sandbox environment (`None`). Re-run `streamlit run dashboard/app.py` in a normal local terminal before pushing to verify browser rendering interactively.
- **Full pytest suite**: Executed after sanitization and `width="stretch"` update (results reported in completion message).

---

## 6. Remaining Blockers

- **None for code, security, privacy, or assets.**
- **Minor operational checks before public launch**:
  1. Perform one manual browser check locally (`.\.venv\Scripts\streamlit.exe run dashboard/app.py`) since the sandbox blocks external loopback access.
  2. When initializing Git and pushing, run `git status` once before `git commit` to confirm `.env`, `.venv/`, `data/processed/`, and `exp_customer_level.csv` are untracked.
