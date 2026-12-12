"""the sessions tab: live sessions on top (breathing dot), then totals, tools and history."""

from __future__ import annotations

import datetime as dt
import time

from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

from .. import stats
from ..cli import dur
from .style import RED


class SessionsView(Widget):
    DEFAULT_CSS = """
    SessionsView { height: auto; padding: 0 0 0 1; }
    """

    tick: reactive[int] = reactive(0)  # bumps twice a second: breathing dot, live timers

    def __init__(self, **kw) -> None:
        super().__init__(**kw)
        self.db = stats.connect()
        self.live: list[dict] = []
        self.summary: dict = {}
        self.recent: list[dict] = []

    def on_mount(self) -> None:
        self.reload()
        self.set_interval(2, self.reload)
        self.set_interval(0.5, self._breathe)

    def _breathe(self) -> None:
        if self.live and self.display:
            self.tick += 1

    def reload(self) -> None:
        self.live = stats.live_sessions(self.db)
        self.summary = stats.summary(self.db)
        self.recent = stats.recent_sessions(self.db, 6)
        self.refresh(layout=True)

    def render(self) -> Text:
        now = time.time()
        out: list[Text] = []

        # live
        if self.live:
            dot = f"bold {RED}" if self.tick % 2 == 0 else f"dim {RED}"
            for s in self.live:
                t = Text("● ", style=dot)
                t.append(f"{(s['client'] or 'connecting…').lower():<20}", style="bold")
                t.append(f"{dur(now - s['started']):>8}  ", style="dim")
                t.append(f"{s['calls']} call{'s' if s['calls'] != 1 else ''}")
                out.append(t)
        else:
            out.append(Text("○ no live session. it starts when a client uses roblox-studio.", style="dim"))
        out.append(Text(""))

        s = self.summary
        if not s.get("sessions"):
            out.append(Text("nothing recorded yet.", style="dim italic"))
            return Text("\n").join(out)

        # totals
        t = Text()
        for label, value in (("sessions", str(s["sessions"])), ("time", dur(s["total_seconds"])),
                             ("avg", dur(s["avg_seconds"])), ("errors", str(s["errors"]))):
            t.append(f"{label} ", style="dim")
            t.append(value, style=f"bold {RED}" if label == "errors" and s["errors"] else "bold")
            t.append("   ")
        out.append(t)
        out.append(Text(""))

        # tools
        if s["tools"]:
            out.append(Text("tools", style="bold"))
            for r in s["tools"][:8]:
                t = Text(f"  {(r['tool'] or '?'):<26}")
                t.append(f"{r['n']:>4}×", style="bold")
                t.append(f"  avg {r['avg_ms'] or 0:>5.0f} ms  max {r['max_ms'] or 0:>6.0f} ms", style="dim")
                if r["errors"]:
                    t.append(f"  {r['errors']} err", style=RED)
                out.append(t)
            out.append(Text(""))

        # recent
        if self.recent:
            out.append(Text("recent", style="bold"))
            for r in self.recent:
                t = Text(f"  {dt.datetime.fromtimestamp(r['started']).strftime('%m-%d %H:%M')}  ", style="dim")
                t.append(f"{(r['client'] or 'unknown').lower():<20}")
                t.append(f"{dur((r['ended'] or now) - r['started']):>8}  ", style="dim")
                t.append(f"{r['calls']} calls", style="dim")
                out.append(t)
        return Text("\n").join(out)
