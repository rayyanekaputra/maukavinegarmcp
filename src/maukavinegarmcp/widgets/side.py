"""the left column: art and credits."""

from __future__ import annotations

from importlib.resources import files

from rich.text import Text
from textual.widgets import Static

BLANK = "⠀"  # braille blank: pads the art without collapsing like a space
ART_W = 15


def load_art() -> list[str]:
    # importlib.resources finds files shipped inside the package, wherever it was installed
    raw = files("maukavinegarmcp").joinpath("assets/art.txt").read_text("utf-8")
    return [line.ljust(ART_W, BLANK) for line in raw.rstrip("\n").splitlines()]


class Side(Static):
    DEFAULT_CSS = """
    Side { width: auto; min-width: 19; padding: 1 4 0 0; }
    """

    def on_mount(self) -> None:
        t = Text()
        for line in load_art():
            t.append(line + "\n")
        t.append("\n")
        t.append("do it here easily.\n", style="dim")
        t.append("\n")
        t.append("created by\nrayyanekaputra\nand opus 5.5", style="dim")
        self.update(t)
