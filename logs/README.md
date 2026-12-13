# logs

redacted excerpts from the studio mcp freeze investigation (2026-12-13), for [vinegarhq/vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013). home paths, user name, roblox user id and the auth token are removed.

setup: vinegar 1.9.4 flatpak, kombucha 20261129140919, studio version-1c723b482cbb4ba4, one studio, mcp on.

| file | shows |
|---|---|
| `1-studio-polling.log` | studio's harmless `ConnectFail` to `localhost:13469/studio` every 3 s while no host runs |
| `2-studio-probe1-hang-then-reset.log` | a bridge becomes host; studio's upgrade hangs ~25 s, `Failed ws recv upgrade`, studio recovers |
| `3-studio-probe2-freeze.log` | same, then `MainThreadHangs`; the log stops (vinegar frozen) |
| `4-bridge-stderr-studio-open.log` | `StudioMCP.exe --stdio` stderr during both probes |
| `5-host-alone-studio-closed.log` | the host alone: `[AUTH]` 401s, 101 with the token, second bridge joins, wineserver async assertion |
| `6-studio-request-standin.log` | studio's exact `/studio` request, logged by a python stand-in answering 401 |
| `issue-1013-comment.md` | draft comment for the upstream issue |

see "the freeze" in `AGENTS.md` for the full story.
