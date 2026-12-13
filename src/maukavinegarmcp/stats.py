"""session/call log in sqlite at ~/.local/state/maukavinegarmcp/stats.db."""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

from .config import STATE_DIR

DB_FILE = STATE_DIR / "stats.db"

# stored as the error of an optional method the bridge doesn't support.
# not counted as an error. older rows stored the method name itself
# (that's the message StudioMCP.exe sends), so those are skipped too.
UNSUPPORTED = "unsupported method"
REAL_ERROR = "c.error IS NOT NULL AND c.error != 'unsupported method' AND c.error != c.method"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    started REAL NOT NULL,
    ended REAL,
    client TEXT,
    client_version TEXT,
    studio_version TEXT,
    msgs_in INTEGER DEFAULT 0,
    msgs_out INTEGER DEFAULT 0,
    bytes_in INTEGER DEFAULT 0,
    bytes_out INTEGER DEFAULT 0,
    exit_reason TEXT
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    ts REAL NOT NULL,
    method TEXT NOT NULL,
    tool TEXT,
    duration_ms REAL,
    error TEXT
);
CREATE INDEX IF NOT EXISTS calls_session ON calls(session_id);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or DB_FILE  # looked up at call time, so tests can point it elsewhere
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    cols = {r["name"] for r in db.execute("PRAGMA table_info(sessions)")}
    if "pid" not in cols:  # older db from before live tracking
        db.execute("ALTER TABLE sessions ADD COLUMN pid INTEGER")
    return db


def start_session(db: sqlite3.Connection, studio_version: str | None) -> int:
    cur = db.execute(
        "INSERT INTO sessions (started, studio_version, pid) VALUES (?, ?, ?)",
        (time.time(), studio_version, os.getpid()),
    )
    return int(cur.lastrowid)


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def live_sessions(db: sqlite3.Connection) -> list[dict]:
    """sessions still running. ones whose proxy died without closing are marked ended."""
    rows = db.execute(
        """SELECT s.*, (SELECT COUNT(*) FROM calls c WHERE c.session_id = s.id AND c.method = 'tools/call') calls
           FROM sessions s WHERE s.ended IS NULL ORDER BY s.started"""
    ).fetchall()
    live = []
    for r in rows:
        if _alive(r["pid"]):
            live.append(dict(r))
        else:
            db.execute("UPDATE sessions SET ended = COALESCE(ended, ?), exit_reason = COALESCE(exit_reason, 'lost') "
                       "WHERE id = ?", (time.time(), r["id"]))
    return live


def recent_sessions(db: sqlite3.Connection, limit: int = 8) -> list[dict]:
    return [dict(r) for r in db.execute(
        """SELECT s.*, (SELECT COUNT(*) FROM calls c WHERE c.session_id = s.id AND c.method = 'tools/call') calls
           FROM sessions s WHERE s.ended IS NOT NULL ORDER BY s.started DESC LIMIT ?""", (limit,))]


def parse_since(text: str | None) -> float:
    """'7d', '12h', '30m' -> unix timestamp; None -> 0."""
    if not text:
        return 0.0
    units = {"m": 60, "h": 3600, "d": 86400, "w": 604800}
    try:
        return time.time() - float(text[:-1]) * units[text[-1]]
    except (KeyError, ValueError):
        raise SystemExit(f"bad --since value {text!r}: use e.g. 30m, 12h, 7d, 2w") from None


def summary(db: sqlite3.Connection, since: float = 0.0) -> dict:
    now = time.time()
    s = db.execute(
        """SELECT COUNT(*) n, SUM(COALESCE(ended, ?) - started) total,
                  SUM(msgs_in) mi, SUM(msgs_out) mo, SUM(bytes_in) bi, SUM(bytes_out) bo,
                  MAX(started) last
           FROM sessions WHERE started >= ?""",
        (now, since),
    ).fetchone()
    calls = db.execute(
        f"""SELECT c.tool, COUNT(*) n, AVG(c.duration_ms) avg_ms, MAX(c.duration_ms) max_ms,
                  SUM({REAL_ERROR}) errors
           FROM calls c JOIN sessions s ON s.id = c.session_id
           WHERE c.method = 'tools/call' AND s.started >= ?
           GROUP BY c.tool ORDER BY n DESC""",
        (since,),
    ).fetchall()
    clients = db.execute(
        """SELECT COALESCE(client, 'unknown') client, COUNT(*) n,
                  SUM(COALESCE(ended, ?) - started) total
           FROM sessions WHERE started >= ? GROUP BY 1 ORDER BY n DESC""",
        (now, since),
    ).fetchall()
    errors = db.execute(
        f"""SELECT COUNT(*) FROM calls c JOIN sessions s ON s.id = c.session_id
           WHERE {REAL_ERROR} AND s.started >= ?""",
        (since,),
    ).fetchone()[0]
    slowest = db.execute(
        """SELECT c.tool, c.duration_ms, c.ts FROM calls c JOIN sessions s ON s.id = c.session_id
           WHERE c.method = 'tools/call' AND c.duration_ms IS NOT NULL AND s.started >= ?
           ORDER BY c.duration_ms DESC LIMIT 5""",
        (since,),
    ).fetchall()
    last = db.execute("SELECT * FROM sessions ORDER BY started DESC LIMIT 1").fetchone()
    return {
        "sessions": s["n"] or 0,
        "total_seconds": s["total"] or 0.0,
        "avg_seconds": (s["total"] or 0.0) / s["n"] if s["n"] else 0.0,
        "messages_in": s["mi"] or 0,
        "messages_out": s["mo"] or 0,
        "bytes_in": s["bi"] or 0,
        "bytes_out": s["bo"] or 0,
        "errors": errors,
        "tools": [dict(r) for r in calls],
        "clients": [dict(r) for r in clients],
        "slowest": [dict(r) for r in slowest],
        "last_session": dict(last) if last else None,
    }
