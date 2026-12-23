# Dev log: what broke and how I fixed it

Format: date, what happened, cause, fix, what I learned.

## Week 1

### 2026-12-12: Docker would not start
- **What happened:** `docker run -d --name redis-real -p 6379:6379 redis:7` failed with
  "failed to connect to the docker API ... dockerDesktopLinuxEngine".
- **Cause:** Docker Desktop was not running, so the `docker` command had no engine to talk to.
- **Fix:** started Docker Desktop, waited for "Engine running", re-ran the command.
- **Learned:** check `docker version` shows both Client and Server before debugging anything else.

### 2026-12-12: Real Redis 7.4.12 reference captures
- Captured replies from real Redis for SET/GET/DEL/INCR, errors, MULTI/EXEC and INFO.
  Saved in `personalities/reference/`.
- **Finding:** the unknown-command error ends with a trailing space after the last argument:
  `-ERR unknown command 'FOO', with args beginning with: 'bar' \r\n`.
  `redis-cli` hides this; only the raw bytes show it. The honeypot copies it exactly and a
  test checks it. A fake that omits the space is an easy probe target.
- **Finding:** INFO's `os:` line leaked the WSL2 kernel string
  (`Linux ...-microsoft-standard-WSL2`). Each personality needs its own believable `os`,
  `gcc_version`, `arch_bits`, `process_id` and so on.
- **Finding:** INFO is stateful. `db0:keys=3` matched the keys I had created, so a stateless
  fake INFO would be inconsistent with earlier commands.
- **Learned:** capture raw bytes, not `redis-cli` output. The CLI prettifies replies.

### 2026-12-18: Stage 1 server built
- Wrote the RESP parser/encoders (`resp.py`), the rules layer (`rules.py`: PING, SET, GET,
  DEL, INCR) and the asyncio server (`server.py`).
- Parser handles RESP arrays and inline commands, partial reads (tested byte by byte) and
  pipelining. 18 pytest tests, using the bytes captured from real Redis as expected values.

### 2026-12-19: rawsend showed empty and shifted replies from real Redis
- **What happened:** comparing real Redis (6379) with the honeypot (6380) showed real Redis
  returning `b''` for several commands, and one line containing two replies joined together.
- **Cause:** `rawsend.py` waited only 0.5 seconds per reply. Docker on Windows added latency,
  so slow replies landed on the next command's line. The honeypot is local, so it answered
  in time.
- **Fix:** wait up to 3 seconds for the first bytes of a reply, then 0.15 seconds for any
  further chunks.
- **Learned:** a flaky capture tool can look like a server bug. Check the tool before the
  server.

### 2026-12-19: Stage 1 result
- After the `rawsend.py` fix, `Compare-Object` between real Redis 7.4.12 and the honeypot
  printed nothing: byte-for-byte match on 8 commands (inline and array PING, SET, GET,
  missing key, unknown command, wrong arity, INCR on a non-integer).
- Not covered yet: `SET ... EX/NX`, `TTL`, `MULTI/EXEC`, `INFO`, `CONFIG`, `AUTH`, quoted inline
  strings, shared state between connections.
- redis-py warns "does not support HELLO" on connect: real Redis 6+ answers HELLO, the honeypot doesn't. Detection tell; implement HELLO later (capture real reply first).