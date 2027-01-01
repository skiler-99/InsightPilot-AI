from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.dashboard.data import sample_orders


def widget(items, label):
    return next(w for w in items if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def start(sample=True):
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=25
    ).run()
    if sample:
        click(app, "Load sample data")
        app.radio[0].set_value("Ask Data").run()
    assert not app.exception
    return app


def ask(app, text, button="Ask"):
    widget(app.text_input, "Business question").set_value(text)
    click(app, button)


def test_rules_journey_scope_reset_and_isolation(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        providers, "_request", lambda *_: pytest.fail("unexpected provider request")
    )
    app = start()
    ask(app, "What is total revenue?")
    assert app.metric[-1].value == "61,201" and "SUM(v)" in app.code[0].value
    ask(app, "Break that down by month")
    assert app.dataframe[0].value.Value.tolist() == ["42,943", "18,258"]
    app.multiselect[0].select("North").run()
    assert len(app.metric) == 4 and not app.code
    ask(app, "total revenue by month")
    assert app.metric[-1].value == "14,183" and app.dataframe[
        0
    ].value.Value.tolist() == ["9,794", "4,389"]
    assert "North" not in app.code[0].value
    click(app, "Reset filters")
    assert len(app.metric) == 4
    click(app, "What is total revenue?")
    assert app.metric[-1].value == "61,201"
    ask(app, "revenue without duplicates")
    assert any("60,390" in m.value and "811" in m.value for m in app.markdown)
    ask(app, "distinct orders")
    assert app.metric[-1].value == "168"
    ask(app, "profit")
    assert not app.code and any("Profit" in w.value for w in app.warning)
    ask(app, "row count")
    assert len(start().metric) == 4
    click(app, "Clear dataset")
    assert not app.metric and "ask_answer" not in app.session_state


def test_uploaded_copy_and_failed_replacement():
    app = start()
    click(app, "What is total revenue?")
    app.file_uploader[0].upload("bad.csv", b"x,x").run()
    click(app, "Load file")
    assert app.error and app.metric[-1].value == "61,201"
    app.file_uploader[0].upload(
        "orders.csv", sample_orders().to_csv(index=False).encode()
    ).run()
    click(app, "Load file")
    app.radio[0].set_value("Ask Data").run()
    assert (
        len(app.metric) == 4
        and "Gemini" not in widget(app.selectbox, "Question engine").options
    )
    ask(app, "total revenue")
    assert not app.code
    widget(app.selectbox, "Text column").set_value("Revenue").run()
    click(app, "Confirm interpretation")
    app.radio[0].set_value("Ask Data").run()
    ask(app, "total revenue")
    assert app.metric[-1].value == "61,201"
    click(app, "Reset interpretations")
    assert "ask_answer" not in app.session_state


def test_mapping_and_empty_filter():
    app = start(False)
    app.file_uploader[0].upload(
        "other.csv", b"Price ($),Region\n10,NA\n0,B\n12,A"
    ).run()
    click(app, "Load file")
    widget(app.selectbox, "Text column").set_value("Price ($)").run()
    click(app, "Confirm interpretation")
    app.radio[0].set_value("Ask Data").run()
    widget(app.selectbox, "Revenue").set_value("Price ($)").run()
    ask(app, "total revenue")
    assert app.metric[-1].value == "22"
    app.number_input[0].set_value(200.0).run()
    ask(app, "total revenue")
    assert app.metric[-1].value == "Unavailable"
    ask(app, "row count")
    assert app.metric[-1].value == "0"


def test_gemini_preview_and_single_confirmation(monkeypatch):
    calls = []

    def respond(engine, path, body):
        calls.append(body)
        return {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {
                        "parts": [{"text": '{"action":"total revenue","group":"none"}'}]
                    },
                }
            ]
        }

    monkeypatch.setattr(providers, "_request", respond)
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-marker")
    app = start()
    click(app, "What is total revenue?")
    widget(app.selectbox, "Question engine").set_value("Gemini").run()
    assert "ask_answer" not in app.session_state
    widget(app.selectbox, "Gemini model").set_value(providers.CLOUD_MODELS[0]).run()
    app.checkbox[0].check().run()
    ask(app, "revenue personal-name", "Preview request")
    assert not calls and not app.code
    ask(app, "total revenue", "Preview request")
    preview = app.code[0].value
    assert not calls and "synthetic-marker" not in preview
    click(app, "Confirm and send once")
    assert calls == [preview.encode()] and app.metric[-1].value == "61,201"
    app.run()
    click(app, "By month")
    assert len(calls) == 1 and "ask_pending" in app.session_state
    app.multiselect[0].select("North").run()
    assert "ask_pending" not in app.session_state and not app.code
    assert len(calls) == 1


def test_local_model_outage_does_not_fallback(monkeypatch):
    monkeypatch.setenv("INSIGHTPILOT_LOCAL_ONLY", "1")

    def outage(*args):
        raise providers.Unavailable("Provider unavailable.")

    monkeypatch.setattr(providers, "_request", outage)
    app = start()
    widget(app.selectbox, "Question engine").set_value("Ollama").run()
    widget(app.text_input, "Installed Ollama model:tag").set_value("test:small").run()
    ask(app, "row count")
    assert any("unavailable" in w.value for w in app.warning) and not app.code


def test_comparison_labels_and_groups():
    app = start()
    ask(app, "Revenue without duplicates")
    assert {m.label: m.value for m in app.metric[-3:]} == {
        "Excluding exact repeats": "60,390",
        "Including all rows": "61,201",
        "Difference": "811",
    }
    ask(app, "By month")
    table = app.dataframe[0].value
    assert table["Excluding exact repeats"].tolist() == ["42,132", "18,258"]
    assert table["Including all rows"].tolist() == ["42,943", "18,258"]
    assert table["Difference"].tolist() == ["811", "0"]


def test_rejection_forgets_previous_target_and_consent():
    app = start()
    ask(app, "Revenue")
    ask(app, "Profit")
    ask(app, "By month")
    assert "ask_plan" not in app.session_state and not app.code
    assert any("metric first" in w.value for w in app.warning)
    ask(app, "Revenue for North")
    assert any("sidebar" in w.value for w in app.warning) and not app.code
    widget(app.selectbox, "Question engine").set_value("Gemini").run()
    widget(app.selectbox, "Gemini model").set_value(providers.CLOUD_MODELS[0]).run()
    app.checkbox[0].check().run()
    ask(app, "Revenue", "Preview request")
    assert "ask_pending" in app.session_state
    ask(app, "Profit", "Preview request")
    assert "ask_pending" not in app.session_state and not app.code
