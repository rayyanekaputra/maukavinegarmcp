"""maukavinegarmcp: mauka (Makassar: "I want") Roblox Studio MCP on Linux."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table

from . import __version__, clients, config, detect, stats

out = Console()
err = Console(stderr=True)

OK, BAD, WARN = "[green]✓[/]", "[red]✗[/]", "[yellow]–[/]"


def _dur(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m" if h else f"{m}m {s}s" if m else f"{s}s"


def _ago(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- detection

def _ask_custom(app: str) -> None:
    if not sys.stdin.isatty():
        return
    out.print(f"\n[yellow]No {app.title()} install found.[/]")
    if not Confirm.ask(f"Is {app.title()} installed somewhere custom?", default=False):
        return
    hint = "folder containing kombucha/, prefixes/, versions/" if app == "vinegar" else "Sober's data folder"
    path = Prompt.ask(f"Path to {app.title()}'s data dir ({hint})")
    p = Path(path).expanduser()
    if not p.is_dir():
        out.print(f"[red]{p} is not a directory; not saved.[/]")
        return
    config.set(f"{app}_data_dir", str(p))
    out.print(f"Saved to {config.CONFIG_FILE}")


def _installs(interactive: bool) -> list[detect.Install]:
    installs = detect.find_installs()
    if interactive:
        for app in ("vinegar", "sober"):
            if not any(i.app == app for i in installs):
                _ask_custom(app)
        installs = detect.find_installs()
    return installs


def _choose_vinegar(installs: list[detect.Install], interactive: bool) -> detect.Install | None:
    vinegars = [i for i in installs if i.app == "vinegar"]
    chosen = detect.pick_vinegar(installs)
    if interactive and len(vinegars) > 1 and not config.get("vinegar_location"):
        out.print("\nMore than one Vinegar install found:")
        for n, v in enumerate(vinegars, 1):
            out.print(f"  {n}. {v.label}  {v.location}")
        k = IntPrompt.ask("Use which one", choices=[str(n) for n in range(1, len(vinegars) + 1)], default=1)
        chosen = vinegars[k - 1]
        config.set("vinegar_location", chosen.location)
    return chosen


# ---------------------------------------------------------------- commands

def cmd_status(_args=None, interactive: bool = True) -> detect.StudioEnv | None:
    installs = _installs(interactive)

    t = Table(title="Roblox on Linux", title_justify="left", show_lines=False)
    t.add_column("App")
    t.add_column("Install type")
    t.add_column("Version")
    t.add_column("Location", overflow="fold")
    for app in ("vinegar", "sober"):
        rows = [i for i in installs if i.app == app]
        if not rows:
            t.add_row(app.title(), "[dim]not found[/]", "", "")
        for i in rows:
            t.add_row(app.title(), i.kind, i.version or "?", i.location)
    out.print(t)

    vinegar = _choose_vinegar(installs, interactive)
    if not vinegar:
        out.print(Panel("Roblox Studio's MCP server needs [bold]Vinegar[/]. Sober runs the Roblox player only, "
                        "so it has no Studio and no MCP.", border_style="yellow"))
        return None

    env = detect.studio_env(vinegar)
    running = detect.studio_running()
    s = Table(title=f"Studio via {vinegar.label}", title_justify="left", show_header=False)
    s.add_column(width=2)
    s.add_column("Item")
    s.add_column("Value", overflow="fold")
    s.add_row(OK if env.studio_version else BAD, "Studio version", env.studio_version or "not installed")
    s.add_row(OK if env.wine else BAD, "Wine (kombucha)", str(env.wine.resolve() if env.wine else "missing"))
    s.add_row(OK if env.prefix else BAD, "Prefix", str(env.prefix or "missing"))
    s.add_row(OK if env.exe else BAD, "StudioMCP.exe", str(env.exe or "missing"))
    s.add_row(OK if running else WARN, "Studio running", "yes" if running else
              "no (open Studio and enable Assistant Settings › MCP Servers › Enable Studio as MCP server)")
    out.print(s)
    for p in env.problems:
        out.print(f"[red]•[/] {p}")

    db = stats.connect()
    last = stats.summary(db)["last_session"]
    if last:
        end = last["ended"]
        state = f"ended {_ago(end)}" if end else "[green]active now[/]"
        out.print(f"\nLast session: {last['client'] or 'unknown client'}, started {_ago(last['started'])}, {state}")
    return env


def cmd_clients(_args=None) -> list:
    with out.status("Looking for MCP clients…"):
        found = clients.detect()
    t = Table(title="MCP clients", title_justify="left")
    t.add_column("#", justify="right")
    t.add_column("Client")
    t.add_column("Installed")
    t.add_column(f"{clients.SERVER_NAME} registered")
    t.add_column("Config", overflow="fold")
    for n, (c, inst, reg) in enumerate(found, 1):
        regs = WARN if reg is None else (OK if reg else BAD)
        cfg = "claude mcp (CLI)" if c.fmt == "claude-cli" else str(c.config)
        t.add_row(str(n), c.name, OK if inst else "[dim]no[/]", regs if inst else "", cfg if inst else "[dim]" + cfg)
    out.print(t)
    return found


def cmd_connect(args) -> int:
    cmd = clients.serve_command()
    if args.client:
        client = clients.by_key(args.client)
    else:
        found = cmd_clients()
        installed = [c for c, inst, _ in found if inst]
        if not installed:
            out.print("[yellow]No MCP clients detected.[/] Pick one anyway with: maukavinegarmcp connect <client>")
            return 1
        n = IntPrompt.ask("Connect which client (#)", choices=[str(i) for i in range(1, len(found) + 1)])
        client = found[n - 1][0]

    out.print(f"\nServer command clients will run:\n  [cyan]{' '.join(cmd)}[/]\n")

    method = args.method
    if not method:
        out.print("How to connect:")
        out.print("  1. Write it for me (shows the change first, backs up the config)")
        out.print("  2. Just print the snippet, I'll add it myself")
        method = "write" if IntPrompt.ask("Choose", choices=["1", "2"], default=1) == 1 else "print"

    if method == "print":
        out.print(Panel(clients.snippet(client, cmd), title=f"{client.name}", border_style="cyan"))
        return 0

    scope = args.scope
    if client.fmt == "claude-cli" and not scope:
        out.print("Claude Code scope: [bold]user[/] (all projects), [bold]local[/] (this folder, private), "
                  "[bold]project[/] (this folder, .mcp.json in git)")
        scope = Prompt.ask("Scope", choices=["user", "local", "project"], default="user")

    try:
        plan = clients.plan_register(client, cmd, scope or "user")
    except ValueError as e:
        out.print(f"[yellow]{e}[/]\nAdd this yourself:")
        out.print(Panel(clients.snippet(client, cmd), border_style="cyan"))
        return 1

    out.print(Panel(plan.diff() or "(no change)", title="Planned change", border_style="cyan"))
    if not args.yes and not Confirm.ask("Apply?", default=True):
        out.print("Nothing changed.")
        return 1
    try:
        out.print(f"{OK} {plan.apply()}")
    except RuntimeError as e:
        out.print(f"{BAD} {e}")
        return 1
    out.print(f"Restart {client.name} (or start a new session) to pick it up. Studio must be open for tools to appear.")
    return 0


def cmd_serve(args) -> int:
    from .proxy import Proxy, log

    installs = detect.find_installs()
    vinegar = detect.pick_vinegar(installs)
    if not vinegar:
        log("no Vinegar install found (Sober can't host Studio). Run `maukavinegarmcp status` to set a custom path.")
        return 1
    env = detect.studio_env(vinegar)
    if not env.ok:
        for p in env.problems:
            log(p)
        return 1
    passthrough = args.args or ["--stdio"]
    return Proxy(env, passthrough).run()


def cmd_stats(args) -> int:
    db = stats.connect()
    s = stats.summary(db, stats.parse_since(args.since))
    if args.json:
        print(json.dumps(s, indent=2, default=str))
        return 0
    if not s["sessions"]:
        out.print("No sessions recorded yet. They're logged whenever a client runs the server.")
        return 0

    span = f" in the last {args.since}" if args.since else ""
    head = Table.grid(padding=(0, 3))
    head.add_row("Sessions", str(s["sessions"]), "Total time", _dur(s["total_seconds"]))
    head.add_row("Avg session", _dur(s["avg_seconds"]), "Errors", str(s["errors"]))
    head.add_row("Messages in/out", f"{s['messages_in']} / {s['messages_out']}",
                 "Data in/out", f"{s['bytes_in'] / 1024:.1f} / {s['bytes_out'] / 1024:.1f} KiB")
    out.print(Panel(head, title=f"maukavinegarmcp stats{span}", title_align="left"))

    if s["tools"]:
        t = Table(title="Tool calls", title_justify="left")
        for col in ("Tool", "Calls", "Avg", "Max", "Errors"):
            t.add_column(col, justify="left" if col == "Tool" else "right")
        for r in s["tools"]:
            t.add_row(r["tool"] or "?", str(r["n"]), f"{(r['avg_ms'] or 0):.0f} ms",
                      f"{(r['max_ms'] or 0):.0f} ms", str(r["errors"] or 0))
        out.print(t)

    c = Table(title="By client", title_justify="left")
    c.add_column("Client")
    c.add_column("Sessions", justify="right")
    c.add_column("Time", justify="right")
    for r in s["clients"]:
        c.add_row(r["client"], str(r["n"]), _dur(r["total"] or 0))
    out.print(c)

    if s["slowest"]:
        out.print("Slowest calls: " + ", ".join(f"{r['tool']} {r['duration_ms']:.0f} ms" for r in s["slowest"]))
    return 0


def cmd_locate(args) -> int:
    if args.reset:
        for k in ("vinegar_data_dir", "sober_data_dir", "vinegar_location"):
            config.set(k, None)
        out.print("Custom paths cleared.")
        return 0
    if not args.path:
        _ask_custom(args.app)
        return 0
    p = Path(args.path).expanduser()
    if not p.is_dir():
        out.print(f"[red]{p} is not a directory[/]")
        return 1
    config.set(f"{args.app}_data_dir", str(p))
    out.print(f"Saved {args.app} data dir: {p}")
    return 0


def _uv_tool_installed() -> bool:
    uv = shutil.which("uv")
    if not uv:
        return False
    r = subprocess.run([uv, "tool", "list"], capture_output=True, text=True)
    return any(line.split()[:1] == ["maukavinegarmcp"] for line in r.stdout.splitlines())


def cmd_uninstall(args) -> int:
    """Undo everything maukavinegarmcp set up. Never touches Vinegar, Studio or the wine prefix."""
    with out.status("Checking what's installed…"):
        registered = [c for c, inst, reg in clients.detect() if inst and reg]
        tool = _uv_tool_installed()
    dirs = [d for d in (config.CONFIG_DIR, config.STATE_DIR) if d.exists()]
    if args.keep_stats:
        dirs = [d for d in dirs if d != config.STATE_DIR]

    t = Table(title="maukavinegarmcp uninstall will remove", title_justify="left", show_header=False)
    t.add_column()
    t.add_column(overflow="fold")
    for c in registered:
        t.add_row(f"{clients.SERVER_NAME} from", c.name)
    for d in dirs:
        t.add_row("folder", f"{d}" + ("  [dim](stats)[/]" if d == config.STATE_DIR else "  [dim](settings)[/]"))
    if tool:
        t.add_row("uv tool", "maukavinegarmcp (and its ~/.local/bin link)")
    if not t.row_count:
        out.print("Nothing to uninstall.")
        return 0
    out.print(t)
    out.print("[dim]Kept: Vinegar, Sober, Studio, the wine prefix, config backups (*.bak), and this source folder.[/]")
    if args.dry_run:
        return 0
    if not args.yes and not Confirm.ask("Uninstall?", default=False):
        out.print("Nothing changed.")
        return 1

    failed = 0
    for c in registered:
        try:
            out.print(f"{OK} {c.name}: {clients.plan_unregister(c).apply()}")
        except (ValueError, RuntimeError) as e:
            failed += 1
            out.print(f"{BAD} {c.name}: {e}")
    for d in dirs:
        shutil.rmtree(d)
        out.print(f"{OK} removed {d}")
    if tool:
        # Last: the running process keeps working after its files are gone.
        r = subprocess.run(["uv", "tool", "uninstall", "maukavinegarmcp"], capture_output=True, text=True)
        if r.returncode == 0:
            out.print(f"{OK} uv tool uninstalled")
        else:
            failed += 1
            out.print(f"{BAD} uv tool uninstall: {(r.stderr or r.stdout).strip()}")
    out.print("Done." if not failed else f"[yellow]Done, with {failed} problem(s) above.[/]")
    return 1 if failed else 0


def menu() -> int:
    out.print(Panel.fit(f"[bold]maukavinegarmcp[/] {__version__}  ·  [dim]mauka = \"I want\" (Makassar)[/]\n"
                        "Roblox Studio MCP for Linux, through Vinegar", border_style="magenta"))
    cmd_status()
    if not sys.stdin.isatty():
        return 0
    out.print("\n  1. MCP clients   2. Connect a client   3. Stats   4. Uninstall   q. Quit")
    choice = Prompt.ask("Choose", choices=["1", "2", "3", "4", "q"], default="q")
    ns = argparse.Namespace(client=None, method=None, scope=None, yes=False, since=None, json=False,
                            keep_stats=False, dry_run=False)
    return {"1": lambda: (cmd_clients(), 0)[1], "2": lambda: cmd_connect(ns), "3": lambda: cmd_stats(ns),
            "4": lambda: cmd_uninstall(ns),
            "q": lambda: 0}[choice]()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="maukavinegarmcp", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("status", help="show Vinegar/Sober installs and Studio MCP status")
    sub.add_parser("clients", help="list MCP clients and whether roblox-studio is registered")

    c = sub.add_parser("connect", help="register roblox-studio with an MCP client")
    c.add_argument("client", nargs="?", choices=[x.key for x in clients.CLIENTS])
    c.add_argument("--method", choices=["write", "print"])
    c.add_argument("--scope", choices=["user", "local", "project"], help="Claude Code scope")
    c.add_argument("-y", "--yes", action="store_true", help="apply without asking")

    s = sub.add_parser("serve", help="run the MCP stdio proxy (clients launch this)")
    s.add_argument("args", nargs=argparse.REMAINDER, help="passed to StudioMCP.exe (default: --stdio)")

    st = sub.add_parser("stats", help="usage stats")
    st.add_argument("--since", help="e.g. 30m, 12h, 7d")
    st.add_argument("--json", action="store_true")

    loc = sub.add_parser("locate", help="point at a custom Vinegar/Sober data dir")
    loc.add_argument("app", choices=["vinegar", "sober"], nargs="?", default="vinegar")
    loc.add_argument("path", nargs="?")
    loc.add_argument("--reset", action="store_true", help="forget custom paths and choices")

    u = sub.add_parser("uninstall", help="remove registrations, settings, stats and the uv tool")
    u.add_argument("--keep-stats", action="store_true", help="keep ~/.local/state/maukavinegarmcp")
    u.add_argument("--dry-run", action="store_true", help="only show what would be removed")
    u.add_argument("-y", "--yes", action="store_true", help="don't ask")

    args = p.parse_args(argv)
    try:
        if args.cmd is None:
            return menu()
        if args.cmd == "status":
            cmd_status()
            return 0
        if args.cmd == "clients":
            cmd_clients()
            return 0
        return {"connect": cmd_connect, "serve": cmd_serve, "stats": cmd_stats, "locate": cmd_locate,
                "uninstall": cmd_uninstall}[args.cmd](args)
    except KeyboardInterrupt:
        err.print("\ninterrupted")
        return 130


if __name__ == "__main__":
    sys.exit(main())
