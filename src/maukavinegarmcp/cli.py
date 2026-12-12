"""plain cli: the same features without the tui.

serve must never print to stdout: stdout is the mcp json stream.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

from . import __version__, bridges, clients, config, health, stats, uninstall

MARK = {True: "✓", False: "✗", None: "●"}


def dur(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m" if h else f"{m}m {s}s" if m else f"{s}s"


def when(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def ask(prompt: str, choices: list[str], default: str | None = None) -> str:
    hint = "/".join(choices) + (f", default {default}" if default else "")
    while True:
        try:
            a = input(f"{prompt} ({hint}): ").strip().lower() or (default or "")
        except EOFError:
            raise SystemExit(1) from None
        if a in choices:
            return a


# ---------------------------------------------------------------- commands

def cmd_status(_args) -> int:
    r = health.gather()
    for i in r.installs:
        print(f"  {i.app:<8} {i.version or '?':<8} {i.kind:<18} {i.location}")
    if not r.installs:
        print("  no vinegar or sober found. point at a custom install: maukavinegarmcp locate vinegar <dir>")
    print()
    for c in health.checks(r):
        print(f"  {MARK[c.ok]} {c.name:<10} {c.detail}")
    for p in (r.env.problems if r.env else []):
        print(f"  ! {p}")
    return 0 if r.ready else 1


def cmd_clients(_args) -> int:
    for c, inst, reg in clients.detect():
        state = "not installed" if not inst else {True: "registered", False: "not registered",
                                                   None: "unknown (config has comments?)"}[reg]
        print(f"  {c.key:<15} {state}")
    return 0


def cmd_connect(args) -> int:
    cmd = clients.serve_command()
    client = clients.by_key(args.client)
    method = args.method or ask("write it for me, or print the snippet", ["write", "print"], "write")
    if method == "print":
        print(clients.snippet(client, cmd))
        return 0
    scope = args.scope or ("user" if client.fmt != "claude-cli" else
                           ask("claude code scope", ["user", "local", "project"], "user"))
    try:
        plan = clients.plan_register(client, cmd, scope)
    except ValueError as e:
        print(f"{e}\nadd this yourself:\n{clients.snippet(client, cmd)}")
        return 1
    print(plan.diff() or "(no change)")
    if not args.yes and ask("apply", ["y", "n"], "y") != "y":
        print("nothing changed.")
        return 1
    try:
        print(f"✓ {plan.apply()}")
    except RuntimeError as e:
        print(f"✗ {e}")
        return 1
    return 0


def cmd_disconnect(args) -> int:
    client = clients.by_key(args.client)
    try:
        plan = clients.plan_unregister(client)
    except ValueError as e:
        print(e)
        return 1
    print(plan.diff() or "(no change)")
    if not args.yes and ask("apply", ["y", "n"], "y") != "y":
        return 1
    try:
        print(f"✓ {plan.apply()}")
    except RuntimeError as e:
        print(f"✗ {e}")
        return 1
    return 0


def cmd_serve(args) -> int:
    from .proxy import Proxy, log

    r = health.gather()
    if not r.vinegar:
        log("no vinegar install found (sober can't host studio). set one with `maukavinegarmcp locate vinegar <dir>`.")
        return 1
    if not r.env or not r.env.ok:
        for p in (r.env.problems if r.env else []):
            log(p)
        return 1
    rc = Proxy(r.env, args.args or ["--stdio"]).run()
    # the stdin pump thread may still be blocked in readline: a normal exit
    # then dies with "could not acquire lock for stdin". leave right away.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(rc)


def cmd_stats(args) -> int:
    db = stats.connect()
    s = stats.summary(db, stats.parse_since(args.since))
    if args.json:
        print(json.dumps(s, indent=2, default=str))
        return 0
    if not s["sessions"]:
        print("no sessions yet. they're recorded whenever a client runs the server.")
        return 0
    print(f"  sessions     {s['sessions']}        total time   {dur(s['total_seconds'])}")
    print(f"  avg session  {dur(s['avg_seconds'])}        errors       {s['errors']}")
    print(f"  messages     {s['messages_in']} in / {s['messages_out']} out")
    if s["tools"]:
        print("\n  tool calls")
        for t in s["tools"]:
            print(f"    {t['tool'] or '?':<28} {t['n']:>5}  avg {t['avg_ms'] or 0:>6.0f} ms  errors {t['errors'] or 0}")
    print("\n  clients")
    for c in s["clients"]:
        print(f"    {c['client']:<28} {c['n']:>5}  {dur(c['total'] or 0)}")
    return 0


def cmd_locate(args) -> int:
    if args.reset:
        for k in ("vinegar_data_dir", "sober_data_dir", "vinegar_location"):
            config.set(k, None)
        print("custom paths cleared.")
        return 0
    p = Path(args.path).expanduser()
    if not p.is_dir():
        print(f"{p} is not a folder")
        return 1
    config.set(f"{args.app}_data_dir", str(p))
    print(f"saved: {args.app} data dir is {p}")
    return 0


def cmd_uninstall(args) -> int:
    p = uninstall.plan(args.keep_stats)
    if p.empty:
        print("nothing to uninstall.")
        return 0
    for kind, what in p.lines():
        print(f"  {kind:<8} {what}")
    print(uninstall.KEPT)
    if args.dry_run:
        return 0
    if not args.yes and ask("uninstall", ["y", "n"], "n") != "y":
        print("nothing changed.")
        return 1
    results = uninstall.run(p)
    for ok, msg in results:
        print(f"  {'✓' if ok else '✗'} {msg}")
    return 0 if all(ok for ok, _ in results) else 1


def cmd_bridges(args) -> int:
    found = bridges.find()
    if not found:
        print("no StudioMCP.exe bridges running.")
        return 0
    for b in found:
        state = "orphan" if b.orphan else f"in use (serve {b.owner})"
        print(f"  {b.pid:>7}  {dur(b.age):>8}  {state:<20} {b.cmd[:70]}")
    orphans = [b for b in found if b.orphan]
    if not args.kill:
        if orphans:
            print(f"{len(orphans)} orphan(s). stop them with `maukavinegarmcp bridges --kill`.")
        return 0
    if not orphans:
        print("no orphans to stop. bridges in use are left alone.")
        return 0
    stopped, left = bridges.stop_orphans()
    print(f"✓ stopped {len(stopped)} orphan(s)" if not left else f"✗ still running: {left}")
    return 1 if left else 0


def run_cli(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="maukavinegarmcp",
                                description="mean `i want` in makassar-bahasa dialect. run with no arguments for the tui.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="vinegar / sober installs and studio health")
    sub.add_parser("clients", help="mcp clients and whether roblox-studio is registered")

    keys = [c.key for c in clients.CLIENTS]
    c = sub.add_parser("connect", help="register roblox-studio with a client")
    c.add_argument("client", choices=keys)
    c.add_argument("--method", choices=["write", "print"])
    c.add_argument("--scope", choices=["user", "local", "project"], help="claude code scope")
    c.add_argument("-y", "--yes", action="store_true")

    d = sub.add_parser("disconnect", help="remove roblox-studio from a client")
    d.add_argument("client", choices=keys)
    d.add_argument("-y", "--yes", action="store_true")

    s = sub.add_parser("serve", help="the mcp stdio proxy (clients run this)")
    s.add_argument("args", nargs=argparse.REMAINDER, help="passed to StudioMCP.exe (default: --stdio)")

    b = sub.add_parser("bridges", help="list StudioMCP.exe bridges; --kill stops orphans")
    b.add_argument("--kill", action="store_true", help="stop bridges no serve owns anymore")

    st = sub.add_parser("stats", help="usage stats")
    st.add_argument("--since", help="e.g. 30m, 12h, 7d")
    st.add_argument("--json", action="store_true")

    loc = sub.add_parser("locate", help="point at a custom vinegar / sober data dir")
    loc.add_argument("app", choices=["vinegar", "sober"])
    loc.add_argument("path", nargs="?", default=".")
    loc.add_argument("--reset", action="store_true", help="forget custom paths")

    u = sub.add_parser("uninstall", help="remove registrations, settings, stats and the uv tool")
    u.add_argument("--keep-stats", action="store_true")
    u.add_argument("--dry-run", action="store_true")
    u.add_argument("-y", "--yes", action="store_true")

    args = p.parse_args(argv)
    try:
        return {"status": cmd_status, "clients": cmd_clients, "connect": cmd_connect, "disconnect": cmd_disconnect,
                "serve": cmd_serve, "bridges": cmd_bridges, "stats": cmd_stats, "locate": cmd_locate,
                "uninstall": cmd_uninstall}[args.cmd](args)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
