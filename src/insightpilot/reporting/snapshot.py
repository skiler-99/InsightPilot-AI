"""Only aggregate numbers, fixed vocabulary and calendar dates may leave this module."""

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from math import isfinite

from insightpilot import __version__
from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.ai.providers import Source
from insightpilot.analytics import profile
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.investigation import Interval, investigate
from insightpilot.database.local import execute
from insightpilot.ml.forecast import BASELINE, RIDGE, forecast, score
from insightpilot.monitoring.revenue import Rule, Scope, evaluate
from insightpilot.semantic.catalog import Catalog
from insightpilot.simulation.revenue import simulate

MAX_JSON = 65536


@dataclass(frozen=True)
class Selection:
    kind: str
    column: int
    count: int


@dataclass(frozen=True)
class Options:
    intervals: tuple[Interval, Interval] | None = None
    forecast: bool = False
    changes: tuple[str, str] | None = None
    rule: Rule | None = None


@dataclass(frozen=True)
class Snapshot:
    """Immutable canonical export. Every reader gets its own detached copy."""

    json: bytes

    def read(self):
        return json.loads(self.json)


def _amount(value):
    return None if value is None else format(value, "f")


def _estimate(value):
    if not isfinite(value):
        raise QuestionError("Non-finite forecast result.")
    return str(value)


def _period(p):
    return dict(
        start=p.window.start.isoformat(),
        end=p.window.end.isoformat(),
        days=p.window.days,
        observed=p.observed,
        rows=p.rows,
        excluded=p.excluded,
        repeats=p.repeats,
        revenue=_amount(p.revenue),
    )


def _extras(cat, options, omissions):
    result = {}
    if options.intervals:
        try:
            study = investigate(cat, *options.intervals)
            result["investigation"] = dict(
                before=_period(study.before),
                after=_period(study.after),
                change=_amount(study.change),
                undated=study.undated,
                coverage_warning=bool(study.warnings),
            )
        except QuestionError:
            omissions.append("Investigation unavailable for these windows or fields.")
    if options.forecast:
        try:
            fc = forecast(daily_revenue(cat))
            scores = {}
            for model in (BASELINE, RIDGE):
                scores[model] = {}
                for key, folds in (
                    ("validation", fc.validation),
                    ("holdout", (fc.holdout,)),
                ):
                    errors = score(folds, model)
                    scores[model][key] = {
                        "mae": _estimate(errors.mae),
                        "rmse": _estimate(errors.rmse),
                    }
            result["forecast"] = dict(
                method=fc.model,
                days=len(fc.history),
                through=fc.history[-1].date.isoformat(),
                holdout_origin=fc.holdout.origin.isoformat(),
                scores=scores,
                estimates=[
                    dict(date=d.isoformat(), value=_estimate(v))
                    for d, v in fc.estimates
                ],
            )
        except QuestionError:
            omissions.append(
                "Forecast needs 42 consecutive valid daily totals and stable inputs."
            )
    if options.changes:
        try:
            case = simulate(cat, *options.changes)
            result["scenario"] = {
                k: _amount(getattr(case, k))
                for k in (
                    "price",
                    "volume",
                    "factor",
                    "baseline",
                    "value",
                    "change",
                    "percent",
                )
            }
        except QuestionError:
            omissions.append("Scenario unavailable. Check the measure and assumptions.")
    if options.rule:
        try:
            check = evaluate(daily_revenue(cat), options.rule, Scope(0, 0, "report"))
            result["alert"] = dict(
                direction=check.rule.direction.value,
                threshold=_amount(check.rule.threshold),
                days=check.rule.days,
                triggered=check.triggered,
                reason=check.reason,
                percent_ratio=str(check.percent) if check.percent is not None else None,
                windows=[
                    dict(
                        start=w.interval.start.isoformat(),
                        end=w.interval.end.isoformat(),
                        valid_days=w.valid_days,
                        excluded=w.excluded,
                        revenue=_amount(w.value),
                    )
                    for w in (check.before, check.after)
                ],
            )
        except QuestionError:
            omissions.append("Alert unavailable. Check dates and the measure.")
    return result


