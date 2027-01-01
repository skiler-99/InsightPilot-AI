import socket
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard import monitor
from insightpilot.monitoring.revenue import (
    MAX_ALERTS,
    Alerts,
    Direction,
    Rule,
    Scope,
    evaluate,
)
from insightpilot.semantic.catalog import Catalog

SCOPE = Scope(1, 0, "all")


def frame(values):
    return pd.DataFrame(
        {
            "Date": [date(2026, 1, 1) + timedelta(days=i) for i in range(len(values))],
            "Revenue": values,
        }
    )


def series(data):
    return daily_revenue(Catalog(data, data, fields_for(data, {}), {}))


def test_inclusive_drop_acknowledgement_recovery_and_new_periods():
    data = frame([100] * 7 + [80] * 7)
    days = series(data)
    alert = evaluate(days, Rule(), SCOPE)
    assert alert.triggered and alert.percent == -20
    assert (alert.before.value, alert.after.value) == (700, 560)
    assert alert.before.interval.end == date(
        2026, 1, 7
    ) and alert.after.interval.start == date(2026, 1, 8)
    records = Alerts().record(alert).acknowledge(alert)
    assert records.record(evaluate(days, Rule(), SCOPE)) is records
    assert len(records.records) == 1 and records.records[0].acknowledged
    quiet = evaluate(days, Rule(threshold=Decimal(21)), SCOPE)
    assert quiet.triggered is False and not Alerts().record(quiet).records
    recovery = series(frame([100] * 7 + [80] * 7 + [100] * 7))
    assert evaluate(recovery, Rule(), SCOPE).triggered is False
    assert evaluate(recovery, Rule(Direction.RISE, Decimal(25)), SCOPE).triggered
    later = evaluate(
        series(frame([100] * 7 + [80] * 7 + [100] * 7 + [70] * 7)), Rule(), SCOPE
    )
    assert len(records.record(later).records) == 2
    assert not Alerts().records


def test_revision_scope_mapping_rule_and_bound():
    days = series(frame([100] * 7 + [70] * 7))
    check = evaluate(days, Rule(), SCOPE)
    records = Alerts().record(check)
    for other in [
        replace(check, scope=Scope(2, 0, "all")),
        replace(check, scope=Scope(1, 1, "all")),
        replace(check, scope=Scope(1, 0, "subset")),
        replace(check, mapping=(3, 1)),
        replace(check, rule=Rule(days=6)),
        replace(check, rule=Rule(threshold=Decimal(30))),
    ]:
        assert len(records.record(other).records) == 2
    for i in range(MAX_ALERTS - 1):
        records = records.record(replace(check, scope=Scope(1, 0, str(i))))
    assert len(records.records) == MAX_ALERTS and records.record(check) is records
    with pytest.raises(QuestionError, match="full"):
        records.record(replace(check, scope=Scope(1, 0, "new")))


@pytest.mark.parametrize(
    "values",
    [
        [100] * 13,
        [100] * 13 + [None],
        [None] + [80] * 13,
        [0] * 7 + [50] * 7,
        [-10] * 7 + [30] * 7,
    ],
)
def test_unavailable_checks(values):
    check = evaluate(series(frame(values)), Rule(), SCOPE)
    assert (
        check.triggered is None
        and check.percent is None
        and not Alerts().record(check).records
    )


def test_gap_missing_and_empty_selection():
    data = frame([100] * 7 + [0] * 7)
    assert evaluate(series(data), Rule(), SCOPE).percent == -100
    check = evaluate(series(data.drop(index=4)), Rule(), SCOPE)
    assert (
        check.before.observed == 6
        and check.before.value is None
        and check.triggered is None
    )
    with pytest.raises(QuestionError, match="No observations"):
        series(data.iloc[:0])
    for invalid in (Decimal("NaN"), Decimal(0), Decimal("0.001"), Decimal(1001)):
        with pytest.raises(QuestionError):
            Rule(threshold=invalid)
    with pytest.raises(QuestionError):
        Rule(days=0)


