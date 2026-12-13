**title:** roblox studio freezes when its mcp websocket connects to StudioMCP.exe (101 upgrade reply never read under wine)

likely the same bug as #1013, with more detail.

ubuntu lts 26. vinegar flatpak 1.9.4, kombucha 20261129140919, studio version-1c723b482cbb4ba4. studio log: `~/.var/app/org.vinegarhq.Vinegar/data/vinegar/appdata/Roblox/logs/0.750.0.7502041_20261213T063309Z_Studio_E8A17_last.log`

### reprod:

manual kick start to reproduce the **0 tools** (`tools/list` returns `[]`) that escalate into roblox studio freezing. roblox studio open, a place loaded, mcp toggle on (save your work first), then start this from any mcp client (or run it in a terminal and paste `initialize` + `tools/list`):
```bash
D=~/.var/app/org.vinegarhq.Vinegar/data/vinegar

flatpak run --command=$D/kombucha/bin/wine \
  --env=WINEPREFIX=$D/prefixes/studio --env=WINEDEBUG=-all \
  org.vinegarhq.Vinegar \
  $D/versions/version-1c723b482cbb4ba4/StudioMCP.exe --stdio
```
the logs of `StudioMCP.exe` (stderr, two runs):
```
2026-12-13T06:34:19.196977Z  WARN studio_mcp_proxy::proxy_server::ws_client: WS host connection error: IO error: Connection refused. (os error 10061)
2026-12-13T06:34:29.871223Z  WARN studio_mcp_proxy::proxy_server::handler: Timed out waiting for tools to become available
2026-12-13T06:36:09.192578Z  WARN studio_mcp_proxy::proxy_server::ws_client: WS host connection error: IO error: Connection refused. (os error 10061)
2026-12-13T06:36:19.996457Z  WARN studio_mcp_proxy::proxy_server::handler: Timed out waiting for tools to become available
```

### test:
my understanding of **the way of roblox studio mcp works**:
roblox studio is a client. it looks for ws://localhost:13469/studio. `StudioMCP.exe` looks for a host there too; if it couldnt find any host then it becomes the host listening to ws://localhost:13469/studio. we can test this manually with curl (roblox studio closed).

open a terminal, run reprod command above. this is where we'll see the logs on going.

open another terminal to test:
`curl -s -o /dev/null -w '%{http_code}\n' --max-time 3 ws://localhost:13469/studio`
and you should get  a reply `401`.

in the first terminal (`StudioMCP.exe`) you'll see:
`2026-12-13T07:07:02.847690Z  WARN studio_mcp_proxy::ws_server::server: [AUTH] Rejected WebSocket request: mode=enforce action=reject status=401 reason=no_auth_header`

now test it with auth.token:
```bash
T=~/.var/app/org.vinegarhq.Vinegar/data/vinegar/appdata/Roblox/StudioMCP/auth.token

curl -v -sN --max-time 3 -H "Authorization: Bearer $(cat $T)" ws://localhost:13469/studio
```
and you should get a `101` and whole initialization frame like this:
```
< HTTP/1.1 101 Switching Protocols
< connection: upgrade
< upgrade: websocket
< sec-websocket-accept: +haJ0EE0LuK2mBzYMxZxVhHoWXw=
< date: Sun, 13 Dec 2026 07:33:59 GMT
<
{ [250 bytes data]
{"type":"json_rpc","jsonrpc":"2.0","id":"init-7c7a2218-22d6-46cf-9b32-1ea8fc3a8cba","method":"initialize","params":{"capabilities":{"roots":{"listChanged":true}},"clientInfo":{"name":"StudioMCP","version":"1.0.0"},"protocolVersion":"2024-11-05"}}
* Operation timed out after 3002 milliseconds with 250 bytes received
```

in the first terminal (`StudioMCP.exe`) you'll see: **nothing**. the host only logs rejected requests, so an accepted one is silent.

