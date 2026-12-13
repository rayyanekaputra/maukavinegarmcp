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

### the difference i can see: one wineserver

native, studio and `StudioMCP.exe` share one wineserver:
```
$ ss -ltnp | grep 13469
LISTEN 0      128        127.0.0.1:13469      0.0.0.0:*    users:(("main",pid=13057,fd=92),("wineserver",pid=9222,fd=2475))
$ pgrep -a wineserver
9222 ~/.local/share/vinegar/kombucha/bin/wineserver --persistent=6
```
(pid 13057 is `StudioMCP.exe --stdio`.)

on the flatpak, each `flatpak run` gets its own private `/tmp`, so the `StudioMCP.exe` started by the mcp client got a **second wineserver on the same prefix** as studio's. that's the setup that froze. on exit, that second wineserver also printed `server/process.c:723: process_destroy: Assertion 'list_empty( &process->asyncs )' failed`.

### what i haven't ruled out

1. **one vs two wineservers** (my top suspect, above)
2. **the 22 commits after 1.9.4** (none look network-related to me: webview2 angle / `--in-process-gpu`, dxvk, kombucha update checks, `exec`, dpi)

not the order: studio first works too. studio open with the mcp toggle on, `ConnectFail` every 3 s, then i started the bridge (three times, one mcp session each). each time studio joined on its next try, the tools answered, and when the session ended studio closed cleanly and went back to `ConnectFail` until the next one:
```
2026-12-13T09:45:04.960Z ws: 4 HttpError: ConnectFail
                                       <- bridge starts, studio joins
2026-12-13T09:45:09.293Z ws: 5 Failed ws recv - err: 0 "No error", curlErrBuf: ""   <- bridge stopped: clean close
2026-12-13T09:45:12.327Z ws: 6 HttpError: ConnectFail
```

if it's 1, flatpak users would need the bridge to run inside studio's sandbox (`flatpak enter`), or vinegar to start it, so both share one wineserver. i'll test `flatpak enter` next and report back.
