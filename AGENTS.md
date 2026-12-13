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
client ──stdio──▶ maukavinegarmcp serve ──stdio──▶ StudioMCP.exe (vinegar's wine)
                                                        │ first one becomes the host:
studio ──ws://localhost:13469/studio──▶ host (StudioMCP.exe) ◀──ws── other StudioMCP.exe bridges
```

- **studio is a client, not the server** (found 2026-12-13, from studio's log and the exe's strings). `StudioMCP.exe` (shipped in every studio version folder) has two roles: each copy first tries to join a host on `127.0.0.1:13469` (`ws_client`); if that's refused it binds the port and becomes the host itself (`ws_server/host.rs`: "bound port, starting ws host server", "studios: / proxies: / tools cached:"). studio connects to `ws://localhost:13469/studio` every ~3 s. studio never opens a listening port.
- the host checks an auth token, `appdata/Roblox/StudioMCP/auth.token` (next to it: `tools-cache.json`). the port may be overridable with `MCP_PROXY_HTTP_PORT` (untested).
- everything talks over localhost tcp, so a separate `flatpak run` sandbox works; no `flatpak enter` needed.
- vinegar's roblox data lives in `<data>/appdata/Roblox/` (logs in `logs/*Studio*_last.log`, plus `mcp.bat`), not in the prefix's `AppData/Local/Roblox`.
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
logs/           redacted freeze logs + draft upstream comment (vinegar#1013)
```

## working rules

- **don't implement anything until the user explicitly says go.** plan first, wait for go.
- explain python, textual and wine/flatpak ideas briefly as they come up, like a mentor.
- keep changes small; ask before large refactors.
- for every change, say how to test it by hand.
- before saying something works, run it: unit tests, plus the real tui (pilot) and the real bridge.
- commit each change with a clear message.

## known gotchas

- **a running bridge can freeze studio.** with studio open, starting one bridge (or pressing studio's mcp button while one runs) left studio's main thread hung and vinegar frozen; force quit needed. see "the freeze" below. don't run `serve` against an open studio you care about.
- `ws_client … connection refused` from `StudioMCP.exe` means no host was on 13469 *yet*; that copy then becomes the host. `timed out waiting for tools to become available` (~10 s) plus `tools/list` = `[]` means no studio finished connecting to the host.
- `RUST_LOG` does nothing for `StudioMCP.exe`; it only prints warnings.
- `bridges` matches any process whose command line mentions `StudioMCP.exe`, including your own shell (shows as an "orphan"). it should look at argv[0] only, like studio detection.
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
- installed with `uv tool install .` (`~/.local/bin/maukavinegarmcp`; after code changes: `uv tool install . --reinstall`). claude code is registered in user scope as `maukavinegarmcp serve` via our own `connect`; `disconnect` tested.
- the repo drive is ntfs, automounted at `/mnt/Megatown`: git has `core.fileMode false` (ntfs has no unix modes), and a `.venv` copied from elsewhere breaks (symlinks).

## the freeze (open, 2026-12-13)

### history
1. 2026-12-12: claude code + claude desktop registered, two studios open, up to 5 bridges. `list_roblox_studios` answered once (~2.5 s, `tools-cache.json` written 00:42 local); later calls hung; studio froze.
2. 2026-12-13, one studio, toggle on, claude desktop closed, no other bridge:
   - studio log, no bridge: `ws://localhost:13469/studio` → `ConnectFail` every ~3 s. harmless.
   - probe 1 (`serve`, `initialize` + `tools/list`, ~27 s): bridge got `connection refused`, became host. studio's next attempt (`ws: 22`) connected over tcp, then **got no upgrade reply for ~25 s**; when the probe exited: `recv failure: connection reset by peer`, studio carried on. `tools/list` = `[]`.
   - probe 2 (same, direct `flatpak run`): same pattern, then `StudioHangMonitor: hang in progress … MainThreadHangs` at 06:36:37 (around when the probe was killed). studio log stopped; vinegar frozen; force quit.
   - user: pressing studio's mcp button (bottom right) while a bridge runs freezes studio every time.
   - earlier sessions' logs (2026-12-12) show the same `connection reset by peer` after hanging upgrades.

### diagnosis (to validate)
studio connects to the host on 13469, the host accepts tcp but **never answers the websocket upgrade**, and studio waits for it on (or blocking) its main thread → freeze. one bridge + one studio is enough; several bridges / two studios are not required.

why the host doesn't answer, candidates:
- **a. auth**: the request lacks or carries a token the host doesn't accept (token file, rotation, `[AUTH]` checks) and the host stalls instead of rejecting.
- **b. wine**: the host's async socket i/o (tokio / iocp) doesn't complete the reply under wine.
- **c. busy host**: the host is still starting (fast flags / telemetry fetch, "fast flags did not load in time") and doesn't serve yet.
- **d. route/protocol**: studio's request (path `/studio`, headers, version) doesn't match what this host expects.

### upstream
[vinegarhq/vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013) (opened 2026-12-12, open, "backlog"): same versions (vinegar 1.9.4 flatpak, kombucha 20261129140919, studio version-1c723b482cbb4ba4), same launch (`flatpak run --command=…/kombucha/bin/wine` + `WINEPREFIX`), client google antigravity. same symptoms: `initialize` ok, 0 tools, refreshing the server with studio open freezes vinegar. studio's status bar there: "mcp is enabled and accepting connections. no clients connected." reporter suspects a second flatpak sandbox on the same prefix (our candidate e). maintainer sewnie couldn't reproduce ("had working mcp"), asked about resource usage. no root cause yet. our findings posted 2026-12-13: https://github.com/vinegarhq/vinegar/issues/1013#issuecomment-7668850983 (text in `logs/issue.md`). watch it for a maintainer reply.

### validation results (2026-12-13, studio closed)
- **phase 1 ✓** one bridge gets `connection refused`, becomes host, binds `127.0.0.1:13469` in ~1 s. `auth.token` is not rewritten.
- **phase 2 ✓ host answers instantly**: `GET /` and ws `/studio` without a token → `401` (logged as `[AUTH] rejected … reason=no_auth_header`); ws `/studio` with `Authorization: Bearer <auth.token>` → `101`, then the host at once sends studio a json-rpc `initialize` frame. two `/studio` connections at once both get `101`. → **b (wine) and c (busy host) ruled out** as general causes.
- **phase 3 ✓** a second bridge joins the host and gets the full tool list (from the host's cache) in <1 s.
- the earlier probes with studio open logged **no `[AUTH]` line**: studio's hanging request never got as far as the host's http layer, or it passed auth and hung after the `101`.
- one wineserver for both studio's and the bridge's sandboxes (seen with studio closed; not yet checked with studio open).

remaining candidates: **a** (studio sends something odd, or no token, and it never gets parsed), **d** (studio's curl mishandles the `101` arriving together with the host's first frame, and waits forever), **e** (something between the studio and bridge sandboxes, e.g. two wineservers on one prefix).

next: phase 4a, a python stand-in host on 13469 (no StudioMCP.exe) that logs exactly what studio sends and replies `401` → safe, no `101`, no freeze expected. then 4b: the stand-in replies `101` only, then `101` + a frame, to find which reply makes studio hang.

### phase 4a result (2026-12-13, studio open, python stand-in on 13469 answering 401)
- studio's request, every 3 s, identical: `GET /studio HTTP/1.1`, `Cache-Control: no-cache`, `Connection: Upgrade`, `User-Agent: RobloxStudio/WinInet RobloxApp/0.750.0.7502041 (GlobalDist; RobloxDirectDownload)`, `Authorization: Bearer <token>` (**matches `auth.token`**), `traceparent`, `Host: localhost:13469`, `Upgrade: websocket`, `Sec-WebSocket-Key`, `Sec-WebSocket-Version: 13`. 438 bytes, arrives instantly.
- on `401` studio closes and retries 3 s later: no hang.
- → **a ruled out**: the request is valid and passes the real host's auth (which only logs rejections, hence the silence). the real host answers it with `101` + an immediate `initialize` frame, and studio's "`Failed ws recv upgrade`" says studio never completed reading that reply. **d (studio's wininet websocket under wine mishandles the `101` / first frame) is the lead.**
- wineservers: studio's wineserver lives in its flatpak's private mount ns (its `/tmp/.wine-1000` isn't visible outside), so each bridge `flatpak run` starts a **second wineserver on the same prefix**. bridge↔bridge across sandboxes works, so e is unlikely to cause the hang, but it's still a prefix risk.
- when the host's sandbox shut down (studio closed), its wineserver printed `server/process.c:723: process_destroy: Assertion 'list_empty( &process->asyncs )' failed`: pending async i/o at exit. possibly related to d (wine async socket handling).
- redacted log excerpts and a draft comment for vinegar#1013 are in `logs/` (see `logs/README.md`).
- studio open, `nc` on 13469 answering plain text: studio reaches it, logs `Connection closed during ws upgrade`, retries 3 s later, no hang (`logs/8`). a failed attempt never hangs studio; only the real host's `101` does.
- next, 4b (can freeze studio): stand-in replies `101` alone, then `101` + frame in one write, then `101` and the frame 1 s later.

### validation plan
see "validation plan" in the conversation of 2026-12-13, mirrored here:
- phase 0, safety: studio closed for phases 1–3. phase 4 only with nothing unsaved, a 10 s kill switch, one bridge.
- phase 1, host alone (studio closed): start one bridge; `ss -ltnp` shows 13469 owned by wine; note how long until it binds; check `auth.token` mtime before/after (rotation?).
- phase 2, knock from linux: python stdlib raw socket to `127.0.0.1:13469`, 5 s timeout each: (1) plain `GET /` → any http reply? (2) ws upgrade on `/studio` without a token, (3) with `Authorization: Bearer <auth.token>` (token never printed), (4) the same after waiting 30–60 s after start. reply = 101 / 401 / hang tells a vs b vs c.
- phase 3, second proxy: start a second bridge while the first hosts. if it logs "connected to ws host" fast, the host's server loop works under wine (rules out a general b) and the hang is specific to studio's request (a or d).
- phase 4, studio (only if phase 2 got a reply): one studio, one bridge, watch studio's log live; kill the bridge after 10 s without a `/studio` upgrade success. optionally `WINEDEBUG=+winsock` on the host (stderr only) to see whether the reply is ever sent.

## open items

open, in order:
1. **the freeze** above: run the validation plan. no working `tools/list` with studio open yet, and no `tools/call` in stats.
2. clear the three test sessions (`proxytest`, `killtest` ×2) from `~/.local/state/maukavinegarmcp/stats.db`; ask first.
3. `connect` bugs (found 2026-12-13): claude code `connect` fails when `roblox-studio` already exists (should remove first, or say so); the `apply (y/n, default y)` prompt does nothing on empty stdin, silently.
4. `bridges`: match argv[0] only (it lists the caller's shell as an orphan).
5. warn in the tui / `serve` while studio is open, until the freeze is fixed.
6. test uninstall's `claude mcp remove` path (connect / disconnect now tested for real).

## backlog

- detect whether studio's mcp is on (studio is a client: watch its log for `13469` attempts, or whether anything connects to the host)
- per-client scope display for claude code (`claude mcp get` output)
- cline / vs code insiders / vscodium config paths
- other distros' vinegar packages (only flatpak tested)
