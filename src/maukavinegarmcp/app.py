"""textual app, the main screen, keybindings."""

from __future__ import annotations

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import ContentSwitcher, Static

from . import bridges, clients, detect, health, stats
from .widgets.clients_list import ClientsList
from .widgets.connect_screen import ConnectScreen
from .widgets.health_box import HealthBox
from .widgets.popups import DisconnectScreen, KillScreen, LocateScreen, StudioHelp, UninstallScreen
from .widgets.sessions import SessionsView
from .widgets.side import Side
from .widgets.style import GREEN, keys

DESCRIPTION = "mean `i want` in makassar-bahasa dialect."
TABS = ["clients", "sessions"]
MIN_W_WITH_SIDE = 80  # narrower terminals hide the art
MIN_H_WITH_SIDE = 22


class MainScreen(Screen):
    AUTO_FOCUS = None  # keys go to the screen
    BINDINGS = [
        Binding("up,k", "move(-1)", show=False),
        Binding("down,j", "move(1)", show=False),
        Binding("enter", "connect", show=False),
        Binding("d", "disconnect", show=False),
        Binding("tab", "switch_tab", show=False, priority=True),
        Binding("r", "refresh", show=False),
        Binding("u", "uninstall", show=False),
        Binding("x", "kill", show=False),
        Binding("l", "locate", show=False),
        Binding("question_mark", "help", show=False),
        Binding("q", "app.quit", show=False),
    ]

    tab = "clients"

    def __init__(self) -> None:
        super().__init__()
        self.report: health.Report | None = None
        self.running = False
        self.live = 0
        self.nbridges = 0

    def compose(self) -> ComposeResult:
        with Vertical(id="frame"):
            with Horizontal(id="body"):
                yield Side(id="side")
                with VerticalScroll(id="right"):
                    yield HealthBox(id="health")
                    yield Static(id="tabs")
                    with ContentSwitcher(initial="clients", id="pages"):
                        yield ClientsList(id="clients")
                        yield SessionsView(id="sessions")

    def on_mount(self) -> None:
        self.nbridges = len(bridges.find())
        self.draw_title()
        self.draw_tabs()
        self.refresh_footer()
        self.load_health()
        self.load_clients()
        self.set_interval(3, self.poll)

    # ------------------------------------------------------------ data

    @property
    def clist(self) -> ClientsList:
        return self.query_one(ClientsList)

    @work(thread=True, exclusive=True, group="health")
    def load_health(self) -> None:
        r = health.gather()
        self.app.call_from_thread(self.show_health, r)

    def show_health(self, r: health.Report) -> None:
        self.report = r
        self.running = r.running
        self.query_one(HealthBox).show(health.checks(r, tui=True))
        self.draw_title()
        self.refresh_footer()

    @work(thread=True, exclusive=True, group="clients")
    def load_clients(self) -> None:
        # `claude mcp get` takes a second or two, so this runs off the ui thread
        rows = clients.detect()
        self.app.call_from_thread(self.show_clients, rows)

    def show_clients(self, rows) -> None:
        self.clist.set_rows(rows)
        self.refresh_footer()

    def poll(self) -> None:
        """cheap checks every few seconds: is studio open, how many live sessions."""
        running = detect.studio_running()
        live = len(self.query_one(SessionsView).live)
        nb = len(bridges.find())
        if nb != self.nbridges:
            self.nbridges = nb
            self.refresh_footer()
        if running != self.running:
            self.load_health()  # studio opened or closed: redo the health box
        if (running, live) != (self.running, self.live):
            self.running, self.live = running, live
            self.draw_title()
            self.refresh_footer()

    # ------------------------------------------------------------ drawing

    def on_resize(self) -> None:
        self.query_one("#side").display = (self.size.width >= MIN_W_WITH_SIDE
                                           and self.size.height >= MIN_H_WITH_SIDE)

    def draw_title(self) -> None:
        title = f"[b]maukavinegarmcp[/b] ── [dim]{DESCRIPTION}[/dim] ── "
        title += f"[{GREEN}]●[/] studio open" if self.running else "[dim]○ studio closed[/dim]"
        if self.live:
            title += f" · [b]{self.live} live[/b]"
        self.query_one("#frame").border_title = title

    def draw_tabs(self) -> None:
        parts = [f"[b]\\[ {n} ][/b]" if n == self.tab else f"[dim]  {n}  [/dim]" for n in TABS]
        self.query_one("#tabs", Static).update(" ".join(parts))

    def refresh_footer(self) -> None:
        other = TABS[1 - TABS.index(self.tab)]
        if self.tab == "clients":
            pairs = [("↑↓", "move")]
            sel = self.clist.selected()
            if sel:
                pairs.append(("enter", "connect"))
                if sel[2]:
                    pairs.append(("d", "disconnect"))
        else:
            pairs = []
        pairs += [("tab", other), ("r", "refresh")]
        if self.nbridges:
            pairs.append(("x", "kill bridges"))
        pairs.append(("u", "uninstall"))
        if self.report and not self.report.vinegar:
            pairs.append(("l", "locate"))
        if not self.running:
            pairs.append(("?", "help"))
        pairs.append(("q", "quit"))
        self.query_one("#frame").border_subtitle = keys(*pairs)

    # ------------------------------------------------------------ actions

    def action_move(self, step: int) -> None:
        if self.tab == "clients":
            self.clist.move(step)
            self.refresh_footer()
        else:
            self.query_one("#right").scroll_relative(y=step)

    def action_switch_tab(self) -> None:
        self.tab = TABS[1 - TABS.index(self.tab)]
        self.query_one(ContentSwitcher).current = self.tab
        if self.tab == "sessions":
            self.query_one(SessionsView).reload()
        self.draw_tabs()
        self.refresh_footer()

    def _after_change(self, changed: bool | None) -> None:
        if changed:
            self.clist.rows = None  # show "looking…" while it re-checks
            self.clist.refresh(layout=True)
            self.load_clients()

    def action_connect(self) -> None:
        sel = self.clist.selected() if self.tab == "clients" else None
        if sel:
            self.app.push_screen(ConnectScreen(sel[0]), self._after_change)

    def action_disconnect(self) -> None:
        sel = self.clist.selected() if self.tab == "clients" else None
        if sel and sel[2]:
            self.app.push_screen(DisconnectScreen(sel[0]), self._after_change)

    def action_refresh(self) -> None:
        self.load_health()
        self._after_change(True)
        self.query_one(SessionsView).reload()

    def action_uninstall(self) -> None:
        def done(removed: bool | None) -> None:
            if removed:
                self.app.exit()
        self.app.push_screen(UninstallScreen(), done)

    def action_kill(self) -> None:
        def done(_killed: bool | None) -> None:
            self.nbridges = len(bridges.find())
            self.refresh_footer()
            self.query_one(SessionsView).reload()
        self.app.push_screen(KillScreen(), done)

    def action_locate(self) -> None:
        if self.report and not self.report.vinegar:
            self.app.push_screen(LocateScreen(), lambda ok: ok and self.load_health())

    def action_help(self) -> None:
        if not self.running:
            self.app.push_screen(StudioHelp())


class Mauka(App):
    TITLE = "maukavinegarmcp"
    CSS = """
    Screen { background: $background; }
    #frame {
        border: round $foreground 40%;
        border-title-color: $foreground;
        border-subtitle-color: $foreground 80%;
        border-subtitle-align: left;
        padding: 0 1;
    }
    #body { height: 1fr; }
    #right { width: 1fr; padding: 1 0 0 0; scrollbar-size-vertical: 1; }
    #tabs { height: 1; margin: 1 0; }
    #pages { height: auto; }
    """

    def on_mount(self) -> None:
        stats.connect().close()  # make sure the state dir and db exist before widgets read them
        self.push_screen(MainScreen())
