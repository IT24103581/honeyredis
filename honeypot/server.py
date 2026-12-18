"""asyncio TCP server. Usage: python -m honeypot.server [port]"""
import asyncio
import sys

from . import resp
from .rules import execute


async def handle_client(reader, writer):
    parser = resp.RespParser()
    store = {}  # per-connection for now; shared fake data comes with personalities
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            parser.feed(data)
            try:
                commands = parser.get_commands()
            except resp.ProtocolError as e:
                writer.write(resp.error("ERR Protocol error: %s" % e))
                await writer.drain()
                break
            for args in commands:
                writer.write(execute(store, args))
            await writer.drain()
    except ConnectionError:
        pass
    finally:
        writer.close()


async def main(host="127.0.0.1", port=6380):
    server = await asyncio.start_server(handle_client, host, port)
    print("honeyredis listening on %s:%d" % (host, port))
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main(port=int(sys.argv[1]) if len(sys.argv) > 1 else 6380))
