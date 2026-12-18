import pytest

from honeypot import resp
from honeypot.resp import RespParser, ProtocolError
from honeypot.rules import execute


def parse(data):
    p = RespParser()
    p.feed(data)
    return p.get_commands()


# parser

def test_array_command():
    assert parse(b"*2\r\n$3\r\nGET\r\n$1\r\nk\r\n") == [[b"GET", b"k"]]

def test_inline_command():
    assert parse(b"PING\r\n") == [[b"PING"]]
    assert parse(b"SET a b\n") == [[b"SET", b"a", b"b"]]

def test_pipelined():
    data = b"*1\r\n$4\r\nPING\r\n" + b"PING\r\n" + b"*2\r\n$3\r\nGET\r\n$1\r\nk\r\n"
    assert parse(data) == [[b"PING"], [b"PING"], [b"GET", b"k"]]

def test_partial_reads_byte_by_byte():
    data = b"*3\r\n$3\r\nSET\r\n$1\r\nk\r\n$1\r\nv\r\n"
    p = RespParser()
    out = []
    for i in range(len(data)):
        p.feed(data[i:i + 1])
        out += p.get_commands()
    assert out == [[b"SET", b"k", b"v"]]

def test_binary_safe_bulk():
    assert parse(b"*2\r\n$3\r\nGET\r\n$4\r\na\r\nb\r\n") == [[b"GET", b"a\r\nb"]]

def test_blank_lines_ignored():
    assert parse(b"\r\n\r\nPING\r\n") == [[b"PING"]]

@pytest.mark.parametrize("data,msg", [
    (b"*abc\r\n", "invalid multibulk length"),
    (b"*1\r\nGET\r\n", "expected '$', got 'G'"),
    (b"*1\r\n$abc\r\n", "invalid bulk length"),
    (b"*1\r\n$-5\r\n", "invalid bulk length"),
    (b"*1\r\n$9999999999\r\n", "invalid bulk length"),
])
def test_protocol_errors(data, msg):
    with pytest.raises(ProtocolError) as e:
        parse(data)
    assert str(e.value) == msg


# replies: expected bytes captured from real Redis 7.4.12

def run(store, *args):
    return execute(store, [a.encode() for a in args])

def test_ping():
    assert run({}, "PING") == b"+PONG\r\n"
    assert run({}, "ping") == b"+PONG\r\n"

def test_set_get():
    s = {}
    assert run(s, "SET", "k", "v") == b"+OK\r\n"
    assert run(s, "GET", "k") == b"$1\r\nv\r\n"

def test_get_missing_is_null_bulk():
    assert run({}, "GET", "missing") == b"$-1\r\n"

def test_del_counts():
    s = {b"a": b"1", b"b": b"2"}
    assert run(s, "DEL", "a", "b", "c") == b":2\r\n"

def test_unknown_command_has_trailing_space():
    assert run({}, "FOO", "bar") == (
        b"-ERR unknown command 'FOO', with args beginning with: 'bar' \r\n")

def test_wrong_arity_uses_lowercase_name():
    assert run({}, "GET") == b"-ERR wrong number of arguments for 'get' command\r\n"
    assert run({}, "SET", "onlyonearg") == b"-ERR wrong number of arguments for 'set' command\r\n"

def test_incr():
    s = {}
    assert run(s, "INCR", "n") == b":1\r\n"
    s[b"k"] = b"v"
    assert run(s, "INCR", "k") == b"-ERR value is not an integer or out of range\r\n"
