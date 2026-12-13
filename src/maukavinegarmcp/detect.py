"""detect vinegar / sober installs and the roblox studio mcp bridge.

everything here is read-only: we look at the vinegar data dir and prefix,
never write to them. and we never execute vinegar or sober themselves:
they are gui apps, so running them (even with `--version`) opens a window.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from . import config

HOME = Path.home()

APPS = {
    "vinegar": {"flatpak": "org.vinegarhq.Vinegar", "bin": "vinegar", "pkg": "vinegar"},
    "sober": {"flatpak": "org.vinegarhq.Sober", "bin": "sober", "pkg": "sober"},
}

APPIMAGE_DIRS = [HOME / "Applications", HOME / ".local/bin", HOME / "Downloads", HOME / "bin", HOME / "AppImages"]


@dataclass
class Install:
    app: str  # "vinegar" | "sober"
    kind: str  # "flatpak (system)" | "flatpak (user)" | "native (pacman)" | "appimage" | "custom" ...
    version: str | None
    location: str  # flatpak app id, binary path, or AppImage path
    data_dir: Path | None = None

    @property
    def is_flatpak(self) -> bool:
        return self.kind.startswith("flatpak")

    @property
    def label(self) -> str:
        return f"{self.app} {self.version or '?'} [{self.kind}]"


@dataclass
class StudioEnv:
    install: Install
    wine: Path | None = None
    prefix: Path | None = None
    exe: Path | None = None
    studio_version: str | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def launch_cmd(self, args: list[str]) -> list[str]:
        """Command that runs StudioMCP.exe with Vinegar's own wine."""
        assert self.ok and self.wine and self.prefix and self.exe
        if self.install.is_flatpak:
            return [
                "flatpak", "run",
                # the sandbox dies with serve, even on kill -9
                "--die-with-parent",
                f"--command={self.wine}",
                f"--env=WINEPREFIX={self.prefix}",
                "--env=WINEDEBUG=-all",
                self.install.location,
                str(self.exe), *args,
            ]
        return [str(self.wine), str(self.exe), *args]

    def launch_env(self) -> dict[str, str]:
        env = dict(os.environ)
        if not self.install.is_flatpak:
            env["WINEPREFIX"] = str(self.prefix)
            env["WINEDEBUG"] = "-all"
        return env


