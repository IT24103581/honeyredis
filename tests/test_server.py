import asyncio

from honeypot.logdb import LogDB
from honeypot.resp import RespParser
from honeypot.server import start


# ---- parser keeps the raw bytes ---------------------------------------------

def test_raw_bytes_for_array_and_inline():
    p = RespParser()
    p.feed(b"*1\r\n$4\r\nPING\r\nPING\r\n")
    assert p.get_raw_commands() == [
        ([b"PING"], b"*1\r\n$4\r\nPING\r\n"),
        ([b"PING"], b"PING\r\n"),
    ]


def test_raw_bytes_skip_blank_lines_and_wait_for_complete_command():
    p = RespParser()
    p.feed(b"\r\n*2\r\n$3\r\nGET\r\n$1\r\n")
    assert p.get_raw_commands() == []
    p.feed(b"k\r\n")
    assert p.get_raw_commands() == [([b"GET", b"k"], b"*2\r\n$3\r\nGET\r\n$1\r\nk\r\n")]


# ---- server logs sessions and commands --------------------------------------

def test_server_logs_session_and_commands():
    async def scenario():
        db = LogDB()
        server = await start(db, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)

        writer.write(b"*1\r\n$4\r\nPING\r\n")
        await writer.drain()
        assert await reader.readexactly(7) == b"+PONG\r\n"

        writer.write(b"FOO bar\r\n")
        await writer.drain()
        unknown_reply = await reader.readline()

        writer.close()
        await writer.wait_closed()
        await asyncio.sleep(0.1)   # let the server notice the disconnect
        server.close()
        await server.wait_closed()
        return db, unknown_reply

    db, unknown_reply = asyncio.run(scenario())

    session = db.sessions()[0]
    assert session["peer"].startswith("127.0.0.1:")
    assert session["ended_at"] is not None

    ping, foo = db.commands(session["id"])
    assert ping["raw"] == b"*1\r\n$4\r\nPING\r\n"
    assert ping["command"] == "PING"
    assert ping["reply"] == b"+PONG\r\n"
    assert ping["source"] == "RULE"
    assert ping["latency_ms"] >= 0

    assert foo["raw"] == b"FOO bar\r\n"
    assert foo["command"] == "FOO"
    assert foo["reply"] == unknown_reply
    assert foo["reply"].startswith(b"-ERR unknown command 'FOO'")
