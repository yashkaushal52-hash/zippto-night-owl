# AI Judgment

AI tools were used throughout this project. This page says where they helped, how their work was checked, and where it was wrong.

## Where AI helped

| Tool | What it did |
|---|---|
| Antigravity | Built the first version: data cleaning, SQL, unit economics, experiment analysis, dashboard and reports |
| Claude Code | Audited that version, fixed the errors it found, redesigned the dashboard, and added the hour-band, order value, day-order and forecast analyses and most of the tests |

I set the task and rules, reviewed the findings at each stage, decided what to change, and committed the code.

## How the work was checked

- **A second tool audited the first.** It recalculated the 12 answers and the main experiment results from the raw files, without using the project's code.
- **The check is now part of the project.** `src/phase3_audit.py` rebuilds the results separately and compares them with the saved ones. It stops with an error if any value differs.
- **Tests were tried on the old code.** Most tests written for a bug were also run against the faulty version, to confirm that they fail there.
- **The dashboard was opened in a browser** with different filters, not just run through automated tests.

## One place AI was wrong: the store scorecard

**What it showed:** with only control customers selected, the dashboard listed **8 of 16** night stores as profitable. The true figure is **1 of 16**.

**Why it was wrong:** both experiment groups share each store's fixed cost of ₹2,300 a night. The AI-written code showed that full cost, but judged each store on a margin carrying only the control group's share of it.

**How it was found:** variable margin minus fixed cost should equal the final margin. With all customers it did (−₹6.32 lakh). With only control customers, the same sum gave −₹12.18 lakh, but the table showed −₹1.13 lakh.

**The fix:** any margin after store cost now covers both groups, whatever the filter. Tests check that changing the experiment filter cannot change a store's result.

**Why it matters:** the code ran, the page looked right, and all 30 tests at the time passed. A manager could have concluded that half the stores were profitable.

## Other AI mistakes that were corrected

- **A projection was called a saving.** The memo said that stopping free delivery "avoids" ₹5.24 lakh. That figure assumes all 42,000 customers get free delivery, and only 21,098 did. The experiment's estimated cost was ₹2.63 lakh.
- **An average was stated as a fact about every order.** The memo said "every night order" earns ₹61.99 before store cost. In fact, 447 of 13,589 control orders lose money.
- **A chart ignored a filter.** The delivery-time chart looked the same whatever dates were selected.

## What I take from this

AI was fast at building and at recalculating. Its mistakes were mostly in meaning: what a cost covers, which customers a number describes, and whether a figure is measured or projected. Those are the parts that need checking by a person who understands the business question.
