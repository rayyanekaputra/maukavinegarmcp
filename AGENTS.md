# maukavinegarmcp

**mauka**: makassar-bahasa dialect for "i want". part of the mauka installer series. i want roblox studio's mcp on linux.

> this project is **python + textual**, same as `../logski` and `../sembunyika`. the tui should look and feel like them.

## what it is

roblox studio has a built-in mcp server. on windows, studio wires clients to it through `%LOCALAPPDATA%\Roblox\mcp.bat`. on linux, studio runs through [vinegar](https://vinegarhq.org) (wine), so nothing is wired up. maukavinegarmcp:

1. **detects** vinegar and sober: flatpak (user/system), native package (pacman, dpkg, rpm), appimage, or a custom path the user points at
2. shows the **status**: studio version, vinegar's wine build (kombucha), the prefix, `StudioMCP.exe`, studio running
3. **detects mcp clients**: claude code, claude desktop, codex, gemini cli, antigravity, cursor, windsurf, vs code, cline, zed
4. **connects** one: write its config (diff first, backup always) or show a snippet to paste
5. runs the **bridge** while a client uses it (`serve`): a stdio proxy around `StudioMCP.exe`
6. shows **stats**: sessions, time used, tool calls, errors, live sessions

## how the bridge works

```
client ──stdio──▶ maukavinegarmcp serve ──stdio──▶ StudioMCP.exe (vinegar's wine) ──websocket──▶ studio
```

- studio is the server. `StudioMCP.exe` (shipped in every studio version folder) is only a bridge, and it reaches studio over a **localhost websocket** (verified: `ws_client … connection refused (os error 10061)` when studio is closed). so a separate `flatpak run` sandbox works; no `flatpak enter` needed.
- flatpak: `flatpak run --command=<data>/kombucha/bin/wine --env=WINEPREFIX=<data>/prefixes/studio --env=WINEDEBUG=-all org.vinegarhq.Vinegar <exe> --stdio`. the data dir is mounted at the same path inside the sandbox.
- `serve` passes bytes through untouched and only peeks at each json-rpc line for stats.
- stopping a client (stdin eof) or the proxy (sigterm/sigint/sighup) stops **only the bridge**. studio keeps running.
- `flatpak run --die-with-parent` takes the sandbox down even when `serve` is `kill -9`ed. on a normal stop `serve` kills the whole process tree (bwrap + wine), not just `flatpak run`: stopping only that left `StudioMCP.exe` running with studio open.
- `serve` leaves with `os._exit`: the stdin pump thread is still blocked in readline.
- without studio open: `initialize` works, `tools/list` is empty after ~15 s.

## rules

- **only vinegar's bundled wine** (`kombucha`), never system wine: another wine version can upgrade or break the studio prefix.
- **never write** inside the wine prefix or vinegar's data dir. read only.
- **stdout belongs to the mcp stream** in `serve`. everything else goes to stderr.
- client configs: show the diff, back up (`*.bak`, never overwriting an older backup), and leave jsonc (comments) alone: show a snippet instead.
- the newest `versions/version-*/StudioMCP.exe` is picked by **mtime**; the folder names are hashes.

## stack

- python 3.12+, managed with **uv**
- **textual** for the interface (the only runtime dependency). ask before adding anything else.
- tests: stdlib `unittest`, no pytest. the tests point config and stats at a temp folder (`tests/_env.py`).
- no nuitka build: `uv tool install .` puts it on `PATH`.

## commands

```
uv run maukavinegarmcp                                    # tui
uv run maukavinegarmcp status|clients|stats               # plain cli
uv run maukavinegarmcp connect <client> [--method write|print] [--scope user|local|project]
uv run maukavinegarmcp disconnect <client>
uv run maukavinegarmcp serve                              # what clients run
uv run maukavinegarmcp bridges [--kill]                   # list StudioMCP.exe bridges; --kill stops them all
uv run maukavinegarmcp locate vinegar <dir>               # custom install
uv run maukavinegarmcp uninstall [--dry-run] [--keep-stats]
uv run python -m unittest discover -s . -p 'test_*.py'    # tests
```

## style rules

same as logski and sembunyika:

- all ui text, docs and comments are lowercase.
- key hints spell out the key, in **bold**: `enter`, `esc`, `tab`. never `^r`.
- emphasis comes from color and weight, not capitals: bold for titles, focus, the selected row and keys; dim for counters and secondary text; italic for hints.
- status colors: green ok / registered, red missing / errors, amber warnings, dim unknown or info.
- footers only list keys that work right now (`d disconnect` only on a registered client, `x kill bridges` only while a bridge runs, `? help` only while studio is closed, `l locate` only without vinegar).
- layout: a box filling the terminal, title bar with name, description and studio state, art on the left (`assets/art.txt`, plain, no accent color), credits under it, key hints in the bottom border. small terminals (under 80×22) hide the art.
- description: "mean `i want` in makassar-bahasa dialect." tagline under the art (wrapped at 20): "roblox studio mcp in linux just got easier." credits: "created by rayyanekaputra and opus 5.5".

## screens

### main

```
╭─ maukavinegarmcp ── mean `i want` in makassar-bahasa dialect. ── ○ studio closed ─╮
│                                                                                    │
│ <art>         ╭─ health ─────────────────────────────────────╮                     │
│               │ ✓ vinegar   1.9.4 · flatpak (system)         │                     │
│               │ ● sober     1.8.0 · flatpak (system)         │                     │
│               │ ✓ studio    version-1c723b482cbb4ba4         │                     │
│               │ ✓ kombucha  20261129140919                   │                     │
│               │ ✓ bridge    StudioMCP.exe                    │                     │
│               │ ● running   studio closed · press ? for help │                     │
│               ╰──────────────────────────────────────────────╯                     │
│               [ clients ]   sessions                                               │
│                ▸ claude code       ○ not registered                                │
│                  zed               ! config has comments                           │
│                  codex cli         ─ not installed                                 │
│ roblox studio mcp in                                                               │
│ linux just got                                                                     │
│ easier.                                                                            │
│ created by rayyanekaputra and opus 5.5                                             │
╰─ ↑↓ move  enter connect  tab sessions  r refresh  u uninstall  ? help  q quit ─────╯
```

- title shows `● studio open` (green) or `○ studio closed` (dim), plus `· n live` while clients use the bridge.
- `sessions` tab: live sessions with a breathing red dot, totals, calls per tool, recent sessions. reloads every 2 s.
- popups: connect (method + diff + `y` copy), disconnect (diff), uninstall (amber), kill bridges (`x`, amber, only while a bridge runs), studio help (`?`, amber), locate (`l`).

## layout

```
pyproject.toml          uv project (textual)
src/maukavinegarmcp/
  __main__.py   entry: no args → tui, else cli
  cli.py        status / clients / connect / disconnect / serve / stats / locate / uninstall
  app.py        textual app, main screen, keybindings
  detect.py     vinegar / sober installs, studio env, launch command, studio running
  health.py     health checks for the box and `status`
  clients.py    mcp client detection, config writers (json, vscode, zed, codex toml, claude cli)
  bridges.py    find / stop StudioMCP.exe bridges (owned vs orphan) via /proc
  proxy.py      stdio proxy around StudioMCP.exe, stats recording
  stats.py      sqlite at ~/.local/state/maukavinegarmcp/stats.db
  config.py     ~/.config/maukavinegarmcp/config.toml (custom paths, chosen install)
  uninstall.py  undo everything we set up
  assets/       art.txt
  widgets/      side, style, health box, clients list, sessions, connect screen, popups, clipboard
tests/          unittest; fake_bridge.py stands in for StudioMCP.exe
```

## working rules

- **don't implement anything until the user explicitly says go.** plan first, wait for go.
- explain python, textual and wine/flatpak ideas briefly as they come up, like a mentor.
- keep changes small; ask before large refactors.
- for every change, say how to test it by hand.
- before saying something works, run it: unit tests, plus the real tui (pilot) and the real bridge.
- commit each change with a clear message.

## known gotchas

- **asking studio for its tools freezes vinegar.** with studio open, a client's `tools/list` through the bridge (studio was reachable at least once: one `list_roblox_studios` call answered in ~2.5 s) left studio, and the whole vinegar session with it, frozen; it needed a force quit. see "the freeze" below.
- with studio open but its mcp server not listening (toggle off, studio still starting, or frozen), `StudioMCP.exe` logs `ws_client … connection refused`, then `timed out waiting for tools to become available` after ~10 s, and answers `tools/list` with `[]`. no studio / wine port shows in `ss -ltnp` then.
- `pgrep -f RobloxStudioBeta` matches your own shell. studio detection only looks at argv[0].
- killing `flatpak run` leaves the sandbox shutting down for a second or two; wait before checking for leftovers.
- a textual widget with `height: auto` measures once: reactives that change its line count need `layout=True`.
- `claude mcp get` is slow (~1–2 s): client detection runs in a worker thread.
- `local` and `project` claude scopes apply to the folder the tui was started in.
- zed's `settings.json` is jsonc: never rewrite it, show a snippet.

## status (2026-12-13)

done and committed: detection, status, clients, connect / disconnect, serve proxy, stats, uninstall, textual tui, unittest suite (25 passing), bridge cleanup (`bridges --kill`, tui `x`, tree stop, die-with-parent).

verified on this machine (vinegar 1.9.4 flatpak, sober 1.8.0 flatpak, studio version-1c723b482cbb4ba4, kombucha 20261129140919):
- the bridge answers `initialize` through `flatpak run` with studio closed; stdout is clean json
- client hangup and sigterm both stop the bridge with nothing left behind

## the freeze (open, 2026-12-13)

what happened, in order:
1. claude code (user scope, `uv run --project …`) and claude desktop were both registered. two studio instances were open.
2. `list_roblox_studios` answered once (~2.5 s). later calls hung; up to 5 `StudioMCP.exe` bridges were running at once (2 claude desktop, 1 claude code, 2 orphans left by the old cleanup bug, now fixed).
3. trying to get the tools froze studio / vinegar; force quit needed.
4. after restarting studio: the bridge gets `connection refused`, studio opens no port, `tools/list` is `[]`. the mcp toggle was not checked.

not known yet:
- whether the freeze comes from several bridges talking to studio at once, from two studios, or from a single `tools/list` under wine.
- which port studio's mcp websocket uses (`ss -ltnp` while it works would show it).

next test, one variable at a time, nothing else connected (quit claude desktop, `bridges --kill`, one studio, a place open, toggle on):
1. `ss -ltnp` shows a studio / wine port.
2. one manual `serve` probe: `initialize` + `tools/list`, with a timeout. if studio freezes, the single-bridge case is enough to freeze it.
3. only then a real client.

## open items

open, in order:
1. **the freeze** above. no working `tools/list` with studio open yet, and no `tools/call` in stats.
2. clear the three test sessions (`proxytest`, `killtest` ×2) from `~/.local/state/maukavinegarmcp/stats.db`; ask first.
3. user to decide: `uv tool install .` before registering (the repo is on an external drive, `/run/media/moke/Megatown`, so a `uv run --project` registration breaks when it isn't mounted).
4. user to pick the claude code scope (user or local), then `connect claude-code`, check `claude mcp list`, and test `disconnect` / uninstall's `claude mcp remove` path (untested so far).

## backlog

- detect whether the mcp toggle is on (needs studio's websocket port)
- per-client scope display for claude code (`claude mcp get` output)
- cline / vs code insiders / vscodium config paths
- other distros' vinegar packages (only flatpak tested)
