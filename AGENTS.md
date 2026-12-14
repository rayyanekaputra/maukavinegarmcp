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
- **never execute vinegar or sober** to detect them: they are gui apps, and even `vinegar version` / `--version` opens a window. detection only reads files (native version: `<prefix>/share/metainfo/org.vinegarhq.Vinegar.metainfo.xml`, newest `<release>`).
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
bash docs/demo-home.sh [connected] && vhs docs/<demo>.tape  # re-record a demo, 15 s max each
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
docs/           vhs demos: demo.tape (overview), demo-connect.tape, demo-disconnect.tape, shared demo-settings.tape (kitty palette, iosevka term), demo-home.sh (sandbox HOME)
logs/           redacted freeze logs + draft upstream comment (vinegar#1013)
```

## working rules

- **don't implement anything until the user explicitly says go.** plan first, wait for go.
- explain python, textual and wine/flatpak ideas briefly as they come up, like a mentor.
- keep changes small; ask before large refactors.
- for every change, say how to test it by hand.
- before saying something works, run it: unit tests, plus the real tui (pilot) and the real bridge.
- commit each change with a clear message.

## demos

- three gifs, **15 s max each**, embedded in the readme.
- recorded in a throwaway HOME (`/tmp/maukavinegarmcp-demo`, built by `docs/demo-home.sh`) so connect / disconnect never touch the real client configs. vinegar's data is symlinked in. `demo-disconnect` needs `demo-home.sh connected`.
- `TEXTUAL_THEME=textual-ansi` makes the tui use the terminal's (kitty) palette; status colors in `widgets/style.py` stay hard-coded.
- the connect gif shows `/home/moke/...` paths. record from a session without claude code running, or the footer shows `x kill bridges`.

## known gotchas

- `claude mcp list` / `get` health-check every server by **starting** it: each runs `serve` (and so detection plus a real bridge). until 2026-12-13 detection ran `vinegar version` and `--version`; on the native build (with vinegar's `exec <prog>` syntax) each of those **launched a whole roblox studio**, so one check opened two studios.
- claude code sends `subscriptions/listen`; `StudioMCP.exe` answers `-32601`. stats store it as `unsupported method` and don't count it as an error.
- **a running bridge could freeze studio on the flatpak build.** with studio open, starting one bridge (or pressing studio's mcp button while one runs) left studio's main thread hung and vinegar frozen; force quit needed. on the native build it works (see "the freeze" below). a claude code session with roblox-studio registered starts a bridge by itself.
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

done and committed: detection, status, clients, connect / disconnect, serve proxy, stats, uninstall, textual tui, unittest suite (28 passing), bridge cleanup (`bridges --kill`, tui `x`, tree stop, die-with-parent).

**this machine moved to a native vinegar build on 2026-12-13**: built from source at `~/.local/opt/vinegar` (`v1.9.4-22-ga8b04c2`), installed as `/usr/bin/vinegar` (no package manager owns it), data in `~/.local/share/vinegar`. detection reads its version (`1.9.4`) from `/usr/share/metainfo/org.vinegarhq.Vinegar.metainfo.xml`. the flatpak is no longer what's detected; the facts below that mention `flatpak run` are from the flatpak days.

verified with the native build (2026-12-13, studio version-1c723b482cbb4ba4, kombucha 20261129140919):
- detection never runs vinegar any more; `status`, the tui and claude code's health checks open nothing.
- **mcp works with studio open**: `list_roblox_studios`, `get_studio_state`, `search_game_tree` from claude code through `maukavinegarmcp serve`, 47–78 ms each, recorded in stats. no hang.
- **studio first works too** (09:44–09:46): studio open with `ConnectFail` every 3 s, then three claude code sessions start and stop the bridge; studio joins each new host on its next knock, closes cleanly (`Failed ws recv - err: 0 "No error"`) when one stops, tool calls answer in 51–92 ms. start order is ruled out (`logs/10`).
- `status` opens nothing and takes ~0.2 s.

verified earlier (vinegar 1.9.4 flatpak, sober 1.8.0 flatpak):
- the bridge answers `initialize` through `flatpak run` with studio closed; stdout is clean json
- client hangup and sigterm both stop the bridge with nothing left behind
- installed with `uv tool install .` (`~/.local/bin/maukavinegarmcp`; after code changes: `uv tool install . --reinstall`). claude code is registered in user scope as `maukavinegarmcp serve` via our own `connect`; `disconnect` tested.
- the repo drive is ntfs, automounted at `/mnt/Megatown`: git has `core.fileMode false` (ntfs has no unix modes), and a `.venv` copied from elsewhere breaks (symlinks).

## the freeze (2026-12-13: gone on the native build, open on flatpak)

**native build result (2026-12-13):** with vinegar built from source (`v1.9.4-22-ga8b04c2`, `/usr/bin/vinegar`, no flatpak), the same kombucha and the same studio version, mcp **works with studio open**. timeline (utc, from claude code's mcp log and studio's logs in `~/.local/share/vinegar/appdata/Roblox/logs/`):
- 09:24:15 the bridge starts (`ws_client … connection refused` → becomes host)
- 09:24:16 studio starts; 09:25:38 and 09:25:57 four more studios start (launched by mistake by our old `vinegar version` detection). each connects on its first try (no `ConnectFail` in any log); claude code gets `tools/list_changed` for each.
- 09:29:15–20 the four extra studios close: `Failed ws recv - err: 0 "No error"`, a clean close. no hang in any of the six studio logs.
- 09:29:43 another studio starts, connects within ~6 s. 09:30:34–40 three tool calls answer in 47–78 ms.
- `ss -ltnp` shows 13469 held by `StudioMCP.exe` **and studio's own wineserver** (`kombucha/bin/wineserver --persistent=6`, pid 9222): one wineserver for studio and the bridge. `pgrep wineserver` lists exactly one.

**studio first (09:44–09:46) works as well**: studio opened with no host (`ConnectFail` ×4), then claude code sessions started and stopped the bridge three times; studio joined each host within one 3 s retry, closed cleanly on each stop, and three tool calls answered in 51–92 ms. no hang (`logs/10`).

**two wineservers on native (09:57) work too**: studio open, then `StudioMCP.exe` in `bwrap --dev-bind / / --tmpfs /tmp` (private `/tmp`, so a second wineserver on the studio prefix, as under flatpak). `pgrep` showed two wineservers, the bwrap one held 13469; studio joined on its next knock, answered the host's tools request ~1.3 s after start, closed cleanly when the bridge stopped, no hang (`logs/11`).

what changed vs the flatpak failures, one of which is the fix:
1. ~~one vs two wineservers~~: **ruled out** 2026-12-13 by the bwrap test above.
2. **the flatpak sandbox / runtime around studio itself**: under flatpak, studio and its wineserver ran inside bwrap on the flatpak runtime's libraries (glibc, gnutls, …) with the sandbox's seccomp filter. now the top suspect.
3. **vinegar commits after 1.9.4** (22, none about networking: webview2 angle / `--in-process-gpu`, dxvk 3.1/3.2, kombucha update checks, `exec <prog>`, dpi). unlikely.
4. ~~order~~: **ruled out** 2026-12-13: studio first, then the bridge, works on native too (and stopping / restarting the bridge with studio open).

upstream update, final: `logs/issue-update-final.md` (not posted yet; older drafts: `issue-update-short.md`, `issue-update-native.md`).

**flatpak summary (unchanged):** roblox studio (mcp toggle on) connects to the `StudioMCP.exe` host on 13469, gets the websocket upgrade reply (`101`), and never finishes reading it. its main thread hangs → vinegar frozen (`flatpak kill`). one bridge + one studio is enough. the host and studio's request are both fine. lead: studio's websocket client (`WinInet` user agent, curl in its log) under wine. **posted upstream**: [vinegar#1013 comment](https://github.com/vinegarhq/vinegar/issues/1013#issuecomment-7668850983), text in `logs/issue.md`, evidence in `logs/` (see `logs/README.md`).

### what's proven (2026-12-13, vinegar 1.9.4 flatpak, kombucha 20261129140919, studio version-1c723b482cbb4ba4)
| case | studio's log | result |
|---|---|---|
| nothing on 13469 | `ConnectFail` every 3 s | fine |
| `401` reply (python stand-in) | `401 Unauthorized`, retry | fine (`logs/6`) |
| plain-text reply, hang-up (`nc`) | `Connection closed during ws upgrade`, retry | fine (`logs/8`) |
| real host: `101` + `initialize` frame | silent ~28 s, then `Failed ws recv upgrade … reset` on bridge stop, or `MainThreadHangs` + log ends | **hang / freeze** (`logs/2`, `logs/3`) |

- **host alone works** (studio closed): binds in ~1 s; `curl ws://localhost:13469/studio` → `401` (host logs `[AUTH] Rejected … no_auth_header`); with `-H "Authorization: Bearer $(cat auth.token)"` → `101` + immediate json-rpc `initialize` frame. a second bridge joins and gets the tool list in <1 s. the host logs only rejections (`logs/5`, `logs/7`).
- **studio's request is valid**: `GET /studio`, `Upgrade: websocket`, `Sec-WebSocket-Version: 13`, `authorization: Bearer <token>` matching `auth.token`, `User-Agent: RobloxStudio/WinInet RobloxApp/0.750.0.7502041 …` (`logs/6`, `logs/8`).
- ruled out: auth, a busy host, the host's sockets under wine, studio's request, several bridges / two studios.
- the toggle does **not** start `StudioMCP.exe`; an mcp client does (on windows via `mcp.bat`). studio only knocks.
- once (2026-12-12, two studios) a call got through (~2.5 s, `tools-cache.json` written); every later attempt hung.

### side findings
- each bridge `flatpak run` gets a private `/tmp`, so it starts a **second wineserver on the same prefix** as studio's. not the cause of the freeze (native bwrap test, `logs/11`), but a prefix risk.
- on host exit its wineserver printed `server/process.c:723: process_destroy: Assertion 'list_empty( &process->asyncs )' failed` (pending async i/o). maybe related.
- studio sends the auth header lowercase (`authorization:`) sometimes: redact case-insensitively.

### upstream
[vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013) (opened 2026-12-12, "backlog"): same versions, same launch, client antigravity, same symptoms. maintainer sewnie couldn't reproduce ("had working mcp"). we asked how they start `StudioMCP.exe`. **watch for a reply.**

### next (only with the user's ok: can freeze studio)
- **flatpak again** (needs the flatpak reinstalled, it's gone from this machine): studio from the flatpak with a native bridge, to see whether studio-in-flatpak alone hangs. or vinegar 1.9.4 flatpak vs a flatpak built from `a8b04c2`, to rule the commits in or out.
- **phase 4b**: a stand-in on 13469 replying `101` alone, then `101` + frame in one write, then `101` and the frame 1 s later, to see which part studio chokes on. one studio, nothing unsaved, 10 s kill switch.
- optionally the host with `WINEDEBUG=+winsock` (stderr only).

### safe test tools (studio closed unless noted)
- host: the `flatpak run … StudioMCP.exe --stdio` command, then `curl -v -sN --max-time 3 [-H "Authorization: Bearer $(cat $T)"] ws://localhost:13469/studio`. hand-built `curl http://` upgrade headers get `400`: use `ws://`.
- studio's request (studio open, no bridge): `printf 'TEST CONNECTION…\n' | nc -l -N 127.0.0.1 13469` (one knock per run; loop for more). `nc` never sends `101`, so it's safe.
- studio's log: `~/.var/app/org.vinegarhq.Vinegar/data/vinegar/appdata/Roblox/logs/*_Studio_*_last.log` (utc), grep `13469` / `WebSocketTraceError` / `Hang`.

## open items

open, in order:
1. **the freeze**: works on the native build in both orders, and with two wineservers. cause narrowed to the flatpak sandbox / runtime around studio (or, unlikely, the 22 commits). post the update (`logs/issue-update-final.md`) to vinegar#1013 once the user ok's it.
2. **warn while studio is open**: only for flatpak installs now (amber, tui and `serve` stderr).
3. clear the test sessions (`proxytest`, `killtest` ×2, and the probes of 2026-12-13) from `~/.local/state/maukavinegarmcp/stats.db`; ask first.

note: claude code is registered (user scope, as `roblox-studio`, running `~/.local/bin/maukavinegarmcp serve` since 2026-12-14; after code changes: `uv tool install . --reinstall`). a new claude code session starts the bridge on its own, and ending it stops the bridge. on the native build that's fine with studio open (studio rejoins the next host by itself); on flatpak it can freeze studio.

## backlog

- detect whether studio's mcp is on (studio is a client: watch its log for `13469` attempts, or whether anything connects to the host)
- per-client scope display for claude code (`claude mcp get` output)
- cline / vs code insiders / vscodium config paths
- hermes and opencode as mcp clients (detect + connect)
- other distros' vinegar packages (flatpak and a source build tested)
- small bugs found in the flatpak days, never hit on the native build:
  - `connect` claude code fails when `roblox-studio` already exists (remove first, or say so). `disconnect` first.
  - the `apply (y/n, default y)` prompt does nothing on empty stdin, silently.
  - `bridges`: match argv[0] only (it lists the caller's shell as an orphan; `--kill` could hit it).
  - test uninstall's `claude mcp remove` path.
