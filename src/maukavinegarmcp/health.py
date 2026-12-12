"""health checks: one row each, shared by the tui health box and `status`."""

from __future__ import annotations

from dataclasses import dataclass

from . import detect


@dataclass
class Check:
    name: str
    ok: bool | None  # true ✓, false ✗, none ● (info only)
    detail: str


@dataclass
class Report:
    installs: list[detect.Install]
    vinegar: detect.Install | None
    env: detect.StudioEnv | None
    running: bool

    @property
    def ready(self) -> bool:
        return bool(self.env and self.env.ok)


def gather() -> Report:
    installs = detect.find_installs()
    vinegar = detect.pick_vinegar(installs)
    env = detect.studio_env(vinegar) if vinegar else None
    return Report(installs, vinegar, env, detect.studio_running())


def _install_detail(i: detect.Install) -> str:
    return f"{i.version or '?'} · {i.kind}"


def checks(r: Report, tui: bool = False) -> list[Check]:
    """tui=true adds key hints (press ? / l) that only make sense inside the tui."""
    out: list[Check] = []
    if r.vinegar:
        out.append(Check("vinegar", True, _install_detail(r.vinegar)))
    else:
        out.append(Check("vinegar", False, "not found · press l to locate" if tui else "not found · see `locate`"))

    sober = next((i for i in r.installs if i.app == "sober"), None)
    out.append(Check("sober", None, _install_detail(sober) if sober else "not found · player only, no mcp"))

    e = r.env
    if e:
        out.append(Check("studio", bool(e.studio_version), e.studio_version or "not installed"))
        kombucha = e.wine.resolve().parent.parent.name.removeprefix("kombucha-") if e.wine else None
        out.append(Check("kombucha", bool(e.wine), kombucha or "missing"))
        out.append(Check("bridge", bool(e.exe), "StudioMCP.exe" if e.exe else "missing"))
    out.append(Check("running", True if r.running else None,
                     "studio is open" if r.running else ("studio closed · press ? for help" if tui else "studio closed")))
    return out
