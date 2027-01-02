"""Direct, fixed-target HTTP adapters. No SDK, proxies, redirects, retries or tools."""

import json
import os
import re
from dataclasses import dataclass
from enum import StrEnum
from http.client import HTTPConnection, HTTPException
from time import perf_counter

from .intent import Action, Group, Intent, Sort


class Engine(StrEnum):
    RULES = "Offline rules"
    LOCAL = "Ollama"
    CLOUD = "Gemini"


class Source(StrEnum):
    SAMPLE = "Built-in sample"
    UPLOAD = "Upload"


class ProviderError(Exception):
    """A safe failure message, never server content."""


class PolicyError(ProviderError):
    pass


class InvalidReply(ProviderError):
    pass


class Unavailable(ProviderError):
    pass


CLOUD_MODELS = ("gemini-3.5-flash-lite",)
MAX_BYTES = 65536
TIMEOUT = 15


@dataclass(frozen=True)
class Provider:
    engine: Engine
    model: str = ""


def has_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def local_enabled() -> bool:
    return os.environ.get("INSIGHTPILOT_LOCAL_ONLY") == "1"


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _decode(data):
    try:
        value = json.loads(data, object_pairs_hook=_object)
        if isinstance(value, dict):
            return value
    except (ValueError, TypeError, RecursionError):
        pass
    raise InvalidReply("Expected one valid JSON object.")


def HTTPSConnection(*args, **kwargs):
    """Cloud transport is disabled. Retain the adapter boundary for offline tests."""
    raise PolicyError(
        "Cloud transport is disabled. Choose offline rules or local Ollama."
    )


def _request(engine: Engine, path: str, body: bytes | None = None) -> dict:
    headers = {"Content-Type": "application/json", "Accept-Encoding": "identity"}
    if engine is Engine.LOCAL:
        client = HTTPConnection("127.0.0.1", 11434, timeout=TIMEOUT)
    elif engine is Engine.CLOUD:
        client = HTTPSConnection("generativelanguage.googleapis.com", timeout=TIMEOUT)
        headers["x-goog-api-key"] = os.environ.get("GEMINI_API_KEY", "")
    else:
        raise PolicyError("Select a supported provider.")
    try:
        client.request(
            "GET" if body is None else "POST", path, body=body, headers=headers
        )
        response = client.getresponse()
        if response.status != 200:
            raise Unavailable(
                "Provider refused the request. Check model, access and quota."
            )
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise InvalidReply("Provider response exceeded the size limit.")
        return _decode(data)
    except TimeoutError:
        raise Unavailable(
            "Provider timed out. Retry or choose offline rules."
        ) from None
    except (HTTPException, OSError, ValueError):
        raise Unavailable(
            "Provider unavailable. Check local settings or choose offline rules."
        ) from None
    finally:
        client.close()


def _check_local(model: str):
    if (
        not local_enabled()
        or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,55}:[a-zA-Z0-9._-]{1,40}", model
        )
        or "cloud" in model.lower()
    ):
        raise PolicyError(
            "Require a local-only Ollama host and an explicit installed model:tag."
        )
    models = _request(Engine.LOCAL, "/api/tags").get("models")
    if isinstance(models, list):
        for item in models:
            if not isinstance(item, dict) or item.get("name") != model:
                continue
            details = item.get("details")
            if (
                item.get("model", model) == model
                and not any(k.startswith("remote") for k in item)
                and isinstance(details, dict)
                and details.get("format") == "gguf"
                and type(item.get("size")) is int
                and item["size"] > 0
                and re.fullmatch("[a-fA-F0-9]{64}", str(item.get("digest", "")))
            ):
                return
    raise PolicyError(
        "Local model weights could not be confirmed. Choose offline rules."
    )


@dataclass
class Inference:
    """Per-question client timings. Tag probes are not model invocations."""

    calls: int = 0
    seconds: float = 0
    load_seconds: float | None = None
    compute_seconds: float | None = None

    def chat(self, model: str, body: bytes) -> dict:
        _check_local(model)
        start = perf_counter()
        self.calls += 1
        try:
            reply = _request(Engine.LOCAL, "/api/chat", body)
            timings = [
                reply.get(name)
                for name in ("load_duration", "prompt_eval_duration", "eval_duration")
            ]
            if all(type(v) is int and 0 <= v <= 10**12 for v in timings):
                self.load_seconds = timings[0] / 1e9
                self.compute_seconds = (timings[1] + timings[2]) / 1e9
            return reply
        finally:
            self.seconds += perf_counter() - start


