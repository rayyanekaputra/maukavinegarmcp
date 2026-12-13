Same setup and same freeze here (Vinegar 1.9.4 Flatpak, kombucha-20261129140919, Studio version-1c723b482cbb4ba4, one Studio instance, one MCP client). I dug into it a bit; maybe this helps narrow it down.

### How Studio and StudioMCP.exe actually talk

Studio is **not** the server. `StudioMCP.exe` has two roles:

- every copy first tries to join a "WS host" on `127.0.0.1:13469`
- if that is refused, it binds the port and **becomes the host** itself (strings in the exe: `Bound port, starting WS host server`, `Studios:` / `Proxies:` / `Tools cached:`)
- Studio, with MCP enabled, connects **out** to `ws://localhost:13469/studio` every ~3 s

So with no MCP client running, the Studio log shows a harmless `ConnectFail` to `localhost:13469/studio` every 3 seconds, and "MCP is enabled and accepting connections. No clients connected." is what Studio shows meanwhile.

### What freezes

When a client starts `StudioMCP.exe --stdio`, it becomes the host. Studio's next attempt connects, and then **the websocket upgrade never completes on Studio's side**. Studio log (first try, Studio recovered when I killed the bridge after ~25 s):

```
[DFLog::WebSocketTraceError] ws: 22 url: http://localhost:13469/studio error: Failed ws recv upgrade - err: 56 "Error", curlErrBuf: "Recv failure: Connection reset by peer."
```

Second try, Studio did not recover:

```
[FLog::StudioHangMonitor] Hang In Progress. ... ServiceId: MainThreadHangs ...
[FLog::HangMonitor] Timeout while signaling onHangInProgress
```

and the log stops there. Pressing the MCP button in the bottom right while a bridge is running freezes Studio every time.

### The host itself works under Wine

With Studio closed, one `StudioMCP.exe` as host (same `flatpak run --command=<kombucha>/bin/wine` + `WINEPREFIX` launch as in this issue):

- binds `127.0.0.1:13469` in ~1 s
- a plain websocket upgrade to `/studio` **without** a token gets `401` (host logs `[AUTH] Rejected WebSocket request: mode=enforce action=reject status=401 reason=no_auth_header`)
- the same upgrade **with** `Authorization: Bearer <contents of %LOCALAPPDATA%\Roblox\StudioMCP\auth.token>` gets `101 Switching Protocols` instantly, and the host immediately sends a JSON-RPC `initialize` frame
- a second `StudioMCP.exe --stdio` joins the host and gets the full tool list in under a second

### Studio's request is fine too

I replaced the host with a small script on port 13469 that logs the request and answers `401`. Studio sends a normal, complete upgrade with the **correct** token:

```
GET /studio HTTP/1.1
Cache-Control: no-cache
Connection: Upgrade
User-Agent: RobloxStudio/WinInet RobloxApp/0.750.0.7502041 (GlobalDist; RobloxDirectDownload)
Authorization: Bearer <matches auth.token>
traceparent: 00-...
Host: localhost:13469
Upgrade: websocket
Sec-WebSocket-Key: ...
Sec-WebSocket-Version: 13
```

On `401` it just closes and retries 3 s later, no hang.

### So

The request is valid and the host answers it, but Studio never finishes reading the `101` reply (plus the frame the host sends right after it) and blocks its main thread on it. That points at Studio's websocket client (`WinInet` in the user agent, curl in the log) under Wine, not at the MCP client or the host.

One more possibly related thing: when the host's sandbox shut down, its wineserver hit an assertion about pending async I/O, which would fit Wine-side websocket/async trouble:

```
wineserver: server/process.c:723: void process_destroy(struct object *): Assertion `list_empty( &process->asyncs )' failed.
```

Side note on the "second container" theory: each `flatpak run` gets its own private `/tmp`, so the bridge starts a second wineserver on the same prefix. That may be worth avoiding in general, but bridge-to-bridge traffic across two sandboxes works fine, so it doesn't look like the cause of the hang.

### Where the logs come from

- **Studio log**: `%LOCALAPPDATA%\Roblox\logs\*_Studio_*_last.log`, which under the Flatpak is `~/.var/app/org.vinegarhq.Vinegar/data/vinegar/appdata/Roblox/logs/` (timestamps UTC)
- **StudioMCP.exe**: its stderr (Rust tracing warnings), started with `flatpak run --die-with-parent --command=<data>/kombucha/bin/wine --env=WINEPREFIX=<data>/prefixes/studio --env=WINEDEBUG=-all org.vinegarhq.Vinegar <data>/versions/<version>/StudioMCP.exe --stdio`, `<data>` = `~/.var/app/org.vinegarhq.Vinegar/data/vinegar`
- **Requests / Studio's request**: small Python stdlib scripts, one sending raw HTTP/websocket requests to `127.0.0.1:13469`, one listening on `127.0.0.1:13469` instead of StudioMCP.exe (token only compared, never printed)

@sewnie when you had MCP working, how was `StudioMCP.exe` started (a `flatpak run` like above, `flatpak enter` into Studio's sandbox, or something else), and on which Studio version? That difference might be the key.

Next I'm going to test which part of the reply Studio chokes on (`101` alone, `101` + frame in one write, `101` then the frame a second later).
