# maukavinegarmcp

mean `i want` in makassar-bahasa dialect. part of the mauka installer series.

connect roblox studio's built-in mcp server to your ai clients (claude code, codex, gemini cli, antigravity, cursor, zed…) on linux, where studio runs through [vinegar](https://vinegarhq.org).

## how it works

studio hosts the mcp server itself. `StudioMCP.exe`, shipped with studio, is a small bridge: it talks mcp over stdio to your client and reaches studio over a local websocket. on windows studio wires this up with `mcp.bat`. here, `maukavinegarmcp serve` runs the bridge with **vinegar's own wine** (never system wine) and passes everything through, keeping usage stats on the side.

```
client ──stdio──▶ maukavinegarmcp serve ──stdio──▶ StudioMCP.exe (wine) ──websocket──▶ roblox studio
```

closing the client stops only the bridge. studio keeps running.

## needs

- [uv](https://docs.astral.sh/uv/)
- vinegar (flatpak, native package, appimage, or a custom folder)
- in studio: **assistant settings › mcp servers › enable studio as mcp server**

## use

```sh
uv run maukavinegarmcp              # the tui
```

or install it once so it's on your `PATH` (a symlink in `~/.local/bin`):

```sh
uv tool install .
maukavinegarmcp
```

in the tui: `↑↓` pick a client, `enter` connect it (see the change first, config backed up), `d` disconnect, `tab` sessions and stats, `u` uninstall, `q` quit.

the same without the tui:

```sh
maukavinegarmcp status
maukavinegarmcp clients
maukavinegarmcp connect claude-code --scope user
maukavinegarmcp connect antigravity --method print
maukavinegarmcp disconnect claude-code
maukavinegarmcp stats --since 7d
maukavinegarmcp locate vinegar ~/somewhere/vinegar
maukavinegarmcp uninstall --dry-run
```

## detection

|         | flatpak | native (pacman, dpkg, rpm) | appimage | custom |
|---------|---------|----------------------------|----------|--------|
| vinegar | ✓       | ✓                          | ✓        | `locate vinegar <dir>` |
| sober   | ✓       | ✓                          | ✓        | `locate sober <dir>` |

sober runs the roblox player, not studio, so it's shown for the feel of it. the mcp server needs vinegar.

## files

- settings: `~/.config/maukavinegarmcp/config.toml`
- stats: `~/.local/state/maukavinegarmcp/stats.db`

nothing is ever written inside the wine prefix or vinegar's data folder.

## uninstall

`u` in the tui, or `maukavinegarmcp uninstall`: removes `roblox-studio` from every client it's registered with, the settings and stats folders, and the uv tool. vinegar, studio, the prefix and your config backups stay.

created by rayyanekaputra and opus 5.5
