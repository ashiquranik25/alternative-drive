"""OpenCode provider: plans through the user's running OpenCode server.

OpenCode exposes a local HTTP API (URL and Basic-auth password in
``~/.local/state/opencode/service.json``). One fresh session is created per
planner turn with read-only permissions, the screenshot(s) are attached
inline, and the assistant's text parts are streamed back as deltas.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile
from pathlib import Path
from typing import Any, AsyncIterator, Sequence

import httpx

from ..commands import model_space
from ..config import check_base_url
from ..redact import redact
from . import _http
from .base import Frame, Message, ProviderError, StreamTiming, ToolSpec

TURN_TIMEOUT_S = 110.0
POLL_INTERVAL_S = 0.12
CALL_TIMEOUT = httpx.Timeout(20.0, connect=5.0)

# The planner only reads text and screenshots; it never needs to touch files.
# Denying every tool makes OpenCode 2.4's free models fail with a free-usage
# limit error, so keep harmless read-only tools enabled. The session still
# cannot edit files, run shell commands or reach the network through tools.
READONLY_PERMISSIONS = [
    {"action": "*", "resource": "*", "effect": "deny"},
    {"action": "read", "resource": "*", "effect": "allow"},
    {"action": "glob", "resource": "*", "effect": "allow"},
    {"action": "grep", "resource": "*", "effect": "allow"},
]


def _service_paths() -> list[Path]:
    paths: list[Path] = []
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        paths.append(Path(xdg) / "opencode" / "service.json")
    paths.append(Path.home() / ".local" / "state" / "opencode" / "service.json")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        paths.append(Path(local) / "opencode" / "service.json")
    return paths


def discover(config: Any = None) -> tuple[str, str | None]:
    """Find the OpenCode server URL and password from env, config or state."""
    url = os.environ.get("ALTDRIVE_OPENCODE_URL") or os.environ.get("ALTDRIVE_OPENCODE_BASE_URL") or ""
    if not url and config is not None:
        unchecked = getattr(config, "base_url_unchecked", None)
        if callable(unchecked):
            url = unchecked("opencode") or ""
    state: dict[str, Any] = {}
    for path in _service_paths():
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            state = data
            if not url and isinstance(data.get("url"), str):
                url = data["url"]
            break
    url = url.strip().rstrip("/")
    if url:
        check_base_url("opencode", url)
    password = (
        os.environ.get("ALTDRIVE_OPENCODE_PASSWORD")
        or os.environ.get("OPENCODE_PASSWORD")
        or os.environ.get("OPENCODE_SERVER_PASSWORD")
    )
    if not password:
        value = state.get("password")
        if isinstance(value, str) and value:
            password = value
    if not password:
        try:
            cfg = json.loads((Path.home() / ".config" / "opencode" / "service.json").read_text(encoding="utf-8-sig"))
            if isinstance(cfg, dict) and isinstance(cfg.get("password"), str):
                password = cfg["password"]
        except (OSError, ValueError):
            pass
    return url, password


def _headers(password: str | None) -> dict[str, str]:
    headers = {"content-type": "application/json", "accept": "application/json"}
    if password:
        token = base64.b64encode(f"opencode:{password}".encode("utf-8")).decode("ascii")
        headers["authorization"] = f"Basic {token}"
    return headers


def _api_error(resp: httpx.Response) -> str:
    text = ""
    try:
        data = resp.json()
    except ValueError:
        data = None
    if isinstance(data, dict):
        msg = data.get("message") or data.get("error") or data.get("_tag") or ""
        if isinstance(msg, dict):
            msg = msg.get("message") or msg
        text = str(msg or "")
        if not text:
            text = json.dumps(data)
    elif data is not None:
        text = str(data)
    if not text:
        text = resp.text
    text = redact(text)[:240]
    if resp.status_code == 401:
        text = (text + " (check the OpenCode service password)").strip()
    return text


def _workdir() -> str:
    # Keep OpenCode sessions in an empty scratch project instead of the user's
    # working tree: even the read-only tools cannot browse source files there.
    directory = Path(tempfile.gettempdir()) / "altdrive-opencode"
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        return str(Path.home())
    return str(directory)


def _text(messages: Sequence[Message]) -> str:
    system = [m.content for m in messages if m.role == "system" and m.content]
    convo = [m for m in messages if m.role != "system" and m.content]
    parts: list[str] = []
    if system:
        parts.append("Do not call any tools. Follow the instructions below and reply only with the requested text.")
        parts.extend(system)
    if convo:
        if len(convo) == 1:
            parts.append(convo[0].content)
        else:
            parts.append("\n\n".join(f"[{m.role}]\n{m.content}" for m in convo))
    return "\n\n".join(p for p in parts if p)


def _files(images: Sequence[Frame]) -> list[dict[str, Any]]:
    return [
        {
            "uri": frame.data_url(),
            "source": {"type": "inline"},
            "name": f"screenshot-{i + 1}.jpg",
            "description": "Screenshot from the user's screen",
        }
        for i, frame in enumerate(images)
    ]


def _progress(messages: Sequence[Any]) -> tuple[str, dict[str, Any] | None, tuple[int, int] | None]:
    """Extract assistant text, the idle marker and summed token usage."""
    chunks: list[str] = []
    idle: dict[str, Any] | None = None
    input_tokens = output_tokens = 0
    have_tokens = False
    for message in messages:
        if not isinstance(message, dict):
            continue
        kind = message.get("type")
        if kind == "assistant":
            pieces: list[str] = []
            for part in message.get("content") or []:
                if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                    pieces.append(part["text"])
            piece = "".join(pieces)
            if piece:
                if chunks and not chunks[-1].endswith("\n") and not piece.startswith("\n"):
                    chunks.append("\n")
                chunks.append(piece)
            tokens = message.get("tokens")
            if isinstance(tokens, dict):
                have_tokens = True
                input_tokens += int(tokens.get("input") or 0)
                output_tokens += int(tokens.get("output") or 0)
        elif kind == "idle":
            idle = message
    return "".join(chunks), idle, (input_tokens, output_tokens) if have_tokens else None


async def _cleanup(base: str, headers: dict[str, str], sid: str, *, interrupt: bool) -> None:
    async def run() -> None:
        client = _http.client(base)
        if interrupt:
            try:
                await client.post(
                    f"{base}/api/session/{sid}/interrupt",
                    headers=headers,
                    timeout=httpx.Timeout(5.0, connect=2.0),
                )
            except Exception:
                pass
        try:
            await client.delete(
                f"{base}/api/session/{sid}",
                headers=headers,
                timeout=httpx.Timeout(5.0, connect=2.0),
            )
        except Exception:
            pass

    try:
        await asyncio.shield(run())
    except (asyncio.CancelledError, Exception):
        pass


class OpenCodeProvider:
    supports_images = True
    supports_audio_in = False

    def __init__(
        self,
        model: str = "",
        config: Any = None,
        *,
        base_url: str = "",
        password: str | None = None,
        turn_timeout_s: float = TURN_TIMEOUT_S,
        poll_interval_s: float = POLL_INTERVAL_S,
    ) -> None:
        self.config = config
        self.base_url = base_url.rstrip("/")
        self._password = password
        self.turn_timeout_s = turn_timeout_s
        self.poll_interval_s = poll_interval_s
        self.timing = StreamTiming()
        self._resolved: tuple[str, str] | None = None
        self._validated = False
        self.provider_id = "opencode"
        self.model_id = ""
        self.model = ""
        self.name = "opencode:default"
        self.coordinate_space = "pixels"
        if model:
            self._set_model("opencode", model)

    def _set_model(self, provider_id: str, model_id: str) -> None:
        provider_id = provider_id or "opencode"
        model_id = (model_id or "").strip()
        if provider_id == "opencode" and model_id.startswith("opencode/"):
            model_id = model_id[len("opencode/") :]
        self.provider_id = provider_id
        self.model_id = model_id
        self.model = model_id
        self._resolved = (provider_id, model_id)
        self.name = f"opencode:{model_id}"
        self.coordinate_space = model_space(model_id)

    async def _ensure_model(self, client: httpx.AsyncClient, headers: dict[str, str]) -> None:
        if self._resolved is not None:
            return
        resp = await client.get(f"{self.base_url}/api/model/default", headers=headers, timeout=CALL_TIMEOUT)
        if resp.status_code >= 400:
            raise ProviderError(
                f"OpenCode HTTP {resp.status_code} reading the default model: {_api_error(resp)}"
            )
        try:
            data = (resp.json() or {}).get("data") or {}
            provider_id = str(data.get("providerID") or "opencode")
            model_id = str(data.get("modelID") or data.get("id") or "")
        except (ValueError, AttributeError, TypeError):
            data, provider_id, model_id = {}, "opencode", ""
        if not model_id:
            raise ProviderError("OpenCode has no default model; use --provider opencode:<model>")
        self._set_model(provider_id, model_id)

    async def _validate_model(self, client: httpx.AsyncClient, headers: dict[str, str]) -> None:
        if self._validated:
            return
        self._validated = True
        try:
            resp = await client.get(f"{self.base_url}/api/model", headers=headers, timeout=CALL_TIMEOUT)
        except Exception:
            return
        if resp.status_code != 200:
            return
        try:
            models = (resp.json() or {}).get("data") or []
        except (ValueError, AttributeError):
            return
        match = None
        for item in models:
            if not isinstance(item, dict):
                continue
            if item.get("providerID") == self.provider_id and (
                item.get("id") == self.model_id or item.get("modelID") == self.model_id
            ):
                match = item
                break
        if match is None:
            raise ProviderError(
                f"OpenCode model {self.provider_id}/{self.model_id} is not available; "
                "run `opencode models` to list models"
            )
        caps = match.get("capabilities") or {}
        inputs = caps.get("input") or []
        if isinstance(inputs, list) and "image" not in inputs:
            raise ProviderError(
                f"OpenCode model {self.provider_id}/{self.model_id} does not accept images; "
                "pick a vision model with --provider opencode:<model>"
            )

    async def stream(
        self,
        messages: list[Message],
        *,
        images: Sequence[Frame] = (),
        tools: Sequence[ToolSpec] = (),
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        self.timing = StreamTiming()
        if not self.base_url:
            try:
                url, password = discover(self.config)
            except ValueError as exc:
                raise ProviderError(f"OpenCode: {exc}") from None
            if url:
                self.base_url = url
                if not self._password:
                    self._password = password
        base = self.base_url
        if not base:
            raise ProviderError(
                "OpenCode server not found. Start OpenCode (or `opencode serve`) so its local service is running, "
                "or set ALTDRIVE_OPENCODE_URL and ALTDRIVE_OPENCODE_PASSWORD."
            )
        client = _http.client(base)
        headers = _headers(self._password)
        sid = ""
        finished = False
        try:
            await self._ensure_model(client, headers)
            await self._validate_model(client, headers)
            resp = await client.post(
                f"{base}/api/session",
                headers=headers,
                timeout=CALL_TIMEOUT,
                json={
                    "title": "AlternativeDrive",
                    "model": {"providerID": self.provider_id, "id": self.model_id},
                    "location": {"directory": _workdir()},
                    "permissions": READONLY_PERMISSIONS,
                },
            )
            if resp.status_code >= 400:
                raise ProviderError(f"OpenCode HTTP {resp.status_code} creating a session: {_api_error(resp)}")
            try:
                sid = str(resp.json()["data"]["id"])
            except (ValueError, KeyError, TypeError):
                raise ProviderError("OpenCode: session create returned no session id") from None
            payload: dict[str, Any] = {"text": _text(messages)}
            files = _files(images)
            if files:
                payload["files"] = files
            resp = await client.post(
                f"{base}/api/session/{sid}/prompt",
                headers=headers,
                timeout=CALL_TIMEOUT,
                json=payload,
            )
            if resp.status_code >= 400:
                raise ProviderError(f"OpenCode HTTP {resp.status_code} sending the prompt: {_api_error(resp)}")
            self.timing.mark_headers()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self.turn_timeout_s
            shown = ""
            while True:
                resp = await client.get(
                    f"{base}/api/session/{sid}/message",
                    headers=headers,
                    timeout=CALL_TIMEOUT,
                    params={"order": "asc", "limit": 100},
                )
                if resp.status_code >= 400:
                    raise ProviderError(f"OpenCode HTTP {resp.status_code} reading replies: {_api_error(resp)}")
                try:
                    items = (resp.json() or {}).get("data") or []
                except (ValueError, AttributeError):
                    items = []
                full, idle, tokens = _progress(items)
                if full != shown:
                    if full.startswith(shown):
                        delta = full[len(shown) :]
                    else:
                        common = 0
                        while common < len(shown) and common < len(full) and shown[common] == full[common]:
                            common += 1
                        delta = full[common:]
                    shown = full
                    if delta:
                        self.timing.mark_token()
                        yield delta
                if idle is not None:
                    if idle.get("outcome") == "failed":
                        error = idle.get("error") or {}
                        message = error.get("message") if isinstance(error, dict) else str(error)
                        raise ProviderError(
                            f"OpenCode turn failed: {redact(str(message or 'unknown error'))[:240]}"
                        )
                    if tokens:
                        self.timing.input_tokens = tokens[0]
                        self.timing.output_tokens = tokens[1]
                    self.timing.mark_done()
                    finished = True
                    return
                if loop.time() >= deadline:
                    raise ProviderError(f"OpenCode turn took longer than {self.turn_timeout_s:.0f} s")
                await asyncio.sleep(self.poll_interval_s)
        finally:
            if sid:
                await _cleanup(base, headers, sid, interrupt=not finished)


def _default_model(url: str, password: str | None) -> tuple[str, str] | None:
    if not url:
        return None
    try:
        with httpx.Client(timeout=httpx.Timeout(2.0, connect=1.0), trust_env=False) as client:
            resp = client.get(f"{url}/api/model/default", headers=_headers(password))
            if resp.status_code != 200:
                return None
            data = (resp.json() or {}).get("data") or {}
            provider_id = str(data.get("providerID") or "opencode")
            model_id = str(data.get("modelID") or data.get("id") or "")
            return (provider_id, model_id) if model_id else None
    except Exception:
        return None


def probe(config: Any = None) -> tuple[str, bool]:
    """(status line, usable) for `altdrive doctor`: checks the local service truthfully."""
    try:
        url, password = discover(config)
    except ValueError as exc:
        return f"misconfigured: {exc}", False
    if not url:
        return "not running (start OpenCode, or run `opencode serve`)", False
    try:
        with httpx.Client(timeout=httpx.Timeout(2.0, connect=1.0), trust_env=False) as client:
            resp = client.get(f"{url}/api/model", headers=_headers(password))
    except Exception as exc:
        return f"not reachable at {url} ({type(exc).__name__})", False
    if resp.status_code != 200:
        return f"HTTP {resp.status_code} ({url})", False
    try:
        data = (resp.json() or {}).get("data")
    except ValueError:
        return f"unexpected response ({url})", False
    if not isinstance(data, list) or not data:
        return f"no models ({url})", False
    return f"reachable at {url} ({len(data)} models)", True


def create(model: str, config: Any) -> OpenCodeProvider:
    try:
        url, password = discover(config)
    except ValueError as exc:
        raise ProviderError(f"OpenCode: {exc}") from None
    model = (model or "").strip()
    resolved = None if model else _default_model(url, password)
    provider = OpenCodeProvider(model, config, base_url=url, password=password)
    if resolved:
        provider._set_model(*resolved)
    return provider
