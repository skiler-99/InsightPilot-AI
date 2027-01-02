"""Untrusted proposals, local-only privacy, consent and session UI regressions."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.ai.intent import QuestionError, recognize
from insightpilot.ai.interpretation import (
    MODEL,
    SAMPLE_QUESTIONS,
    interpret_sample,
    local_preview,
)
from insightpilot.ai.providers import Engine, Inference, Provider, Source
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.evaluation.ask_benchmark import benchmark
from insightpilot.semantic.catalog import Catalog

LOCAL = Provider(Engine.LOCAL, MODEL)
CLOUD = Provider(Engine.CLOUD, providers.CLOUD_MODELS[0])
QUESTION = SAMPLE_QUESTIONS[0]


def proposal(**changes):
    data = dict(
        metric="revenue",
        aggregation="sum",
        dimension="region",
        sort="desc",
        limit=1,
        filter_region="none",
    )
    return json.dumps({**data, **changes})


@pytest.fixture
def fake(monkeypatch):
    calls = []

    def respond(engine, path, body=None):
        assert engine is Engine.LOCAL
        if path == "/api/tags":
            return {
                "models": [
                    dict(
                        name=MODEL,
                        details={"format": "gguf"},
                        size=123,
                        digest="a" * 64,
                    )
                ]
            }
        assert path == "/api/chat"
        calls.append(json.loads(body))
        return {"message": {"content": proposal(), "role": "assistant"}, "done": True}

    monkeypatch.setenv("INSIGHTPILOT_LOCAL_ONLY", "1")
    monkeypatch.setattr(providers, "_request", respond)
    return calls


def interpret(question=QUESTION, source=Source.SAMPLE, confirmed=None):
    sample = sample_orders()
    cat = Catalog(sample, sample, fields_for(sample, {}), {})
    return interpret_sample(
        cat,
        LOCAL,
        source,
        question,
        confirmed=confirmed
        if confirmed is not None
        else local_preview(LOCAL, Source.SAMPLE, question),
        inference=Inference(),
    )


def test_literal_consent_and_cloud_boundary(fake, monkeypatch):
    body = local_preview(LOCAL, Source.SAMPLE, QUESTION)
    assert QUESTION.encode() in body and b"ORD-" not in body and b"Order ID" not in body
    with pytest.raises(providers.PolicyError):
        interpret(source=Source.UPLOAD, confirmed=body)
    for provider in (
        CLOUD,
        Provider(Engine.LOCAL, "other:small"),
        Provider(Engine.RULES),
    ):
        with pytest.raises(providers.PolicyError):
            local_preview(provider, Source.SAMPLE, QUESTION)
    for prompt in (
        QUESTION + " private@example.com",
        "Notes: " + QUESTION,
        "North OR 1=1",
        "secret-marker",
    ):
        with pytest.raises(providers.PolicyError):
            interpret(prompt, confirmed=body)
    with pytest.raises(providers.PolicyError):
        interpret(SAMPLE_QUESTIONS[1], confirmed=body)
    for text in (
        "sales for north region",
        "top 3 regions by sales",
        "minimum units",
        "revenue by region and category",
        "sales by channel",
    ):
        with pytest.raises(providers.PolicyError):
            providers.preview(CLOUD, Source.SAMPLE, recognize(text), opt_in=True)
    monkeypatch.delenv("INSIGHTPILOT_LOCAL_ONLY")
    with pytest.raises(providers.PolicyError):
        interpret(confirmed=body)
    assert fake == []


@pytest.mark.parametrize(
    "reply",
    [
        {"done": False, "message": {"content": proposal()}},
        {"done": True, "message": {"tool_calls": [{}], "content": proposal()}},
        {"done": True, "message": None},
        *[
            {"done": True, "message": {"content": text}}
            for text in [
                "synthetic-secret",
                proposal(sql="select *"),
                proposal(limit=True),
                proposal(sort="desc", limit=0),
                proposal(sort="none"),
                proposal(limit=21),
                proposal(dimension="none"),
                proposal(filter_region="south"),
                proposal(metric="orders", aggregation="sum"),
                proposal(dimension="user_input"),
                proposal()[:-1] + ',"limit":2}',
                proposal(aggregation="exec"),
            ]
        ],
    ],
)
def test_malformed_local_proposals_fail_closed(fake, reply, monkeypatch, caplog):
    monkeypatch.setattr(providers.Inference, "chat", lambda *_: reply)
    with pytest.raises(providers.InvalidReply) as error:
        interpret()
    assert "synthetic-secret" not in str(error.value) + caplog.text


def test_model_cannot_discard_a_condition(fake):
    with pytest.raises(providers.InvalidReply):
        interpret(SAMPLE_QUESTIONS[2])
    assert len(fake) == 1


def test_local_failure_and_latency(monkeypatch):
    monkeypatch.setenv("INSIGHTPILOT_LOCAL_ONLY", "1")
    monkeypatch.setattr(providers, "_check_local", lambda _: None)

    def fail(*args):
        raise providers.Unavailable("Timed out.")

    monkeypatch.setattr(providers, "_request", fail)
    timer = Inference()
    with pytest.raises(providers.Unavailable):
        timer.chat(MODEL, local_preview(LOCAL, Source.SAMPLE, QUESTION))
    assert timer.calls == 1 and timer.seconds >= 0


def widget(items, label):
    return next(w for w in items if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def start():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()
    click(app, "Load sample data")
    app.radio[0].set_value("Ask Data").run()
    return app


def ask(app, text):
    widget(app.text_input, "Business question").set_value(text)
    click(app, "Ask")


def test_rankings_followups_and_scope_invalidation(monkeypatch):
    monkeypatch.setattr(
        providers, "_request", lambda *_: pytest.fail("Unexpected network")
    )
    app = start()
    ask(app, "What is total revenue?")
    ask(app, "Break it down by region.")
    ask(app, "Show the highest one.")
    assert app.metric[-1].value == "16,183" and app.get("plotly_chart")
    assert app.dataframe[0].value.Region.tolist() == ["South"]
    ask(app, "Now show the top 3.")
    assert app.dataframe[0].value.Region.tolist() == ["South", "East", "West"]
    ask(app, "What about North?")
    assert (
        app.metric[-1].value == "14,183" and app.session_state["ask_answer"].rows == 42
    )
    assert any("Ollama calls: 0" in c.value for c in app.caption)
    ask(app, "Break that down by month.")
    assert app.dataframe[0].value.Value.tolist() == ["9,794", "4,389"]
    assert "North" not in app.code[0].value
    app.multiselect[0].select("West").run()
    assert (
        "ask_answer" not in app.session_state and "ask_trace" not in app.session_state
    )
    ask(app, "profit?")
    assert widget(app.text_input, "Business question").value == "profit?"
    assert "ask_plan" not in app.session_state and not app.code
    ask(app, "total revenue")
    widget(app.selectbox, "Revenue").set_value("Units").run()
    assert "ask_answer" not in app.session_state
    ask(app, "total revenue")
    click(app, "Reset question")
    assert "ask_plan" not in app.session_state and not app.code
    assert not widget(app.text_input, "Business question").value
    assert not app.session_state["history"].turns
    click(app, "Distinct orders")
    assert widget(app.text_input, "Business question").value == "Distinct orders"


def test_review_then_confirm_once_and_isolate(fake):
    app = start()
    widget(app.selectbox, "Question engine").set_value("Ollama").run()
    ask(app, QUESTION)
    assert not fake and "ask_pending" in app.session_state
    click(app, "Send once to local Ollama")
    assert len(fake) == 1 and "ask_proposal" in app.session_state
    assert "ask_answer" not in app.session_state and not app.code
    other = start()
    assert (
        "ask_proposal" not in other.session_state
        and "ask_trace" not in other.session_state
    )
    click(app, "Confirm and calculate")
    assert app.metric[-1].value == "16,183" and "ask_proposal" not in app.session_state
    assert any("Ollama calls: 1" in c.value for c in app.caption)
    app.run()
    assert len(fake) == 1
    ask(app, QUESTION)
    click(app, "Cancel request")
    assert "ask_pending" not in app.session_state and len(fake) == 1
    ask(app, QUESTION)
    click(app, "Send once to local Ollama")
    app.multiselect[0].select("North").run()
    assert "ask_proposal" not in app.session_state and len(fake) == 2
    ask(app, QUESTION)
    app.radio[0].set_value("Overview").run()
    assert "ask_pending" not in app.session_state
    app.radio[0].set_value("Ask Data").run()
    ask(app, QUESTION + " private@example.com")
    assert "ask_pending" not in app.session_state and len(fake) == 2


def test_unseen_upload_never_enters_local_free_text(fake):
    app = start()
    app.file_uploader[0].upload("synthetic.csv", b"PrivateHeader,Region\n1,North").run()
    click(app, "Load file")
    app.radio[0].set_value("Ask Data").run()
    widget(app.selectbox, "Question engine").set_value("Ollama").run()
    ask(app, QUESTION)
    assert not fake and "ask_pending" not in app.session_state and not app.code


def test_benchmark_separates_rules_and_live_cases(fake):
    for question in SAMPLE_QUESTIONS:
        with pytest.raises(QuestionError):
            recognize(question)
    summary = benchmark()
    assert summary["invocations"] == 0 and not fake
    assert summary["counts"] == {
        "correct": 16,
        "incorrect": 0,
        "clarification": 2,
        "failed": 0,
    }
