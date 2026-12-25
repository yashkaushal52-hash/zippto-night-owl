# Bonus Analysis

Produced by `src/bonus_analysis.py` from `sql/analysis/bonus_night_users_day_orders.sql` and `sql/analysis/bonus_weekly_night_orders.sql`.

## 1. Do night users order more during the day too?

**No.** Since launch, night users placed 3.439 day orders each and other customers placed 3.437. The difference is +0.002 (95% CI -0.069 to +0.073, p = 0.960).

| Average day orders per customer | Customers | 8 weeks before launch | 8 weeks after launch | Change |
|---|---:|---:|---:|---:|
| Night users (1+ night order) | 8,968 | 3.454 | 3.439 | -0.015 |
| Other customers | 33,032 | 3.399 | 3.437 | +0.038 |

Night users' day orders changed by -0.053 compared with other customers (95% CI -0.114 to +0.008, p = 0.089). The data gives no clear sign that night ordering builds a daytime habit, or that it takes orders away from the day.

**Caution:** customers chose to order at night, so this comparison shows a pattern, not cause and effect.

## 2. Night demand for the next 4 weeks (weeks 17–20)

| Scenario | Orders per week | 95% range for one week | Orders in 4 weeks | Margin after store cost, 4 weeks |
|---|---:|---:|---:|---:|
| Today's mix (half get free delivery) | 3,570 | 3,404–3,736 | 14,280 | −₹3.26 lakh |
| Everyone pays ₹25 (estimate) | 3,441 | 3,185–3,697 | 13,764 | −₹1.73 lakh |

Charging everyone gives up few orders, because the free-delivery lift has already faded. It cuts the expected loss, but night delivery as a whole still loses money. That is why the memo also recommends fixing the low-volume cities.

### Method

The forecast is the average of the last 4 weeks. The "everyone pays" case scales the control group up to all customers. I compared three simple methods by forecasting later weeks from earlier ones:

| Method | Average error |
|---|---:|
| Last week repeated | 1.3% |
| Average of last 4 weeks | 3.4% |
| Straight-line trend | 6.1% |

Repeating last week scored best, partly because the early tests include the launch surge. I kept the four-week average because a single week is noisy, especially when the control group is scaled up. The choice matters little: last week had 3,538 orders, 0.9% away from the average.

### Weekly history

| Week | Night orders | If everyone paid ₹25 (estimate) |
|---|---:|---:|
| 9 | 3,946 | 3,334 |
| 10 | 3,766 | 3,313 |
| 11 | 3,791 | 3,575 |
| 12 | 3,560 | 3,319 |
| 13 | 3,538 | 3,366 |
| 14 | 3,637 | 3,422 |
| 15 | 3,567 | 3,438 |
| 16 | 3,538 | 3,539 |

**Caution:** there are only 8 weeks of night data. The forecast cannot account for festivals, new stores, price changes or longer-term growth, and the range assumes the next weeks behave like the last four.
