import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from tests import _env  # noqa: F401

from maukavinegarmcp import stats

ROOT = Path(__file__).resolve().parents[1]

RUN_PROXY = f"""
import sys
sys.path.insert(0, {str(ROOT / 'src')!r})
from maukavinegarmcp.proxy import Proxy

class Env:
    exe = 'fake.exe'
    studio_version = 'version-test'
    def launch_cmd(self, args):
        return [sys.executable, {str(ROOT / 'tests' / 'fake_bridge.py')!r}, *args]
    def launch_env(self):
        import os
        return dict(os.environ)

sys.exit(Proxy(Env(), []).run())
"""


def req(i, method, params=None):
    return json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}})


class ProxyEndToEnd(unittest.TestCase):
    def test_stream_and_stats(self):
        lines = [
            req(1, "initialize", {"clientInfo": {"name": "unit-test", "version": "1"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            req(2, "tools/list"),
            req(3, "tools/call", {"name": "run_code", "arguments": {}}),
            req(4, "tools/call", {"name": "run_code", "arguments": {}}),
            req(5, "tools/call", {"name": "broken", "arguments": {}}),
            req(6, "subscriptions/listen"),
        ]
        p = subprocess.run([sys.executable, "-c", RUN_PROXY], input="\n".join(lines) + "\n",
                           capture_output=True, text=True, timeout=30, env=dict(os.environ))
        self.assertEqual(p.returncode, 0, p.stderr)

        # stdout is only the json stream: one response per request, in order
        out = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([m["id"] for m in out], [1, 2, 3, 4, 5, 6])
        self.assertIn("error", out[4])

        db = stats.connect()
        s = stats.summary(db)
        mine = [c for c in s["clients"] if c["client"] == "unit-test"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["n"], 1)
        tools = {t["tool"]: t for t in s["tools"]}
        self.assertEqual(tools["run_code"]["n"], 2)
        self.assertEqual(tools["broken"]["errors"], 1)
        # the unsupported subscriptions/listen is not an error
        self.assertEqual(s["errors"], 1)
        self.assertEqual(stats.live_sessions(db), [])


class LiveSessions(unittest.TestCase):
    def test_dead_pid_is_closed(self):
        db = stats.connect()
        db.execute("INSERT INTO sessions (started, pid) VALUES (?, ?)", (time.time(), 2 ** 22 + 12345))
        self.assertEqual(stats.live_sessions(db), [])
        row = db.execute("SELECT exit_reason FROM sessions ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(row["exit_reason"], "lost")

    def test_since_parsing(self):
        self.assertAlmostEqual(stats.parse_since("1h"), time.time() - 3600, delta=2)
        with self.assertRaises(SystemExit):
            stats.parse_since("soon")


if __name__ == "__main__":
    unittest.main()
