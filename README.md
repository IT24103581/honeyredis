# honeyredis

A decoy Redis server that combines fast rules with an AI fallback, with switchable
personalities and a live dashboard. The project measures how hard it is to detect.

**Status: work in progress (Week 1)**

## Research question

Can a hybrid rules+AI Redis honeypot be harder to detect, faster, and cheaper
than a pure-AI one?

## Planned layout

- `honeypot/` server, rules layer, AI layer
- `personalities/` one YAML per fake machine
- `probes/` one file per detection probe
- `dashboard/` backend + frontend
- `experiments/` scripts and results

## Safety

Everything runs locally or in Docker. Only test against your own server.
