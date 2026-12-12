import os
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path

from tests import _env  # noqa: F401

from maukavinegarmcp import bridges
from maukavinegarmcp.bridges import Proc

ROOT = Path(__file__).resolve().parents[1]


def procs_with(tag: str) -> list[int]:
    return [p.pid for p in bridges.snapshot().values() if tag in p.cmd and bridges.alive(p.pid)]


class FindOrphans(unittest.TestCase):
    def test_owned_and_orphan(self):
        procs = {
            10: Proc(10, 1, 0, "python maukavinegarmcp serve"),
            11: Proc(11, 10, 0, "bwrap -- wine StudioMCP.exe --stdio"),
            12: Proc(12, 11, 0, "StudioMCP.exe --stdio"),
            20: Proc(20, 1, 0, "bwrap -- wine StudioMCP.exe --stdio"),
            21: Proc(21, 20, 0, "StudioMCP.exe --stdio"),
            30: Proc(30, 1, 0, "vim notes"),
        }
        found = {b.pid: b for b in bridges.find(procs)}
        self.assertEqual(set(found), {11, 12, 20, 21})
        self.assertEqual(found[12].owner, 10)
        self.assertTrue(found[20].orphan and found[21].orphan)
        self.assertEqual(sorted(bridges.descendants(10, procs)), [11, 12])


class StubbornBridge(unittest.TestCase):
    def run_proxy(self, tag):
        code = f"""
import sys
sys.path.insert(0, {str(ROOT / 'src')!r})
from maukavinegarmcp.proxy import Proxy
class Env:
    exe = 'fake.exe'; studio_version = 'version-test'
    def launch_cmd(self, args): return [sys.executable, {str(ROOT / 'tests' / 'fake_stubborn.py')!r}, __import__('os').environ['FAKE_TAG']]
    def launch_env(self):
        import os; return dict(os.environ)
sys.exit(Proxy(Env(), []).run())
"""
        return subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE,
                                env={**os.environ, "FAKE_TAG": tag},
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def wait_for(self, tag, n):
        end = time.monotonic() + 10
        while len(procs_with(tag)) < n and time.monotonic() < end:
            time.sleep(0.1)

    def assert_gone(self, tag):
        end = time.monotonic() + 3
        while procs_with(tag) and time.monotonic() < end:
            time.sleep(0.1)
        left = procs_with(tag)
        bridges.stop(left, timeout=0)  # don't leak on failure
        self.assertEqual(left, [])

    def test_client_hangup_stops_whole_tree(self):
        tag = f"tag-{uuid.uuid4().hex}"
        p = self.run_proxy(tag)
        self.wait_for(tag, 2)
        p.stdin.close()
        p.wait(timeout=20)
        self.assert_gone(tag)

    def test_sigterm_stops_whole_tree(self):
        tag = f"tag-{uuid.uuid4().hex}"
        p = self.run_proxy(tag)
        self.wait_for(tag, 2)
        p.terminate()
        p.wait(timeout=20)
        p.stdin.close()
        self.assert_gone(tag)

    def test_in_use_bridge_is_owned_and_stops_through_serve(self):
        # the tag carries the StudioMCP.exe mark so find() sees our fake bridge
        tag = f"StudioMCP.exe-{uuid.uuid4().hex}"
        p = self.run_proxy(tag)
        self.wait_for(tag, 2)
        procs = bridges.snapshot()
        mine = [b for b in bridges.find(procs) if tag in b.cmd]
        self.assertEqual(len(mine), 2)
        # the test wrapper isn't named `maukavinegarmcp serve`, so check the tree
        self.assertTrue({b.pid for b in mine} <= set(bridges.descendants(p.pid, procs)))
        # what stop_all does for an owned bridge: stop its serve and the tree
        bridges.stop([p.pid, *bridges.descendants(p.pid, procs)], timeout=5)
        p.wait(timeout=20)
        p.stdin.close()
        self.assert_gone(tag)