**now that we know the StudioMCP.exe IS FINE, it accepts our auth.token. lets test roblox studio now: kill the reprod flatpak run first (and close any mcp client that has it configured), open roblox studio with the mcp toggle on, then run:**
```bash
printf 'TEST CONNECTION: roblox studio reached our nc on port 13469\n' \
 | tee >(sed 's/^/>> to studio:   /' >&2) \
 | nc -l -N 127.0.0.1 13469 \
 | sed 's/^/<< from studio: /'
```
`nc` listens on 13469 in place of the host. `>>` is the plain text we send to roblox studio (not http, so nothing can be mistaken for a roblox reply), `<<` is what roblox studio sends. then `nc` hangs up.

output:
```
>> to studio:   TEST CONNECTION: roblox studio reached our nc on port 13469
<< from studio: GET /studio HTTP/1.1
<< from studio: Cache-Control: no-cache
<< from studio: Connection: Upgrade
<< from studio: User-Agent: RobloxStudio/WinInet RobloxApp/0.750.0.7502041 (GlobalDist; RobloxDirectDownload)
<< from studio: authorization: Bearer <token>
<< from studio: Host: localhost:13469
<< from studio: Upgrade: websocket
<< from studio: Sec-WebSocket-Key: 57Jp/FYnAaPk9OZq4dFbcQ==
<< from studio: Sec-WebSocket-Version: 13
<< from studio: 
```
(`>>` shows first only because `tee` prints it right away; `nc` sends it after roblox studio connects.)

and the roblox studio log closes it and just retries 3 s later, no hang:
```
2026-12-13T08:07:56.584Z,238.584091,0150,6 [DFLog::WebSocketTraceError] ws: 77 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T08:07:59.618Z,241.618256,0128,6 [DFLog::WebSocketTraceError] ws: 78 url: http://localhost:13469/studio error: Connection closed during ws upgrade
2026-12-13T08:08:02.650Z,244.650391,0158,6 [DFLog::WebSocketTraceError] ws: 79 url: http://localhost:13469/studio error: HttpError: ConnectFail
```

### what to expect when sending 101
this is what should happen when the real host (`StudioMCP.exe`) answers roblox studio, going by the websocket standard and the host's own messages (`Handshake complete`, `Received … tools from WS host`, `Tools cached`):

1. roblox studio sends the upgrade (same request as the `nc` test above).
2. the host answers `101 Switching Protocols` with `sec-websocket-accept` (same as the curl test above).
3. roblox studio checks `sec-websocket-accept`, and the connection is now a websocket.
4. the host sends the json-rpc `initialize` right away (the frame curl received above).
5. roblox studio answers it with its capabilities, then hands over its tools.
6. the host caches them (`tools-cache.json` next to `auth.token`), and the mcp client's `tools/list` returns the tools instead of `[]`.
7. roblox studio's status bar should change from "no clients connected" to a connected client.

what actually happens under vinegar: roblox studio stops at step 3. its log shows nothing for that attempt (`ws: 22` silent ~28 s instead of 3), the host gets no answer to `initialize`, `tools/list` stays `[]` (`Timed out waiting for tools to become available`), and then either:
- the bridge is stopped → `Failed ws recv upgrade … Connection reset by peer`, roblox studio recovers, or
- it stays stuck → `StudioHangMonitor … MainThreadHangs`, the log ends, vinegar needs `flatpak kill`.

it did get through once for me (2026-12-12, two studios open at the time): one `list_roblox_studios` call answered in ~2.5 s and `tools-cache.json` was written, then every later attempt hung.

###diagnose
the request is fine, the host is fine, and roblox studio handles a closed or failed attempt fine. it only gets stuck reading the websocket upgrade (`101`) and blocks its main thread on it. looks like roblox studio's websocket client (`WinInet` in the user agent) under wine, not the mcp client or `StudioMCP.exe`

---- additional logs to see

