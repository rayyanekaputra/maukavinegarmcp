"""tiny flat key/value config at ~/.config/maukavinegarmcp/config.toml."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "maukavinegarmcp"
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "maukavinegarmcp"
CONFIG_FILE = CONFIG_DIR / "config.toml"


def load() -> dict[str, str]:
    try:
        return tomllib.loads(CONFIG_FILE.read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def get(key: str) -> str | None:
    v = load().get(key)
    return str(v) if v is not None else None


def set(key: str, value: str | None) -> None:  # noqa: A001
    data = load()
    if value is None:
        data.pop(key, None)
    else:
        data[key] = value
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lines = [f'{k} = "{str(v).replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"' for k, v in data.items()]
    CONFIG_FILE.write_text("\n".join(lines) + "\n")
