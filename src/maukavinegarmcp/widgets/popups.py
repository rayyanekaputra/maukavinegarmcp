"""popups: disconnect, uninstall, kill bridges, studio help, locate."""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from .. import bridges, clients, config, uninstall
from .style import ACCENT, AMBER, GREEN, RED, diff_text, keys


def _box_css(name: str, color: str, width: int = 70) -> str:
    return f"""
    {name} {{ align: center middle; }}
    {name} > Vertical {{
        width: {width};
        height: auto;
        max-height: 90%;
        padding: 0 1;
        border: round {color};
        border-title-color: {color};
        border-title-style: bold;
        border-subtitle-align: right;
        background: $surface;
    }}
    """


class DisconnectScreen(ModalScreen[bool]):
    DEFAULT_CSS = _box_css("DisconnectScreen", ACCENT, 84)
    BINDINGS = [Binding("enter", "apply", show=False), Binding("escape,q", "close", show=False)]

    def __init__(self, client: clients.Client) -> None:
        super().__init__()
        self.client = client
        self.done = False
        self.plan: clients.Plan | None = None

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(id="body")

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = f"disconnect {self.client.name.lower()}"
        body = self.query_one("#body", Static)
        try:
            self.plan = clients.plan_unregister(self.client)
            t = Text("\n")
            t.append_text(diff_text(self.plan.diff() or "(no change)"))
            t.append("\n\nstudio keeps running. only this client stops seeing it.\n", style="italic dim")
            body.update(t)
            box.border_subtitle = keys(("enter", "remove"), ("esc", "back"))
        except ValueError as e:
            body.update(Text(f"\n{e}\n", style=AMBER))
            box.border_subtitle = keys(("esc", "back"))

    def action_apply(self) -> None:
        if self.done or not self.plan:
            self.dismiss(self.done)
            return
        body = self.query_one("#body", Static)
        try:
            body.update(Text(f"\n✓ {self.plan.apply()}\n", style=GREEN))
            self.done = True
        except RuntimeError as e:
            body.update(Text(f"\n✗ {e}\n", style=RED))
        self.query_one(Vertical).border_subtitle = keys(("esc", "close"))

    def action_close(self) -> None:
        self.dismiss(self.done)


class UninstallScreen(ModalScreen[bool]):
    """amber, like logski's kernel popup. dismisses true once something was removed."""

    DEFAULT_CSS = _box_css("UninstallScreen", AMBER)
    BINDINGS = [Binding("enter", "apply", show=False), Binding("escape,q", "close", show=False)]

    def __init__(self) -> None:
        super().__init__()
        self.plan: uninstall.Plan | None = None
        self.done = False

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(Text("\nchecking what's installed…\n", style="dim italic"), id="body")

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = "! uninstall maukavinegarmcp"
        box.border_subtitle = keys(("esc", "back"))
        self.load()

    @work(thread=True)
    def load(self) -> None:
        # clients.detect() asks `claude mcp get`, which takes a moment: keep the ui responsive
        p = uninstall.plan()
        self.app.call_from_thread(self.show_plan, p)

    def show_plan(self, p: uninstall.Plan) -> None:
        self.plan = p
        body = self.query_one("#body", Static)
        box = self.query_one(Vertical)
        if p.empty:
            body.update(Text("\nnothing to uninstall.\n", style="dim"))
            return
        t = Text("\nthis removes:\n\n")
        for kind, what in p.lines():
            t.append(f"  {kind:<9}", style="dim")
            t.append(what + "\n", style="bold")
        t.append(f"\n{uninstall.KEPT}\n", style="dim")
        body.update(t)
        box.border_subtitle = keys(("enter", "uninstall"), ("esc", "back"))

    def action_apply(self) -> None:
        if self.done:
            self.dismiss(True)
            return
        if not self.plan or self.plan.empty:
            return
        t = Text("\n")
        for ok, msg in uninstall.run(self.plan):
            t.append(("✓ " if ok else "✗ ") + msg + "\n", style=GREEN if ok else RED)
        t.append("\nbye.\n", style="italic dim")
        self.query_one("#body", Static).update(t)
        self.query_one(Vertical).border_subtitle = keys(("enter", "quit"))
        self.done = True

    def action_close(self) -> None:
        if self.done:
            self.dismiss(True)
        else:
            self.dismiss(False)


