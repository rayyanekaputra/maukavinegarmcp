# maukavinegarmcp

> *mauka* — "I want" in the Makassar dialect. Part of the mauka installer series.

Connect Roblox Studio's built-in MCP server to your AI clients (Claude Code,
Codex, Gemini CLI, Antigravity, Cursor, Zed, …) on Linux, where Studio runs
through [Vinegar](https://vinegarhq.org).

## How it works

Studio hosts the MCP server itself. `StudioMCP.exe` (shipped with Studio) is a
small bridge: it speaks MCP over stdio to your client and talks to Studio over a
local WebSocket. On Windows, Studio wires this up via `mcp.bat`; here,
`maukavinegarmcp serve` runs the bridge with **Vinegar's own bundled wine**
(never system wine), inside the Vinegar flatpak when that's how it's installed,
and sits in between as a pass-through proxy that records usage stats.

```
AI client ──stdio──▶ maukavinegarmcp serve ──stdio──▶ StudioMCP.exe (wine) ──ws──▶ Roblox Studio
```

Stopping the client or the proxy stops only the bridge. Studio and its server
keep running.

## Requirements

- [uv](https://docs.astral.sh/uv/)
- Vinegar (flatpak, native package, AppImage, or a custom path)
- In Studio: **Assistant Settings › MCP Servers › Enable Studio as MCP server**

No virtualenv to activate; uv handles it.

## Usage

```sh
uv run maukavinegarmcp            # status + menu
uv run maukavinegarmcp status     # Vinegar / Sober installs, Studio, bridge
uv run maukavinegarmcp clients    # detected MCP clients, registered or not
uv run maukavinegarmcp connect    # register with a client (pick one, choose method)
uv run maukavinegarmcp stats      # sessions, time used, tool calls, errors
uv run maukavinegarmcp stats --since 7d --json
uv run maukavinegarmcp locate vinegar ~/somewhere/vinegar   # custom install
uv run maukavinegarmcp uninstall  # remove registrations, settings, stats, uv tool
```

Or install once and drop the `uv run`:

```sh
uv tool install .
maukavinegarmcp status
```

`connect` registers the server as `roblox-studio`. It shows the exact change
first and backs up any config file it edits (`*.bak`). Choose "print" to get a
snippet and add it yourself.

## Detection

| | Flatpak | Native (pacman/dpkg/rpm) | AppImage | Custom |
|---|---|---|---|---|
| Vinegar | ✓ | ✓ | ✓ | `locate vinegar <dir>` |
| Sober | ✓ | ✓ | ✓ | `locate sober <dir>` |

Sober runs the Roblox player, not Studio, so it's shown for completeness only;
the MCP server needs Vinegar.

## Files

- Config: `~/.config/maukavinegarmcp/config.toml`
- Stats: `~/.local/state/maukavinegarmcp/stats.db` (SQLite)

Nothing is ever written inside the wine prefix or Vinegar's data dir.
