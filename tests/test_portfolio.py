"""Evidence checks for the portfolio, independent of the UI's displayed totals."""

import json
import subprocess
import sys
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pandas as pd
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from insightpilot.dashboard.data import sample_orders
from insightpilot.reporting import Snapshot, render_pdf
from insightpilot.reporting.sample import sample_review


def test_sample_command_and_pdf_reproduction(tmp_path):
    command = [sys.executable, "-I", "-m", "insightpilot.reporting.sample"]
    subprocess.run(command, check=True, cwd=tmp_path)
    base = tmp_path / "outputs" / "InsightPilot_Sample_Report_17"
    snapshot = Snapshot(base.with_suffix(".json").read_bytes())
    data = snapshot.read()
    assert data["source_kind"] == "synthetic_sample" and data["omissions"] == []
    assert data["metrics"]["revenue"] == "61201"
    sections = data["sections"]
    assert sections["investigation"]["change"] == "4789"
    assert Decimal(sections["scenario"]["value"]) == Decimal("63955.045")
    assert sections["forecast"]["days"] == 42
    assert sections["alert"]["threshold"] == "17.77"
    assert sections["alert"]["triggered"] is False
    pdf = base.with_suffix(".pdf").read_bytes()
    assert pdf == render_pdf(snapshot)
    pages = PdfReader(BytesIO(pdf)).pages
    assert len(pages) == 3
    assert all("SYNTHETIC SAMPLE" in page.extract_text() for page in pages)
    retry = subprocess.run(command, cwd=tmp_path, capture_output=True)
    assert retry.returncode != 0 and b"fresh --output-dir" in retry.stderr
    assert snapshot.json == base.with_suffix(".json").read_bytes()


def test_legacy_snapshot_has_no_implied_source():
    data = sample_review().read()
    del data["source_kind"]
    legacy = Snapshot(json.dumps(data).encode())
    pages = PdfReader(BytesIO(render_pdf(legacy))).pages
    assert "61,201" in pages[0].extract_text()
    assert all("SYNTHETIC SAMPLE" not in page.extract_text() for page in pages)


def test_case_study_from_source_rows():
    orders = sample_orders()
    unique = orders.drop_duplicates()
    assert len(orders) == 170 and orders["Order ID"].nunique() == 168
    assert len(unique) == 168
    assert orders.Revenue.sum() == 61201 and unique.Revenue.sum() == 60390
    assert orders.loc[orders.duplicated(), "Revenue"].sum() == 811

    def windows(frame):
        return [
            frame[frame["Order date"].between(date(2026, m, 1), date(2026, m, 11))]
            for m in (1, 2)
        ]

    before, after = windows(orders)
    assert (len(before), len(after)) == (46, 44)
    assert (before.Revenue.sum(), after.Revenue.sum()) == (13469, 18258)
    for key, expected in (
        ("Region", {"North": 2095, "South": 1987, "East": 552, "West": 155}),
        ("Category", {"Home": 2638, "Office": 1678, "Travel": 473}),
    ):
        delta = after.groupby(key).Revenue.sum() - before.groupby(key).Revenue.sum()
        assert delta.to_dict() == expected and delta.sum() == 4789
    first, second = windows(unique)
    assert (first.Revenue.sum(), second.Revenue.sum()) == (12658, 18258)
    for a, b, change, percent in (
        (before, after, 4789, "35.56"),
        (first, second, 5600, "44.24"),
    ):
        assert b.Revenue.sum() - a.Revenue.sum() == change
        assert f"{100 * change / a.Revenue.sum():.2f}" == percent
    days = orders.groupby("Order date").Revenue.sum().sort_index()
    assert len(days) == 42
    start, end = int(days.iloc[-14:-7].sum()), int(days.iloc[-7:].sum())
    assert (start, end) == (10670, 12566)
    rise = Decimal(100 * (end - start)) / start
    assert Decimal("17.76") < rise < Decimal("17.77")


def test_uploaded_copy_and_different_filtered_upload():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()

    def click(label):
        next(w for w in app.button if w.label == label).click().run()
        assert not app.exception

    click("Load sample data")
    other = pd.DataFrame(
        {"Region": ["Harbor", "Harbor", "Orchard"], "Revenue": [17, 24, 85]}
    )
    for frame, expected in ((sample_orders(), 61201), (other, 126)):
        app.file_uploader[0].upload("sample_orders.parquet", frame.to_parquet()).run()
        click("Load file")
        assert "report_bundle" not in app.session_state
        app.radio[0].set_value("Reports").run()
        click("Approve this snapshot")
        _, snap, pdf = app.session_state["report_bundle"]
        assert snap.read()["source_kind"] == "upload"
        assert snap.read()["metrics"]["revenue"] == str(expected)
        assert all(
            "SYNTHETIC SAMPLE" not in page.extract_text()
            for page in PdfReader(BytesIO(pdf)).pages
        )
    app.multiselect[0].select("Harbor").run()
    assert "report_bundle" not in app.session_state
    click("Approve this snapshot")
    _, snap, pdf = app.session_state["report_bundle"]
    assert snap.read()["source_kind"] == "upload"
    assert snap.read()["quality"]["rows"] == 2
    assert snap.read()["metrics"]["revenue"] == "41"
    assert b"Harbor" not in snap.json and b"sample_orders" not in snap.json
    assert pdf == render_pdf(snap)
