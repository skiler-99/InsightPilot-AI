"""Fixed comparison of two inclusive windows, using the existing metric contract."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from time import monotonic

from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.analytics import profile
from insightpilot.database.local import Answer, execute
from insightpilot.semantic.catalog import Catalog, Plan
from insightpilot.workflow import Permission, Route

MAX_STEPS = 6
MAX_SECONDS = 10
MAX_VISIBLE = 20


@dataclass(frozen=True)
class Interval:
    start: date
    end: date

    def __post_init__(self):
        if (
            type(self.start) is not date
            or type(self.end) is not date
            or self.start > self.end
        ):
            raise QuestionError("Choose a valid start and end date for each interval.")

    @property
    def days(self):
        return (self.end - self.start).days + 1


@dataclass(frozen=True)
class Period:
    window: Interval
    rows: int
    observed: int
    missing: int
    excluded: int
    repeats: int
    revenue: Decimal | None


@dataclass(frozen=True)
class Bucket:
    rows: int
    valid: int
    value: Decimal | None


@dataclass(frozen=True)
class Contribution:
    label: str | None
    before: Bucket
    after: Bucket
    change: Decimal | None
    status: str


@dataclass(frozen=True)
class Breakdown:
    group: Group
    column: str
    contributions: tuple[Contribution, ...]
    omitted: int
    unresolved: int
    residual: Decimal


@dataclass(frozen=True)
class Study:
    plan: Plan
    before: Period
    after: Period
    undated: int
    change: Decimal | None
    percent: Fraction | None
    breakdowns: tuple[Breakdown, ...]
    warnings: tuple[str, ...]
    trace: tuple[str, ...]
    templates: tuple[str, ...]
    stop: str


def _buckets(answer: Answer, period: Period):
    groups = {r.label: Bucket(r.rows, r.valid, r.value) for r in answer.groups}
    # The SELECT excludes null grouping keys. Recover that exact bucket by subtraction.
    rows = period.rows - answer.total.rows
    if rows:
        valid = period.rows - period.excluded - answer.total.valid
        value = period.revenue - (answer.total.value or Decimal(0)) if valid else None
        groups[None] = Bucket(rows, valid, value)
    return groups


def _breakdown(group, column, first, second, change):
    absent = Bucket(0, 0, None)
    contributions = []
    for key in sorted(
        first.keys() | second.keys(), key=lambda k: (k is not None, k or "")
    ):
        a, b = first.get(key, absent), second.get(key, absent)
        status = "New" if not a.rows else "Absent" if not b.rows else "Present in both"
        if (a.rows and not a.valid) or (b.rows and not b.valid):
            amount = None
            status += " · missing measure"
        else:
            # An absent group contributes no recorded revenue. Retain its absent label.
            amount = (b.value or Decimal(0)) - (a.value or Decimal(0))
        contributions.append(Contribution(key, a, b, amount, status))
    contributions.sort(
        key=lambda item: (item.label is not None, -abs(item.change or 0))
    )
    shown = tuple(contributions[:MAX_VISIBLE])
    unresolved = sum(c.change is None for c in contributions)
    omitted = len(contributions) - len(shown)
    residual = change - sum(c.change for c in shown if c.change is not None)
    if not omitted and not unresolved and residual:
        raise QuestionError("Breakdown did not reconcile. No comparison was published.")
    return Breakdown(group, column, shown, omitted, unresolved, residual)


def revenue_change(before: Decimal, after: Decimal) -> tuple[Decimal, Fraction | None]:
    """Use the same signed change and positive denominator policy across views."""
    with localcontext() as context:
        context.prec = 80
        change = after - before
        percent = Fraction(change) * 100 / Fraction(before) if before > 0 else None
    return change, percent


def investigate(catalog: Catalog, baseline: Interval, comparison: Interval) -> Study:
    Route.STUDY.require(Permission.COMPARE)
    if baseline.end >= comparison.start:
        raise QuestionError(
            "Choose non-overlapping periods with the baseline first. Both endpoints count."
        )
    deadline = monotonic() + MAX_SECONDS
    trace = []
    templates = []
    warnings = []

    def checkpoint():
        if monotonic() >= deadline:
            raise QuestionError(
                "Stopped at the time limit. Narrow the filters and try again."
            )

    def query(scope, plan, side):
        Route.STUDY.require(Permission.SELECT)
        checkpoint()
        if len(trace) >= MAX_STEPS:
            raise QuestionError(
                "Stopped at the query limit. No partial results retained."
            )
        result = execute(scope, plan, deadline=deadline)
        checkpoint()
        trace.append(
            f"{side} · {plan.intent.question} · {result.rows} input rows · {result.total.valid} valid · LIMIT {result.limit}"
        )
        if result.sql not in templates:
            templates.append(result.sql)
        return result

    plan = catalog.plan(Intent(Action.REVENUE))
    monthly = catalog.plan(Intent(Action.REVENUE, Group.MONTH))
    dates = catalog.dimension(monthly)
    undated = int(dates.isna().sum())
    if undated:
        warnings.append(
            f"{undated:,} filtered rows lack a usable date and fall outside both periods."
        )
    periods = []
    scopes = []
    for side, window in (("Baseline", baseline), ("Comparison", comparison)):
        mask = dates.between(window.start, window.end, inclusive="both")
        frame = catalog.current.loc[mask]
        scope = replace(catalog, current=frame)
        result = query(scope, plan, side)
        repeats = profile(frame).duplicate_rows
        observed = int(dates[mask].nunique())
        missing = int(frame.iloc[:, plan.measure].isna().sum())
        excluded = len(frame) - result.total.valid
        periods.append(
            Period(
                window,
                len(frame),
                observed,
                missing,
                excluded,
                repeats,
                result.total.value,
            )
        )
        scopes.append(scope)
        if observed < window.days:
            warnings.append(
                f"{side} has observations on {observed} of {window.days} calendar days. Gaps are not zeros."
            )
        if excluded:
            warnings.append(
                f"{side} excludes {excluded} rows without finite revenue. Totals use available values only."
            )
        checkpoint()
    before, after = periods
    if baseline.days != comparison.days or before.observed != after.observed:
        warnings.append(
            "Unequal exposure. Totals span different numbers of calendar or observed days."
        )
    breakdowns = []
    change = percent = None
    if before.revenue is None or after.revenue is None:
        stop = "Stopped early · Both periods need at least one valid revenue value."
    else:
        with localcontext() as context:
            context.prec = 80
            change, percent = revenue_change(before.revenue, after.revenue)
            if percent is None:
                warnings.append(
                    "Percentage change is unavailable for a zero or negative baseline."
                )
            limited = False
            for group in (Group.REGION, Group.CATEGORY):
                try:
                    grouped = catalog.plan(Intent(Action.REVENUE, group))
                except QuestionError as error:
                    warnings.append(f"{group.value.title()} breakdown skipped. {error}")
                    limited = True
                    continue
                a = _buckets(query(scopes[0], grouped, "Baseline"), before)
                b = _buckets(query(scopes[1], grouped, "Comparison"), after)
                part = _breakdown(
                    group, catalog.source.columns[grouped.dimension], a, b, change
                )
                limited = limited or bool(part.omitted or part.unresolved)
                breakdowns.append(part)
            stop = (
                "Limited · Review missing dimensions, unresolved groups or residuals."
                if limited
                else "Complete · Both breakdowns reconcile independently."
            )
    checkpoint()
    return Study(
        plan,
        before,
        after,
        undated,
        change,
        percent,
        tuple(breakdowns),
        tuple(warnings),
        tuple(trace),
        tuple(templates),
        stop,
    )
