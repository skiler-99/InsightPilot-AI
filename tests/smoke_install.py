"""Run explicitly with a clean regular installation, outside pytest."""

import os
import sysconfig
from datetime import date
from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
from openpyxl import Workbook

import insightpilot.ingestion as ingestion
from insightpilot.ai.intent import recognize
from insightpilot.ai.language import inspect_question
from insightpilot.ai.providers import Engine, Provider, Source, propose
from insightpilot.analytics import profile
from insightpilot.analytics.answers import explanation, resolve
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.explore import fields_for
from insightpilot.analytics.investigation import Interval, investigate
from insightpilot.analytics.local_csv import Operation, calculate
from insightpilot.dashboard.data import sample_orders
from insightpilot.dashboard.ui import main as dashboard
from insightpilot.database.local import execute
from insightpilot.ingestion.local_csv import Folder, inspect_csv
from insightpilot.ml.forecast import forecast
from insightpilot.monitoring.revenue import Rule, Scope, evaluate
from insightpilot.rag.retrieval import SAMPLE_NOTES, Index
from insightpilot.reporting import Options, capture, render_pdf
from insightpilot.semantic.catalog import Catalog
from insightpilot.simulation.revenue import simulate
from insightpilot.workflow import Route, route_question


def main() -> None:
    source = Path(ingestion.__file__).resolve()
    assert source.is_relative_to(Path(sysconfig.get_path("purelib")).resolve())
    assert find_spec("pytest") is None and find_spec("ruff") is None
    assert callable(dashboard)
    print("Regular import:", source)

    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "sample.csv").write_bytes(b"id,value\n00042,NA\n")
        book = Workbook()
        book.active.append(["id", "value"])
        book.active.append(["00042", "NA"])
        book.save(root / "sample.xlsx")
        book.close()
        pq.write_table(
            pa.table({"id": ["00042"], "value": ["NA"]}), root / "sample.parquet"
        )
        for kind in ("csv", "xlsx", "parquet"):
            result = ingestion.load_table(root / f"sample.{kind}")
            assert result.format == kind
            assert result.shape == (1, 2)
            assert result.columns == ("id", "value")
            assert result.data.iloc[0].tolist() == ["00042", "NA"]
            assert profile(result.data).missing_cells == 0
            print(kind, result.shape, "passed")
        (root / "groups.csv").write_bytes(b"group,price\nA,0.10\nA,0.20\nB,\n")
        large = inspect_csv(Folder.approve(root).choices()["groups.csv"])
        assert large.rows == 3 and large.empty == (0, 1)
        totals = calculate(large, Operation.SUM, group=0, measure=1)
        assert [(r.label, r.value) for r in totals] == [
            ("A", Decimal("0.30")),
            ("B", None),
        ]
        print("Approved CSV scan and exact grouped totals passed")

    os.environ.pop("GEMINI_API_KEY", None)
    os.environ.pop("INSIGHTPILOT_LOCAL_ONLY", None)
    frame = sample_orders()
    catalog = Catalog(frame, frame, fields_for(frame, {}), {})
    intent = propose(Provider(Engine.RULES), Source.SAMPLE, recognize("total revenue"))
    assert (
        execute(catalog, catalog.plan(intent)).total.value == frame.Revenue.sum().item()
    )
    print("Offline rules and in-memory DuckDB passed")
    ranked = recognize("Which region generated the highest revenue?")
    (winner,) = execute(catalog, catalog.plan(ranked)).groups
    totals = frame.groupby("Region").Revenue.sum()
    assert (winner.label, winner.value) == (totals.idxmax(), int(totals.max()))
    north = recognize("North region ka total revenue kitna hai?")
    monthly = execute(catalog, catalog.plan(recognize("By month", north)))
    selected = frame.loc[frame.Region == "North"]
    assert monthly.rows == len(selected) and len(monthly.groups) == 2
    assert monthly.total.value == int(selected.Revenue.sum())
    print("Ranked groups, question filters and follow-ups passed")
    first = catalog.plan(intent)
    highest, reuse = resolve(
        "Which region contributed the most?", first, execute(catalog, first)
    )
    assert not reuse
    plan = catalog.plan(highest)
    answer = execute(catalog, plan)
    assert f"{totals.max() / totals.sum():.2%}" in explanation(plan, answer)
    comparison, _ = resolve("Compare it with North.", plan, answer)
    peers = execute(catalog, catalog.plan(comparison))
    assert {r.label: r.value for r in peers.groups} == {
        label: int(totals[label]) for label in (totals.idxmax(), "North")
    }
    ranged, _ = resolve("Revenue where units between 2 and 5 and North region")
    assert execute(catalog, catalog.plan(ranged)).total.value == int(
        selected.loc[selected.Units.between(2, 5), "Revenue"].sum()
    )
    assert inspect_question("What area generated the most turnover?").limit == 1
    print("Flexible question safety, explanations and comparisons passed offline")
    question = "How are duplicates handled?"
    assert route_question(question) is Route.NOTES
    hit = Index().add(SAMPLE_NOTES).search(question)
    assert hit.answer and hit.answer in hit.passages[0].text
    study = investigate(
        catalog,
        Interval(date(2026, 1, 1), date(2026, 1, 11)),
        Interval(date(2026, 2, 1), date(2026, 2, 11)),
    )
    assert study.change == 4789 and all(b.residual == 0 for b in study.breakdowns)
    print("Offline retrieval, routing and interval comparison passed")
    history = daily_revenue(catalog)
    future = forecast(history)
    assert len(future.estimates) == 7 and future.estimates[0][0] == date(2026, 2, 12)
    assert simulate(catalog, 10, -5).value == Decimal("63955.045")
    check = evaluate(history, Rule(), Scope(1, 0, "sample"))
    assert check.after.value == int(
        frame.loc[frame["Order date"] >= date(2026, 2, 5), "Revenue"].sum()
    )
    assert check.triggered is not None
    print("Forecast, exact scenario and local monitoring passed")
    snapshot = capture(
        catalog,
        Options((study.before.window, study.after.window), True, ("10", "-5"), Rule()),
        origin=Source.SAMPLE,
    )
    assert snapshot.read()["source_kind"] == "synthetic_sample"
    assert snapshot.read()["metrics"]["revenue"] == str(frame.Revenue.sum())
    assert len(snapshot.read()["sections"]) == 4
    assert render_pdf(snapshot).startswith(b"%PDF-")
    assert find_spec("pypdf") is None
    print("Offline aggregate PDF and JSON passed")


if __name__ == "__main__":
    main()
