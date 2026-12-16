"""`wait` pauses the brain's dispatch, not the client.

The Windows/Linux clients acknowledge a `wait` line as a no-op, so sending it
over the wire fired every command in a plan at once. A client-connected
session now sleeps here, holding the next line and the next planner turn
until the pause is over, like the in-process executor does.
"""

from __future__ import annotations

import asyncio
import time

from altdrive.clock import SessionClock
from altdrive.commands import parse_line
from altdrive.server.dispatch import WireSink
from altdrive.types import Frame

FRAME = Frame(b"jpg", 100, 50, 0.0)


class _Session:
    mode = "drive"
    local = False

    def __init__(self, mode="drive"):
        self.mode = mode
        self.clock = SessionClock()
        self.requests = []

    def scripted_ok(self, mode):
        return True

    async def request(self, *args, **kwargs):
        self.requests.append((args, kwargs))
        raise AssertionError("a wait line must not be sent to the client")

    async def emit(self, *args, **kwargs):
        pass


def _sink(mode="drive", scripted=False):
    sink = WireSink.__new__(WireSink)
    sink.s = _Session(mode)
    sink.scripted = scripted
    sink.clipboard_said = False
    return sink


def test_wait_sleeps_in_brain_and_never_reaches_client():
    sink = _sink()
    cmd = parse_line("wait 60", width=100, height=50)
    t0 = time.perf_counter()
    res = asyncio.run(sink.execute(cmd, FRAME))
    elapsed = time.perf_counter() - t0
    assert res.error is None and res.posted_t is not None
    assert elapsed >= 0.05
    assert sink.s.requests == []


def test_wait_is_allowed_in_guide_and_dry_run():
    for mode in ("guide", "dry-run"):
        sink = _sink(mode)
        res = asyncio.run(sink.execute(parse_line("wait 1", width=100, height=50), FRAME))
        assert res.error is None and sink.s.requests == []


def test_scripted_planner_outside_dry_run_still_refused_before_waiting():
    sink = _sink("drive", scripted=True)

    sink.s.scripted_ok = lambda mode: False
    t0 = time.perf_counter()
    res = asyncio.run(sink.execute(parse_line("wait 500", width=100, height=50), FRAME))
    assert res.error == "dry_run_only"
    assert time.perf_counter() - t0 < 0.2