# Keep the original canonical payload vocabulary independent of new local features.
CANONICAL_ACTIONS = (
    Action.REVENUE,
    Action.MEAN,
    Action.ROWS,
    Action.ORDERS,
    Action.UNITS,
    Action.COMPARE,
)
CANONICAL_GROUPS = (Group.NONE, Group.MONTH, Group.REGION, Group.CATEGORY)


def canonical(intent: Intent) -> bool:
    return (
        type(intent) is Intent
        and type(intent.action) is Action
        and type(intent.group) is Group
        and intent.action in CANONICAL_ACTIONS
        and intent.group in CANONICAL_GROUPS
        and intent.secondary is Group.NONE
        and intent.sort is Sort.LABEL
        and intent.limit is None
        and type(intent.filters) is tuple
        and not intent.filters
    )


def _schema():
    return {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": [a.value for a in CANONICAL_ACTIONS]},
            "group": {"type": "string", "enum": [g.value for g in CANONICAL_GROUPS]},
        },
        "required": ["action", "group"],
        "additionalProperties": False,
    }


def _payload(provider: Provider, intent: Intent) -> bytes:
    if not canonical(intent):
        raise PolicyError("Only approved questions can be sent.")
    prompt = (
        "Classify the metric and grouping. Return JSON only. No grouping means none. Question: "
        + intent.question
    )
    if provider.engine is Engine.LOCAL:
        data = {
            "model": provider.model,
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "format": _schema(),
            "options": {"temperature": 0, "num_predict": 128},
        }
    else:
        data = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "maxOutputTokens": 512,
                "responseMimeType": "application/json",
                "responseJsonSchema": _schema(),
            },
        }
    return json.dumps(data, separators=(",", ":")).encode()


def preview(
    provider: Provider, source: Source, intent: Intent, *, opt_in: bool = False
) -> bytes:
    if (
        source is not Source.SAMPLE
        or provider.engine is not Engine.CLOUD
        or provider.model not in CLOUD_MODELS
        or opt_in is not True
    ):
        raise PolicyError(
            "Cloud access requires an approved model and explicit built-in sample opt-in."
        )
    return _payload(provider, intent)


def _proposal(reply: dict, engine: Engine) -> Intent:
    try:
        if engine is Engine.LOCAL:
            message = reply["message"]
            if (
                reply.get("done") is not True
                or message.get("tool_calls")
                or reply.get("done_reason", "stop") != "stop"
            ):
                raise ValueError
            text = message["content"]
        else:
            (candidate,) = reply["candidates"]
            if candidate["finishReason"] != "STOP":
                raise ValueError
            (part,) = candidate["content"]["parts"]
            if set(part) != {"text"}:
                raise ValueError
            text = part["text"]
        if not isinstance(text, str) or len(text) > 512:
            raise ValueError
        data = _decode(text)
        if set(data) != {"action", "group"}:
            raise ValueError
        return Intent(Action(data["action"]), Group(data["group"]))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise InvalidReply("Invalid structured intent. Try offline rules.") from None


def propose(
    provider: Provider,
    source: Source,
    intent: Intent,
    *,
    opt_in: bool = False,
    confirmed: bytes | None = None,
    inference: Inference | None = None,
) -> Intent:
    """Classify only a closed, canonical question. Caller owns each confirmation."""
    if provider.engine is Engine.RULES:
        return intent
    if provider.engine is Engine.LOCAL:
        body = _payload(provider, intent)
        reply = (inference or Inference()).chat(provider.model, body)
    else:
        body = preview(provider, source, intent, opt_in=opt_in)
        if confirmed != body or not has_key():
            raise PolicyError("Confirm this payload and configure a Gemini key first.")
        path = f"/v1beta/models/{provider.model}:generateContent"
        start = perf_counter()
        try:
            reply = _request(provider.engine, path, body)
        finally:
            if inference is not None:
                inference.seconds += perf_counter() - start
    result = _proposal(reply, provider.engine)
    if result != intent:
        raise InvalidReply(
            "Model and local interpretation disagree. Clarify the metric or use offline rules."
        )
    return result
