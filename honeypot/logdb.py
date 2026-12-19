"""SQLite log of every session and command.

One row per connection (sessions) and one row per command (commands). Each
command row records where the reply came from (RULE, AI or CACHE), how long it
took and what it cost, so the dashboard and the experiments read the same data.
"""
import sqlite3
import time

SOURCES = ("RULE", "AI", "CACHE")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    peer        TEXT NOT NULL,
    started_at  REAL NOT NULL,
    ended_at    REAL
);
CREATE TABLE IF NOT EXISTS commands (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    ts          REAL NOT NULL,
    raw         BLOB NOT NULL,
    command     TEXT NOT NULL,
    reply       BLOB NOT NULL,
    source      TEXT NOT NULL CHECK (source IN ('RULE', 'AI', 'CACHE')),
    latency_ms  REAL NOT NULL,
    cost_usd    REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_commands_session ON commands(session_id);
"""


class LogDB:
    def __init__(self, path=":memory:"):
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    def close(self):
        self._db.close()

    # writing

    def start_session(self, peer):
        cur = self._db.execute(
            "INSERT INTO sessions (peer, started_at) VALUES (?, ?)", (peer, time.time()))
        self._db.commit()
        return cur.lastrowid

    def end_session(self, session_id):
        self._db.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?", (time.time(), session_id))
        self._db.commit()

    def log_command(self, session_id, raw, command, reply, source, latency_ms, cost_usd=0.0):
        if source not in SOURCES:
            raise ValueError("source must be one of %s, got %r" % (SOURCES, source))
        self._db.execute(
            "INSERT INTO commands (session_id, ts, raw, command, reply, source, latency_ms, cost_usd)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id, time.time(), raw, command.upper(), reply, source, latency_ms, cost_usd))
        self._db.commit()

    # reading

    def session_cost(self, session_id):
        row = self._db.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) FROM commands WHERE session_id = ?",
            (session_id,)).fetchone()
        return row[0]

    def total_cost(self):
        return self._db.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM commands").fetchone()[0]

    def commands(self, session_id=None):
        if session_id is None:
            rows = self._db.execute("SELECT * FROM commands ORDER BY id")
        else:
            rows = self._db.execute(
                "SELECT * FROM commands WHERE session_id = ? ORDER BY id", (session_id,))
        return [dict(r) for r in rows]

    def sessions(self):
        return [dict(r) for r in self._db.execute("SELECT * FROM sessions ORDER BY id")]
