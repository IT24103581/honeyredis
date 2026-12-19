import pytest

from honeypot.logdb import LogDB


def test_session_lifecycle():
    db = LogDB()
    sid = db.start_session("127.0.0.1:5000")
    s = db.sessions()[0]
    assert s["id"] == sid and s["peer"] == "127.0.0.1:5000"
    assert s["started_at"] > 0 and s["ended_at"] is None
    db.end_session(sid)
    assert db.sessions()[0]["ended_at"] >= s["started_at"]


def test_log_command_roundtrip():
    db = LogDB()
    sid = db.start_session("peer")
    raw = b"*2\r\n$3\r\nGET\r\n$1\r\nk\r\n"
    db.log_command(sid, raw, "get", b"$-1\r\n", "RULE", 0.4)
    row = db.commands(sid)[0]
    assert row["raw"] == raw
    assert row["command"] == "GET"          # stored upper-case
    assert row["reply"] == b"$-1\r\n"
    assert row["source"] == "RULE"
    assert row["latency_ms"] == 0.4
    assert row["cost_usd"] == 0


def test_binary_safe_raw_and_reply():
    db = LogDB()
    sid = db.start_session("peer")
    junk = bytes(range(256))
    db.log_command(sid, junk, "?", junk, "RULE", 0.1)
    row = db.commands(sid)[0]
    assert row["raw"] == junk and row["reply"] == junk


def test_rejects_unknown_source():
    db = LogDB()
    sid = db.start_session("peer")
    with pytest.raises(ValueError):
        db.log_command(sid, b"x", "x", b"x", "MAGIC", 1.0)


def test_cost_per_session_and_total():
    db = LogDB()
    a, b = db.start_session("a"), db.start_session("b")
    db.log_command(a, b"1", "X", b"r", "AI", 120.0, 0.002)
    db.log_command(a, b"2", "Y", b"r", "AI", 110.0, 0.003)
    db.log_command(a, b"3", "Z", b"r", "CACHE", 0.5, 0.0)
    db.log_command(b, b"4", "X", b"r", "AI", 100.0, 0.001)
    assert db.session_cost(a) == pytest.approx(0.005)
    assert db.session_cost(b) == pytest.approx(0.001)
    assert db.total_cost() == pytest.approx(0.006)


def test_cost_is_zero_when_nothing_logged():
    db = LogDB()
    sid = db.start_session("peer")
    assert db.session_cost(sid) == 0
    assert db.total_cost() == 0


def test_commands_filtered_by_session_in_order():
    db = LogDB()
    a, b = db.start_session("a"), db.start_session("b")
    db.log_command(a, b"1", "PING", b"+PONG\r\n", "RULE", 0.1)
    db.log_command(b, b"2", "GET", b"$-1\r\n", "RULE", 0.1)
    db.log_command(a, b"3", "SET", b"+OK\r\n", "RULE", 0.1)
    assert [c["command"] for c in db.commands(a)] == ["PING", "SET"]
    assert [c["command"] for c in db.commands()] == ["PING", "GET", "SET"]


def test_data_persists_in_file(tmp_path):
    path = str(tmp_path / "log.db")
    db = LogDB(path)
    sid = db.start_session("peer")
    db.log_command(sid, b"x", "PING", b"+PONG\r\n", "RULE", 0.2)
    db.close()
    again = LogDB(path)
    assert again.commands()[0]["command"] == "PING"
