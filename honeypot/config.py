import os
from dataclasses import dataclass, field


def _parse_bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def load_env_file(path=".env"):
    """Parse KEY=VALUE lines. Missing file means no values. Blank lines and # comments are skipped."""
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                values[key.strip()] = val.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return values


@dataclass(frozen=True)
class Config:
    db_path: str = "honeyredis.db"

    ai_enabled: bool = False
    ai_model: str = "gemini-3.5-flash-lite"
    ai_temperature: float = 0.2
    gemini_api_key: str = field(default="", repr=False)   # repr=False: never printed in logs

    # Paid-tier prices, USD per 1,000,000 tokens (gemini-3.5-flash-lite, checked Dec 2026; re-check Google's pricing page).
    price_input_per_m: float = 0.30
    price_output_per_m: float = 2.50

    # Spending caps in USD (enforced in a later commit).
    global_cost_cap_usd: float = 1.00
    session_cost_cap_usd: float = 0.10

    @classmethod
    def from_env(cls, environ=None, env_file=".env"):
        """Real environment variables win over values in the .env file."""
        env = dict(load_env_file(env_file))
        env.update(os.environ if environ is None else environ)
        d = cls()
        return cls(
            db_path=env.get("HONEYREDIS_DB", d.db_path),
            ai_enabled=_parse_bool(env.get("AI_ENABLED", d.ai_enabled)),
            ai_model=env.get("AI_MODEL", d.ai_model),
            ai_temperature=float(env.get("AI_TEMPERATURE", d.ai_temperature)),
            gemini_api_key=env.get("GEMINI_API_KEY", d.gemini_api_key),
            price_input_per_m=float(env.get("PRICE_INPUT_PER_M", d.price_input_per_m)),
            price_output_per_m=float(env.get("PRICE_OUTPUT_PER_M", d.price_output_per_m)),
            global_cost_cap_usd=float(env.get("GLOBAL_COST_CAP_USD", d.global_cost_cap_usd)),
            session_cost_cap_usd=float(env.get("SESSION_COST_CAP_USD", d.session_cost_cap_usd)),
        )
