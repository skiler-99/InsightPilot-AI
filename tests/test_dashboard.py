"""Drive real Streamlit reruns with synthetic data. No hosted services."""

import asyncio
import json
from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from openpyxl import Workbook
from starlette.responses import Response
from streamlit.testing.v1 import AppTest
from streamlit.web.server.starlette.starlette_gzip_middleware import (
    SelectiveGZipMiddleware,
)

from insightpilot.analytics import profile
from insightpilot.analytics.explore import fields_for, filter_rows, quality_json
from insightpilot.dashboard import data
from insightpilot.ingestion import IngestionError


def test_streamlit_delivers_icon_headers_before_body():
    """AppTest skips HTTP. An incompatible Starlette caused a real favicon 500."""
    events = []

    async def collect(message):
        events.append(message["type"])

    response = Response(b"synthetic", media_type="image/png")
    server = SelectiveGZipMiddleware(response)
    scope = {
        "type": "http",
        "path": "/favicon.png",
        "headers": [(b"accept-encoding", b"gzip")],
    }
    asyncio.run(server(scope, None, collect))
    assert events == ["http.response.start", "http.response.body"]


def start():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=25
    ).run()
    assert not app.exception and not app.metric
    return app


def widget(items, label):
    return next(w for w in items if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def choose(app, label, option):
    widget(app.selectbox, label).set_value(option).run()
    assert not app.exception


def test_demo_filters_views_empty_reset_and_clear():
    app = start()
    click(app, "Load sample data")
    assert [m.value for m in app.metric] == ["170", "8", "2.94%", "2"]
    assert len(app.dataframe[-1].value) == 25
    app.multiselect[0].select("North").run()
    assert app.metric[0].value == "42"
    app.date_input[0].set_value((date(2026, 1, 1), date(2026, 1, 2))).run()
    assert app.metric[0].value == "2"
    app.radio[0].set_value("Data Quality").run()
    assert not app.exception and len(app.get("plotly_chart")) == 1
    assert app.dataframe[-1].value.iloc[0]["Non-null"] == 2
    app.number_input[0].set_value(99999.0).run()
    assert app.metric[0].value == "0" and app.metric[2].value == "—"
    assert not app.get("plotly_chart") and app.info
    click(app, "Reset filters")
    assert app.metric[0].value == "170"
    click(app, "Clear dataset")
    assert not app.metric and not app.file_uploader[0].value


def test_chart_switches_and_filtered_aggregation():
    app = start()
    click(app, "Load sample data")
    app.radio[0].set_value("Explore").run()
    assert not app.exception
    choose(app, "Metric", "Revenue")
    assert "Order ID" not in str(widget(app.selectbox, "Metric").options)
    choose(app, "Aggregation", "Mean")
    app.multiselect[0].select("North").run()
    spec = json.loads(app.get("plotly_chart")[0].proto.spec)
    orders = data.sample_orders()
    assert spec["data"][0]["y"] == pytest.approx(
        [orders.loc[orders.Region == "North", "Revenue"].mean()]
    )
    for choice, expected in [
        ("Distribution", "histogram"),
        ("Date trend", "scatter"),
        ("Grouped bar", "bar"),
    ]:
        app.radio[1].set_value(choice).run()
        assert not app.exception
        spec = json.loads(app.get("plotly_chart")[0].proto.spec)
        assert spec["data"][0]["type"] == expected


def test_csv_confirm_reset_replacement_and_failure():
    app = start()
    app.file_uploader[0].upload(
        "sales.csv", b"id;amount\n00042;0\n00043;10\n00044;NA\n00045;"
    ).run()
    choose(app, "Delimiter", "Semicolon")
    click(app, "Load file")
    assert app.metric[1].value == "2"
    assert app.session_state["source"].iloc[0, 0] == "00042"
    assert not app.file_uploader[0].value
    choose(app, "Text column", "amount")
    assert not app.session_state["views"]
    click(app, "Confirm interpretation")
    assert app.session_state["views"]["amount"].failed.sum() == 1
    assert app.dataframe[0].value.iloc[0]["Mean"] == "5.0"
    assert app.metric[2].value == "12.50%"
    app.number_input[0].set_value(1.0).run()
    assert app.metric[0].value == "1"
    click(app, "Reset interpretations")
    assert not app.session_state["views"] and app.metric[0].value == "4"
    app.file_uploader[0].upload("bad.csv", b"a,a\n0,1").run()
    click(app, "Load file")
    assert app.error and app.metric[0].value == "4"
    click(app, "Load sample data")
    assert app.metric[0].value == "170" and not app.file_uploader[0].value
    assert not start().metric


def test_workbook_picker_and_parquet_binary():
    book = Workbook()
    book.active.append(["bad", "bad"])
    good = book.create_sheet("Valid")
    good.append(["id", "units"])
    good.append(["00042", 0])
    stream = BytesIO()
    book.save(stream)
    book.close()
    app = start()
    app.file_uploader[0].upload("orders.xlsx", stream.getvalue()).run()
    choose(app, "Worksheet", "Valid")
    click(app, "Load file")
    assert app.session_state["source"].iloc[0].tolist() == ["00042", 0]
    binary = BytesIO()
    pq.write_table(pa.table({"payload": [b"\\x00", None], "n": [2, 3]}), binary)
    app.file_uploader[0].upload("binary.parquet", binary.getvalue()).run()
    click(app, "Load file")
    assert app.metric[0].value == "2"
    assert "bytes" in app.dataframe[-1].value.iloc[0, 0]


def test_header_only_and_dates():
    app = start()
    app.file_uploader[0].upload("empty.csv", b"id,date").run()
    click(app, "Load file")
    assert app.metric[0].value == "0" and app.info
    app.file_uploader[0].upload("d.csv", b"day\n2026-01-01\n01/02/03\n2026-01-02").run()
    click(app, "Load file")
    choose(app, "Text column", "day")
    choose(app, "Interpret as", "Date")
    click(app, "Confirm interpretation")
    app.date_input[0].set_value((date(2026, 1, 1), date(2026, 1, 2))).run()
    assert not app.exception
    assert app.metric[0].value == "2"


@pytest.mark.parametrize("valid", [True, False])
def test_private_temporary_input_lifetime(valid, monkeypatch):
    seen = []
    original = data.load_table

    def observe(path, **kwargs):
        assert path.name == "table.csv" and path.is_file()
        seen.append(path)
        return original(path, **kwargs)

    monkeypatch.setattr(data, "load_table", observe)
    if valid:
        data.read_upload("../../synthetic.csv", b"a,b\n1,2")
    else:
        with pytest.raises(IngestionError):
            data.read_upload("private.csv", b"a,a")
    assert len(seen) == 1 and not seen[0].parent.exists()


def test_oversize_never_parsed(monkeypatch):
    monkeypatch.setattr(data, "MAX_FILE", 2)
    monkeypatch.setattr(data, "load_table", lambda *_args, **_kw: pytest.fail("parsed"))
    with pytest.raises(IngestionError, match="8 MiB"):
        data.read_upload("large.csv", b"xyz")


def test_json_has_no_names_or_values_and_category_cap():
    frame = pd.DataFrame(
        {
            "private-column": [f"private-{i}" for i in range(51)],
            "order_id": range(51),
            "amount": [None] * 50 + [3.25],
        }
    )
    fields = fields_for(frame, {})
    assert not fields.categories and list(fields.numbers) == ["amount"]
    mask = filter_rows(frame.index, numeric=(fields.numbers["amount"], 1, None))
    result = quality_json(profile(frame[mask]))
    assert "private" not in result and "3.25" not in result
    assert json.loads(result)["rows"] == 1


def test_group_ranking_and_missing_column_limits_are_announced():
    labels = [f"c{i}" for i in range(13)]
    header = ",".join(["region", *labels])
    rows = [f"region-{i}" + "," * len(labels) for i in range(16)]
    app = start()
    app.file_uploader[0].upload("groups.csv", "\n".join([header, *rows]).encode()).run()
    click(app, "Load file")
    app.radio[0].set_value("Explore").run()
    assert "15 of 16" in app.warning[0].value
    assert len(json.loads(app.get("plotly_chart")[0].proto.spec)["data"][0]["x"]) == 15
    app.radio[0].set_value("Data Quality").run()
    assert any("12 most affected columns of 13" in c.value for c in app.caption)
    assert len(app.dataframe[-1].value) == 14
    assert not app.exception


def test_identifier_only_table_explains_absent_charts():
    app = start()
    app.file_uploader[0].upload("ids.csv", b"customer_id\n00001\n00002").run()
    click(app, "Load file")
    app.radio[0].set_value("Explore").run()
    for choice in ("Grouped bar", "Distribution", "Date trend"):
        app.radio[1].set_value(choice).run()
        assert not app.exception and not app.get("plotly_chart")
        assert app.info
