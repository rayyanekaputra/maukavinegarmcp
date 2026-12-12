"""the health box: one check per row."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from ..health import Check
from .style import GREEN, RED

NAME_W = 10


def check_row(c: Check) -> Text:
    if c.ok is True:
        mark, style = "✓", f"bold {GREEN}"
    elif c.ok is False:
        mark, style = "✗", f"bold {RED}"
    else:
        mark, style = "●", "dim"
    t = Text()
    t.append(mark, style=style)
    t.append(f" {c.name:<{NAME_W}}")
    t.append(c.detail, style="dim")
    return t


class HealthBox(Static):
    DEFAULT_CSS = """
    HealthBox {
        width: auto;
        min-width: 44;
        height: auto;
        border: round $foreground 30%;
        border-title-color: $foreground 60%;
        padding: 0 1;
    }
    """

    def on_mount(self) -> None:
        self.border_title = "health"
        self.update(Text("checking…", style="dim italic"))

    def show(self, checks: list[Check]) -> None:
        self.update(Text("\n").join(check_row(c) for c in checks))
