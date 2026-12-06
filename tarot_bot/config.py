from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    bot_token: str
    llm_base_url: str
    llm_api_key: str
    llm_models: tuple[str, ...]
    llm_timeout: float
    llm_max_tokens: int
    llm_temperature: float
    reversed_chance: float
    rate_limit_requests: int
    rate_limit_window: int
    admin_ids: frozenset[int] = field(default_factory=frozenset)


def load_config() -> Config:
    models = tuple(
        m.strip() for m in os.getenv("LLM_MODEL", "deepseek-chat").split(",") if m.strip()
    )
    admins = frozenset(
        int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()
    )
    return Config(
        bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com"),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_models=models,
        llm_timeout=_float("LLM_TIMEOUT", 120),
        llm_max_tokens=_int("LLM_MAX_TOKENS", 1800),
        llm_temperature=_float("LLM_TEMPERATURE", 0.8),
        reversed_chance=min(max(_float("TAROT_REVERSED_CHANCE", 0.3), 0.0), 1.0),
        rate_limit_requests=_int("RATE_LIMIT_REQUESTS", 5),
        rate_limit_window=_int("RATE_LIMIT_WINDOW", 3600),
        admin_ids=admins,
    )
