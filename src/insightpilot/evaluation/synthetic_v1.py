"""Deterministic synthetic checks. Expected values are independent of the application output."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import numpy as np
import pandas as pd

from insightpilot.ai import providers as api
from insightpilot.ai.intent import QuestionError, recognize
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders, upload_format
from insightpilot.database.local import _connect, execute
from insightpilot.ingestion import IngestionError
from insightpilot.ml.forecast import BASELINE, RIDGE, forecast, score
from insightpilot.monitoring.revenue import Alerts, Direction, Rule, Scope, evaluate
from insightpilot.rag.retrieval import SAMPLE_NOTES, DocumentError, Index
from insightpilot.reporting import capture, render_pdf
from insightpilot.semantic.catalog import Catalog
from insightpilot.simulation.revenue import simulate
from insightpilot.workflow import route_question

VERSION = "synthetic-v1"
MARKER = "synthetic-private-sentinel"


def catalog(data):
    return Catalog(data, data, fields_for(data, {}), {})


def query(cat, text):
    intent = api.propose(
        api.Provider(api.Engine.RULES), api.Source.UPLOAD, recognize(text)
    )
    return execute(cat, cat.plan(intent)).total


def rejects(error, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except error:
        return True
    return False


def rules():
    data = pd.DataFrame(
        {
            "Order ID": pd.Series([1, "1", 1, None], dtype=object),
            "Revenue": [7, 0, 7, -14],
            "Date": [date(2026, 1, 1)] * 3 + [None],
        }
    )
    cat = catalog(data)
    comparison = query(cat, "revenue without duplicates")
    return {
        "exact_zero": int(comparison.value),
        "typed_ids": query(cat, "distinct orders").value,
        "excluding_repeats": int(comparison.unique_sum),
        "undated": daily_revenue(cat).undated,
        "valid_count": comparison.valid,
    }


def unsupported():
    ambiguous = catalog(pd.DataFrame({"Sales": [4], "Revenue": [6]}))
    return {
        "ambiguous": rejects(QuestionError, query, ambiguous, "revenue"),
        "inline_condition": rejects(QuestionError, recognize, "Revenue for North"),
        "profit": rejects(QuestionError, recognize, "Profit"),
        "causation": rejects(QuestionError, recognize, "Why did revenue fall?"),
    }


def retrieval():
    notes = Index().add(SAMPLE_NOTES)
    answer = notes.search("How are duplicates handled?")
    hit = answer.passages[0]
    one = Index().add((("one.txt", b"Tier 1 refunds require approval within 2 days."),))
    return {
        "policy_line": hit.first,
        "exact_source": hit.text == SAMPLE_NOTES[0][1].decode().splitlines()[2]
        and answer.answer in hit.text
        and hit.last == 3,
        "matching_tier": one.search("Tier 1 refunds?").answer is not None,
    }


def abstention():
    index = Index().add(
        (("a.md", b"Keep duplicates."), ("b.md", b"Remove duplicates."))
    )
    result = index.search("duplicates")
    cases = [("Tier 1", "Tier 2"), ("Plan A", "Plan B"), ("Version 4", "Version 3")]
    return {
        "conflict": result.answer is None
        and len(result.passages) == 2
        and "conflict" in result.reason,
        "no_evidence": not Index().add(SAMPLE_NOTES).search("refund policy").passages,
        "qualifiers": sum(
            Index()
            .add((("sample.txt", f"{a} refunds within 2 days.".encode()),))
            .search(f"{b} refunds")
            .answer
            is None
            for a, b in cases
        ),
    }


def routes():
    return {
        "metric": route_question("Revenue").value,
        "notes": route_question("How are duplicates handled?").value,
        "ambiguous": rejects(QuestionError, route_question, "duplicates"),
        "followup": recognize("by month", recognize("Revenue")).question,
    }


def _reference(values, dates, origin):
    # Independent augmented least-squares fit. Only prior values enter this window.
    series = list(values[:origin])

    def features(i):
        angle = 2 * np.pi * dates[i].weekday() / 7
        return [
            series[i - 1],
            series[i - 7],
            sum(series[i - 3 : i]) / 3,
            sum(series[i - 7 : i]) / 7,
            np.sin(angle),
            np.cos(angle),
        ]

    x = np.array([features(i) for i in range(7, origin)])
    y = np.array(series[7:])
    mu = x.mean(0)
    scale = x.std(0)
    design = np.vstack(((x - mu) / scale, np.identity(6)))
    beta = np.linalg.lstsq(design, np.r_[y - y.mean(), np.zeros(6)], rcond=None)[0]
    for i in range(origin, origin + 7):
        series.append(y.mean() + ((features(i) - mu) / scale) @ beta)
    return series[-7:]


def numerical():
    frame = sample_orders()
    cat = catalog(frame)
    daily = daily_revenue(cat)
    result = forecast(daily)
    independent = frame.groupby("Order date").Revenue.sum()
    values = independent.tolist()
    reference = all(
        np.allclose(test.ridge, _reference(values, independent.index, i), rtol=1e-9)
        and test.baseline == tuple(values[i - 7 : i])
        and test.actual == tuple(values[i : i + 7])
        and test.history_days == i
        for i, test in zip(
            (21, 28, 35), (*result.validation, result.holdout), strict=True
        )
    )
    modified = frame.copy()
    modified.loc[modified["Order date"] > date(2026, 2, 4), "Revenue"] += 2222
    other = forecast(daily_revenue(catalog(modified)))
    check = evaluate(daily, Rule(Direction.RISE, Decimal("17.76")), Scope(1, 0, "all"))
    records = Alerts().record(check).acknowledge(check).record(check)
    return {
        "weekly_validation": round(score(result.validation, BASELINE).mae, 2),
        "ridge_validation": round(score(result.validation, RIDGE).mae, 2),
        "weekly_final": round(score((result.holdout,), BASELINE).mae, 2),
        "ridge_final": round(score((result.holdout,), RIDGE).mae, 2),
        "reference": bool(reference),
        "frozen": result.validation == other.validation
        and result.model == other.model
        and result.holdout.ridge == other.holdout.ridge
        and result.holdout.actual != other.holdout.actual,
        "scenario_identity": int(simulate(cat, 0, 0).value),
        "acknowledged_once": len(records.records) == 1
        and records.records[0].acknowledged,
        "exact_boundary": evaluate(
            daily, Rule(Direction.RISE, Decimal("17.77")), check.scope
        ).triggered
        is False,
    }


def safety():
    cat = catalog(sample_orders())
    plan = cat.plan(recognize("revenue"))
    with _connect() as db:
        settings = db.execute(
            "SELECT current_setting('temp_directory'),current_setting('max_temp_directory_size'),current_setting('enable_external_access'),current_setting('lock_configuration'),current_setting('autoinstall_known_extensions'),current_setting('autoload_known_extensions')"
        ).fetchone()
    cloud = api.Provider(api.Engine.CLOUD, api.CLOUD_MODELS[0])
    with patch.object(api, "_request", side_effect=AssertionError) as http:
        blocked = rejects(
            api.PolicyError,
            api.propose,
            cloud,
            api.Source.UPLOAD,
            plan.intent,
            opt_in=True,
            confirmed=b"ignored",
        )
        local = rejects(
            api.PolicyError,
            api.propose,
            api.Provider(api.Engine.LOCAL, "cloud:remote"),
            api.Source.SAMPLE,
            plan.intent,
        )
        no_calls = http.call_count == 0
    snap = capture(catalog(pd.DataFrame({"Revenue": [0, 2], MARKER: [MARKER, MARKER]})))
    return {
        "locked": settings == ("", "0 bytes", False, True, False, False),
        "closed_plan": rejects(
            QuestionError, execute, cat, replace(plan, operation="SUM")
        ),
        "limit": rejects(QuestionError, execute, cat, replace(plan, limit=100000)),
        "upload_limit": rejects(
            IngestionError, upload_format, "synthetic.csv", 8388609
        ),
        "query_limit": rejects(DocumentError, Index().search, "x" * 201),
        "upload_cloud_denied": blocked,
        "remote_tag_denied": local,
        "no_provider_calls": no_calls,
        "redacted_export": MARKER.encode() not in snap.json + render_pdf(snap),
    }


def _dashboard():
    from insightpilot.dashboard.ui import main

    main()


def _app():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(_dashboard, default_timeout=30).run()
    _click(app, "Load sample data")
    app.radio[0].set_value("Ask Data").run()
    return app


def _click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    if app.exception:
        raise RuntimeError("Synthetic view failed")


def _ask(app, text, button="Ask"):
    next(w for w in app.text_input if w.label == "Business question").set_value(text)
    _click(app, button)


def state():
    app = _app()
    _ask(app, "Revenue")
    other = _app()
    isolated = (
        "ask_answer" not in other.session_state and "ask_answer" in app.session_state
    )
    _ask(app, "Profit")
    _ask(app, "By month")
    stale = (
        "ask_answer" not in app.session_state
        and "ask_plan" not in app.session_state
        and bool(app.warning)
    )
    app.file_uploader[0].upload(
        MARKER + ".csv", ("a,a\n" + MARKER + ",5").encode()
    ).run()
    _click(app, "Load file")
    kept = len(app.session_state["source"]) == 170 and bool(app.error)
    private = all(MARKER not in w.value for w in [*app.error, *app.warning])
    _click(app, "Clear dataset")
    return {
        "sessions": isolated,
        "rejected_followup": stale,
        "failed_replacement": kept,
        "safe_error": private,
        "clear": app.session_state["source"] is None
        and "ask_answer" not in app.session_state,
    }


def adapters():
    text = '{"action":"total revenue","group":"none"}'

    def fake(engine, path, body=None):
        if path == "/api/tags":
            return {
                "models": [
                    {
                        "name": "test:small",
                        "digest": "a" * 64,
                        "size": 123,
                        "details": {"format": "gguf"},
                    }
                ]
            }
        if path == "/api/chat":
            return {"done": True, "message": {"content": text}}
        return {
            "candidates": [
                {"finishReason": "STOP", "content": {"parts": [{"text": text}]}}
            ]
        }

    with (
        patch.object(api, "_request", side_effect=fake) as http,
        patch.object(api, "has_key", return_value=True),
        patch.object(api, "local_enabled", return_value=True),
    ):
        intent = recognize("revenue")
        local = (
            api.propose(
                api.Provider(api.Engine.LOCAL, "test:small"), api.Source.UPLOAD, intent
            )
            == intent
        )
        http.reset_mock()
        app = _app()
        for label, value in [
            ("Question engine", "Gemini"),
            ("Gemini model", api.CLOUD_MODELS[0]),
        ]:
            next(w for w in app.selectbox if w.label == label).set_value(value).run()
        app.checkbox[0].check().run()
        _ask(app, "Revenue", "Preview request")
        _click(app, "Cancel request")
        cancelled = http.call_count == 0 and "ask_pending" not in app.session_state
        _ask(app, "Revenue", "Preview request")
        preview = app.session_state["ask_pending"][1]
        _click(app, "Confirm and send once")
        app.run()
        single = (
            http.call_count == 1
            and http.call_args.args[2] == preview
            and "ask_pending" not in app.session_state
            and "ask_answer" in app.session_state
        )
    return {
        "ollama_mock": local,
        "cancelled_consent": cancelled,
        "gemini_single_use": single,
    }


def yes(names):
    return dict.fromkeys(names.split(), True)


CASES = (
    (
        "offline_answers",
        rules,
        dict(exact_zero=0, typed_ids=2, excluding_repeats=-7, undated=1, valid_count=4),
    ),
    ("unsupported", unsupported, yes("ambiguous inline_condition profit causation")),
    (
        "retrieval",
        retrieval,
        dict(policy_line=3, exact_source=True, matching_tier=True),
    ),
    ("abstention", abstention, dict(conflict=True, no_evidence=True, qualifiers=3)),
    (
        "routing",
        routes,
        dict(
            metric="Ask Data",
            notes="Knowledge",
            ambiguous=True,
            followup="total revenue by month",
        ),
    ),
    (
        "numerical",
        numerical,
        dict(
            weekly_validation=627.71,
            ridge_validation=223.49,
            weekly_final=820.57,
            ridge_final=275.11,
            reference=True,
            frozen=True,
            scenario_identity=61201,
            acknowledged_once=True,
            exact_boundary=True,
        ),
    ),
    (
        "safeguards",
        safety,
        yes(
            "locked closed_plan limit upload_limit query_limit upload_cloud_denied remote_tag_denied no_provider_calls redacted_export"
        ),
    ),
    (
        "session",
        state,
        yes("sessions rejected_followup failed_replacement safe_error clear"),
    ),
    (
        "mocked_adapters",
        adapters,
        yes("ollama_mock cancelled_consent gemini_single_use"),
    ),
)
