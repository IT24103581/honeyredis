import asyncio

import pytest

from honeypot.ai import StubFallback, cost_usd
from honeypot.config import Config, load_env_file
from honeypot.logdb import LogDB
from honeypot.rules import is_known, unknown_command
from honeypot.server import start


# config

def test_defaults_are_safe():
    c = Config()
    assert c.ai_enabled is False
    assert c.gemini_api_key == ""


def test_from_env_reads_values():
    c = Config.from_env(
        {"AI_ENABLED": "true", "GEMINI_API_KEY": "k", "AI_MODEL": "m",
         "PRICE_INPUT_PER_M": "2", "SESSION_COST_CAP_USD": "0.5"},
        env_file="/nonexistent/.env")
    assert c.ai_enabled is True
    assert c.gemini_api_key == "k" and c.ai_model == "m"
    assert c.price_input_per_m == 2.0 and c.session_cost_cap_usd == 0.5


def test_env_file_parsing_and_environment_wins(tmp_path):
    f = tmp_path / ".env"
    f.write_text('# comment\n\nAI_MODEL="from-file"\nGEMINI_API_KEY=filekey\nbadline\n')
    assert load_env_file(str(f)) == {"AI_MODEL": "from-file", "GEMINI_API_KEY": "filekey"}
    c = Config.from_env({"AI_MODEL": "from-env"}, env_file=str(f))
    assert c.ai_model == "from-env"
    assert c.gemini_api_key == "filekey"


def test_missing_env_file_is_fine():
    assert load_env_file("/nonexistent/.env") == {}


def test_api_key_never_appears_in_repr():
    assert "secret123" not in repr(Config(gemini_api_key="secret123"))


# cost

def test_cost_from_tokens():
    c = Config(price_input_per_m=0.15, price_output_per_m=1.25)
    assert cost_usd(c, 1000, 500) == pytest.approx(0.000775)
    assert cost_usd(c, 0, 0) == 0


# routing

def test_is_known():
    assert is_known([b"get", b"k"]) and not is_known([b"FOO"])


def test_stub_returns_standard_unknown_error():
    r = StubFallback(Config()).handle([b"FOO", b"bar"], 1)
    assert r.reply == unknown_command([b"FOO", b"bar"]) and r.source == "AI" and r.cost_usd == 0


def _run_server_with(config):
    async def scenario():
        db = LogDB()
        server = await start(db, "127.0.0.1", 0, config)
        port = server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"PING\r\nFOO bar\r\n")
        await writer.drain()
        await reader.readline()
        await reader.readline()
        writer.close()
        await writer.wait_closed()
        await asyncio.sleep(0.1)
        server.close()
        await server.wait_closed()
        return db
    return asyncio.run(scenario())


def test_unknown_goes_to_ai_only_when_enabled():
    ping, foo = _run_server_with(Config(ai_enabled=True)).commands()
    assert (ping["source"], foo["source"]) == ("RULE", "AI")


def test_unknown_stays_rule_when_ai_disabled():
    ping, foo = _run_server_with(Config(ai_enabled=False)).commands()
    assert (ping["source"], foo["source"]) == ("RULE", "RULE")
