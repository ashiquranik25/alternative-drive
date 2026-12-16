"""OpenCode local-server provider: session setup, screenshots, streaming and cleanup."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from altdrive.providers import _http, get_provider
from altdrive.providers.base import Message, ProviderError
from altdrive.providers.opencode import OpenCodeProvider
from altdrive.types import Frame

FRAME = Frame(b"\xff\xd8jpeg", 4, 2, 0.0)
MSGS = [Message("system", "planner rules"), Message("user", "open Notepad")]


def collect(provider, images=(FRAME,)):
    async def go():
        return [chunk async for chunk in provider.stream(MSGS, images=images, max_tokens=50)]

    return asyncio.run(go())


def test_streams_text_attaches_image_and_cleans_up(monkeypatch):
    seen: list[httpx.Request] = []
    poll = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if request.method == "GET" and path == "/api/model":
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "vision-free",
                            "providerID": "opencode",
                            "capabilities": {"input": ["text", "image"], "output": ["text"]},
                        }
                    ]
                },
            )
        if request.method == "POST" and path == "/api/session":
            return httpx.Response(200, json={"data": {"id": "ses_test"}})
        if request.method == "POST" and path == "/api/session/ses_test/prompt":
            return httpx.Response(200, json={"data": {"id": "msg_user"}})
        if request.method == "GET" and path == "/api/session/ses_test/message":
            poll["n"] += 1
            if poll["n"] == 1:
                assistant = {"type": "assistant", "content": [{"type": "text", "text": "click 1 1\n"}]}
                return httpx.Response(200, json={"data": [assistant]})
            assistant = {
                "type": "assistant",
                "content": [{"type": "text", "text": "click 1 1\nwait 10\n"}],
                "tokens": {"input": 12, "output": 4},
            }
            idle = {"type": "idle", "outcome": "succeeded"}
            return httpx.Response(200, json={"data": [assistant, idle]})
        if request.method == "DELETE" and path == "/api/session/ses_test":
            return httpx.Response(204)
        return httpx.Response(404, json={"message": "unexpected"})

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(_http, "client", lambda base_url="": transport)

    provider = OpenCodeProvider(
        "vision-free",
        base_url="http://127.0.0.1:9",
        password="secret",
        poll_interval_s=0.001,
        turn_timeout_s=5,
    )
    assert "".join(collect(provider)) == "click 1 1\nwait 10\n"
    assert provider.timing.input_tokens == 12 and provider.timing.output_tokens == 4
    assert provider.timing.first_token_at is not None and provider.timing.done_at is not None

    create = next(r for r in seen if r.method == "POST" and r.url.path == "/api/session")
    assert create.headers["authorization"].startswith("Basic ")
    body = json.loads(create.content)
    assert body["model"] == {"providerID": "opencode", "id": "vision-free"}
    effects = {(p["action"], p["effect"]) for p in body["permissions"]}
    assert ("shell", "allow") not in effects and ("edit", "allow") not in effects
    assert ("read", "allow") in effects

    prompt = next(r for r in seen if r.url.path.endswith("/prompt"))
    payload = json.loads(prompt.content)
    assert "Do not call any tools" in payload["text"] and "planner rules" in payload["text"]
    assert payload["files"][0]["uri"].startswith("data:image/jpeg;base64,")
    assert payload["files"][0]["source"] == {"type": "inline"}

    assert any(r.method == "DELETE" and r.url.path == "/api/session/ses_test" for r in seen)
    assert not any(r.url.path.endswith("/interrupt") for r in seen)


def test_failed_turn_raises_and_interrupts(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if request.method == "GET" and path == "/api/model":
            return httpx.Response(
                200,
                json={"data": [{"id": "vision-free", "providerID": "opencode", "capabilities": {"input": ["image"]}}]},
            )
        if request.method == "POST" and path == "/api/session":
            return httpx.Response(200, json={"data": {"id": "ses_fail"}})
        if request.method == "POST" and path.endswith("/prompt"):
            return httpx.Response(200, json={"data": {"id": "msg_user"}})
        if request.method == "GET" and path.endswith("/message"):
            idle = {
                "type": "idle",
                "outcome": "failed",
                "error": {"message": "Free usage limit reached"},
            }
            return httpx.Response(200, json={"data": [idle]})
        if request.method == "POST" and path.endswith("/interrupt"):
            return httpx.Response(200, json={"data": {}})
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(404)

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(_http, "client", lambda base_url="": transport)
    provider = OpenCodeProvider(
        "vision-free", base_url="http://127.0.0.1:9", poll_interval_s=0.001, turn_timeout_s=5
    )
    with pytest.raises(ProviderError, match="Free usage limit reached"):
        collect(provider, images=())
    assert any(r.url.path.endswith("/interrupt") for r in seen)
    assert any(r.method == "DELETE" and r.url.path == "/api/session/ses_fail" for r in seen)


def test_rejects_text_only_model(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/model":
            return httpx.Response(
                200,
                json={"data": [{"id": "text-only", "providerID": "opencode", "capabilities": {"input": ["text"]}}]},
            )
        return httpx.Response(500, json={"message": "should not get here"})

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(_http, "client", lambda base_url="": transport)
    provider = OpenCodeProvider("text-only", base_url="http://127.0.0.1:9")
    with pytest.raises(ProviderError, match="does not accept images"):
        collect(provider)


def test_probe_reports_models_and_opencode_needs_no_key(monkeypatch):
    import httpx

    from altdrive import cli
    from altdrive.config import Config
    from altdrive.providers import opencode

    assert cli._key_vendor("opencode:vision-free") is None
    assert cli._key_vendor("opencode") is None
    assert cli.serve_notes(Config(provider="opencode:vision-free", decider="local")) == []

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": [{"id": "vision-free"}]})

    real_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(opencode, "discover", lambda config=None: ("http://127.0.0.1:28894", "pw"))
    monkeypatch.setattr(httpx, "Client", fake_client)
    line, ok = opencode.probe()
    assert ok and "reachable" in line and "(1 models)" in line
    assert seen[0].url.path == "/api/model"
    assert seen[0].headers["authorization"].startswith("Basic ")


def test_probe_reports_unreachable_and_empty_server(monkeypatch):
    from altdrive.providers import opencode

    monkeypatch.setattr(opencode, "discover", lambda config=None: ("", None))
    assert opencode.probe() == ("not running (start OpenCode, or run `opencode serve`)", False)

    monkeypatch.setattr(opencode, "discover", lambda config=None: ("http://127.0.0.1:9", None))
    monkeypatch.setattr(
        opencode.httpx, "Client", lambda *a, **kw: (_ for _ in ()).throw(opencode.httpx.ConnectError("nope"))
    )
    line, ok = opencode.probe()
    assert not ok and "not reachable" in line


def test_registry_and_missing_service(monkeypatch):
    monkeypatch.setenv("ALTDRIVE_OPENCODE_URL", "")
    monkeypatch.setenv("ALTDRIVE_OPENCODE_BASE_URL", "")
    monkeypatch.setenv("ALTDRIVE_OPENCODE_PASSWORD", "")
    monkeypatch.setenv("OPENCODE_PASSWORD", "")
    monkeypatch.setenv("OPENCODE_SERVER_PASSWORD", "")
    monkeypatch.setenv("XDG_STATE_HOME", "Z:/no-such-state-dir")
    monkeypatch.setattr("altdrive.providers.opencode._service_paths", lambda: [])
    monkeypatch.setattr("altdrive.providers.opencode.Path.home", lambda: __import__("pathlib").Path("Z:/no-such-home"))
    provider = get_provider("opencode")
    assert provider.name == "opencode:default"
    with pytest.raises(ProviderError, match="OpenCode server not found"):
        collect(provider)