when polling:
```
2026-12-13T06:34:12.152Z,63.152431,0128,12 [DFLog::HttpTraceError] CURLINFO_OS_ERRNO: 10061 Unknown error
2026-12-13T06:34:12.152Z,63.152431,0128,12 [DFLog::HttpTraceError] CURLOPT_ERRORBUFFER: Failed to connect to localhost port 13469 after 2 ms: Error
2026-12-13T06:34:12.152Z,63.152431,0154,12 [DFLog::HttpTraceError] HttpResponse(#167 0x140d53e0f8) time:3.6ms (net:3.5ms timeInRetryQueue:0.0ms) error:3 message:HttpError: ConnectFail url:{ "http://localhost:13469/studio" } ip: external:0 numberOfTimesRetried:0
2026-12-13T06:34:12.152Z,63.152431,0154,6 [DFLog::WebSocketTraceError] ws: 19 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:34:15.183Z,66.183846,0128,12 [DFLog::HttpTraceError] CURLINFO_OS_ERRNO: 10061 Unknown error
2026-12-13T06:34:15.183Z,66.183846,0128,12 [DFLog::HttpTraceError] CURLOPT_ERRORBUFFER: Failed to connect to localhost port 13469 after 1 ms: Error
2026-12-13T06:34:15.183Z,66.183846,015c,12 [DFLog::HttpTraceError] HttpResponse(#177 0x1416ad85f8) time:2.2ms (net:2.1ms timeInRetryQueue:0.0ms) error:3 message:HttpError: ConnectFail url:{ "http://localhost:13469/studio" } ip: external:0 numberOfTimesRetried:0
2026-12-13T06:34:15.183Z,66.183846,015c,6 [DFLog::WebSocketTraceError] ws: 20 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:34:18.218Z,69.218025,0128,12 [DFLog::HttpTraceError] CURLINFO_OS_ERRNO: 10061 Unknown error
2026-12-13T06:34:18.218Z,69.218025,0128,12 [DFLog::HttpTraceError] CURLOPT_ERRORBUFFER: Failed to connect to localhost port 13469 after 3 ms: Error
2026-12-13T06:34:18.218Z,69.218025,0154,12 [DFLog::HttpTraceError] HttpResponse(#180 0x13ca31bdf8) time:3.9ms (net:3.8ms timeInRetryQueue:0.0ms) error:3 message:HttpError: ConnectFail url:{ "http://localhost:13469/studio" } ip: external:0 numberOfTimesRetried:0
2026-12-13T06:34:18.218Z,69.218025,0154,6 [DFLog::WebSocketTraceError] ws: 21 url: http://localhost:13469/studio error: HttpError: ConnectFail
```

when it hangs and reset:
```
2026-12-13T06:34:18.218Z,69.218025,0154,6 [DFLog::WebSocketTraceError] ws: 21 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:34:46.791Z,97.791443,0128,6 [DFLog::WebSocketTraceError] ws: 22 url: http://localhost:13469/studio error: Failed ws recv upgrade - err: 56 "Error", curlErrBuf: "Recv failure: Connection reset by peer."
2026-12-13T06:34:49.817Z,100.817253,0150,6 [DFLog::WebSocketTraceError] ws: 23 url: http://localhost:13469/studio error: HttpError: ConnectFail
```

2nd try, when it hangs and needed a flatpak kill:
```
2026-12-13T06:36:06.528Z,177.528854,0150,6 [DFLog::WebSocketTraceError] ws: 48 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:36:09.564Z,180.564590,015c,6 [DFLog::WebSocketTraceError] ws: 49 url: http://localhost:13469/studio error: HttpError: ConnectFail
2026-12-13T06:36:39.501Z,210.501526,0170,6,Warning [FLog::StudioHangMonitor] Hang In Progress. HangId: DDB74492-DABE-488B-9DE3-138DD1E0868F, ServiceId: MainThreadHangs, _mod_faulting_tid: 208, LastTimeAlive: Sun, 13 Dec 2026 06:36:37 GMT
2026-12-13T06:36:40.000Z,211.000870,0244,6,Error [FLog::HangMonitor] Timeout while signaling onHangInProgress
```
