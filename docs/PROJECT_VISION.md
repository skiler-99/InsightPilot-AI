# Project vision

**From Business Questions to Evidence-Backed Decisions.**

## Business problem

Teams often agree on a headline number while disagreeing about its meaning.
A change in reported sales could reflect fewer orders, a shift in product mix,
a different treatment of returns or a missing batch of records. The distinction
matters before anyone acts on the result.

InsightPilot AI aims to connect a business question to the data, calculations
and assumptions behind an answer. The person making the decision should be
able to inspect those steps and challenge the interpretation.

## Target users

| User | Job to be done |
| --- | --- |
| Data analyst | Check source quality, reproduce calculations and investigate anomalies. |
| Business analyst | Apply consistent metric definitions, compare segments and evaluate options. |
| Business stakeholder | Understand the size of a change, its possible drivers and the limits of the evidence. |

## Project objectives

1. Surface missing, inconsistent or incomplete data before drawing conclusions.
2. Show the source, time period, filters and calculation used for each metric.
3. Ground generated explanations in query results and relevant documents.
4. Separate observed facts, hypotheses, forecasts and scenario assumptions.
5. Keep decisions under human review and make analysis reproducible locally.

## Long-term capabilities

For a question such as “Why did net sales fall, and what could we do?”, the
planned workflow would support four kinds of analysis.

- **Descriptive** — compare net sales across equivalent periods and flag
  incomplete coverage.
- **Diagnostic** — quantify which segments contributed to the difference and
  identify hypotheses that require more evidence.
- **Predictive** — compare a forecast with a baseline and explain uncertainty.
- **Prescriptive** — compare potential actions under stated constraints, costs
  and assumptions.

If returns data is missing, the system should explain why net sales cannot be
verified and identify the missing input. These are design goals for future
phases. The current scope is documented in [progress](PROGRESS.md).
