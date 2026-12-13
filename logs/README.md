# logs

redacted excerpts from the studio mcp freeze investigation (2026-12-13), for [vinegarhq/vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013). home paths, user name, roblox user id and the auth token are removed.

## sources

- **studio log** (files 1-3): studio writes it to `%LOCALAPPDATA%\Roblox\logs\`. under the vinegar flatpak that is `~/.var/app/org.vinegarhq.Vinegar/data/vinegar/appdata/Roblox/logs/`, file `0.750.0.7502041_20261213T063309Z_Studio_E8A17_last.log`. timestamps are utc.
- **StudioMCP.exe stderr** (files 4-5): the bridge / host prints rust tracing warnings to stderr. started with `flatpak run --die-with-parent --command=<data>/kombucha/bin/wine --env=WINEPREFIX=<data>/prefixes/studio --env=WINEDEBUG=-all org.vinegarhq.Vinegar <data>/versions/version-1c723b482cbb4ba4/StudioMCP.exe --stdio`, where `<data>` is `~/.var/app/org.vinegarhq.Vinegar/data/vinegar`; probe 1 through `maukavinegarmcp serve`, which runs the same command. the wineserver assertion in file 5 is from the same stderr, as the sandbox exited.
- **python scripts** (files 5-6): small stdlib scripts, one sending http / websocket upgrade requests to `127.0.0.1:13469`, one listening on `127.0.0.1:13469` in place of StudioMCP.exe and printing what studio sends. the auth token (`%LOCALAPPDATA%\Roblox\StudioMCP\auth.token`) is only compared, never printed.

- **native build** (files 9-11): vinegar built from source (`v1.9.4-22-ga8b04c2`, `/usr/bin/vinegar`), data in `~/.local/share/vinegar`. studio logs, StudioMCP.exe stderr and the mcp client's (claude code) log, plus `ss` / `pgrep`.
- **stock tools** (files 7-8): `curl` 8.18 (native `ws://`) and openbsd `nc`, so anyone can redo files 5 and 6 without the python scripts.

each file's first line names its source.

setup for files 1-8: vinegar 1.9.4 flatpak, kombucha 20261129140919, studio version-1c723b482cbb4ba4, one studio, mcp on.

| file | shows |
|---|---|
| `1-studio-polling.log` | studio's harmless `ConnectFail` to `localhost:13469/studio` every 3 s while no host runs |
| `2-studio-probe1-hang-then-reset.log` | a bridge becomes host; studio's upgrade hangs ~25 s, `Failed ws recv upgrade`, studio recovers |
| `3-studio-probe2-freeze.log` | same, then `MainThreadHangs`; the log stops (vinegar frozen) |
| `4-bridge-stderr-studio-open.log` | `StudioMCP.exe --stdio` stderr during both probes |
| `5-host-alone-studio-closed.log` | the host alone: `[AUTH]` 401s, 101 with the token, second bridge joins, wineserver async assertion |
| `6-studio-request-standin.log` | studio's exact `/studio` request, logged by a python stand-in answering 401, plus studio's log reading those 401s fine |
| `7-stock-tools-curl-nc.log` | files 5 and 6 reproduced with stock tools: `curl ws://` against the host (401 / initialize frame), `nc` answering 401 and printing the request |
| `8-studio-reaches-nc-text-reply.log` | studio open: studio reaches `nc` on 13469 (plain-text reply, no fake http status), its request, and its log: `connection closed during ws upgrade`, retry, no hang |
| `9-native-build-works.log` | native build: the host and studio share one wineserver; six studios connect on the first try, no hang; three tool calls answer in 49-78 ms |
| `10-native-studio-first.log` | native build, studio opened first: `ConnectFail` until a bridge starts, then studio joins; the bridge stopped and restarted three times with studio open, clean closes, tool calls answer, no hang |
| `11-native-two-wineservers.log` | native build, studio open, then StudioMCP.exe in `bwrap` with a private `/tmp` (second wineserver on the prefix, like flatpak): studio joins, answers, clean close, no hang |
| `issue-update-final.md` | **final** vinegar#1013 update: statements with logs, the `101` hang tied to the cause. not posted yet |
| `issue-update-short.md` | one-paragraph version of the vinegar#1013 update. **not posted yet** |
| `issue-update-native.md` | draft follow-up comment for vinegar#1013 (native build works). **not posted yet** |
| `issue.md` | the comment as posted on [vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013#issuecomment-7668850983) (2026-12-13) |
| `issue-1013-comment.md` | early draft, superseded by `issue.md` |

see "the freeze" in `AGENTS.md` for the full story.
