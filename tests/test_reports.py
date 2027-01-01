import json
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from insightpilot.ai.intent import QuestionError
from insightpilot.ai.providers import Source
from insightpilot.analytics.explore import fields_for
from insightpilot.analytics.investigation import Interval
from insightpilot.dashboard.data import sample_orders
from insightpilot.monitoring.revenue import Direction, Rule
from insightpilot.reporting import Options, Selection, capture, render_pdf
from insightpilot.semantic.catalog import Catalog, Role


def catalog(data, current=None, mapping=None):
    return Catalog(
        data, data if current is None else current, fields_for(data, {}), mapping or {}
    )


def full():
    return Options(
        tuple(Interval(date(2026, m, 1), date(2026, m, 11)) for m in (1, 2)),
        True,
        ("10", "-5"),
        Rule(Direction.RISE, Decimal("17.77")),
    )


def parse(snap, pages):
    pdf = render_pdf(snap)
    assert len(pdf) <= 524288 and len(snap.json) <= 65536
    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) == pages
    for page in reader.pages:
        assert not page.get("/Annots")
        assert int(page.mediabox.height) == 820
    return "\n".join(page.extract_text() for page in reader.pages)


def test_full_reconciliation_and_snapshot():
    data = sample_orders()
    snap = capture(catalog(data), full())
    result = json.loads(snap.json)
    q, m, s = result["quality"], result["metrics"], result["sections"]
    assert (
        q["rows"] == len(data) == 170 and q["missing"] == data.isna().sum().sum() == 40
    )
    assert q["repeats"] == data.duplicated().sum() == 2
    assert int(m["revenue"]) == data.Revenue.sum() == 61201
    assert int(m["without_repeats"]) == data.drop_duplicates().Revenue.sum() == 60390
    assert m["distinct_orders"] == data["Order ID"].nunique() == 168
    assert (
        s["investigation"]["change"] == "4789"
        and s["investigation"]["before"]["repeats"] == 2
    )
    assert Decimal(s["scenario"]["value"]) == Decimal("63955.045")
    assert s["alert"]["triggered"] is False
    assert [g["observed"] for g in result["months"]] == [31, 11]
    assert result["currency"] is None and result["generated_utc"].endswith("+00:00")
    data["Revenue"] = 0
    m.clear()
    text = parse(snap, 3)
    for item in (
        "61,201",
        "60,390",
        "40 of 1,360",
        "168",
        "63,955.045",
        "+4,789",
        "46 rows",
        "2 repeats",
        "223.49",
        "275.11",
        "17.769447",
        "01    /    03",
        "Calculation appendix",
        "Selected analyses",
    ):
        assert item in text
    assert snap.read()["metrics"]["revenue"] == "61201"


def test_empty_unmapped_no_dates_and_nonfinite():
    frame = sample_orders()
    empty = capture(catalog(frame, frame.head(0)))
    assert empty.read()["metrics"]["revenue"] is None and "No rows" in parse(empty, 2)
    basic = capture(catalog(pd.DataFrame({"Units": [1, 2]})), full())
    assert basic.read()["omissions"] and "Cell coverage" in parse(basic, 2)
    plain = capture(catalog(pd.DataFrame({"Revenue": [0, None, float("inf")]})))
    m = plain.read()["metrics"]
    assert Decimal(m["revenue"]) == 0 and m["missing"] == 1 and m["excluded"] == 2
    assert "Date range unavailable" in parse(plain, 2)


def test_private_labels_never_reach_pdf_or_json():
    secret = "synthetic-private-marker"
    label = secret + "漢字🙂" * 200 + "https://example.invalid/"
    frame = pd.DataFrame({label: [1, 2], "Region": [secret, secret]})
    cat = catalog(frame, mapping={Role.REVENUE: label})
    snap = capture(cat, filters=(Selection("category", 2, 1),))
    assert snap.read()["metrics"]["revenue"] == "3"
    pdf = render_pdf(snap)
    text = parse(snap, 2) + str(PdfReader(BytesIO(pdf)).metadata)
    assert secret not in text and secret.encode() not in pdf + snap.json
    assert "example.invalid" not in text and label not in snap.json.decode()
    with pytest.raises(QuestionError):
        capture(cat, filters=(Selection(secret, 1, 1),))


