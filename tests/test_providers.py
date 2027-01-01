"""No listening daemon, model, network or real credential is needed."""

import json
import traceback

import pytest

from insightpilot.ai import providers as api
from insightpilot.ai.intent import Action, Group, Intent, QuestionError, recognize
from insightpilot.ai.providers import Engine, Provider, Source

LOCAL = Provider(Engine.LOCAL, "test:small")
CLOUD = Provider(Engine.CLOUD, api.CLOUD_MODELS[0])
TOTAL = Intent(Action.REVENUE)
TEXT = '{"action":"total revenue","group":"none"}'
TAGS = {
    "models": [
        {
            "name": LOCAL.model,
            "size": 123,
            "digest": "a" * 64,
            "details": {"format": "gguf"},
        }
    ]
}


@pytest.fixture
def fake(monkeypatch):
    calls = []
    queue = []

    class Client:
        def __init__(self, *args, timeout):
            assert timeout == 15
            self.args = args

        def request(self, method, path, body, headers):
            calls.append((self.args, method, path, body))

        def getresponse(self):
            self.status, value = queue.pop(0)
            if isinstance(value, Exception):
                raise value
            self.data = (
                value if isinstance(value, bytes) else json.dumps(value).encode()
            )
            return self

        def read(self, limit):
            return self.data[:limit]

        def close(self):
            pass

    monkeypatch.setattr(api, "HTTPConnection", Client)
    monkeypatch.setattr(api, "HTTPSConnection", Client)
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-marker")
    monkeypatch.setenv("INSIGHTPILOT_LOCAL_ONLY", "1")
    return calls, queue


def test_rules_are_offline_and_cloud_requires_exact_consent(fake, monkeypatch):
    calls, _ = fake
    assert api.propose(Provider(Engine.RULES), Source.UPLOAD, TOTAL) == TOTAL
    body = api.preview(CLOUD, Source.SAMPLE, TOTAL, opt_in=True)
    for source, opt, confirmation in [
        (Source.UPLOAD, True, body),
        (Source.SAMPLE, False, body),
        (Source.SAMPLE, True, None),
        (Source.SAMPLE, True, body + b" "),
    ]:
        with pytest.raises(api.PolicyError):
            api.propose(CLOUD, source, TOTAL, opt_in=opt, confirmed=confirmation)
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(api.PolicyError):
        api.propose(CLOUD, Source.SAMPLE, TOTAL, opt_in=True, confirmed=body)
    assert not calls


def test_gemini_sends_preview_only(fake):
    calls, queue = fake
    queue.append(
        (
            200,
            {
                "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": TEXT}]}}
                ]
            },
        )
    )
    body = api.preview(CLOUD, Source.SAMPLE, TOTAL, opt_in=True)
    assert (
        api.propose(CLOUD, Source.SAMPLE, TOTAL, opt_in=True, confirmed=body) == TOTAL
    )
    assert calls == [
        (
            ("generativelanguage.googleapis.com",),
            "POST",
            f"/v1beta/models/{CLOUD.model}:generateContent",
            body,
        )
    ]
    assert b"synthetic-marker" not in body


def test_ollama_only_local_installed_weights(fake):
    calls, queue = fake
    queue.extend([(200, TAGS), (200, {"message": {"content": TEXT}, "done": True})])
    assert api.propose(LOCAL, Source.UPLOAD, TOTAL) == TOTAL
    assert [c[:3] for c in calls] == [
        (("127.0.0.1", 11434), "GET", "/api/tags"),
        (("127.0.0.1", 11434), "POST", "/api/chat"),
    ]
    queue.append((200, {"models": [{**TAGS["models"][0], "remote_host": "blocked"}]}))
    with pytest.raises(api.PolicyError):
        api.propose(LOCAL, Source.SAMPLE, TOTAL)
    assert len(calls) == 3


def test_block_cloud_tags_and_unattested_host(fake, monkeypatch):
    for model in (
        "a:cloud",
        "a:7b-cloud",
        "host/model:tag",
        "no-tag",
        "localhost:11434/api",
    ):
        with pytest.raises(api.PolicyError):
            api.propose(Provider(Engine.LOCAL, model), Source.SAMPLE, TOTAL)
    monkeypatch.delenv("INSIGHTPILOT_LOCAL_ONLY")
    with pytest.raises(api.PolicyError):
        api.propose(LOCAL, Source.SAMPLE, TOTAL)
    assert not fake[0]


@pytest.mark.parametrize(
    "status,reply",
    [
        (302, {}),
        (429, {}),
        (500, {}),
        (200, TimeoutError("synthetic-marker")),
        (200, b"x" * 65537),
        (200, b"["),
        (200, {"done": True, "message": {"content": TEXT, "tool_calls": [{}]}}),
    ],
)
def test_errors_are_bounded_and_private(fake, status, reply):
    calls, queue = fake
    queue.extend([(200, TAGS), (status, reply)])
    with pytest.raises(api.ProviderError) as caught:
        api.propose(LOCAL, Source.SAMPLE, TOTAL)
    assert "synthetic-marker" not in "".join(traceback.format_exception(caught.value))
    assert len(calls) == 2


@pytest.mark.parametrize(
    "content",
    [
        '{"action":"total revenue","group":"month"}',
        TEXT[:-1] + ',"sql":"select 1"}',
        TEXT[:-1] + ',"group":"none"}',
        "null",
        "not json",
        '{"action":"drop","group":"none"}',
    ],
)
def test_reject_untrusted_proposals(fake, content):
    fake[1].extend(
        [(200, TAGS), (200, {"done": True, "message": {"content": content}})]
    )
    with pytest.raises(api.InvalidReply):
        api.propose(LOCAL, Source.SAMPLE, TOTAL)


def test_free_text_never_enters_payload():
    for text in (
        "revenue for Alice",
        "revenue at C:/tmp",
        "total revenue me@example.com",
        "select *",
        "sales 555",
    ):
        with pytest.raises(QuestionError):
            recognize(text)
    with pytest.raises(api.PolicyError):
        api.preview(CLOUD, Source.SAMPLE, Intent("raw"), opt_in=True)
    assert recognize("What is total revenue?") == TOTAL
    assert recognize("Break that down by month", TOTAL) == Intent(
        Action.REVENUE, Group.MONTH
    )


def test_cloud_rejects_changed_question_and_tool_part(fake):
    calls, queue = fake
    body = api.preview(CLOUD, Source.SAMPLE, TOTAL, opt_in=True)
    with pytest.raises(api.PolicyError):
        api.propose(
            CLOUD, Source.SAMPLE, Intent(Action.ROWS), opt_in=True, confirmed=body
        )
    assert not calls
    part = {"text": TEXT, "functionCall": {"name": "forbidden"}}
    queue.append(
        (200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [part]}}]})
    )
    with pytest.raises(api.InvalidReply):
        api.propose(CLOUD, Source.SAMPLE, TOTAL, opt_in=True, confirmed=body)
    assert len(calls) == 1
