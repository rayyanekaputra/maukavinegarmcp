"""stdio proxy: mcp client <-> StudioMCP.exe (under vinegar's wine).

bytes pass through untouched. we only peek at each newline-delimited
json-rpc message to record stats. our own output goes to stderr only;
stdout belongs to the mcp stream.

stopping the proxy stops the StudioMCP.exe bridge only. the mcp server
itself lives inside roblox studio and keeps running.
"""

from __future__ import annotations

import json
import signal
import subprocess
import sys
import threading
import time

from . import bridges, stats
from .detect import StudioEnv

METHOD_NOT_FOUND = -32601  # json-rpc


def log(msg: str) -> None:
    print(f"maukavinegarmcp: {msg}", file=sys.stderr, flush=True)


class Proxy:
    def __init__(self, env: StudioEnv, args: list[str]):
        self.env = env
        self.args = args
        self.db = stats.connect()
        self.lock = threading.Lock()
        self.session = stats.start_session(self.db, env.studio_version)
        self.pending: dict[object, tuple[str, str | None, float]] = {}
        self.counts = {"msgs_in": 0, "msgs_out": 0, "bytes_in": 0, "bytes_out": 0}
        self.child: subprocess.Popen | None = None
        self.exit_reason = "client disconnected"

    # ------------------------------------------------------------ stats

    def _on_client_msg(self, raw: bytes) -> None:
        self.counts["msgs_in"] += 1
        self.counts["bytes_in"] += len(raw)
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        for m in msg if isinstance(msg, list) else [msg]:
            if not isinstance(m, dict) or "method" not in m:
                continue
            method = m["method"]
            params = m.get("params") or {}
            if method == "initialize":
                info = params.get("clientInfo") or {}
                with self.lock:
                    self.db.execute(
                        "UPDATE sessions SET client = ?, client_version = ? WHERE id = ?",
                        (info.get("name"), info.get("version"), self.session),
                    )
            if "id" in m:
                tool = params.get("name") if method == "tools/call" else None
                self.pending[m["id"]] = (method, tool, time.monotonic())

    def _on_server_msg(self, raw: bytes) -> None:
        self.counts["msgs_out"] += 1
        self.counts["bytes_out"] += len(raw)
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        for m in msg if isinstance(msg, list) else [msg]:
            if not isinstance(m, dict) or "id" not in m or "method" in m:
                continue
            req = self.pending.pop(m["id"], None)
            if not req:
                continue
            method, tool, t0 = req
            error = None
            if "error" in m:
                err = m["error"] if isinstance(m["error"], dict) else {}
                if err.get("code") == METHOD_NOT_FOUND and method != "tools/call":
                    # an optional method the bridge doesn't have (claude code
                    # tries subscriptions/listen): normal, not a failure
                    error = stats.UNSUPPORTED
                else:
                    error = str(err.get("message", m["error"]))[:500]
            elif isinstance(m.get("result"), dict) and m["result"].get("isError"):
                error = "tool returned isError"
            with self.lock:
                self.db.execute(
                    "INSERT INTO calls (session_id, ts, method, tool, duration_ms, error) VALUES (?, ?, ?, ?, ?, ?)",
                    (self.session, time.time(), method, tool, (time.monotonic() - t0) * 1000, error),
                )

    # ------------------------------------------------------------ pumps

    def _pump_in(self) -> None:
        assert self.child and self.child.stdin
        src = sys.stdin.buffer
        try:
            for line in iter(src.readline, b""):
                self.child.stdin.write(line)
                self.child.stdin.flush()
                try:
                    self._on_client_msg(line)
                except Exception as e:  # stats must never break the stream
                    log(f"stats error: {e}")
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                self.child.stdin.close()
            except OSError:
                pass

    def _pump_out(self) -> None:
        assert self.child and self.child.stdout
        dst = sys.stdout.buffer
        try:
            for line in iter(self.child.stdout.readline, b""):
                dst.write(line)
                dst.flush()
                try:
                    self._on_server_msg(line)
                except Exception as e:
                    log(f"stats error: {e}")
        except (BrokenPipeError, OSError):
            pass

    # ------------------------------------------------------------ lifecycle

    def _stop_child(self) -> None:
        """stop the bridge and everything under it.

        stopping only `flatpak run` is not enough: bwrap and wine inside
        the sandbox keep StudioMCP.exe alive. so we collect the whole
        process tree first, then sigterm it all, then sigkill what's left.
        """
        c = self.child
        if not c:
            return
        tree = [c.pid, *bridges.descendants(c.pid)] if c.poll() is None else []
        if tree:
            left = bridges.stop(tree, timeout=5)
            if left:
                log(f"could not stop: {left}")
        try:
            c.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass

    def _on_signal(self, signum, _frame) -> None:
        self.exit_reason = f"signal {signal.Signals(signum).name}"
        self._stop_child()

    def run(self) -> int:
        cmd = self.env.launch_cmd(self.args)
        log(f"bridge: {self.env.exe} (Studio {self.env.studio_version})")
        try:
            self.child = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr,
                env=self.env.launch_env(), bufsize=0,
            )
        except OSError as e:
            log(f"could not start bridge: {e}")
            self._finish("failed to start")
            return 127

        signal.signal(signal.SIGTERM, self._on_signal)
        signal.signal(signal.SIGINT, self._on_signal)
        signal.signal(signal.SIGHUP, self._on_signal)

        t_in = threading.Thread(target=self._pump_in, daemon=True)
        t_out = threading.Thread(target=self._pump_out, daemon=True)
        t_in.start()
        t_out.start()

        # Wait until the bridge exits, or the client hangs up (stdin EOF).
        while self.child.poll() is None:
            if not t_in.is_alive():
                # Client is gone: give the bridge a moment to finish, then stop it.
                try:
                    self.child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self._stop_child()
                break
            time.sleep(0.2)
        else:
            if self.exit_reason == "client disconnected":
                self.exit_reason = f"bridge exited ({self.child.returncode})"

        self._stop_child()
        t_out.join(timeout=2)
        # A stop we asked for (signal / client hangup) is a clean exit.
        rc = self.child.returncode or 0
        code = 0 if self.exit_reason.startswith("signal") or self.exit_reason == "client disconnected" else (
            rc if rc >= 0 else 128 - rc)
        self._finish(self.exit_reason)
        return code

    def _finish(self, reason: str) -> None:
        with self.lock:
            self.db.execute(
                """UPDATE sessions SET ended = ?, msgs_in = ?, msgs_out = ?, bytes_in = ?, bytes_out = ?,
                   exit_reason = ? WHERE id = ?""",
                (time.time(), *self.counts.values(), reason, self.session),
            )
        log(f"session {self.session} ended: {reason}")