def widget(group, label):
    return next(w for w in group if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def start():
    return AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()


def alerts(app):
    app.radio[0].set_value("Planning").run()
    app.radio[1].set_value("Alerts").run()
    assert not app.exception


def test_upload_auto_session_acknowledge_and_reset(monkeypatch):
    calls = []
    real = monitor.evaluate

    def counted(*args):
        calls.append(args[-1])
        return real(*args)

    monkeypatch.setattr(monitor, "evaluate", counted)
    app = start()
    data = frame([100] * 7 + [80] * 7)
    buf = BytesIO()
    data.to_parquet(buf, index=False)
    app.file_uploader[0].upload("test.parquet", buf.getvalue()).run()
    click(app, "Load file")
    alerts(app)
    click(app, "Check now")
    assert (
        app.metric[-1].value == "-20.00%"
        and len(app.session_state["alerts"].records) == 1
    )
    click(app, "Acknowledge")
    click(app, "Check now")
    assert app.session_state["alerts"].records[0].acknowledged
    assert not any(w.label == "Acknowledge" for w in app.button)
    widget(app.number_input, "Threshold (%)").set_value(21.0).run()
    assert "last_check" not in app.session_state
    widget(app.checkbox, "Check automatically in this session").check().run()
    assert app.session_state["last_check"].triggered is False
    count = len(calls)
    app.run()
    app.radio[0].set_value("Overview").run()
    assert len(calls) == count
    app.date_input[0].set_value((date(2026, 1, 2), date(2026, 1, 14))).run()
    assert len(calls) == count + 1 and app.session_state["last_check"].triggered is None
    click(app, "Reset filters")
    assert (
        len(calls) == count + 2 and app.session_state["last_check"].triggered is False
    )
    other = start()
    click(other, "Load sample data")
    alerts(other)
    assert "alerts" not in other.session_state and not other.session_state["auto_check"]
    app.file_uploader[0].upload("bad.csv", b"bad,bad\n1,2").run()
    click(app, "Load file")
    assert app.session_state["alerts"].records[0].acknowledged
    click(app, "Load sample data")
    assert (
        app.session_state["auto_check"]
        and app.session_state["last_check"].scope.dataset == 2
    )
    assert not app.session_state["alerts"].records
    alerts(app)
    click(app, "Reset monitoring")
    assert (
        not app.session_state["auto_check"]
        and "last_check" not in app.session_state
        and "alerts" not in app.session_state
    )


def test_local_planning_without_connections_and_bad_input(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Unexpected socket connection")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    app = start()
    click(app, "Load sample data")
    app.radio[0].set_value("Planning").run()
    assert app.get("plotly_chart")
    app.radio[1].set_value("What-if").run()
    assert app.metric[-2].value == "61,201.00"
    app.radio[1].set_value("Alerts").run()
    click(app, "Check now")
    assert app.session_state["last_check"].percent is not None
    app.radio[0].set_value("Overview").run()
    app.multiselect[0].select("North").run()
    assert "last_check" not in app.session_state
    app.file_uploader[0].upload("typed.csv", b"Date,Revenue\n2026-01-01,100").run()
    click(app, "Load file")
    alerts(app)
    click(app, "Check now")
    assert (
        "last_check" not in app.session_state and "Unavailable" in app.warning[-1].value
    )


def test_interpreted_csv_mapping_applies_across_planning():
    app = start()
    data = frame([100] * 35 + [80] * 7).rename(columns={"Revenue": "Value!"})
    data["Other"] = 10
    app.file_uploader[0].upload(
        "synthetic.csv", data.to_csv(index=False).encode()
    ).run()
    click(app, "Load file")
    for name, kind in [("Date", "Date"), ("Value!", "Numeric"), ("Other", "Numeric")]:
        widget(app.selectbox, "Text column").set_value(name).run()
        widget(app.selectbox, "Interpret as").set_value(kind).run()
        click(app, "Confirm interpretation")
    app.radio[0].set_value("Ask Data").run()
    widget(app.selectbox, "Revenue").set_value("Value!").run()
    app.radio[0].set_value("Planning").run()
    assert app.get("plotly_chart")
    app.radio[1].set_value("What-if").run()
    assert app.metric[-2].value == "4,060.00"
    app.radio[1].set_value("Alerts").run()
    widget(app.checkbox, "Check automatically in this session").check().run()
    assert app.session_state["last_check"].triggered
    app.radio[0].set_value("Ask Data").run()
    widget(app.selectbox, "Revenue").set_value("Other").run()
    assert app.session_state["last_check"].before.value == 70
    assert app.session_state["last_check"].triggered is False
    assert app.session_state["source"]["Other"].iloc[0] == "10"


def test_reordered_regions_keep_acknowledged_alert():
    app = start()
    click(app, "Load sample data")
    alerts(app)
    widget(app.selectbox, "Revenue direction").select("Rise").run()
    widget(app.number_input, "Threshold (%)").set_value(15.0).run()
    widget(app.multiselect, "Categories").set_value(["East", "North"]).run()
    click(app, "Check now")
    click(app, "Acknowledge")
    first = app.session_state["last_check"]
    widget(app.multiselect, "Categories").set_value(["North", "East"]).run()
    click(app, "Check now")
    assert app.session_state["last_check"].identity == first.identity
    records = app.session_state["alerts"].records
    assert len(records) == 1 and records[0].acknowledged
    widget(app.multiselect, "Categories").set_value(["North"]).run()
    click(app, "Check now")
    assert app.session_state["last_check"].identity != first.identity


def test_exact_rise_threshold_despite_display_rounding():
    app = start()
    click(app, "Load sample data")
    alerts(app)
    widget(app.selectbox, "Revenue direction").select("Rise").run()
    for threshold, triggered in [(17.76, True), (17.77, False)]:
        widget(app.number_input, "Threshold (%)").set_value(threshold).run()
        click(app, "Check now")
        check = app.session_state["last_check"]
        assert (check.before.value, check.after.value) == (10670, 12566)
        assert check.triggered is triggered
        assert app.metric[-1].value == "+17.77%"
    assert any("rounds up" in notice.value for notice in app.info)
