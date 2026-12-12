import unittest
from pathlib import Path
from unittest import mock

from tests import _env  # noqa: F401

from maukavinegarmcp import bridges, clients, detect, health
from maukavinegarmcp.app import MainScreen, Mauka
from maukavinegarmcp.widgets.clients_list import ClientsList
from maukavinegarmcp.widgets.connect_screen import ConnectScreen
from maukavinegarmcp.widgets.popups import KillScreen, StudioHelp

VINEGAR = detect.Install("vinegar", "flatpak (system)", "1.9.4", "org.vinegarhq.Vinegar", Path("/nowhere"))
ENV = detect.StudioEnv(VINEGAR, Path("/w/kombucha-1/bin/wine"), Path("/p"), Path("/v/StudioMCP.exe"), "version-x")
REPORT = health.Report([VINEGAR], VINEGAR, ENV, running=False)


def rows():
    by = {c.key: c for c in clients.CLIENTS}
    return [(by["cursor"], False, None), (by["claude-code"], True, True), (by["zed"], True, None)]


class MainScreenTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for target, value in (("maukavinegarmcp.health.gather", REPORT),
                              ("maukavinegarmcp.clients.detect", rows()),
                              ("maukavinegarmcp.detect.studio_running", False),
                              ("maukavinegarmcp.bridges.find", [])):
            p = mock.patch(target, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    async def test_layout_and_keys(self):
        app = Mauka()
        async with app.run_test(size=(100, 32)) as pilot:
            await pilot.pause(0.5)
            screen = app.screen
            self.assertIsInstance(screen, MainScreen)
            frame = screen.query_one("#frame")
            self.assertIn("○ studio closed", frame.border_title)

            # installed clients first, registered one offers disconnect
            cl = screen.query_one(ClientsList)
            self.assertEqual([r[0].key for r in cl.rows], ["claude-code", "zed", "cursor"])
            self.assertIn("disconnect", frame.border_subtitle)
            self.assertIn("[b]?[/b] help", frame.border_subtitle)

            # tab switches to sessions and back
            await pilot.press("tab")
            self.assertEqual(screen.tab, "sessions")
            await pilot.press("tab")

            # ? explains studio, enter opens connect
            await pilot.press("question_mark")
            self.assertIsInstance(app.screen, StudioHelp)
            await pilot.press("escape")
            await pilot.press("enter")
            self.assertIsInstance(app.screen, ConnectScreen)
            await pilot.press("escape")
            self.assertIsInstance(app.screen, MainScreen)

    async def test_kill_bridges(self):
        hung = [bridges.Bridge(4242, "bwrap -- wine /v/StudioMCP.exe --stdio", 90.0, 4241)]
        app = Mauka()
        with mock.patch("maukavinegarmcp.bridges.find", return_value=hung), \
             mock.patch("maukavinegarmcp.bridges.stop_all", return_value=(hung, [])) as stop_all:
            async with app.run_test(size=(100, 32)) as pilot:
                await pilot.pause(0.5)
                frame = app.screen.query_one("#frame")
                self.assertIn("kill bridges", frame.border_subtitle)
                await pilot.press("x")
                self.assertIsInstance(app.screen, KillScreen)
                await pilot.press("enter")
                stop_all.assert_called_once()
                await pilot.press("escape")
                self.assertIsInstance(app.screen, MainScreen)

    async def test_no_kill_key_without_bridges(self):
        app = Mauka()
        async with app.run_test(size=(100, 32)) as pilot:
            await pilot.pause(0.5)
            self.assertNotIn("kill", app.screen.query_one("#frame").border_subtitle)

    async def test_small_terminal_hides_art(self):
        app = Mauka()
        async with app.run_test(size=(70, 20)) as pilot:
            await pilot.pause(0.3)
            self.assertFalse(app.screen.query_one("#side").display)


if __name__ == "__main__":
    unittest.main()
