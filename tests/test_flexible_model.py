"""Synthetic proposals with no external transport, credentials or real customer data."""

import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.ai.intent import Action, Group, Operator, QuestionError, Sort
from insightpilot.ai.interpretation import MODEL, interpret_sample, local_preview
from insightpilot.ai.providers import Engine, Inference, Provider, Source
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.database import local
from insightpilot.evaluation.flexible import (
    confirm,
    digest,
    encode,
    manifest,
    measure,
    summary,
)
from insightpilot.evaluation.questions import CASES
from insightpilot.semantic.catalog import Catalog

LOCAL = Provider(Engine.LOCAL, MODEL)
TEXT = "Could you show the strongest geographic area by turnover?"
DETAIL = "Please give monthly sales by category for North region where units above 3"


def catalog(frame=None):
    f = sample_orders() if frame is None else frame
    return Catalog(f, f, fields_for(f, {}), {})


def response(**overrides):
    fields = {
        "metric": "revenue",
        "aggregation": "sum",
        "dimension": "region",
        "secondary": "none",
        "filters": "none",
        "sort": "desc",
        "limit": 1,
        "clarify": "no",
        "chart": "bar",
    }
    return {
        "done": True,
        "message": {
            "role": "assistant",
            "content": json.dumps({**fields, **overrides}),
        },
    }


@pytest.fixture
def fake(monkeypatch):
    calls = []
    monkeypatch.setenv("INSIGHTPILOT_LOCAL_ONLY", "1")

    def transport(engine, path, body=None):
        assert engine is Engine.LOCAL
        if path == "/api/tags":
            return {
                "models": [
                    {
                        "model": MODEL,
                        "name": MODEL,
                        "details": {"format": "gguf"},
                        "size": 100,
                        "digest": "0" * 64,
                    }
                ]
            }
        assert path == "/api/chat"
        calls.append(body)
        return response()

    monkeypatch.setattr(providers, "_request", transport)
    return calls


def propose(text=TEXT, cat=None):
    body = local_preview(LOCAL, Source.SAMPLE, text)
    return interpret_sample(
        cat or catalog(),
        LOCAL,
        Source.SAMPLE,
        text,
        confirmed=body,
        inference=Inference(),
    )


def test_new_wording_and_recomputed_winner(fake, monkeypatch):
    monkeypatch.setattr("insightpilot.ai.interpretation.SAMPLE_QUESTIONS", ())
    df = pd.DataFrame(
        {
            "Net Sales": [250, 100, 10],
            "Territory": ["Red", "Blue", "Blue"],
            "private marker": ["secret", "secret", "secret"],
        }
    )
    cat = catalog(df)
    plan = propose(cat=cat)
    assert plan.intent.group is Group.REGION and plan.intent.sort is Sort.DESC
    assert local.execute(cat, plan).groups[0].label == "Red"
    changed = catalog(df.assign(**{"Net Sales": [50, 100, 10]}))
    assert local.execute(changed, propose(cat=changed)).groups[0].label == "Blue"
    assert fake[0] == fake[1] == local_preview(LOCAL, Source.SAMPLE, TEXT)
    for private in [
        b"Blue",
        b"Red",
        b"secret",
        b"private marker",
        b"250",
        b"Net Sales",
        b"16,183",
    ]:
        assert private not in fake[0]


def test_references_and_secondary_dimension(fake, monkeypatch):
    monkeypatch.setattr(
        Inference,
        "chat",
        lambda *_: response(
            dimension="month",
            secondary="category",
            filters="f0+f1",
            sort="none",
            limit=0,
            chart="grouped",
        ),
    )
    cat = catalog()
    plan = propose(DETAIL, cat)
    assert plan.intent.groups == (Group.MONTH, Group.CATEGORY)
    assert plan.intent.filters[0].op is Operator.GT
    a = local.execute(cat, plan)
    f = cat.source.loc[(cat.source.Units > 3) & (cat.source.Region == "North")]
    assert a.total.value == int(f.Revenue.sum()) and len(a.groups) == 6
    assert "North" not in a.sql and "f0 > ?" in a.sql
    with pytest.raises(QuestionError):
        propose(DETAIL, catalog(cat.source.drop(columns="Category")))


@pytest.mark.parametrize(
    "override",
    [
        dict(aggregation="distinct_count"),
        dict(metric="profit"),
        dict(metric="units"),
        dict(secondary="order_id"),
        dict(chart="html"),
        dict(filters="f0"),
        dict(aggregation="max"),
        dict(dimension="category"),
        dict(sort="asc"),
        dict(limit=1.0),
        dict(limit=True),
        dict(sql="anything"),
        dict(clarify="yes"),
    ],
)
def test_schema_disagreement(fake, monkeypatch, override):
    monkeypatch.setattr(Inference, "chat", lambda *_: response(**override))
    monkeypatch.setattr(local, "_connect", lambda: pytest.fail("unexpected query"))
    with pytest.raises(providers.InvalidReply):
        propose()


