from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_preserve_analysis_choices_without_preserving_download_approval():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()

    def click(label):
        next(w for w in app.button if w.label == label).click().run()
        assert not app.exception

    def view(name):
        app.radio[0].set_value(name).run()
        assert not app.exception

    click("Load sample data")
    view("Explore")
    app.radio[1].set_value("Date trend").run()
    next(w for w in app.selectbox if w.label == "Metric").set_value("Revenue").run()
    app.radio[2].set_value("Month").run()
    view("Planning")
    app.radio[1].set_value("What-if").run()
    app.text_input[0].set_value("10").run()
    view("Reports")
    click("Approve this snapshot")
    view("Explore")
    assert "report_bundle" not in app.session_state
    assert (app.radio[1].value, app.radio[2].value) == ("Date trend", "Month")
    assert next(w for w in app.selectbox if w.label == "Metric").value == "Revenue"
    view("Planning")
    assert app.radio[1].value == "What-if" and app.text_input[0].value == "10"
    view("Reports")
    assert not app.get("download_button")
    click("Clear dataset")
    click("Load sample data")
    view("Planning")
    assert app.radio[1].value == "Forecast"
