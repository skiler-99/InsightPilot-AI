"""Synthetic-only two-stage benchmark. No service calls without manifest approval."""

import argparse
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from fractions import Fraction
from time import perf_counter

from insightpilot.ai import providers
from insightpilot.ai.intent import (
    Action,
    Condition,
    Field,
    Group,
    Intent,
    Operator,
    QuestionError,
    Sort,
)
from insightpilot.ai.interpretation import MODEL, interpret_sample, local_preview
from insightpilot.ai.providers import Engine, Inference, Provider, ProviderError, Source
from insightpilot.analytics.answers import resolve
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.database.local import execute
from insightpilot.semantic.catalog import Catalog

from .questions import CASES

LOCAL = Provider(Engine.LOCAL, MODEL)


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def manifest():
    if not providers.local_enabled():
        raise SystemExit("Confirm the local-only daemon before preparing a live batch.")
    entries = {}
    for i, case in enumerate(CASES, 1):
        try:
            resolve(case.question)
        except QuestionError:
            try:
                body = local_preview(LOCAL, Source.SAMPLE, case.question)
            except ProviderError:
                continue
            entries[str(i)] = body.decode()
    return entries


def encode(intent):
    return [
        intent.action.value,
        intent.group.value,
        intent.secondary.value,
        intent.sort.value,
        intent.limit,
        [[item.group.value, item.op.value, *item.values] for item in intent.filters],
    ]


def decode(data):
    action, group, second, sort, limit, filters = data

    def clause(field, op, value, *extra):
        return Condition(
            Group(field) if field in Group else Field(field),
            value,
            Operator(op),
            tuple(extra),
        )

    return Intent(
        Action(action),
        Group(group),
        Group(second),
        tuple(clause(*f) for f in filters),
        Sort(sort),
        limit,
    )


def _reference(frame, intent):
    # Independent pandas calculation against the expected case, outside timing.
    f = frame.copy()
    f["Month"] = f["Order date"].map(lambda d: d.isoformat()[:7])
    f["Date"] = f["Order date"].map(lambda d: d.isoformat())
    for c in intent.filters:
        series = f[c.group.value.title()]
        vals = (
            [int(x) for x in c.values]
            if c.group in (Field.REVENUE, Field.UNITS)
            else [x.lower() for x in c.values]
        )
        if type(c.group) is Group:
            series = series.str.lower()
        if c.op is Operator.BETWEEN:
            mask = series.between(*vals)
        elif c.op is Operator.GT:
            mask = series > vals[0]
        elif c.op is Operator.LT:
            mask = series < vals[0]
        else:
            mask = series.isin(vals)
        f = f[mask]
    cols = [g.value.title() for g in intent.groups]
    f = f.dropna(subset=cols)

    def agg(df):
        a = intent.action
        if a is Action.ORDERS:
            return df["Order ID"].nunique()
        if a is Action.ROWS:
            return len(df)
        v = df["Units" if "units" in a.value else "Revenue"].dropna()
        if not len(v):
            return None
        if a in (Action.MEAN, Action.AVG_UNITS):
            return Fraction(int(v.sum()), len(v))
        if a in (Action.MIN, Action.MIN_UNITS):
            return int(v.min())
        if a in (Action.MAX, Action.MAX_UNITS):
            return int(v.max())
        return int(v.sum())

    groups = []
    if cols:
        groups = [(tuple(key), agg(rows)) for key, rows in f.groupby(cols, sort=True)]
        if intent.limit:
            groups = sorted(
                groups, key=lambda item: item[1], reverse=intent.sort is Sort.DESC
            )[: intent.limit]
    return (
        agg(f),
        groups,
        int(f.drop_duplicates().Revenue.sum())
        if intent.action is Action.COMPARE
        else None,
    )


def _score(cat, case, row, intent):
    start = perf_counter()
    answer = execute(cat, cat.plan(intent))
    row["sql_path_ms"] = round(1000 * (perf_counter() - start), 3)
    row["sql_ms"] = round(1000 * answer.query_seconds, 3)
    row["total_ms"] = round(row["total_ms"] + row["sql_path_ms"], 3)
    groups = [
        (tuple(x for x in (g.label, g.secondary) if x is not None), g.value)
        for g in answer.groups
    ]
    row["numeric"] = (
        answer.total.value,
        groups,
        answer.total.unique_sum,
    ) == _reference(cat.source, case.expected)


