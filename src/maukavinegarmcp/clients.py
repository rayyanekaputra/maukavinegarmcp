"""detect mcp clients and register the roblox-studio server with them."""

from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

HOME = Path.home()
CFG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
SERVER_NAME = "roblox-studio"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def serve_command() -> list[str]:
    """How a client should launch us.

    Prefer an installed `maukavinegarmcp` (uv tool install); otherwise run
    straight from this checkout with `uv run`, so no venv needs activating.
    """
    venv = str(PROJECT_ROOT / ".venv")
    exe = shutil.which("maukavinegarmcp")
    if exe and not exe.startswith(venv):
        return [exe, "serve"]
    uv = shutil.which("uv") or "uv"
    return [uv, "run", "--quiet", "--project", str(PROJECT_ROOT), "maukavinegarmcp", "serve"]


@dataclass
class Client:
    key: str
    name: str
    bins: tuple[str, ...]
    marker_paths: tuple[Path, ...]  # any of these existing => installed
    config: Path | None  # file we write to (JSON unless fmt says otherwise)
    fmt: str  # "claude-cli" | "mcpServers" | "vscode" | "zed" | "codex-toml"

    def installed(self) -> bool:
        return any(shutil.which(b) for b in self.bins) or any(p.exists() for p in self.marker_paths)

    def registered(self) -> bool | None:
        """True/False, or None when we can't tell."""
        if self.fmt == "claude-cli":
            if not shutil.which("claude"):
                return None
            try:
                r = subprocess.run(["claude", "mcp", "get", SERVER_NAME], capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                return None
            return r.returncode == 0
        if not self.config or not self.config.exists():
            return False
        text = self.config.read_text(errors="replace")
        if self.fmt == "codex-toml":
            return f"[mcp_servers.{SERVER_NAME}]" in text or f'[mcp_servers."{SERVER_NAME}"]' in text
        data = _load_json(text)
        if data is None:
            return SERVER_NAME in text or None
        section = {"mcpServers": "mcpServers", "vscode": "servers", "zed": "context_servers"}[self.fmt]
        return SERVER_NAME in (data.get(section) or {})


CLIENTS = [
    Client("claude-code", "Claude Code", ("claude",), (HOME / ".claude.json",), None, "claude-cli"),
    Client("claude-desktop", "Claude Desktop", ("claude-desktop",), (CFG / "Claude",),
           CFG / "Claude/claude_desktop_config.json", "mcpServers"),
    Client("codex", "Codex CLI", ("codex",), (HOME / ".codex",), HOME / ".codex/config.toml", "codex-toml"),
    Client("gemini", "Gemini CLI", ("gemini",), (HOME / ".gemini/settings.json",), HOME / ".gemini/settings.json", "mcpServers"),
    Client("antigravity", "Antigravity", ("antigravity",), (HOME / ".gemini/antigravity",),
           HOME / ".gemini/antigravity/mcp_config.json", "mcpServers"),
    Client("cursor", "Cursor", ("cursor",), (HOME / ".cursor",), HOME / ".cursor/mcp.json", "mcpServers"),
    Client("windsurf", "Windsurf", ("windsurf",), (HOME / ".codeium/windsurf",),
           HOME / ".codeium/windsurf/mcp_config.json", "mcpServers"),
    Client("vscode", "VS Code (Copilot)", ("code",), (CFG / "Code/User",), CFG / "Code/User/mcp.json", "vscode"),
    Client("cline", "Cline (VS Code)", (), (CFG / "Code/User/globalStorage/saoudrizwan.claude-dev",),
           CFG / "Code/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json", "mcpServers"),
    Client("zed", "Zed", ("zed", "zeditor"), (CFG / "zed",), CFG / "zed/settings.json", "zed"),
]


def by_key(key: str) -> Client:
    for c in CLIENTS:
        if c.key == key:
            return c
    raise SystemExit(f"unknown client {key!r}; choose from: {', '.join(c.key for c in CLIENTS)}")


def _load_json(text: str) -> dict | None:
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return None  # JSONC (comments/trailing commas) or broken: don't touch it
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------- entries

def entry_for(client: Client, cmd: list[str]) -> dict:
    command, args = cmd[0], cmd[1:]
    if client.fmt == "vscode":
        return {"type": "stdio", "command": command, "args": args}
    if client.fmt == "zed":
        return {"source": "custom", "command": command, "args": args, "env": {}}
    return {"command": command, "args": args}


def snippet(client: Client, cmd: list[str]) -> str:
    if client.fmt == "claude-cli":
        return " ".join(["claude", "mcp", "add", "--scope", "user", SERVER_NAME, "--", *cmd])
    if client.fmt == "codex-toml":
        return _codex_block(cmd)
    section = {"mcpServers": "mcpServers", "vscode": "servers", "zed": "context_servers"}[client.fmt]
    return json.dumps({section: {SERVER_NAME: entry_for(client, cmd)}}, indent=2)


def _codex_block(cmd: list[str]) -> str:
    return f'[mcp_servers.{SERVER_NAME}]\ncommand = {json.dumps(cmd[0])}\nargs = {json.dumps(cmd[1:])}\n'


# ---------------------------------------------------------------- writing

@dataclass
class Plan:
    """A pending config change: show the diff, then apply()."""
    client: Client
    path: Path | None
    old: str
    new: str
    shell: list[str] | None = None  # for claude-cli

    def diff(self) -> str:
        if self.shell:
            return "$ " + " ".join(self.shell)
        return "".join(difflib.unified_diff(
            self.old.splitlines(True), self.new.splitlines(True),
            fromfile=str(self.path), tofile=f"{self.path} (new)",
        ))

    def apply(self) -> str:
        if self.shell:
            r = subprocess.run(self.shell, capture_output=True, text=True)
            if r.returncode != 0 and self.shell[:3] == ["claude", "mcp", "remove"]:
                # Registered in more than one scope: remove from each.
                done = [s for s in ("local", "project", "user")
                        if subprocess.run([*self.shell, "--scope", s], capture_output=True).returncode == 0]
                if done:
                    return f"removed from scope(s): {', '.join(done)}"
            if r.returncode != 0:
                raise RuntimeError((r.stderr or r.stdout).strip())
            return (r.stdout or "done").strip()
        assert self.path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        if self.path.exists():
            stamp = time.strftime("%Y%m%d-%H%M%S")
            backup = self.path.with_name(f"{self.path.name}.{stamp}.bak")
            n = 1
            while backup.exists():  # never overwrite an earlier backup (two edits in one second)
                n += 1
                backup = self.path.with_name(f"{self.path.name}.{stamp}-{n}.bak")
            shutil.copy2(self.path, backup)
        self.path.write_text(self.new)
        return f"wrote {self.path}" + (f" (backup: {backup.name})" if backup else "")


def plan_register(client: Client, cmd: list[str], scope: str = "user") -> Plan:
    """Raise ValueError when the config can't be edited safely (caller shows a snippet)."""
    if client.fmt == "claude-cli":
        return Plan(client, None, "", "", shell=["claude", "mcp", "add", "--scope", scope, SERVER_NAME, "--", *cmd])

    assert client.config
    old = client.config.read_text() if client.config.exists() else ""

    if client.fmt == "codex-toml":
        if SERVER_NAME in old:
            raise ValueError(f"{client.config} already mentions {SERVER_NAME}; edit it by hand")
        sep = "" if not old or old.endswith("\n\n") else ("\n" if old.endswith("\n") else "\n\n")
        return Plan(client, client.config, old, old + sep + _codex_block(cmd))

    data = _load_json(old)
    if data is None:
        raise ValueError(f"{client.config} isn't plain JSON (comments?), so it won't be edited automatically")
    section = {"mcpServers": "mcpServers", "vscode": "servers", "zed": "context_servers"}[client.fmt]
    data.setdefault(section, {})[SERVER_NAME] = entry_for(client, cmd)
    return Plan(client, client.config, old, json.dumps(data, indent=2) + "\n")


def _remove_codex_block(text: str) -> str:
    """Drop the [mcp_servers.roblox-studio] table (and its sub-tables) from codex TOML."""
    heads = {f"[mcp_servers.{SERVER_NAME}]", f'[mcp_servers."{SERVER_NAME}"]'}
    subs = (f"[mcp_servers.{SERVER_NAME}.", f'[mcp_servers."{SERVER_NAME}".')
    out, skipping = [], False
    for line in text.splitlines(True):
        s = line.strip()
        if s.startswith("["):
            skipping = s in heads or s.startswith(subs)
        if not skipping:
            out.append(line)
    return "".join(out).rstrip("\n") + "\n" if out else ""


def plan_unregister(client: Client) -> Plan:
    """Undo plan_register. Raise ValueError when it can't be done safely."""
    if client.fmt == "claude-cli":
        # Without --scope, claude picks the one scope it's in; we retry per scope on ambiguity.
        return Plan(client, None, "", "", shell=["claude", "mcp", "remove", SERVER_NAME])

    assert client.config
    old = client.config.read_text() if client.config.exists() else ""
    if client.fmt == "codex-toml":
        return Plan(client, client.config, old, _remove_codex_block(old))

    data = _load_json(old)
    if data is None:
        raise ValueError(f"{client.config} isn't plain JSON (comments?); remove '{SERVER_NAME}' by hand")
    section = {"mcpServers": "mcpServers", "vscode": "servers", "zed": "context_servers"}[client.fmt]
    (data.get(section) or {}).pop(SERVER_NAME, None)
    return Plan(client, client.config, old, json.dumps(data, indent=2) + "\n")


def detect() -> list[tuple[Client, bool, bool | None]]:
    return [(c, c.installed(), c.registered() if c.installed() else None) for c in CLIENTS]

