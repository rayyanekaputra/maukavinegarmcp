**update:** i switched from the flatpak to vinegar built from source (`v1.9.4-22-ga8b04c2`, same kombucha 20261129140919, same studio version-1c723b482cbb4ba4) and studio mcp just works now: tools answer in ~50–90 ms, no freeze, whether the bridge starts before or after studio, and even when it's stopped and restarted with studio open (studio closes cleanly with `Failed ws recv - err: 0 "No error"` and rejoins the next host). on the flatpak, studio handled every reply that closed the connection fine (the `nc` text, the `401`) and only got stuck on the real `101` + `initialize`, the one reply that keeps the connection open. it never noticed the data arrived and only woke up when the bridge was killed (`connection reset by peer`). my first suspect was the second wineserver the flatpak gave the bridge (private `/tmp`), but i recreated that natively with `bwrap --dev-bind / / --tmpfs /tmp` and studio still connected and answered with no hang. so it's not studio, not `StudioMCP.exe`, not wine, not the start order and not the extra wineserver. what's left is the flatpak sandbox/runtime studio itself runs in, which somehow breaks wine's "data arrived" wake-up on an open socket (or, less likely, one of the 22 commits since 1.9.4, though none of them touch networking). @sewnie, was your working mcp on the flatpak or a native build?

<details><summary>logs (utc, home paths as ~)</summary>

**native, tool calls with studio open** (mcp client log):
```
09:45:24.683 Calling MCP tool: list_roblox_studios
09:45:24.768 Tool 'list_roblox_studios' completed successfully in 85ms
09:45:33.212 Calling MCP tool: get_studio_state
09:45:33.213 Calling MCP tool: search_game_tree
09:45:33.267 Tool 'get_studio_state' completed successfully in 54ms
09:45:33.307 Tool 'search_game_tree' completed successfully in 94ms
```

**native, studio opened first, bridge started and stopped with studio open** (studio log, shortened):
```
2026-12-13T09:45:04.960Z ws: 4 url: http://localhost:13469/studio error: HttpError: ConnectFail      <- no host yet
                                                                                                       <- bridge starts, studio joins
2026-12-13T09:45:09.293Z ws: 5 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""   <- bridge stopped
2026-12-13T09:45:12.327Z ws: 6 url: http://localhost:13469/studio error: HttpError: ConnectFail      <- back to knocking, rejoins the next host
```
no `MainThreadHangs` anywhere.

**native, second wineserver on purpose** (bridge in `bwrap --dev-bind / / --tmpfs /tmp`, studio open):
```
$ pgrep -a wineserver
36177 ~/.local/share/vinegar/kombucha/bin/wineserver --persistent=6                    <- studio's
36835 ~/.local/share/vinegar/kombucha-20261129140919/lib/wine/../../bin/wineserver     <- the bridge's
$ ss -ltnp | grep 13469
LISTEN 0      128        127.0.0.1:13469      0.0.0.0:*    users:(("wineserver",pid=36835,fd=264),("main",pid=36831,fd=92))
```
StudioMCP.exe stderr (studio answered the host's tools request 1.3 s in):
```
2026-12-13T09:57:19.417911Z  WARN studio_mcp_proxy::proxy_server::ws_client: WS host connection error: IO error: Connection refused. (os error 10061)
2026-12-13T09:57:20.074004Z  WARN studio_mcp_proxy::ws_server::server: No proxy found waiting for response init-tools-…
```
studio log:
```
2026-12-13T09:57:18.350Z,27.350372,0154,6 [DFLog::WebSocketTraceError] ws: 7 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T09:57:50.581Z,59.581726,0128,6 [DFLog::WebSocketTraceError] ws: 8 url: http://localhost:13469/studio error: Failed ws recv - err: 0 "No error", curlErrBuf: ""
```

**flatpak, for comparison** (same studio, same host reply; from my earlier comment):
```
2026-12-13T06:34:18.218Z,69.218025,0154,6 [DFLog::WebSocketTraceError] ws: 21 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:34:46.791Z,97.791443,0128,6 [DFLog::WebSocketTraceError] ws: 22 url: http://localhost:13469/studio error: Failed ws recv upgrade - err: 56 "Error", curlErrBuf: "Recv failure: Connection reset by peer."
```
```
2026-12-13T06:36:09.564Z,180.564590,015c,6 [DFLog::WebSocketTraceError] ws: 49 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:36:39.501Z,210.501526,0170,6,Warning [FLog::StudioHangMonitor] Hang In Progress. HangId: DDB74492-DABE-488B-9DE3-138DD1E0868F, ServiceId: MainThreadHangs, _mod_faulting_tid: 208, LastTimeAlive: Sun, 13 Dec 2026 06:36:37 GMT
```
native `ws:` lines end in `err: 0 "No error"` (a websocket that was open, closed cleanly). flatpak ones end in `Failed ws recv upgrade` (stuck reading the `101`) or a main thread hang.

</details>
