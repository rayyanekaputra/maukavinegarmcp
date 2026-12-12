import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests import _env  # noqa: F401

from maukavinegarmcp import clients as c

CMD = ["/bin/maukavinegarmcp", "serve"]


def fake(path: Path, fmt: str = "mcpServers") -> c.Client:
    return c.Client("fake", "Fake", (), (path,), path, fmt)


class JsonConfigs(unittest.TestCase):
    def test_round_trip_keeps_everything_else(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "mcp.json"
            before = {"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}
            p.write_text(json.dumps(before))
            cl = fake(p)
            c.plan_register(cl, CMD).apply()
            self.assertTrue(cl.registered())
            c.plan_unregister(cl).apply()
            self.assertFalse(cl.registered())
            self.assertEqual(json.loads(p.read_text()), before)
            self.assertEqual(len(list(Path(d).glob("mcp.json.*.bak"))), 2)

    def test_creates_missing_file(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "sub" / "mcp.json"
            c.plan_register(fake(p), CMD).apply()
            self.assertEqual(json.loads(p.read_text())["mcpServers"]["roblox-studio"]["command"], CMD[0])

    def test_vscode_and_zed_shapes(self):
        self.assertEqual(c.entry_for(fake(Path("x"), "vscode"), CMD)["type"], "stdio")
        self.assertEqual(c.entry_for(fake(Path("x"), "zed"), CMD)["source"], "custom")

    def test_jsonc_is_left_alone(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "settings.json"
            p.write_text('{\n  // comment\n  "a": 1\n}\n')
            with self.assertRaises(ValueError):
                c.plan_register(fake(p, "zed"), CMD)
            self.assertIsNone(fake(p, "zed").registered())


class CodexToml(unittest.TestCase):
    def test_add_then_remove(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "config.toml"
            p.write_text('model = "x"\n\n[profiles.p]\nk = 1\n')
            cl = fake(p, "codex-toml")
            c.plan_register(cl, CMD).apply()
            self.assertTrue(cl.registered())
            c.plan_unregister(cl).apply()
            self.assertFalse(cl.registered())
            self.assertIn("[profiles.p]", p.read_text())

    def test_remove_takes_sub_tables(self):
        t = ('[mcp_servers.other]\ncommand = "a"\n\n[mcp_servers.roblox-studio]\ncommand = "b"\n\n'
             '[mcp_servers.roblox-studio.env]\nX = "1"\n\n[profiles.p]\nk = 1\n')
        r = c._remove_codex_block(t)
        self.assertNotIn("roblox-studio", r)
        self.assertIn("[mcp_servers.other]", r)
        self.assertIn("[profiles.p]", r)


class Claude(unittest.TestCase):
    def test_register_is_a_claude_command(self):
        plan = c.plan_register(c.by_key("claude-code"), CMD, "local")
        self.assertEqual(plan.shell, ["claude", "mcp", "add", "--scope", "local", "roblox-studio", "--", *CMD])


if __name__ == "__main__":
    unittest.main()
