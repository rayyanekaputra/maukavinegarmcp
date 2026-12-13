ubuntu lts 26. vinegar built from source (`v1.9.4-22-ga8b04c2`). same kombucha 20261129140919, same studio version-1c723b482cbb4ba4. logs are utc, home paths as `~`.

studio mcp works now:
```
09:45:24.683 Calling MCP tool: list_roblox_studios
09:45:24.768 Tool 'list_roblox_studios' completed successfully in 85ms
09:45:33.212 Calling MCP tool: get_studio_state
09:45:33.213 Calling MCP tool: search_game_tree
09:45:33.267 Tool 'get_studio_state' completed successfully in 54ms
09:45:33.307 Tool 'search_game_tree' completed successfully in 94ms
```

no freeze, even with studio opened first and `StudioMCP.exe` started after:
```
2026-12-13T09:45:01.927Z,14.927815,015c,6 [DFLog::WebSocketTraceError] ws: 3 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T09:45:04.960Z,17.960808,0158,6 [DFLog::WebSocketTraceError] ws: 4 url: http://localhost:13469/studio error: HttpError: ConnectFail
                                   <- 09:45:05 StudioMCP.exe starts, studio joins on its next try
```
no `MainThreadHangs` anywhere in the log.

studio closes cleanly when `StudioMCP.exe` stops, and rejoins the next one:
```
2026-12-13T09:45:09.293Z,22.293243,0128,6 [DFLog::WebSocketTraceError] ws: 5 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
2026-12-13T09:45:12.327Z,25.327339,0154,6 [DFLog::WebSocketTraceError] ws: 6 url: http://localhost:13469/studio error: HttpError: ConnectFail
                                   <- next StudioMCP.exe starts, studio joins again, the tool calls above go through
2026-12-13T09:46:03.877Z,76.877220,0128,6 [DFLog::WebSocketTraceError] ws: 9 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
```
that `err: 0 "No error"` means studio got through the `101` and had an open websocket that just closed. that's the step it never got past on the flatpak:

### reprod:

on the flatpak, studio was fine with replies that close the connection (`nc` plain text, a `401`):
```
2026-12-13T08:04:24.243Z,26.243357,0128,6 [DFLog::WebSocketTraceError] ws: 7 url: http://localhost:13469/studio error: Connection closed during ws upgrade
2026-12-13T06:46:55.438Z,28.438391,0128,6 [DFLog::WebSocketTraceError] ws: 8 url: http://localhost:13469/studio error: 401 Unauthorized
```

**and only got stuck on the real `101` + `initialize`, the one reply that keeps the connection open.** silent for ~28 s, only woke up when i killed `StudioMCP.exe`:
```
2026-12-13T06:34:18.218Z,69.218025,0154,6 [DFLog::WebSocketTraceError] ws: 21 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:34:46.791Z,97.791443,0128,6 [DFLog::WebSocketTraceError] ws: 22 url: http://localhost:13469/studio error: Failed ws recv upgrade - err: 56 "Error", curlErrBuf: "Recv failure: Connection reset by peer."
```
or when it hangs:
```
2026-12-13T06:36:09.564Z,180.564590,015c,6 [DFLog::WebSocketTraceError] ws: 49 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:36:39.501Z,210.501526,0170,6,Warning [FLog::StudioHangMonitor] Hang In Progress. HangId: DDB74492-DABE-488B-9DE3-138DD1E0868F, ServiceId: MainThreadHangs, _mod_faulting_tid: 208, LastTimeAlive: Sun, 13 Dec 2026 06:36:37 GMT
```
the host had already sent the `101` and the `initialize` frame right after it (the curl test in my last comment shows both arrive at once), so the data was there. studio just never noticed it. the only thing that woke it up was the connection going away.

### test:
i tried testing whether it's the flatpak sandbox or the second wineserver. i found out that **it's not the second wineserver** (the flatpak gave `StudioMCP.exe` its own wineserver through a private `/tmp`), so i recreated that natively with `bwrap`. `StudioMCP.exe --stdio` is the program an mcp client starts: it talks to the client over stdin/stdout, and the first copy running becomes the host on `localhost:13469`, which roblox studio connects to. studio open first (mcp on, `ConnectFail` every 3 s), then:
```bash
D=~/.local/share/vinegar
bwrap --dev-bind / / --tmpfs /tmp --die-with-parent \
  env WINEPREFIX=$D/prefixes/studio WINEDEBUG=-all \
  $D/kombucha/bin/wine $D/versions/version-1c723b482cbb4ba4/StudioMCP.exe --stdio
```
two wineservers, the bwrap one is the host:
```
$ pgrep -a wineserver
36177 ~/.local/share/vinegar/kombucha/bin/wineserver --persistent=6                    <- studio's
36835 ~/.local/share/vinegar/kombucha-20261129140919/lib/wine/../../bin/wineserver     <- StudioMCP.exe's
$ ss -ltnp | grep 13469
LISTEN 0      128        127.0.0.1:13469      0.0.0.0:*    users:(("wineserver",pid=36835,fd=264),("main",pid=36831,fd=92))
```
studio still answered the host 1.3 s in (nothing was waiting for the reply, hence the warning):
```
2026-12-13T09:57:19.417911Z  WARN studio_mcp_proxy::proxy_server::ws_client: WS host connection error: IO error: Connection refused. (os error 10061)
2026-12-13T09:57:20.074004Z  WARN studio_mcp_proxy::ws_server::server: No proxy found waiting for response init-tools-…
```
to answer, studio had to read the same `101` + `initialize` that hung it on the flatpak, so with two wineservers it still gets past the upgrade.

and closed cleanly when i stopped `StudioMCP.exe`, no hang:
```
2026-12-13T09:57:50.581Z,59.581726,0128,6 [DFLog::WebSocketTraceError] ws: 8 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
```

### what i think is the cause:
i think its the flatpak sandbox/runtime studio itself runs in, which somehow breaks wine's "data arrived" wake-up on an open socket. 

that's why only the `101` hangs: a reply that closes the connection (`nc`, `401`) wakes studio up by closing, so it never needs that wake-up. the `101` + `initialize` keeps the connection open, so studio has to be woken by the data itself, and on the flatpak that never happens until the connection is killed (`connection reset by peer`). natively, with one wineserver or two, the same `101` is read right away.