def measure(cat, batch=None):
    if batch:
        providers._check_local(MODEL)
        loaded = providers._request(Engine.LOCAL, "/api/ps").get("models")
        if not isinstance(loaded, list):
            raise SystemExit("Cannot establish model residency.")
        cold = not any(
            v.get("name") == MODEL or v.get("model") == MODEL for v in loaded
        )
    else:
        cold = False
    rows = []
    for i, case in enumerate(CASES, 1):
        row = {"case": i, "split": case.split}
        timer = Inference()
        intent = None
        start = perf_counter()
        try:
            try:
                intent, _ = resolve(case.question)
            except QuestionError:
                parsed = perf_counter()
                if not batch or str(i) not in batch:
                    raise
                intent = interpret_sample(
                    cat,
                    LOCAL,
                    Source.SAMPLE,
                    case.question,
                    confirmed=batch[str(i)].encode(),
                    inference=timer,
                ).intent
            else:
                parsed = perf_counter()
                cat.plan(intent)
            row["outcome"] = "correct" if intent == case.expected else "incorrect"
            if timer.calls:
                row["plan"] = encode(intent)
        except QuestionError:
            row["outcome"] = "clarification" if case.expected is None else "refusal"
        except providers.InvalidReply:
            row["outcome"] = "invalid_proposal"
        except ProviderError:
            row["outcome"] = "failure"
        row.update(
            rules_ms=round(1000 * (parsed - start), 3),
            model_ms=round(1000 * timer.seconds, 3),
            calls=timer.calls,
            total_ms=round(1000 * (perf_counter() - start), 3),
        )
        if timer.calls:
            row["cold"] = cold
            cold = False
            if timer.load_seconds is not None:
                row.update(
                    load_ms=round(timer.load_seconds * 1000, 3),
                    compute_ms=round(timer.compute_seconds * 1000, 3),
                )
        if row["outcome"] == "correct" and not timer.calls:
            _score(cat, case, row, intent)
        rows.append(row)
    return rows


def confirm(cat, rows, approval):
    if digest(rows) != approval or len(rows) != len(CASES):
        raise SystemExit("Review this exact proposal batch first.")
    verified = []
    for i, (case, row) in enumerate(zip(CASES, rows, strict=True), 1):
        if row["case"] != i:
            raise SystemExit("Unexpected case order.")
        if row.get("plan") is not None:
            plan = cat.plan(decode(row["plan"]))
            if row["outcome"] == "correct":
                if plan.intent != case.expected or row["calls"] != 1:
                    raise SystemExit("Unexpected plan. No model calculations executed.")
                verified.append((case, row, plan.intent))
    for case, row, intent in verified:
        _score(cat, case, row, intent)


def summary(rows):
    def stats(samples):
        if not samples:
            return None
        return dict(
            n=len(samples),
            mean=round(statistics.mean(samples), 3),
            median=round(statistics.median(samples), 3),
            p95=sorted(samples)[math.ceil(0.95 * len(samples)) - 1],
        )

    model = [r for r in rows if r["calls"]]
    reject = [r for r in rows if CASES[r["case"] - 1].expected is None]
    return dict(
        outcomes=dict(Counter(r["outcome"] for r in rows)),
        held_out=dict(Counter(r["outcome"] for r in rows if r["split"] == "held-out")),
        calls=sum(r["calls"] for r in rows),
        model_outcomes=dict(Counter(r["outcome"] for r in model)),
        rejected=[sum(r["outcome"] == "clarification" for r in reject), len(reject)],
        numerical=[
            sum(r.get("numeric", False) for r in rows),
            sum("numeric" in r for r in rows),
        ],
        cold_ms=[r["model_ms"] for r in model if r["cold"]],
        warm_ms=stats([r["model_ms"] for r in model if not r["cold"]]),
        model_total_ms=stats([r["total_ms"] for r in model if "numeric" in r]),
        rules_total_ms=stats(
            [r["total_ms"] for r in rows if not r["calls"] and "numeric" in r]
        ),
        **{
            k: stats([r[k] for r in rows if k in r and (k != "model_ms" or r["calls"])])
            for k in (
                "rules_ms",
                "model_ms",
                "compute_ms",
                "sql_ms",
                "sql_path_ms",
                "total_ms",
            )
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    flags = p.add_mutually_exclusive_group()
    flags.add_argument("--manifest", action="store_true")
    flags.add_argument("--approve-local-batch", metavar="SHA256")
    flags.add_argument("--confirm-calculations", metavar="SHA256")
    args = p.parse_args()
    frame = sample_orders()
    cat = Catalog(frame, frame, fields_for(frame, {}), {})
    if args.confirm_calculations:
        rows = json.load(sys.stdin)["rows"]
        confirm(cat, rows, args.confirm_calculations)
    else:
        batch = None
        if args.manifest or args.approve_local_batch:
            batch = manifest()
            if args.manifest:
                print(
                    json.dumps(
                        {
                            "endpoint": "http://127.0.0.1:11434/api/chat",
                            "payloads": batch,
                            "sha256": digest(batch),
                        },
                        indent=2,
                    )
                )
                return
            if args.approve_local_batch != digest(batch) or not batch:
                raise SystemExit("Pass the reviewed request manifest digest.")
        rows = measure(cat, batch)
    print(
        json.dumps(
            dict(
                version="synthetic-v2",
                summary=summary(rows),
                rows=rows,
                sha256=digest(rows),
            )
        )
    )
    if any(
        r["outcome"] in {"incorrect", "failure"}
        or r.get("numeric") is False
        or (c.expected is None and r["outcome"] != "clarification")
        for r, c in zip(rows, CASES, strict=True)
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
