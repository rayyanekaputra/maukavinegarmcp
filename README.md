# maukavinegarmcp

**mauka**: makassar-bahasa dialect for "i want". part of the mauka installer series. i want roblox studio's mcp on linux.

roblox studio has a built-in mcp server, so claude code, codex, gemini cli, antigravity, cursor, zed and friends can poke at your place, read scripts, run luau. on windows it just works. on linux studio runs through [vinegar](https://vinegarhq.org) (wine), and nothing is wired up. maukavinegarmcp wires it up.

## heads up: flatpak vinegar

**mcp is currently broken on the flatpak build of vinegar.** with studio open, starting the bridge (or pressing studio's mcp button while one runs) can hang studio's main thread and freeze vinegar. you'll need to force quit. save your place first if you want to try anyway.

the same vinegar, same wine and same studio version **work fine on a native build** (vinegar built from source, or your distro's package). so the problem looks like it's somewhere in the flatpak sandbox around studio, not in mcp itself. it's tracked upstream in [vinegar#1013](https://github.com/vinegarhq/vinegar/issues/1013).

so for now: use a native vinegar if you want mcp.

## why

studio ships a little `StudioMCP.exe` next to itself. your ai client talks to it over stdio, and studio knocks on it over a local websocket. on windows studio points your client at `mcp.bat`, which starts that exe. on linux there's no `mcp.bat` you can run, so the client has nothing to start.

maukavinegarmcp finds your vinegar install, finds the exe, and runs it with **vinegar's own wine** (never your system wine, that can mess up the studio prefix). your client just runs `maukavinegarmcp serve`.

```
client ──stdio──▶ maukavinegarmcp serve ──stdio──▶ StudioMCP.exe (vinegar's wine) ◀──websocket── roblox studio
```

closing your client stops only the bridge. studio keeps running.

## what you get

- **detection:** vinegar and sober from flatpak, native packages (pacman, dpkg, rpm), appimage, or a folder you point at. nothing gets launched to find them.
- **health:** studio version, vinegar's wine (kombucha), the prefix, `StudioMCP.exe`, whether studio is open.
- **clients:** finds claude code, claude desktop, codex, gemini cli, antigravity, cursor, windsurf, vs code, cline and zed.
- **connect:** writes the client's config for you. you see the diff first, and the old config gets a `.bak`. configs with comments (zed) are left alone, you get a snippet to paste instead.
- **stats:** sessions, time used, tool calls per tool, errors, live sessions with a breathing red dot.
- **bridge cleanup:** **x** in the tui (or `bridges --kill`) stops leftover `StudioMCP.exe` processes.

## run it

needs linux, python 3.12+, [uv](https://docs.astral.sh/uv/) and vinegar with studio installed.

in studio, turn on **assistant settings › mcp servers › enable studio as mcp server**.

then, from this folder:

```
uv run maukavinegarmcp
```

or install it once so it's on your `PATH`:

```
uv tool install .
maukavinegarmcp
```

pick your client, press **enter**, done. next time your client starts, it starts the bridge by itself.

## keys

| where | keys |
|---|---|
| main | **↑↓** move, **enter** connect, **d** disconnect, **tab** sessions, **r** refresh, **u** uninstall, **q** quit |
| sometimes | **x** kill bridges (while one runs), **?** help (while studio is closed), **l** locate (when vinegar isn't found) |
| connect | pick write or print, **y** copy the snippet |

## without the tui

```
maukavinegarmcp status
maukavinegarmcp clients
maukavinegarmcp connect claude-code --scope user
maukavinegarmcp connect antigravity --method print
maukavinegarmcp disconnect claude-code
maukavinegarmcp stats
maukavinegarmcp bridges --kill
maukavinegarmcp locate vinegar ~/somewhere/vinegar
maukavinegarmcp uninstall --dry-run
```

## what it touches

- settings: `~/.config/maukavinegarmcp/config.toml`
- stats: `~/.local/state/maukavinegarmcp/stats.db`
- your clients' configs, only when you connect one (backed up first)

nothing is ever written inside the wine prefix or vinegar's data folder.

## uninstall

**u** in the tui, or `maukavinegarmcp uninstall`. it removes `roblox-studio` from every client it's in, the settings and stats folders, and the uv tool. vinegar, studio, the prefix and your config backups stay.

## dev

```
uv run python -m unittest discover -s . -p 'test_*.py'     # tests
```

python + textual, nothing else at runtime. see [AGENTS.md](AGENTS.md) for the full spec and the freeze notes.

## not yet

the flatpak freeze, other distros' vinegar packages (flatpak and a source build are what's tested), knowing whether studio's mcp toggle is on, cline / vscodium config paths.

---

created by rayyanekaputra and opus 5.5
