"""the clients tab: every known mcp client, installed ones first."""

from __future__ import annotations

from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

from ..clients import Client
from .style import AMBER, GREEN

NAME_W = 18


class ClientsList(Widget):
    DEFAULT_CSS = """
    ClientsList { height: auto; padding: 0 0 0 1; }
    """

    # a reactive attribute re-renders the widget whenever it changes
    cursor: reactive[int] = reactive(0)
    version: reactive[int] = reactive(0, layout=True)

    def __init__(self, **kw) -> None:
        super().__init__(**kw)
        self.rows: list[tuple[Client, bool, bool | None]] | None = None  # none = still looking

    def set_rows(self, rows: list[tuple[Client, bool, bool | None]]) -> None:
        # installed first, keeping the built-in order inside each group
        self.rows = sorted(rows, key=lambda r: not r[1])
        self.cursor = min(self.cursor, max(len(self.rows) - 1, 0))
        self.version += 1

    def selected(self) -> tuple[Client, bool, bool | None] | None:
        return self.rows[self.cursor] if self.rows else None

    def move(self, step: int) -> None:
        if self.rows:
            self.cursor = max(0, min(len(self.rows) - 1, self.cursor + step))

    @staticmethod
    def state(c: Client, installed: bool, reg: bool | None) -> Text:
        if not installed:
            return Text("─ not installed", style="dim")
        if reg is True:
            return Text("● registered", style=f"bold {GREEN}")
        if reg is False:
            return Text("○ not registered", style="dim")
        if c.fmt == "claude-cli":
            return Text("? couldn't ask claude", style=AMBER)
        return Text("! config has comments", style=AMBER)

    def render(self) -> Text:
        if self.rows is None:
            return Text("looking for mcp clients…", style="dim italic")
        lines = []
        for i, (c, installed, reg) in enumerate(self.rows):
            here = i == self.cursor
            t = Text("▸ " if here else "  ", style="bold")
            name_style = "bold" if here else ("" if installed else "dim")
            t.append(f"{c.name.lower():<{NAME_W}}", style=name_style)
            t.append_text(self.state(c, installed, reg))
            lines.append(t)
        return Text("\n").join(lines)
