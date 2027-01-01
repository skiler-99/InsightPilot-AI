# How much did revenue change after accounting for repeats?

**Synthetic business review · January 1 to February 11, 2026**

The first eleven days of February recorded **4,789 more revenue units**
than the first eleven days of January. The direction holds under both
duplicate policies. The size of the increase depends on whether two repeated
January rows belong in the baseline. Currency is unspecified.

## Observations and sensitivity

January has 31 observed days and February only 11. Compare the same days
of each month, endpoints included. The full [synthetic table](../src/insightpilot/dashboard/data.py)
has 170 rows and 168 distinct order IDs. All 170 revenue values are usable.
The default total retains every row. A separate sensitivity check keeps the
first instance of each identical full row. Matching order IDs alone would
be insufficient grounds to remove records.

| Counting policy | Full 42 days | Jan 1–11 | Feb 1–11 | Change | Change / January |
| --- | ---: | ---: | ---: | ---: | ---: |
| All rows | 61,201 | 13,469 | 18,258 | +4,789 | +35.56% |
| Exclude exact repeats | 60,390 | 12,658 | 18,258 | +5,600 | +44.24% |

Both repeats fall in the January window. Removing their combined 811 lowers
the baseline from 46 rows to 44 and leaves February's 44 rows unchanged.
The [independent pandas check](../tests/test_portfolio.py) recomputes the
two windows with and without `drop_duplicates()`. The [report tests](../tests/test_reports.py)
reconcile the original totals and coverage with the export.

## Where the difference appears

With all rows included, North rises from 2,294 to 4,389. It has the largest
regional increase. Each row below partitions the **same** overall change.

| Breakdown | Signed contributions | Sum | Residual |
| --- | --- | ---: | ---: |
| Region | North +2,095 · South +1,987 · East +552 · West +155 | +4,789 | 0 |
| Category | Home +2,638 · Office +1,678 · Travel +473 | +4,789 | 0 |

Adding the two rows would count the increase twice. These comparisons cannot
identify a cause. See the [window and reconciliation tests](../tests/test_investigation.py)
and [independent grouped sums](../tests/test_portfolio.py).

## Estimates, assumptions and a decision rule

- **Estimate.** Over two validation weeks, mean absolute error in daily
  revenue units was 627.71 for repeating the previous week and 223.49 for
  ridge. The choice was frozen before February 5–11. On that final week,
  weekly MAE was **820.57** and ridge MAE **275.11**. The February 12–18
  estimates use a refit through February 11. Just 42 synthetic days and one
  holdout week give little evidence about future accuracy.
  [Chronology tests](../tests/test_forecast.py) · [Independent numerical checks](../src/insightpilot/evaluation/synthetic_v1.py)
- **Assumption.** Uniform +10% effective price and −5% volume give
  `61,201 × 1.10 × 0.95 = 63,955.045`, a hypothetical increase of 2,754.045.
  The factors are independent. No demand response or profit is estimated.
  [Scenario tests](../tests/test_scenario.py) · [Exact exported result](../tests/test_portfolio.py)
- **Observed threshold.** January 29–February 4 totaled 10,670 and February
  5–11 totaled 12,566. The exact change is `100 × 1,896 / 10,670` percent,
  or 17.769447…%. An inclusive rise rule triggers at 17.76% and stays quiet
  at 17.77%, even though the display rounds to 17.77%.
  [Boundary tests](../tests/test_monitoring.py) · [Daily reference](../tests/test_portfolio.py)

## Recommendation

Confirm the repeated records with the source owner before choosing a headline
growth rate. Review North's order mix over additional comparable weeks before
changing prices. This exercise measures no real business impact.

[Run the demo](DEMO.md) or use the [installed interpreter](../README.md#quick-start)
to reproduce the figures locally.

```console
python -m pytest -q tests/test_portfolio.py tests/test_investigation.py tests/test_reports.py tests/test_forecast.py tests/test_scenario.py tests/test_monitoring.py
python -m insightpilot.evaluation
python -m insightpilot.reporting.sample
```
