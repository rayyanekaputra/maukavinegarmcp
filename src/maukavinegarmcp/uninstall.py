"""undo everything maukavinegarmcp set up. never touches vinegar, studio or the wine prefix."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import bridges, clients, config

KEPT = "kept: vinegar, sober, studio, the wine prefix, config backups (*.bak) and the source folder."


@dataclass
class Plan:
    registered: list[clients.Client] = field(default_factory=list)
    dirs: list[Path] = field(default_factory=list)
    tool: bool = False

    @property
    def empty(self) -> bool:
        return not (self.registered or self.dirs or self.tool)

    def lines(self) -> list[tuple[str, str]]:
        rows = [("client", f"{clients.SERVER_NAME} from {c.name.lower()}") for c in self.registered]
        for d in self.dirs:
            rows.append(("folder", f"{tilde(d)}  ({'stats' if d == config.STATE_DIR else 'settings'})"))
        if self.tool:
            rows.append(("uv tool", "maukavinegarmcp and its ~/.local/bin link"))
        return rows


def tilde(path: Path) -> str:
    """/home/you/x → ~/x, so the ui doesn't show the username."""
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def uv_tool_installed() -> bool:
    uv = shutil.which("uv")
    if not uv:
        return False
    r = subprocess.run([uv, "tool", "list"], capture_output=True, text=True)
    return any(line.split()[:1] == ["maukavinegarmcp"] for line in r.stdout.splitlines())


def plan(keep_stats: bool = False) -> Plan:
    registered = [c for c, inst, reg in clients.detect() if inst and reg]
    dirs = [d for d in (config.CONFIG_DIR, config.STATE_DIR) if d.exists()]
    if keep_stats:
        dirs = [d for d in dirs if d != config.STATE_DIR]
    return Plan(registered, dirs, uv_tool_installed())


def run(p: Plan) -> list[tuple[bool, str]]:
    """apply the plan; returns (ok, message) per step. the uv tool goes last:
    a running process keeps working after its files are gone."""
    done: list[tuple[bool, str]] = []
    for c in p.registered:
        try:
            done.append((True, f"{c.name.lower()}: {clients.plan_unregister(c).apply()}"))
        except (ValueError, RuntimeError) as e:
            done.append((False, f"{c.name.lower()}: {e}"))
    stopped, left = bridges.stop_orphans()
    if stopped:
        done.append((not left, f"stopped {len(stopped)} orphaned bridge(s)" + (f", still running: {left}" if left else "")))
    for d in p.dirs:
        shutil.rmtree(d, ignore_errors=True)
        done.append((True, f"removed {tilde(d)}"))
    if p.tool:
        r = subprocess.run(["uv", "tool", "uninstall", "maukavinegarmcp"], capture_output=True, text=True)
        done.append((r.returncode == 0, "uv tool uninstalled" if r.returncode == 0
                     else f"uv tool uninstall: {(r.stderr or r.stdout).strip()}"))
    return done
