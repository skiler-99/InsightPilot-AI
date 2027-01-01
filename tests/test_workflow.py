from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.ai.intent import QuestionError
from insightpilot.workflow import History, Permission, Route, Turn, route_question


def test_explicit_permissions_and_bounded_context():
    assert route_question("How are duplicates handled?") is Route.NOTES
    assert route_question("Notes: why?") is Route.NOTES
    assert route_question("by region") is Route.METRIC
    with pytest.raises(QuestionError):
        route_question("duplicates")
    for route, operation in [
        (Route.NOTES, Permission.CLASSIFY),
        (Route.NOTES, Permission.SELECT),
        (Route.METRIC, Permission.SEARCH),
        (Route.STUDY, Permission.CLASSIFY),
    ]:
        with pytest.raises(QuestionError):
            route.require(operation)
    history = History()
    for i in range(11):
        history = history.append(Turn(Route.NOTES, citations=(str(i),)))
    assert len(history.turns) == 6 and history.turns[0].citations == ("5",)


def select(app, view):
    app.radio[0].set_value(view).run()
    assert not app.exception


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def ask(app, text, button="Ask"):
    next(w for w in app.text_input if w.label == "Business question").set_value(text)
    click(app, button)


def start():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=25
    ).run()
    click(app, "Load sample data")
    select(app, "Knowledge")
    return app


def test_cross_view_history_invalidation_and_isolation(monkeypatch):
    monkeypatch.setattr(providers, "_request", lambda *_: pytest.fail("network"))
    app = start()
    click(app, "Add sample notes")
    select(app, "Ask Data")
    ask(app, "Total revenue")
    select(app, "Overview")
    select(app, "Ask Data")
    ask(app, "By month")
    assert app.dataframe[0].value.Value.tolist() == ["42,943", "18,258"]
    ask(app, "How are duplicates handled?")
    assert (
        not app.code and "Keep exact duplicate" in app.session_state["evidence"].answer
    )
    history = app.session_state["history"].turns
    assert [t.route for t in history] == [Route.METRIC, Route.METRIC, Route.NOTES]
    assert history[-1].citations == (app.session_state["evidence"].passages[0].id,)
    other = start()
    assert (
        not other.session_state["documents"].documents
        and "history" not in other.session_state
    )
    select(app, "Knowledge")
    assert any("Keep exact duplicate" in w.value for w in app.text)
    click(app, "Remove")
    assert "evidence" not in app.session_state and "history" not in app.session_state
    select(app, "Ask Data")
    ask(app, "Revenue")
    click(app, "Clear history")
    assert "ask_plan" not in app.session_state and "history" not in app.session_state
    assert len(app.session_state["documents"].documents) == 2
    click(app, "Clear dataset")
    assert "documents" not in app.session_state


def test_cloud_consent_never_crosses_views(monkeypatch):
    monkeypatch.setattr(
        providers, "_request", lambda *_: pytest.fail("unexpected request")
    )
    app = start()
    click(app, "Add sample notes")
    select(app, "Ask Data")
    next(w for w in app.selectbox if w.label == "Question engine").set_value(
        "Gemini"
    ).run()
    next(w for w in app.selectbox if w.label == "Gemini model").set_value(
        providers.CLOUD_MODELS[0]
    ).run()
    app.checkbox[0].check().run()
    ask(app, "Revenue", "Preview request")
    assert "ask_pending" in app.session_state
    select(app, "Knowledge")
    assert "ask_pending" not in app.session_state
    click(app, "How are duplicates handled?")
    select(app, "Ask Data")
    assert not app.code
    ask(app, "How are duplicates handled?", "Preview request")
    assert app.session_state["evidence"].answer and not app.code
    app.multiselect[0].select("North").run()
    assert "history" not in app.session_state and "evidence" not in app.session_state
    ask(app, "total revenue", "Preview request")
    assert "ask_pending" in app.session_state
    next(w for w in app.selectbox if w.label == "Question engine").set_value(
        "Offline rules"
    ).run()
    assert "ask_pending" not in app.session_state
