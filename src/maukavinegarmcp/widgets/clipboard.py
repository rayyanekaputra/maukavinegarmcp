"""copy text: wl-copy on wayland, xclip / xsel on x11, else osc 52 through textual.

gnome terminal and ptyxis ignore osc 52, so the real tools come first.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from textual.app import App


def copy(app: App, text: str) -> str:
    tools = []
    if os.environ.get("WAYLAND_DISPLAY"):
        tools.append(["wl-copy"])
    if os.environ.get("DISPLAY"):
        tools += [["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
    for cmd in tools:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text.encode(), check=True, timeout=5)
                return cmd[0]
            except (OSError, subprocess.SubprocessError):
                continue
    app.copy_to_clipboard(text)
    return "osc 52"
