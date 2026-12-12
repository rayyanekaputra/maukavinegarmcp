"""connect a client (enter on the clients tab): pick a method, see the change, apply."""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Static

from .. import clients
from .clipboard import copy
from .style import ACCENT, AMBER, GREEN, RED, diff_text, keys


@dataclass
class Option:
    label: str
    hint: str
    scope: str | None  # claude code scope; none for "snippet"
    write: bool


def options_for(c: clients.Client) -> list[Option]:
    if c.fmt == "claude-cli":
        return [
            Option("user", "every project, just you", "user", True),
            Option("local", "this folder only, just you", "local", True),
            Option("project", "this folder, .mcp.json in git", "project", True),
            Option("snippet", "show the command, i'll run it", None, False),
        ]
    return [
        Option("write it", f"edit {c.config.name if c.config else 'the config'}, backup first", None, True),
        Option("snippet", "show it, i'll paste it myself", None, False),
    ]


class ConnectScreen(ModalScreen[bool]):
    DEFAULT_CSS = f"""
    ConnectScreen {{ align: center middle; }}
    ConnectScreen > Vertical {{
        width: 84;
        height: auto;
        max-height: 90%;
        padding: 0 1;
        border: round {ACCENT};
        border-title-color: {ACCENT};
        border-title-style: bold;
        border-subtitle-align: right;
        background: $surface;
    }}
    #opts {{ height: auto; margin: 1 0; }}
    #preview {{ height: auto; max-height: 20; overflow-y: auto; border: round $foreground 20%;
                border-title-color: $foreground 50%; padding: 0 1; }}
    #result {{ height: auto; margin-top: 1; }}
    """
    BINDINGS = [
        Binding("up,k", "move(-1)", show=False),
        Binding("down,j", "move(1)", show=False),
        Binding("enter", "apply", show=False),
        Binding("y", "copy", show=False),
        Binding("escape,q", "close", show=False),
    ]

    def __init__(self, client: clients.Client) -> None:
        super().__init__()
        self.client = client
        self.cmd = clients.serve_command()
        self.options = options_for(client)
        self.cursor = 0
        self.done = False

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(id="opts")
            yield Static(id="preview")
            yield Static(id="result")

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = f"connect {self.client.name.lower()}"
        self.draw()

    @property
    def opt(self) -> Option:
        return self.options[self.cursor]

    def draw(self) -> None:
        rows = []
        for i, o in enumerate(self.options):
            here = i == self.cursor
            t = Text("▸ " if here else "  ", style="bold")
            t.append(f"{o.label:<10}", style="bold" if here else "")
            t.append(o.hint, style="dim")
            rows.append(t)
        self.query_one("#opts", Static).update(Text("\n").join(rows))

        preview = self.query_one("#preview", Static)
        if self.opt.write:
            try:
                plan = clients.plan_register(self.client, self.cmd, self.opt.scope or "user")
                preview.border_title = "change"
                preview.update(diff_text(plan.diff() or "(no change)"))
            except ValueError as e:
                preview.border_title = "can't write it"
                preview.update(Text(f"{e}\nuse snippet instead.", style=AMBER))
        else:
            preview.border_title = "snippet"
            preview.update(Text(clients.snippet(self.client, self.cmd)))

        pairs = [("↑↓", "method")]
        pairs += [("enter", "apply")] if self.opt.write else []
        pairs += [("y", "copy snippet"), ("esc", "back")]
        self.query_one(Vertical).border_subtitle = keys(*(pairs if not self.done else [("esc", "close")]))

    def action_move(self, step: int) -> None:
        if not self.done:
            self.cursor = max(0, min(len(self.options) - 1, self.cursor + step))
            self.draw()

    def action_copy(self) -> None:
        how = copy(self.app, clients.snippet(self.client, self.cmd))
        self.notify(f"snippet copied ({how})")

    def action_apply(self) -> None:
        if self.done:
            self.dismiss(True)
            return
        if not self.opt.write:
            self.action_copy()
            return
        result = self.query_one("#result", Static)
        try:
            msg = clients.plan_register(self.client, self.cmd, self.opt.scope or "user").apply()
        except (ValueError, RuntimeError) as e:
            result.update(Text(f"✗ {e}", style=RED))
            return
        self.done = True
        t = Text(f"✓ {msg}\n", style=GREEN)
        t.append(f"restart {self.client.name.lower()} or start a new session to pick it up.", style="italic dim")
        result.update(t)
        self.draw()

    def action_close(self) -> None:
        self.dismiss(self.done)
