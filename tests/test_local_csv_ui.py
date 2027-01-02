"""Offline application checks with disposable exports. No external datasets."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.dashboard import local_csv
from insightpilot.ingestion.local_csv import Folder

ROOT = Path(__file__).parents[1]
SCOPE = "INSIGHTPILOT_CSV_SCOPE"


def start():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    return app


def widget(items, label):
    return next(w for w in items if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def open_csv(app, name):
    widget(app.selectbox, "Local CSV").select(name).run()
    click(app, "Open large CSV")


@pytest.fixture
def folder(tmp_path, monkeypatch):
    root = Folder.approve(tmp_path)
    (tmp_path / "sample.csv").write_bytes(b"Region,Amount\nA,2\nB,0\nA,1.1\nC,NA\n,\n")
    (tmp_path / "second.csv").write_bytes(b"type,v\nQ,3\n")
    (tmp_path / "broken.csv").write_bytes(b"x,y\nsecret-marker\n")
    monkeypatch.setenv(SCOPE, json.dumps([str(tmp_path), *root.identity]))
    monkeypatch.setattr(
        providers, "_request", lambda *_: pytest.fail("Unexpected provider call")
    )
    return tmp_path


def test_no_default_access_or_nonlocal_binding(folder, monkeypatch):
    monkeypatch.setattr(local_csv.st, "get_option", lambda _: "0.0.0.0")
    assert local_csv.configured_folder() is None
    monkeypatch.undo()
    monkeypatch.delenv(SCOPE, raising=False)
    app = start()
    assert not any(w.label == "Local CSV" for w in app.selectbox)


def test_launcher_scopes_to_child_without_changing_upload_limits(folder, monkeypatch):
    launch = runpy.run_path(str(ROOT / "launch.py"))["main"]
    calls = []

    def fake(cmd, *, cwd, env):
        calls.append((cmd, env.get(SCOPE)))
        return 0

    monkeypatch.setattr(subprocess, "call", fake)
    monkeypatch.setattr(sys, "argv", ["launch.py"])
    assert launch() == 0 and calls[0][1] is None
    monkeypatch.setattr(sys, "argv", ["launch.py", "--local-csv-dir", str(folder)])
    assert launch() == 0
    cmd, scope = calls[1]
    assert "--server.address=127.0.0.1" in cmd and str(folder) not in cmd
    assert json.loads(scope) == [str(folder), *Folder.approve(folder).identity]
    assert not any("maxUploadSize" in arg for arg in cmd)
    monkeypatch.setattr(
        sys, "argv", ["launch.py", "--local-csv-dir", "//remote/folder"]
    )
    with pytest.raises(SystemExit):
        launch()
    assert len(calls) == 2


def test_large_workspace_isolated_results_and_replacement(folder, caplog):
    app = start()
    assert set(widget(app.selectbox, "Local CSV").options) == {
        "sample.csv",
        "second.csv",
        "broken.csv",
    }
    open_csv(app, "sample.csv")
    assert app.session_state["origin"] is providers.Source.UPLOAD
    assert not app.radio and len(app.dataframe) == 1
    assert [w.value for w in app.metric][:3] == ["5", "2", "2"]
    assert app.dataframe[0].value["Empty %"].tolist() == [20, 20]
    widget(app.toggle, "Show text preview").set_value(True).run()
    assert len(app.dataframe) == 2 and app.dataframe[-1].value.iloc[3, 1] == "NA"
    widget(app.selectbox, "Group by").select_index(1).run()
    click(app, "Run calculation")
    assert app.dataframe[0].value["Rows"].tolist() == [2, 1, 1, 1]
    widget(app.selectbox, "Calculation").select_index(1).run()
    assert "csv_result" not in app.session_state
    widget(app.selectbox, "Numeric measure").select_index(1).run()
    click(app, "Run calculation")
    assert app.dataframe[0].value["Sum"].tolist() == [
        "3.1",
        "0",
        "Unavailable",
        "Unavailable",
    ]
    assert app.warning
    widget(app.selectbox, "Calculation").select_index(2).run()
    click(app, "Run calculation")
    assert app.dataframe[0].value["Average"].iloc[0] == "1.550000"
    other = start()
    assert "large_profile" not in other.session_state
    open_csv(other, "second.csv")
    assert other.metric[0].value == "1" and "csv_result" not in other.session_state
    saved = app.session_state["large_profile"]
    open_csv(app, "broken.csv")
    assert app.error and app.session_state["large_profile"] is saved
    assert "csv_result" in app.session_state
    assert "secret-marker" not in caplog.text + app.error[0].value
    open_csv(app, "second.csv")
    assert app.metric[0].value == "1" and "csv_result" not in app.session_state
    click(app, "Clear dataset")
    assert "large_profile" not in app.session_state and not app.metric
    assert other.session_state["large_profile"].rows == 1


def test_preserve_standard_then_clear_incompatible_state(folder):
    app = start()
    click(app, "Load sample data")
    widget(app.multiselect, "Categories").set_value(["North"]).run()
    app.radio[0].set_value("Ask Data").run()
    widget(app.text_input, "Business question").set_value("total revenue")
    click(app, "Ask")
    assert app.metric[-1].value == "14,183"
    open_csv(app, "broken.csv")
    assert app.error and app.metric[-1].value == "14,183"
    assert app.session_state["origin"] is providers.Source.SAMPLE
    app.radio[0].set_value("Reports").run()
    click(app, "Approve this snapshot")
    assert "report_bundle" in app.session_state
    widget(app.selectbox, "Local CSV").select("sample.csv").run()
    app.session_state["ask_pending"] = ("test",)
    app.session_state["ask_proposal"] = "test"
    click(app, "Open large CSV")
    assert app.session_state["source"] is None
    for name in (
        "ask_plan",
        "ask_answer",
        "ask_pending",
        "ask_proposal",
        "report_bundle",
        "report_preview",
        "history",
        "ask_scope",
    ):
        assert name not in app.session_state
    assert not app.multiselect and not app.radio
    click(app, "Load sample data")
    assert "large_profile" not in app.session_state
    assert not widget(app.multiselect, "Categories").value
    assert app.session_state["origin"] is providers.Source.SAMPLE


def test_stale_file_and_refresh(folder):
    app = start()
    open_csv(app, "sample.csv")
    click(app, "Run calculation")
    assert "csv_result" in app.session_state
    (folder / "sample.csv").write_bytes(b"key,value\nA,100\n")
    app.run()
    assert app.warning and not app.exception
    assert (
        "large_profile" not in app.session_state
        and "csv_result" not in app.session_state
    )
    open_csv(app, "sample.csv")
    assert app.metric[0].value == "1"
    (folder / "sample.csv").unlink()
    app.run()
    assert "large_profile" not in app.session_state and app.warning
    assert "sample.csv" not in widget(app.selectbox, "Local CSV").options
