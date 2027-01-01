import json

from insightpilot.evaluation import __main__ as cli
from insightpilot.evaluation import evaluate_suite
from insightpilot.evaluation.synthetic_v1 import MARKER


def test_offline_requirements():
    result = evaluate_suite()
    assert result["version"] == "synthetic-v1"
    assert set(result["groups"]) == {
        "offline_answers",
        "unsupported",
        "abstention",
        "retrieval",
        "routing",
        "session",
        "safeguards",
        "numerical",
        "mocked_adapters",
        "isolation",
    }
    assert result["total"] == sum(s["total"] for s in result["groups"].values())
    assert result["total"] == result["passed"], [
        c for c in result["cases"] if not c["passed"]
    ]
    assert MARKER not in json.dumps(result)


def test_evaluation_failure_is_counted_and_redacted(monkeypatch, capsys):
    def broken():
        raise ValueError(MARKER)

    result = evaluate_suite(
        [
            ("synthetic", broken, {"a": True}),
            ("mismatch", lambda: {"x": MARKER}, {"x": "safe"}),
        ]
    )
    monkeypatch.setattr(cli, "evaluate_suite", lambda: result)
    assert cli.main() == 1
    text = capsys.readouterr().out
    assert MARKER not in text and result["total"] - result["passed"] == 2
    assert json.loads(text)["cases"][0]["failure"]