class KillScreen(ModalScreen[bool]):
    """amber: stop every StudioMCP.exe bridge. studio itself keeps running."""

    DEFAULT_CSS = _box_css("KillScreen", AMBER, 84)
    BINDINGS = [Binding("enter", "apply", show=False), Binding("escape,q", "close", show=False)]

    def __init__(self) -> None:
        super().__init__()
        self.done = False
        self.found: list[bridges.Bridge] = []

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(id="body")

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = "! kill bridges"
        self.found = bridges.find()
        if not self.found:
            self.query_one("#body", Static).update(Text("\nno bridges running.\n", style="dim"))
            box.border_subtitle = keys(("esc", "back"))
            return
        t = Text("\n")
        for b in self.found:
            t.append(f"  {b.pid:>7}  ", style="dim")
            t.append("orphan    " if b.orphan else "in use    ", style=AMBER if b.orphan else "bold")
            t.append(b.cmd.rsplit("/", 1)[-1][:50] + "\n", style="dim")
        t.append("\nclients using a bridge lose roblox-studio until they reconnect.\n"
                 "studio keeps running.\n", style="italic dim")
        self.query_one("#body", Static).update(t)
        box.border_subtitle = keys(("enter", "kill all"), ("esc", "back"))

    def action_apply(self) -> None:
        if self.done or not self.found:
            self.dismiss(self.done)
            return
        stopped, left = bridges.stop_all()
        body = self.query_one("#body", Static)
        if left:
            body.update(Text(f"\n✗ still running: {left}\n", style=RED))
        else:
            body.update(Text(f"\n✓ stopped {len(stopped)} bridge process(es).\n", style=GREEN))
        self.done = True
        self.query_one(Vertical).border_subtitle = keys(("esc", "close"))

    def action_close(self) -> None:
        self.dismiss(self.done)


def studio_help_text() -> Text:
    t = Text("\n")
    t.append("roblox studio is the mcp server. maukavinegarmcp only runs the\n"
             "small bridge (StudioMCP.exe) that your client talks to. without\n"
             "studio open, clients connect fine but see no tools.\n\n")
    t.append("to turn it on:\n")
    t.append("  1. open studio through vinegar\n", style="bold")
    t.append("  2. assistant settings › mcp servers\n", style="bold")
    t.append("  3. enable studio as mcp server\n", style=f"bold {ACCENT}")
    t.append("\nclosing a client stops only its bridge. studio keeps running.\n", style="dim")
    return t


class StudioHelp(ModalScreen[None]):
    DEFAULT_CSS = _box_css("StudioHelp", AMBER)
    BINDINGS = [Binding("escape,enter,q,question_mark", "close", show=False)]

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(studio_help_text())

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = "! studio is closed"
        box.border_subtitle = keys(("esc", "close"))

    def action_close(self) -> None:
        self.dismiss(None)


class LocateScreen(ModalScreen[bool]):
    """point at a custom vinegar data dir."""

    DEFAULT_CSS = _box_css("LocateScreen", ACCENT) + """
    LocateScreen Input { margin: 1 0 0 0; }
    LocateScreen #msg { height: auto; margin-bottom: 1; }
    """
    BINDINGS = [Binding("escape", "close", show=False)]

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(Text("\nno vinegar found. where is its data folder?\n"
                              "it holds kombucha/, prefixes/ and versions/.", style=""))
            yield Input(placeholder="~/.local/share/vinegar", id="path")
            yield Static(id="msg")

    def on_mount(self) -> None:
        box = self.query_one(Vertical)
        box.border_title = "locate vinegar"
        box.border_subtitle = keys(("enter", "save"), ("esc", "back"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        p = Path(event.value.strip() or "~/.local/share/vinegar").expanduser()
        missing = [d for d in ("prefixes", "versions") if not (p / d).is_dir()]
        if not p.is_dir() or missing:
            why = "not a folder" if not p.is_dir() else f"no {' or '.join(missing)} inside"
            self.query_one("#msg", Static).update(Text(f"✗ {p}: {why}", style=RED))
            return
        config.set("vinegar_data_dir", str(p))
        self.dismiss(True)

    def action_close(self) -> None:
        self.dismiss(False)