def test_six_month_limit_and_negative_totals():
    frame = pd.DataFrame(
        {
            "Date": [date(2025, m, 1) for m in range(1, 10)],
            "Revenue": list(range(-6, 3)),
        }
    )
    snap = capture(catalog(frame))
    assert len(snap.read()["months"]) == 6 and "six latest" in parse(snap, 2)


def app_start():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()
    click(app, "Load sample data")
    return app


def click(app, label):
    next(w for w in app.button if w.label == label).click().run()
    assert not app.exception


def test_report_review_filter_reset_replacement_and_isolation():
    app = app_start()
    app.radio[0].set_value("Reports").run()
    assert not app.exception and "report_bundle" not in app.session_state
    shown = app.session_state["report_preview"][1]
    assert shown.read()["source_kind"] == "synthetic_sample"
    click(app, "Approve this snapshot")
    _, snap, pdf = app.session_state["report_bundle"]
    assert snap == shown and pdf == render_pdf(snap)
    app.multiselect[0].select("North").run()
    assert "report_bundle" not in app.session_state
    click(app, "Approve this snapshot")
    _, north, north_pdf = app.session_state["report_bundle"]
    assert north_pdf != pdf and b"North" not in north.json
    assert north.read()["quality"]["rows"] == 42 and "14,183" in parse(north, 2)
    assert north.read()["filters"] == [{"column": 3, "count": 1, "kind": "category"}]
    click(app, "Reset filters")
    assert "report_bundle" not in app.session_state
    click(app, "Approve this snapshot")
    assert app.session_state["report_bundle"][1].read()["metrics"]["revenue"] == "61201"
    assert "report_bundle" not in app_start().session_state
    app.file_uploader[0].upload("synthetic.csv", b"Code\n0001").run()
    click(app, "Load file")
    assert "report_bundle" not in app.session_state
    app.radio[0].set_value("Reports").run()
    click(app, "Approve this snapshot")
    assert app.session_state["report_bundle"][1].read()["metrics"]["revenue"] is None
    click(app, "Clear dataset")
    assert (
        "report_bundle" not in app.session_state
        and "report_preview" not in app.session_state
    )


def test_optional_analysis_uses_only_current_settings():
    app = app_start()
    app.radio[0].set_value("Investigate").run()
    click(app, "Compare Jan 1–11 with Feb 1–11, 2026")
    app.radio[0].set_value("Planning").run()
    app.radio[1].set_value("What-if").run()
    for label, v in [("Effective price", "10"), ("Volume", "-5")]:
        next(w for w in app.text_input if w.label.startswith(label)).set_value(v).run()
    app.radio[1].set_value("Alerts").run()
    click(app, "Check now")
    app.radio[0].set_value("Reports").run()
    for label in ("Investigation", "Forecast", "What-if scenario", "Alert rule"):
        next(w for w in app.checkbox if w.label == label).check().run()
    click(app, "Approve this snapshot")
    details = app.session_state["report_bundle"][1].read()["sections"]
    assert len(details) == 4 and Decimal(details["scenario"]["value"]) == Decimal(
        "63955.045"
    )
    app.checkbox[0].uncheck().run()
    assert "report_bundle" not in app.session_state
    app.multiselect[0].select("North").run()
    assert (
        "investigation" not in app.session_state["report_preview"][1].read()["sections"]
    )


def test_source_label_uses_provenance_and_covers_every_page():
    cat = catalog(sample_orders())
    for origin, kind in (
        (Source.SAMPLE, "synthetic_sample"),
        (Source.UPLOAD, "upload"),
        (None, "unspecified"),
    ):
        snap = capture(cat, full(), origin=origin)
        assert snap.read()["source_kind"] == kind
        pages = PdfReader(BytesIO(render_pdf(snap))).pages
        assert len(pages) == 3
        for page in pages:
            assert ("SYNTHETIC SAMPLE" in page.extract_text()) == (
                origin is Source.SAMPLE
            )
