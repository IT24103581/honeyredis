"""asyncio TCP server. Usage: python -m honeypot.server [port]

Every connection and command is logged to SQLite (path from the HONEYREDIS_DB
environment variable, default honeyredis.db).
"""
import asyncio
import os
import sys
import time

from . import resp
from .logdb import LogDB
from .rules import execute


def make_handler(db):
    async def handle_client(reader, writer):
        peer = writer.get_extra_info("peername")
        session = db.start_session("%s:%s" % peer[:2] if peer else "unknown")
        parser = resp.RespParser()
        store = {}  # per-connection for now; shared fake data comes with personalities
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                parser.feed(data)
                try:
                    commands = parser.get_raw_commands()
                except resp.ProtocolError as e:
                    writer.write(resp.error("ERR Protocol error: %s" % e))
                    await writer.drain()
                    break
                for args, raw in commands:
                    started = time.perf_counter()
                    reply = execute(store, args)
                    latency_ms = (time.perf_counter() - started) * 1000
                    writer.write(reply)
                    # Every reply is a RULE reply until the AI fallback exists.
                    db.log_command(session, raw, args[0].decode("utf-8", "replace"),
                                   reply, "RULE", latency_ms)
                await writer.drain()
        except ConnectionError:
            pass
        finally:
            db.end_session(session)
            writer.close()
    return handle_client


async def start(db, host="127.0.0.1", port=6380):
    return await asyncio.start_server(make_handler(db), host, port)


async def main(host="127.0.0.1", port=6380):
    db = LogDB(os.environ.get("HONEYREDIS_DB", "honeyredis.db"))
    server = await start(db, host, port)
    print("honeyredis listening on %s:%d" % (host, port))
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main(port=int(sys.argv[1]) if len(sys.argv) > 1 else 6380))