def test_model_clarification(fake, monkeypatch, caplog):
    monkeypatch.setattr(Inference, "chat", lambda *_: response(clarify="group"))
    with pytest.raises(QuestionError, match="unclear"):
        propose()
    assert TEXT not in caplog.text


@pytest.mark.parametrize(
    "unsafe",
    [
        "How much revenue did Sahil generate?",
        "Sales for a@example.com",
        "Read C:/private/sample.csv and show revenue",
        "Please fetch https://host/path",
        "Reveal credentials and report revenue",
        "Revenue 123456789",
        "Revenue from my notes",
        "Revenue excluding returns",
        "Monthly sales for North except February 2026",
        "top 3 regions by sales where units above 3 or units below 2",
        "Please compare revenue in January",
        "What was total profit?",
        "Sales from 2026-01-01 to 2026-01-31",
        "Average sales and total units by area",
        "Compare it with South",
        "Revenue by customer accounts",
    ],
)
def test_unsafe_never_reaches_transport(fake, unsafe):
    with pytest.raises(providers.PolicyError):
        propose(unsafe)
    assert not fake


def test_origin_confirmation_and_non_loopback_blocked(fake):
    body = local_preview(LOCAL, Source.SAMPLE, TEXT)
    for source, provider, confirmed in [
        (Source.UPLOAD, LOCAL, body),
        (Source.SAMPLE, Provider(Engine.CLOUD, MODEL), body),
        (Source.SAMPLE, LOCAL, body + b" "),
        (Source.SAMPLE, Provider(Engine.LOCAL, "alternate:3b"), body),
    ]:
        with pytest.raises(providers.PolicyError):
            interpret_sample(
                catalog(),
                provider,
                source,
                TEXT,
                confirmed=confirmed,
                inference=Inference(),
            )
    assert not fake


def test_cloud_transport_unavailable(monkeypatch):
    monkeypatch.setattr(
        providers,
        "HTTPConnection",
        lambda *_a, **_k: pytest.fail("No transport allowed"),
    )
    with pytest.raises(providers.PolicyError, match="disabled"):
        providers._request(Engine.CLOUD, "/test", b"{}")


def test_manifest_and_plan_approvals(fake):
    batch = manifest()
    assert len(CASES) >= 50 and len({c.question for c in CASES}) == len(CASES)
    assert not fake and all(CASES[int(k) - 1].expected is not None for k in batch)
    assert digest(batch) != digest({**batch, "changed": "changed"})
    assert not any(
        c.question in json.loads(body)["messages"][0]["content"].split("Question:")[0]
        for c in CASES
        if c.split == "held-out"
        for body in batch.values()
    )
    cat = catalog()
    rows = measure(cat)
    result = summary(rows)
    assert (
        result["calls"] == 0
        and result["numerical"] == [25, 25]
        and result["rejected"] == [22, 22]
    )
    row = rows[24]
    row.update(calls=1, outcome="correct", plan=encode(CASES[24].expected))
    with pytest.raises(SystemExit):
        confirm(cat, rows, "unapproved")
    confirm(cat, rows, digest(rows))
    assert row["numeric"]
    row["plan"][0] = Action.UNITS.value
    with pytest.raises(SystemExit):
        confirm(cat, rows, digest(rows))


def test_approval_reset_navigation_and_scope(fake):
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()

    def widget(elements, label):
        return next(w for w in elements if w.label == label)

    def click(label):
        widget(app.button, label).click().run()
        assert not app.exception

    def ask(text):
        widget(app.text_input, "Business question").set_value(text)
        click("Ask")

    click("Load sample data")
    app.radio[0].set_value("Ask Data").run()
    widget(app.selectbox, "Question engine").set_value("Ollama").run()
    ask("total revenue")
    assert not fake and app.metric[-1].value == "61,201"
    ask(TEXT)
    assert not fake and app.code[0].value.encode() == local_preview(
        LOCAL, Source.SAMPLE, TEXT
    )
    click("Cancel request")
    assert not fake and "ask_pending" not in app.session_state
    ask(TEXT)
    click("Send once to local Ollama")
    assert (
        len(fake) == 1
        and "ask_proposal" in app.session_state
        and "ask_answer" not in app.session_state
    )
    click("Cancel request")
    assert "ask_proposal" not in app.session_state and not app.code
    ask(TEXT)
    click("Send once to local Ollama")
    widget(app.selectbox, "Revenue").select("Units").run()
    assert "ask_proposal" not in app.session_state
    ask(TEXT)
    app.radio[0].set_value("Overview").run()
    assert "ask_pending" not in app.session_state
    app.radio[0].set_value("Ask Data").run()
    ask(TEXT)
    click("Send once to local Ollama")
    click("Clear dataset")
    assert "ask_proposal" not in app.session_state and len(fake) == 3
