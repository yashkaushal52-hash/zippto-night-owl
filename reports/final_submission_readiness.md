# Final Submission Readiness

**Date:** 25 December 2026  
**Project:** Zippto Night Owl, India AI Open Round 2, Data Analyst (Build)

## Status

**Ready to submit,** once the latest changes are pushed and the live dashboard has been checked in a browser.

- All 17 findings from the [project audit](independent_project_audit.md) are fixed.
- All 85 tests pass.
- Every mandatory requirement in the brief is covered, plus two bonus analyses.
- The 12 business answers did not change. Only the rounding of the Q12 lift was corrected.

## Coverage of the brief

| Requirement | Where it is |
|---|---|
| M1 Data quality, with counts before and after | Report section 3; dashboard tab *Data Quality & Methods* |
| M2 Unit economics by hour band and city | Report section 4; dashboard tab *Unit Economics* |
| M3 The 12 questions with their queries | Report section 1 and appendix; `sql/analysis/` |
| M4 Experiment: randomisation, conversion, frequency, order value, margin and novelty | Report section 5; dashboard tab *Free-Delivery Experiment* |
| M5 Dashboard: city, hour band, week and experiment filters, with drill-down | Live dashboard; drill-down is in the *City & Store* tab |
| M6 CFO memo: decision, three pieces of evidence, risks | Report section 2; `reports/cfo_memo.md` |
| M7 AI judgment | Report section 6; `reports/ai_judgment.md` |
| Bonus: day orders of night users, and a 4-week forecast | Report section 7; dashboard tab *Habit & Forecast* |

The "ask the data" chat was not built.

## Final checks

| Check | Result |
|---|---|
| Full test suite in a new environment (Python 3.14) | 85 of 85 passed |
| README rebuild steps from a clean copy | All 8 commands ran without errors |
| Pipeline data checks | 16 of 16 passed |
| Results recalculated separately from the raw files | 50 of 50 values match |
| Dashboard with only the packages in `dashboard/requirements.txt` | All 8 tabs load with no errors |
| Raw data files | Unchanged (checksums match) |
| CFO memo | Fits on one A4 page |

## Audit findings and fixes

| ID | Finding | Fix |
|---|---|---|
| H1 | Store scorecard was wrong when one experiment group was selected | Margins after store cost now always cover both groups |
| H2 | ₹5.24 lakh was described as a saving or an actual loss | Now labelled as a projection; the experiment's estimated impact is ₹2.63 lakh |
| M1 | Delivery-time chart ignored the date filter | The chart now follows it |
| M2 | Lift shown as both 14.85% and 14.86% | 14.85% everywhere |
| M3 | Figures typed into dashboard text | Read from the dashboard data |
| M4 | Memo claimed every night order makes money | Now says "the average night order" |
| M5 | CFO memo was over 1,000 words | Rewritten to fit one page |
| M6 | Two commands crashed on Windows when output was redirected | Fixed |
| M7 | README had no setup steps and a wrong deployment note | Both corrected |
| L1 | A 7.59% lift was described as the repeat rate | Now shows the rates: 17.63% to 18.97% |
| L2 | Sections that ignore the filters did not say so | Labelled |
| L3 | Cross-origin protection was switched off | Setting removed, so the safe default applies |
| L4 | Store filter logged a warning | Fixed |
| L5 | Audit "PASS" labels were not checked by code | The audit script now compares 50 values and fails on a mismatch |
| L6 | Two weak tests | Now compare actual values and report errors correctly |
| L7 | Negative amounts shown as `₹-21.52` | Dashboard and memo now show `−₹21.52` |
| L8 | One table's row order could change between runs | Tie-breaker added |

The dashboard was also redesigned, with key figures and the recommendation shown first.

## Known limitations

**Analysis**
- The experiment covers 8 weeks. The lift had gone by week 16, but later behaviour is unknown.
- City results at a ₹25 fee are estimates scaled up from control customers. Mumbai is too close to break-even to call.
- The 4-week forecast rests on only 8 weeks of night data. In the backtest, repeating the last week scored better than the four-week average that is used; the two forecasts differ by about 1%.
- Both experiment groups share the same stores, so the effect of free delivery is measured on margin before fixed store cost.
- The official margin formula excludes refunds. A separate view shows their effect.
- The data does not say why orders were refunded.

**Dashboard**
- The repeat rate shows N/A for custom dates, or for more than one store, week or hour band, because the same customer could be counted twice.
- Experiment results always cover all 42,000 assigned users and do not follow the filters. The page says so.
- The conclusions, such as the Executive Verdict heading, are written text. They would need review if the data changed.

**Testing**
- Tests ran on Windows with Python 3.14. Other versions and Linux were not tested directly.
- The live dashboard was checked separately, before the latest additions. It needs one more look after the next push.

## Privacy review

- No raw data, customer-level rows, `.env` file, database, virtual environment or credentials are among the files for Git.
- The dashboard data holds totals by date, store, time of day and experiment group. It has no customer, order or rider IDs, although some totals cover a single order. Repeat customers are stored only as counts.

## Before submitting

1. Commit and push the latest changes.
2. Open the GitHub repository and check that the README and CFO memo display correctly.
3. Open the live dashboard in a private browser window to confirm it loads without a login.
4. Click through all eight tabs and try the week, hour band, city and experiment filters.
5. Submit the repository, dashboard and report links before 27 December 2026, 11:59 PM IST.
