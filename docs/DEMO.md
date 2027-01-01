# Three minutes with synthetic orders

[Start the local app](../README.md#quick-start) before the timer. Keep
**Offline rules** and all rows. This walkthrough uses only built-in data
and notes. Revenue has no stated currency.

| Time | Click or ask | What to check |
| --- | --- | --- |
| 0:00–0:20 | **Load sample data → Ask Data → Distinct orders** | Overview counts 170 source rows. Ask Data counts 168 unique non-null order IDs. |
| 0:20–0:40 | Enter `Revenue without duplicates` in **Business question** and click **Ask → Calculation & SQL**. | 61,201 including all rows, 60,390 excluding exact repeats. Difference 811. Inspect the SELECT and 170 valid rows. |
| 0:40–1:00 | **Knowledge → Add sample notes → How are duplicates handled?** | Expand **Source 1** if needed. Line 3 of `Order policy.md` says to keep repeats in default totals. The note explains policy. SQL supplies the amounts. |
| 1:00–1:25 | **Investigate → Compare Jan 1–11 with Feb 1–11, 2026** | Both have 11 observed days. 13,469 → 18,258, up 4,789 or 35.56%. North contributes 2,095. Check zero residual in each separate breakdown. |
| 1:25–1:45 | **Planning → Forecast**. Scroll to **How accurate were the predictions?** | Validation MAE selected ridge. Final-week MAE was 275.11 versus 820.57 for weekly repetition. Only 42 days of history. |
| 1:45–2:00 | **What-if**. Enter `10` for effective price and `-5` for volume. Press Enter after each. | The exact line shows 63,955.045, up 2,754.045. Observations remain unchanged. |
| 2:00–2:25 | **Alerts → Revenue direction → Rise**, 7 days. Enter `17.76`, press Enter, then **Check now**. Repeat at `17.77`. | 10,670 → 12,566. The first check triggers. The second stays quiet because 17.769447…% rounds up for display. Leave 17.77 selected. |
| 2:25–3:00 | **Reports**. Select **Investigation**, **What-if scenario**, **Forecast** and **Alert rule**. Review the summaries and **Review calculations and masked JSON**. Choose **Approve this snapshot**. | Check `source_kind` is `synthetic_sample`. Use **Download business PDF** and **Download report JSON** before leaving the view. All three pages say **SYNTHETIC SAMPLE**. |

Wait for each preview update. Tab to a checkbox and press Space to toggle it.
If a section is unavailable, restore the original scope, rerun Investigate and
re-enter the Planning settings. Changing views revokes download approval.

**Reset** — Open the sidebar with the top-left chevron if collapsed. **Reset
filters** restores all rows. **Clear dataset** also discards notes, history
and the session report. Choose **Load sample data** to start again.

[Check the arithmetic](CASE_STUDY.md) · [Generate the same review locally](../README.md#regenerate-the-sample-review)
