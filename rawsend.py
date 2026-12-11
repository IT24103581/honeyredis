import socket
import sys


def send(port, *commands):
    s = socket.create_connection(("127.0.0.1", port))
    s.settimeout(0.5)
    for cmd in commands:
        s.sendall(cmd)
        data = b""
        try:
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
        except socket.timeout:
            pass
        print(repr(cmd), "->", repr(data))
    s.close()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 6379
    send(
        port,
        b"PING\r\n",                                   # inline command
        b"*1\r\n$4\r\nPING\r\n",                       # RESP array
        b"*3\r\n$3\r\nSET\r\n$1\r\nk\r\n$1\r\nv\r\n",
        b"*2\r\n$3\r\nGET\r\n$1\r\nk\r\n",
        b"*2\r\n$3\r\nGET\r\n$7\r\nmissing\r\n",
        b"*2\r\n$3\r\nFOO\r\n$3\r\nbar\r\n",           # unknown command with an arg
        b"*1\r\n$3\r\nGET\r\n",                        # wrong arg count
        b"*2\r\n$4\r\nINCR\r\n$1\r\nk\r\n",            # INCR on non-integer
    )
