"""colors and key hints, shared by every widget (same palette as logski and sembunyika)."""

from rich.markup import escape
from rich.text import Text

GREEN = "#87d787"
RED = "#ff5f5f"
AMBER = "#ffaf00"
ACCENT = "#5fafff"


def keys(*pairs: tuple[str, str]) -> str:
    """key in bold, then what it does: `enter connect  esc back`."""
    return "  ".join(f"[b]{escape(k)}[/b] {escape(v)}" for k, v in pairs)


def diff_text(diff: str) -> Text:
    """a unified diff with + green and - red. a `$ cmd` line is shown in the accent color."""
    t = Text()
    for line in diff.splitlines():
        if line.startswith("$ "):
            t.append(line, style=f"bold {ACCENT}")
        elif line.startswith(("+++", "---")):
            t.append(line, style="dim")
        elif line.startswith("+"):
            t.append(line, style=GREEN)
        elif line.startswith("-"):
            t.append(line, style=RED)
        elif line.startswith("@@"):
            t.append(line, style="dim")
        else:
            t.append(line)
        t.append("\n")
    t.rstrip()
    return t
