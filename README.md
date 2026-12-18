# honeyredis

A decoy Redis server that combines fast rules with an AI fallback, with switchable
personalities and a live dashboard. The project measures how hard it is to detect.

**Status: Stage 1 code complete (exact replies for basic commands, checked against real Redis).
Stage 1 write-up (one-page brief, literature notes) in progress. Stage 2 next: SQLite logging
and the AI fallback.**

## Research question

Can a hybrid rules+AI Redis honeypot be harder to detect, faster, and cheaper
than a pure-AI one?

## How it works

Common commands get fast, exact replies from a rules layer. Commands the rules do not
know will go to an AI fallback (Stage 2) that invents a believable reply. A probe suite
(Stage 4+) then tries to tell the fake from real Redis, and the experiments compare
hybrid against pure-AI on detection rate, latency and cost.

Replies are checked against real Redis 7.4.12 captured from a Docker container, down to
the exact bytes (for example, the trailing space in the unknown-command error).

## Current features

- RESP parser: arrays and inline commands, partial reads, pipelining
- Commands: `PING`, `SET`, `GET`, `DEL`, `INCR`
- Exact Redis error messages for unknown commands and wrong argument counts
- Per-connection in-memory store
- 18 pytest tests built from real Redis reply bytes

## Quick start

```
pip install -r requirements.txt
python -m pytest -q
python -m honeypot.server 6380
```

In another terminal:

```
python rawsend.py 6380          # prints raw replies from the honeypot
redis-cli -p 6380               # or any Redis client
```

## Checking against real Redis

```
docker run -d --name redis-real -p 6379:6379 redis:7
docker exec redis-real redis-cli FLUSHALL
python rawsend.py 6379 > real.txt
python rawsend.py 6380 > fake.txt
```

Compare the two files. In PowerShell: `Compare-Object (Get-Content real.txt) (Get-Content fake.txt)`
(no output means identical). Start both servers from the same state first.

## Layout

- `honeypot/` server, rules layer, AI layer
- `tests/` unit tests for the code
- `personalities/` one YAML per fake machine; `reference/` holds raw captures from real Redis
- `probes/` one file per detection probe
- `dashboard/` backend + frontend
- `experiments/` scripts and results
- `rawsend.py` sends sample commands and prints the raw reply bytes
- `LOG.md` dev log: what broke and how it was fixed

## Operating modes (planned)

- `scripted`: rules only, no AI. The lazy baseline.
- `ai_only`: every command goes to the model, including PING.
- `hybrid`: rules first, AI for the rest. The proposed design.

## Roadmap

1. **Stage 1:** foundations and bare-bones server: RESP parser, PING/SET/GET/DEL (code done; brief and literature notes pending)
2. **Stage 2:** SQLite logging, AI fallback with response cache and spending caps
3. **Stage 3:** mode switch, Docker Compose (real Redis, scripted fake, honeypot), personalities in YAML
4. **Stage 4:** probe suite (20-30 probes), validated against real Redis
5. **Stage 5:** experiment round 1: detection, latency, cost, consistency
6. **Stage 6:** fixes and re-run, with before/after numbers
7. **Stage 7:** FastAPI dashboard, one-command `docker compose up`, tests
8. **Stage 8:** write-up, architecture diagram, charts, demo GIF

## Safety

Everything runs locally or in Docker. Only test against your own server. Do not expose
the honeypot to the internet: it has no connection limits, timeouts or memory caps yet.