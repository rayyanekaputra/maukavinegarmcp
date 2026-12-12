"""find and stop StudioMCP.exe bridges.

a bridge is any process whose command line mentions StudioMCP.exe: the
exe itself (as wine shows it) and the bwrap sandbox around it. a bridge
is "owned" while a `maukavinegarmcp serve` is one of its ancestors, and
an "orphan" once that serve is gone (it was reparented to init or a
subreaper). only orphans are safe to stop: an owned bridge is in use.

linux only: everything here reads /proc.
"""

from __future__ import annotations

import os
import signal
import time
from dataclasses import dataclass
from pathlib import Path

PROC = Path("/proc")
MARK = "StudioMCP.exe"


@dataclass
class Proc:
    pid: int
    ppid: int
    start: float  # seconds since boot
    cmd: str


@dataclass
class Bridge:
    pid: int
    cmd: str
    age: float  # seconds
    owner: int | None  # pid of the serve that owns it, None for an orphan

    @property
    def orphan(self) -> bool:
        return self.owner is None


def _read(pid: int) -> Proc | None:
    try:
        raw = (PROC / str(pid) / "cmdline").read_bytes()
        stat = (PROC / str(pid) / "stat").read_text()
    except OSError:
        return None
    # comm (field 2) may hold spaces and parens: split after the last ')'
    rest = stat[stat.rindex(")") + 2:].split()
    ticks = os.sysconf("SC_CLK_TCK")
    return Proc(pid, int(rest[1]), int(rest[19]) / ticks, raw.replace(b"\0", b" ").decode(errors="replace").strip())


def snapshot() -> dict[int, Proc]:
    out = {}
    for d in PROC.iterdir():
        if d.name.isdigit() and (p := _read(int(d.name))):
            out[p.pid] = p
    return out


def _is_serve(cmd: str) -> bool:
    return "maukavinegarmcp" in cmd and " serve" in cmd


def _uptime() -> float:
    try:
        return float((PROC / "uptime").read_text().split()[0])
    except OSError:
        return 0.0


def find(procs: dict[int, Proc] | None = None) -> list[Bridge]:
    procs = procs if procs is not None else snapshot()
    up = _uptime()
    me = os.getpid()
    out = []
    for p in procs.values():
        if MARK not in p.cmd or p.pid == me or _is_serve(p.cmd):
            continue
        owner, cur, seen = None, p.ppid, set()
        while cur > 1 and cur in procs and cur not in seen:
            seen.add(cur)
            if _is_serve(procs[cur].cmd):
                owner = cur
                break
            cur = procs[cur].ppid
        out.append(Bridge(p.pid, p.cmd, max(0.0, up - p.start), owner))
    return sorted(out, key=lambda b: b.pid)


def descendants(pid: int, procs: dict[int, Proc] | None = None) -> list[int]:
    procs = procs if procs is not None else snapshot()
    kids: dict[int, list[int]] = {}
    for p in procs.values():
        kids.setdefault(p.ppid, []).append(p.pid)
    out, todo = [], [pid]
    while todo:
        for k in kids.get(todo.pop(), []):
            out.append(k)
            todo.append(k)
    return out


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie still answers signal 0
    try:
        return (PROC / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def stop(pids: list[int], timeout: float = 5.0) -> list[int]:
    """sigterm, wait, then sigkill. returns the pids still alive."""
    def send(sig, ps):
        for pid in ps:
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, PermissionError):
                pass

    send(signal.SIGTERM, pids)
    end = time.monotonic() + timeout
    while time.monotonic() < end and any(alive(p) for p in pids):
        time.sleep(0.1)
    left = [p for p in pids if alive(p)]
    if left:
        send(signal.SIGKILL, left)
        time.sleep(0.3)
    return [p for p in pids if alive(p)]


def stop_all(timeout: float = 5.0) -> tuple[list[Bridge], list[int]]:
    """stop every bridge. an owned one is stopped through its serve too, so
    the client sees the server go away instead of a dead pipe."""
    procs = snapshot()
    found = find(procs)
    roots = {b.owner or b.pid for b in found}
    pids = sorted({p for r in roots for p in [r, *descendants(r, procs)]})
    return found, stop(pids, timeout) if pids else []


def stop_orphans(timeout: float = 5.0) -> tuple[list[Bridge], list[int]]:
    """stop every orphaned bridge (and anything under it). returns (stopped, still alive)."""
    procs = snapshot()
    orphans = [b for b in find(procs) if b.orphan]
    pids = sorted({p for b in orphans for p in [b.pid, *descendants(b.pid, procs)]})
    return orphans, stop(pids, timeout) if pids else []
