"""entry point: `maukavinegarmcp` or `python -m maukavinegarmcp`."""

from __future__ import annotations

import sys


def main() -> None:
    args = sys.argv[1:]
    if args:
        from .cli import run_cli

        sys.exit(run_cli(args))
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("maukavinegarmcp is interactive: run it in a terminal (or see maukavinegarmcp --help).", file=sys.stderr)
        sys.exit(2)
    from .app import Mauka

    Mauka().run()


if __name__ == "__main__":
    main()
