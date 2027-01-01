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
from insightpilot.ai.providers import Engine, Provider, Source, propose
from insightpilot.analytics import profile
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.explore import fields_for
from insightpilot.analytics.investigation import Interval, investigate
from insightpilot.dashboard.data import sample_orders
from insightpilot.dashboard.ui import main as dashboard
from insightpilot.database.local import execute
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

    os.environ.pop("GEMINI_API_KEY", None)
    os.environ.pop("INSIGHTPILOT_LOCAL_ONLY", None)
    frame = sample_orders()
    catalog = Catalog(frame, frame, fields_for(frame, {}), {})
    intent = propose(Provider(Engine.RULES), Source.SAMPLE, recognize("total revenue"))
    assert (
        execute(catalog, catalog.plan(intent)).total.value == frame.Revenue.sum().item()
    )
    print("Offline rules and in-memory DuckDB passed")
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
