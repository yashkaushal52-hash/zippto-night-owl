# Independent Project Audit

**Date:** 25 December 2026  
**Version audited:** commit `9037622`  
**Status:** all findings below have since been fixed. See [final_submission_readiness.md](final_submission_readiness.md)  
**Scope:** data pipeline, 12 business answers, unit economics, experiment, dashboard, CFO memo, documentation

## 1. Conclusion

The analysis is correct. A separate recalculation from the raw files, using none of the project's code, reproduced all 12 business answers and the main unit-economics and experiment results.

The problems are in how some results are presented. Two could mislead a reader and should be fixed first:

1. The store scorecard shows wrong profitability when one experiment group is selected.
2. The CFO memo and dashboard present a full-rollout projection of ₹5.24 lakh as a saving or a loss that happened. The measured loss was ₹2.63 lakh.

None of the proposed fixes changes a business answer, the contribution margin (CM) formula or the experiment result.

| Severity | Findings |
|---|---:|
| Critical | 0 |
| High | 2 |
| Medium | 7 |
| Low | 8 |

## 2. How this was checked

- **Independent recalculation:** a new script read the raw CSV and JSON files directly and rebuilt cleaning, refunds, costs and experiment statistics.
- **Dashboard:** the app was run with Streamlit's AppTest under different filters. It was not reviewed visually in a browser.
- **Clean copy:** the pipeline, analysis and asset-build modules, plus the test suite, were run on a fresh export of the commit, using the existing Python environment. A fresh dependency install has not been tested yet. The data-quality report step was not repeated on this export.
- **Tests:** 30 of 30 passed.

## 3. Verified results

### Definitions and method

| Check | Result |
|---|---|
| Night is 00:00–03:59 IST | Correct. No delivered orders fall in 04:00–05:59, so the "Day (06:00–23:59)" label is also accurate |
| Launch is 28 September 2026, 00:00 IST | Correct. No night orders exist before launch |
| UTC conversion | Correct. All 102,224 `legacy_pos` rows, and only those, are in UTC |
| Duplicates | 3,702 removed, with no conflicting values between copies |
| Refund attribution | Correct. All 10,005 refunds match a delivered parent order |
| Rider cost by IST hour | Correct |
| Night store cost | Correct. 16 stores × 56 nights = 896 store-nights × ₹2,300 = ₹20,60,800 |
| CM formula | Matches the cost sheet |
| Experiment population | Correct. All 42,000 assigned users are included, with zero-order users |
| Experiment fees | Control always paid ₹25 at night; free delivery always paid ₹0 |

### The 12 business answers

| Question | Independent result | Matches |
|---|---|:---:|
| Q1 Delivered orders | 316,981 | Yes |
| Q2 Net GMV by city | Bengaluru ₹3,21,23,772; Mumbai ₹2,91,64,027; Gurugram ₹1,70,17,373; Hyderabad ₹1,68,15,853 | Yes |
| Q3 Night share | 16.89% | Yes |
| Q4 Average order value | Night ₹475.08; day ₹575.30 | Yes |
| Q5 On-time | Night 80.31%; day 66.58% | Yes |
| Q6 CM per order | Night −₹21.52; day +₹97.17 | Yes |
| Q7 Most negative city | Hyderabad, −₹52.14 | Yes |
| Q8 Night repeat rate | 85.72% | Yes |
| Q9 Refund rate | Night 2.72%; day 1.81% | Yes |
| Q10 Duplicates removed | 3,702 | Yes |
| Q11 UTC rows | 102,224 | Yes |
| Q12 Night orders per user | 0.746706 vs 0.650129 (+14.85%) | Yes |

### Experiment and break-even

| Measure | Independent result | Matches |
|---|---|:---:|
| Group sizes | 21,098 free delivery; 20,902 control (sample-ratio p = 0.339) | Yes |
| Night variable CM per user | ₹27.82 vs ₹40.30 = **−₹12.48** (p = 5.5 × 10⁻⁴⁸) | Yes |
| 95% confidence interval | −₹14.16 to −₹10.80 (normal approximation); project bootstrap: −₹14.14 to −₹10.75 | Yes |
| Total variable CM per user | −₹7.47 (p = 0.020) | Yes |
| Night conversion | 21.18% to 21.53% (p = 0.377, not significant) | Yes |
| Day orders per user | +0.95% (p = 0.275, not significant) | Yes |
| Break-even orders per store-night | 37.11 control; 47.22 blended; 61.73 free delivery | Yes |
| Week 16 lift | −0.03% | Yes |

## 4. High-severity findings

### H1. Store scorecard is wrong when an experiment group is selected

- **Where:** `dashboard/app.py`, lines 495–520
- **Type:** mismatched denominators, which produce a misleading status

| Filter | Shown as profitable | Variable CM | Fixed cost shown | Official CM shown |
|---|---:|---:|---:|---:|
| All | 1 of 16 | ₹14.29 lakh | ₹20.61 lakh | −₹6.32 lakh |
| Control | **8 of 16** | ₹8.42 lakh | ₹20.61 lakh | **−₹1.13 lakh** |
| Free delivery | 0 of 16 | ₹5.87 lakh | ₹20.61 lakh | −₹5.19 lakh |

Variable CM minus fixed cost equals official CM only in the first row. With one group selected, the fixed cost is the store's full cost, but official CM carries only that group's share of it.

Both groups use the same stores on the same nights, so one group cannot make a store profitable. Charging control the full cost would show 0 of 16, which would also mislead.

- **Correction:** always calculate the scorecard from all night orders. Keep the city, store and date filters, and say in the UI that the experiment filter does not apply.
- **Tests:** the scorecard is the same for every experiment setting, and variable CM minus fixed cost equals official CM for every store.
- **Effect on results:** none. The unfiltered answer stays 1 of 16.

