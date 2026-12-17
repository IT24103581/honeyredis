"""Rules layer: exact, fast replies for common commands.

execute(store, args) -> bytes. Anything not handled here is an "unknown
command" for now; in Stage 2 that is where the AI fallback plugs in.
"""
from . import resp

# Redis-style arity: positive = exact count, negative = at least abs(n).
# Counts include the command name itself.
ARITY = {
    b"PING": -1,
    b"SET": -3,
    b"GET": 2,
    b"DEL": -2,
    b"INCR": 2,
}


def unknown_command(args):
    name = args[0].decode("utf-8", "replace")
    msg = "ERR unknown command '%s', with args beginning with: " % name
    for a in args[1:]:
        msg += "'%s' " % a.decode("utf-8", "replace")
    return resp.error(msg)


def wrong_arity(cmd):
    return resp.error("ERR wrong number of arguments for '%s' command" % cmd.decode().lower())


def execute(store, args):
    cmd = args[0].upper()
    arity = ARITY.get(cmd)
    if arity is None:
        return unknown_command(args)
    if (arity > 0 and len(args) != arity) or (arity < 0 and len(args) < -arity):
        return wrong_arity(cmd)

    if cmd == b"PING":
        if len(args) == 1:
            return resp.simple("PONG")
        if len(args) == 2:
            return resp.bulk(args[1])
        return wrong_arity(cmd)

    if cmd == b"SET":
        if len(args) > 3:
            return resp.error("ERR syntax error")  # options (EX, NX...) come later
        store[args[1]] = args[2]
        return resp.simple("OK")

    if cmd == b"GET":
        return resp.bulk(store.get(args[1]))

    if cmd == b"DEL":
        return resp.integer(sum(1 for k in args[1:] if store.pop(k, None) is not None))

    if cmd == b"INCR":
        raw = store.get(args[1], b"0")
        try:
            n = int(raw)
        except ValueError:
            return resp.error("ERR value is not an integer or out of range")
        store[args[1]] = str(n + 1).encode()
        return resp.integer(n + 1)