def capture(
    cat: Catalog,
    options: Options = Options(),
    *,
    origin: Source | None = None,
    filters: tuple[Selection, ...] = (),
    views=None,
) -> Snapshot:
    """Recompute from one active filtered catalog. No cached answers or free text."""
    views = views or {}
    q = profile(cat.current, views)
    if len(filters) > 3 or any(
        type(f) is not Selection
        or type(f.kind) is not str
        or f.kind not in ("category", "numeric", "date")
        or type(f.column) is not int
        or not 1 <= f.column <= q.columns
        or type(f.count) is not int
        or not 1 <= f.count <= 50
        for f in filters
    ):
        raise QuestionError("Invalid report filter descriptor.")
    omissions = []
    metrics = dict(
        revenue=None,
        without_repeats=None,
        repeat_difference=None,
        valid=None,
        missing=None,
        excluded=None,
        distinct_orders=None,
    )
    mapping = {"revenue": None, "date": None, "order_id": None}
    try:
        plan = cat.plan(Intent(Action.COMPARE))
        total = execute(cat, plan).total
        mapping["revenue"] = plan.measure + 1
        with localcontext() as ctx:
            ctx.prec = 80
            diff = (
                total.value - total.unique_sum
                if total.value is not None and total.unique_sum is not None
                else None
            )
        metrics.update(
            revenue=_amount(total.value),
            without_repeats=_amount(total.unique_sum),
            repeat_difference=_amount(diff),
            valid=total.valid,
            missing=int(cat.current.iloc[:, plan.measure].isna().sum()),
            excluded=q.rows - total.valid,
        )
        if total.value is None:
            omissions.append("No valid revenue in this selection.")
    except QuestionError:
        omissions.append(
            "Revenue unavailable. Check mapping, interpretation or numeric limits."
        )
    try:
        plan = cat.plan(Intent(Action.ORDERS))
        mapping["order_id"] = plan.measure + 1
        metrics["distinct_orders"] = execute(cat, plan).total.value
    except QuestionError:
        omissions.append("Distinct orders need a compatible order identifier.")
    coverage = {"start": None, "end": None, "observed": 0, "undated": None}
    months = []
    try:
        plan = cat.plan(Intent(Action.ROWS, Group.MONTH))
        mapping["date"] = plan.dimension + 1
        dates = cat.dimension(plan).dropna()
        coverage["undated"] = q.rows - len(dates)
        if len(dates):
            coverage.update(
                start=dates.min().isoformat(),
                end=dates.max().isoformat(),
                observed=int(dates.nunique()),
            )
            if metrics["revenue"] is not None:
                groups = execute(
                    cat, cat.plan(Intent(Action.REVENUE, Group.MONTH))
                ).groups
                months = [
                    dict(
                        month=g.label,
                        first=g.start.isoformat(),
                        last=g.end.isoformat(),
                        observed=sum(
                            1 for day in set(dates) if day.isoformat()[:7] == g.label
                        ),
                        rows=g.rows,
                        valid=g.valid,
                        revenue=_amount(g.value),
                    )
                    for g in groups[-6:]
                ]
                if len(groups) > 6:
                    omissions.append("Chart limited to the six latest observed months.")
    except QuestionError:
        omissions.append(
            "Monthly view unavailable. Check date mapping or grouping limits."
        )
    if not q.rows:
        omissions.append("Empty selection. Widen the filters or load observations.")
    interpretations = []
    for i, summary in enumerate(q.summaries, 1):
        if summary.name in views:
            kind = views[summary.name].kind
            if kind not in ("numeric", "date"):
                raise QuestionError("Unsupported interpretation.")
            interpretations.append(dict(column=i, kind=kind, failures=summary.failures))
    data = dict(
        schema=1,
        source_kind="synthetic_sample"
        if origin is Source.SAMPLE
        else "upload"
        if origin is Source.UPLOAD
        else "unspecified",
        generated_utc=datetime.now(UTC).isoformat(timespec="seconds"),
        version=__version__,
        currency=None,
        source_rows=len(cat.source),
        filters=[asdict(f) for f in filters],
        mapping=mapping,
        interpretations=interpretations,
        quality=dict(
            rows=q.rows,
            columns=q.columns,
            cells=q.cells,
            missing=q.missing_cells,
            repeats=q.duplicate_rows,
        ),
        metrics=metrics,
        coverage=coverage,
        months=months,
        policy="Sum finite revenue including repeats. Deduplicate only for the exact source-row comparison. Missing dates are excluded from months.",
        privacy="Labels and filter values masked. Small groups may reveal individual information.",
        sections=_extras(cat, options, omissions),
        omissions=omissions,
    )
    payload = json.dumps(data, sort_keys=True, allow_nan=False, indent=2).encode(
        "ascii"
    )
    if len(payload) > MAX_JSON:
        raise QuestionError("Report exceeds 64 KiB. Reduce optional sections.")
    return Snapshot(payload)


def number(value, signed=False):
    if value is None:
        return "Unavailable"
    return format(Decimal(value), "+,f" if signed else ",f")


def summary(data):
    q, m = data["quality"], data["metrics"]
    if not q["rows"]:
        return "No rows match the current selection. Widen the filters to calculate historical metrics."
    if m["revenue"] is None:
        return f"{q['rows']:,} selected rows have {q['missing']:,} missing cells. Revenue is unavailable."
    return f"Revenue totals {number(m['revenue'])} across {m['valid']:,} valid rows. Excluding exact repeats gives {number(m['without_repeats'])}."