For context, scaling the control group to all users suggests about 5 of 16 stores (all four in Bengaluru and one in Mumbai) would cover their costs if everyone paid ₹25. This is an estimate, not an observed result.

### H2. ₹5.24 lakh is a projection, not a saving or an actual loss

- **Where:** `reports/cfo_memo.md`, line 65; `dashboard/app.py`, line 324

| Figure | Calculation | Meaning |
|---|---|---|
| **₹2.63 lakh** | 21,098 treated users × ₹12.48 | Estimated loss caused during the 8-week experiment (95% CI: ₹2.28–2.99 lakh) |
| **₹5.24 lakh** | 42,000 users × ₹12.48 | Projected 8-week loss if every user had free delivery, compared with none |

The memo says stopping the subsidy "avoids" ₹5.24 lakh. About half the users never had free delivery, so stopping it today does not save that amount. The dashboard says free delivery "destroyed" about ₹524,051 "over 8 weeks", as though it happened.

`reports/experiment_analysis.md` describes the figure correctly ("at full 42,000-user rollout"). The qualifier was lost in the memo and dashboard.

- **Correction:** lead with ₹2.63 lakh as the experiment's estimated cost. Show ₹5.24 lakh only as a labelled full-rollout projection. Do not call either one savings.
- **Effect on results:** wording only. The STOP recommendation still holds.

## 5. Medium-severity findings

| ID | Finding | Where | Correction |
|---|---|---|---|
| M1 | **Delivery-time histogram ignores the date filter.** The chart was identical for all dates, week 9 and week 16. Its data file has no date column. | `dashboard/data_loader.py` `apply_hist_filters`; `src/build_dashboard_assets.py` lines 70–88 | Add the order date to the file and apply the filter. The file grows from about 7 KB to 81 KB |
| M2 | **Lift shows as both 14.85% and 14.86%.** The true value is 14.854998%. It was rounded to 14.8550, then rounded again. | `reports/cfo_memo.md` lines 15 and 52; `reports/business_questions.md` line 461; `reports/phase3_final_audit.md` line 162 | Use +14.85% everywhere and fix the generator that rounds twice |
| M3 | **Metrics are typed into dashboard text** although the app claims "zero hardcoded business metrics". All those checked are correct today, but would go stale if data changed. | `dashboard/app.py` lines 203, 354, 452–454, 593, 607–608, 678, 688–692 | Read values from the dashboard data. Leave fixed definitions as text |
| M4 | **"Every night order generates +₹61.99" is wrong.** This is an average. 447 of 13,589 control night orders have negative variable CM. | `reports/cfo_memo.md` line 15 | Say "on average" |
| M5 | **The "one-page" memo is 1,015 words** with two tables. | `reports/cfo_memo.md` | Cut to about 400–450 words |
| M6 | **Two README steps crash on Windows if output is redirected to a file or pipe,** because `₹` cannot be encoded. Reports are written before the crash. | `src/business_questions.py` line 248; `src/unit_economics.py` line 227 | Make console output UTF-8 safe |
| M7 | **README setup is incomplete and one claim is wrong.** It has no environment or install step. Streamlit Cloud checks the app's own folder for requirements before the repository root, not the reverse. | `README.md` | Add setup steps and correct the claim |

## 6. Low-severity findings

| ID | Finding | Correction |
|---|---|---|
| L1 | "+7.59% repeat rate" in `reports/experiment_analysis.md` is the relative lift. The rate rose from 17.63% to 18.97%. | Reword in the generator |
| L2 | The verdict, break-even and city-density content does not follow the sidebar filters, and this is not stated. | Label as full post-launch results |
| L3 | `enableCORS = false` allows cross-origin access without a clear need. Streamlit logs a warning. | Remove the setting |
| L4 | The store filter logs a Streamlit warning about its default value. | Remove the duplicate default |
| L5 | `src/phase3_audit.py` calculates values but never fails on a mismatch, so the "PASS" labels are handwritten. | Add comparisons or reword the claim |
| L6 | One test compares column names but not values, despite its name. Another has an undefined variable in its failure message. | Strengthen both |
| L7 | Negative amounts appear as `₹-21.52`. | Show as `−₹21.52` |
| L8 | Row order in one `reports/unit_economics.md` table can change between runs. Values are unaffected. | Add a tie-breaker to the sort |

## 7. What should not change

- Cleaning, timezone, duplicate and refund logic
- The CM formula and night store cost allocation
- All 12 business answers
- Experiment method and results
- The STOP recommendation
- The dashboard's overall structure

**Privacy:** no raw data, customer-level data, credentials or `.env` file is tracked in Git.

## 8. Insights the memo could use

- **The subsidy became more costly over time.** The weekly loss per user grew from ₹0.77 in week 9 to ₹2.17 in week 16, because the order lift faded while the fee was still waived.
- **Bengaluru's case is solid; Mumbai's is not settled.** If all users paid ₹25, estimated CM per night order is +₹7.90 in Bengaluru (95% CI: +₹4.82 to +₹10.74) and −₹0.74 in Mumbai (95% CI: −₹4.59 to +₹2.60). Mumbai could fall on either side of break-even.

## 9. Proposed order of work

| Stage | Work |
|---|---|
| 2. Critical correctness | H1 with tests; H2 in the memo and dashboard; M4, which is in the same memo section |
| 3. Filters and metrics | M1, M2, M3, L1, L2, L4 |
| 4. Dashboard design | Proposal first, then approved changes, including L7 |
| 5. Documentation and validation | M5, M6, M7, L3, L5, L6, L8, then full tests and the readiness report |
