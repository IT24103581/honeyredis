"""RESP protocol: incremental parser and reply encoders.

The parser accepts both RESP arrays (what redis-py sends) and inline
commands (what `nc` / telnet send), and copes with partial reads and
pipelined commands.
"""

MAX_BULK = 512 * 1024 * 1024
MAX_MULTIBULK = 1024 * 1024
MAX_INLINE = 64 * 1024


class ProtocolError(Exception):
    """Malformed input. The message is what real Redis puts after 'Protocol error: '."""


def _parse_one(buf):
    """Parse one command from the start of buf.

    Returns (args, consumed), or None if the buffer holds an incomplete command.
    args is [] for blank lines / empty arrays (real Redis ignores those).
    """
    if not buf:
        return None

    # Inline command: anything that doesn't start with '*'
    if buf[0] != 0x2A:
        idx = buf.find(b"\n")
        if idx == -1:
            if len(buf) > MAX_INLINE:
                raise ProtocolError("too big inline request")
            return None
        line = bytes(buf[:idx]).rstrip(b"\r")
        return line.split(), idx + 1

    # Array of bulk strings
    idx = buf.find(b"\r\n")
    if idx == -1:
        return None
    try:
        n = int(buf[1:idx])
    except ValueError:
        raise ProtocolError("invalid multibulk length")
    if n > MAX_MULTIBULK:
        raise ProtocolError("invalid multibulk length")
    pos = idx + 2
    if n <= 0:
        return [], pos

    args = []
    for _ in range(n):
        if pos >= len(buf):
            return None
        if buf[pos] != 0x24:  # '$'
            raise ProtocolError("expected '$', got '%s'" % chr(buf[pos]))
        e = buf.find(b"\r\n", pos)
        if e == -1:
            return None
        try:
            ln = int(buf[pos + 1:e])
        except ValueError:
            raise ProtocolError("invalid bulk length")
        if ln < 0 or ln > MAX_BULK:
            raise ProtocolError("invalid bulk length")
        start = e + 2
        end = start + ln
        if len(buf) < end + 2:
            return None
        args.append(bytes(buf[start:end]))
        pos = end + 2
    return args, pos


class RespParser:
    def __init__(self):
        self._buf = bytearray()

    def feed(self, data):
        self._buf.extend(data)

    def get_raw_commands(self):
        """Return every complete command currently buffered as (args, raw) pairs.

        raw is the exact bytes the client sent for that command, for logging.
        Blank lines and empty arrays are skipped, as real Redis does.
        """
        commands = []
        while True:
            result = _parse_one(self._buf)
            if result is None:
                break
            args, consumed = result
            raw = bytes(self._buf[:consumed])
            del self._buf[:consumed]
            if args:
                commands.append((args, raw))
        return commands

    def get_commands(self):
        """Return every complete command currently buffered (may be empty)."""
        return [args for args, _ in self.get_raw_commands()]


# encoders

def simple(s):
    return b"+" + s.encode() + b"\r\n"


def error(msg):
    return b"-" + msg.encode() + b"\r\n"


def integer(n):
    return b":" + str(n).encode() + b"\r\n"


def bulk(data):
    if data is None:
        return b"$-1\r\n"
    return b"$" + str(len(data)).encode() + b"\r\n" + data + b"\r\n"


def array(items):
    """items: already-encoded replies."""
    return b"*" + str(len(items)).encode() + b"\r\n" + b"".join(items)