def _run(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


# ---------------------------------------------------------------- installs

def _flatpak_installs() -> list[Install]:
    if not shutil.which("flatpak"):
        return []
    out = _run(["flatpak", "list", "--app", "--columns=application,version,installation"]) or ""
    found = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        app_id, version, where = (p.strip() for p in parts[:3])
        for app, meta in APPS.items():
            if app_id == meta["flatpak"]:
                data = HOME / ".var/app" / app_id / "data" / app if app == "vinegar" else HOME / ".var/app" / app_id
                found.append(Install(app, f"flatpak ({where})", version or None, app_id, data))
    return found


def _package_version(pkg: str) -> tuple[str, str] | None:
    """(manager, version) if a native package is installed."""
    checks = [
        ("pacman", ["pacman", "-Q", pkg], lambda s: s.split()[1]),
        ("dpkg", ["dpkg-query", "-W", "-f=${Version}", pkg], lambda s: s.strip()),
        ("rpm", ["rpm", "-q", "--qf", "%{VERSION}", pkg], lambda s: s.strip()),
    ]
    for mgr, cmd, parse in checks:
        if shutil.which(cmd[0]):
            out = _run(cmd)
            if out and out.strip():
                try:
                    return mgr, parse(out)
                except IndexError:
                    continue
    return None


def _metainfo_version(binpath: Path, app_id: str) -> str | None:
    """newest <release version=…> from the app's metainfo xml, or none.

    looks next to the binary first (<prefix>/bin → <prefix>/share/metainfo,
    so /usr/local builds work), then /usr/share/metainfo.
    """
    dirs = [binpath.resolve().parent.parent / "share/metainfo", Path("/usr/share/metainfo")]
    for d in dict.fromkeys(dirs):
        for name in (f"{app_id}.metainfo.xml", f"{app_id}.appdata.xml"):
            try:
                root = ET.parse(d / name).getroot()
            except (OSError, ET.ParseError):
                continue
            # releases are listed newest first
            rel = root.find("releases/release")
            if rel is not None and rel.get("version"):
                return rel.get("version")
    return None


def _native_installs() -> list[Install]:
    found = []
    for app, meta in APPS.items():
        binpath = shutil.which(meta["bin"])
        pkg = _package_version(meta["pkg"])
        if not binpath and not pkg:
            continue
        # A flatpak exported wrapper is not a native install.
        if binpath and "/flatpak/exports/" in os.path.realpath(binpath):
            continue
        kind = f"native ({pkg[0]})" if pkg else "native"
        version = pkg[1] if pkg else None
        # never run the binary to ask its version: vinegar is a gtk app, and
        # `vinegar version` / `--version` open its window. read the file instead.
        if not version and binpath:
            version = _metainfo_version(Path(binpath), meta["flatpak"])
        data = HOME / ".local/share" / app
        found.append(Install(app, kind, version, binpath or meta["pkg"], data))
    return found


def _appimage_installs() -> list[Install]:
    found = []
    for d in APPIMAGE_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            name = p.name.lower()
            if not name.endswith(".appimage"):
                continue
            for app in APPS:
                if app in name:
                    stem = p.stem
                    version = next((t.lstrip("v") for t in stem.replace("_", "-").split("-") if t[:1].isdigit() or t[:2] == "v" and t[1:2].isdigit()), None)
                    found.append(Install(app, "appimage", version, str(p), HOME / ".local/share" / app))
    return found


def _custom_installs() -> list[Install]:
    found = []
    for app in APPS:
        data = config.get(f"{app}_data_dir")
        if data:
            found.append(Install(app, "custom", None, data, Path(data).expanduser()))
    return found


def find_installs() -> list[Install]:
    seen: set[tuple[str, str]] = set()
    out = []
    for inst in _custom_installs() + _flatpak_installs() + _native_installs() + _appimage_installs():
        key = (inst.app, inst.location)
        if key not in seen:
            seen.add(key)
            out.append(inst)
    return out


# ---------------------------------------------------------------- studio

def _newest(pattern: str) -> Path | None:
    hits = [Path(p) for p in glob.glob(pattern)]
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def studio_env(inst: Install) -> StudioEnv:
    env = StudioEnv(inst)
    data = inst.data_dir
    if not data or not data.is_dir():
        env.problems.append(f"vinegar data dir not found: {data}")
        return env

    wine = data / "kombucha/bin/wine"
    if not wine.exists():
        newest = _newest(str(data / "kombucha-*/bin/wine"))
        wine = newest or wine
    if wine.exists():
        env.wine = wine
    else:
        env.problems.append("vinegar's wine build (kombucha) not found. launch studio once through vinegar.")

    prefix = data / "prefixes/studio"
    if prefix.is_dir():
        env.prefix = prefix
    else:
        env.problems.append(f"studio wine prefix not found: {prefix}")

    exe = _newest(str(data / "versions/version-*/StudioMCP.exe"))
    if exe:
        env.exe = exe
        env.studio_version = exe.parent.name
    else:
        env.problems.append("StudioMCP.exe not found. install or update studio through vinegar.")
    return env


def is_studio_cmdline(raw: bytes) -> bool:
    """true when argv[0] is RobloxStudioBeta.exe (windows or unix path).

    only argv[0] counts, so a shell that merely mentions the name doesn't match.
    """
    argv0 = raw.split(b"\0", 1)[0].decode(errors="replace")
    return argv0.replace("\\", "/").rsplit("/", 1)[-1].lower() == "robloxstudiobeta.exe"


def studio_running() -> bool:
    for cmdline in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            if is_studio_cmdline(Path(cmdline).read_bytes()):
                return True
        except OSError:
            continue
    return False


def pick_vinegar(installs: list[Install]) -> Install | None:
    vinegars = [i for i in installs if i.app == "vinegar"]
    chosen = config.get("vinegar_location")
    for i in vinegars:
        if i.location == chosen:
            return i
    return vinegars[0] if vinegars else None
