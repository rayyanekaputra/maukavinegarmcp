**update: it works on a native (non-flatpak) vinegar build.**

i moved from the flatpak to vinegar built from source, and studio mcp works with studio open: no freeze, tools answer.

- vinegar: built from source, `v1.9.4-22-ga8b04c2`, installed as `/usr/bin/vinegar`
- same as before: kombucha 20261129140919, studio version-1c723b482cbb4ba4 (0.750.0.7502041), ubuntu 26.04.1 lts
- data dir: `~/.local/share/vinegar`

@sewnie: when you had working mcp, were you on the flatpak or a native build?

### what i ran

the mcp client (claude code) starts `StudioMCP.exe` with vinegar's own wine and studio's prefix:
```bash
D=~/.local/share/vinegar

WINEPREFIX=$D/prefixes/studio WINEDEBUG=-all \
  $D/kombucha/bin/wine \
  $D/versions/version-1c723b482cbb4ba4/StudioMCP.exe --stdio
```
it becomes the host (`WS host connection error: … Connection refused` is its only startup line, same as before). i tried both orders: bridge first then studio, and studio first then the bridge.

three tool calls from the client, studio open, all answered (first run, bridge first):
```
09:30:34.280 Calling MCP tool: list_roblox_studios
09:30:34.358 Tool 'list_roblox_studios' completed successfully in 78ms
09:30:40.791 Calling MCP tool: get_studio_state
09:30:40.792 Calling MCP tool: search_game_tree
09:30:40.840 Tool 'get_studio_state' completed successfully in 49ms
09:30:40.857 Tool 'search_game_tree' completed successfully in 65ms
```
`list_roblox_studios` returned my open place (`Place1`, edit mode), and `search_game_tree` returned `Workspace` (camera, baseplate, terrain, spawnlocation). `tools-cache.json` was written next to `auth.token`.

over ~6 minutes, six studio sessions connected to that one host (several open at once). none of their logs has a `ConnectFail` (each connected on the first try) or a `MainThreadHangs`. the ones i closed ended cleanly:
```
2026-12-13T09:29:16.994Z,218.994858,0a38,6 [DFLog::WebSocketTraceError] ws: 1 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
```

### it's not the second wineserver

native, studio and `StudioMCP.exe` normally share one wineserver:
```
$ ss -ltnp | grep 13469
LISTEN 0      128        127.0.0.1:13469      0.0.0.0:*    users:(("main",pid=13057,fd=92),("wineserver",pid=9222,fd=2475))
$ pgrep -a wineserver
9222 ~/.local/share/vinegar/kombucha/bin/wineserver --persistent=6
```
on the flatpak, each `flatpak run` gets a private `/tmp`, so the `StudioMCP.exe` started by the mcp client got a second wineserver on the same prefix as studio's. that was my first suspect, so i recreated it natively: studio open, then the bridge in `bwrap` with its own `/tmp`:
```bash
bwrap --dev-bind / / --tmpfs /tmp --die-with-parent \
  env WINEPREFIX=$D/prefixes/studio WINEDEBUG=-all \
  $D/kombucha/bin/wine $D/versions/version-1c723b482cbb4ba4/StudioMCP.exe --stdio
```
two wineservers on the prefix, the bwrap one is the host:
```
36177 ~/.local/share/vinegar/kombucha/bin/wineserver --persistent=6
36835 ~/.local/share/vinegar/kombucha-20261129140919/lib/wine/../../bin/wineserver
LISTEN 0      128        127.0.0.1:13469      0.0.0.0:*    users:(("wineserver",pid=36835,fd=264),("main",pid=36831,fd=92))
```
studio still joined on its next try, answered the host (`No proxy found waiting for response init-tools-…` on the host's stderr ~1.3 s in, i had no client asking), and closed cleanly when i stopped the bridge:
```
2026-12-13T09:57:18.350Z,27.350372,0154,6 [DFLog::WebSocketTraceError] ws: 7 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T09:57:50.581Z,59.581726,0128,6 [DFLog::WebSocketTraceError] ws: 8 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
```
no hang.

### what's left

not the order either: studio first works too. studio open with the mcp toggle on, `ConnectFail` every 3 s, then i started the bridge (three times, one mcp session each). each time studio joined on its next try, the tools answered, and when the session ended studio closed cleanly and went back to `ConnectFail` until the next one:
```
2026-12-13T09:45:04.960Z ws: 4 HttpError: ConnectFail
                                       <- bridge starts, studio joins
2026-12-13T09:45:09.293Z ws: 5 Failed ws recv - err: 0 "No error", curlErrBuf: ""   <- bridge stopped: clean close
2026-12-13T09:45:12.327Z ws: 6 HttpError: ConnectFail
```

so what's left between my flatpak (freezes) and my native build (works):
1. **the flatpak sandbox / runtime around studio itself**: studio and its wineserver running inside bwrap, on the flatpak runtime's libraries and seccomp filter. my top suspect now.
2. **the 22 commits after 1.9.4** (none look network-related to me: webview2 angle / `--in-process-gpu`, dxvk, kombucha update checks, `exec`, dpi)

on the flatpak, studio handled every reply that closed the connection fine (the `nc` text, the `401`) and only got stuck on the real `101` + `initialize`, the one reply that keeps the connection open. it never noticed the data arrived and only woke up when the bridge was killed (`connection reset by peer`). natively the same reply is read instantly, so whatever breaks that wake-up lives in the flatpak environment studio runs in.
