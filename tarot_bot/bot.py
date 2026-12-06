from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import load_config
from handlers import router
from llm import LLMClient, RateLimiter
from memory import Journal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("bot")


async def main() -> None:
    config = load_config()
    if not config.bot_token:
        raise SystemExit("Задайте TELEGRAM_BOT_TOKEN в файле .env (см. .env.example)")
    local_llm = "127.0.0.1" in config.llm_base_url or "localhost" in config.llm_base_url
    if not config.llm_api_key and not local_llm:
        raise SystemExit(
            "Задайте LLM_API_KEY в .env.\n"
            "Бесплатно: локальная Ollama — см. README."
        )

    bot = Bot(token=config.bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    dp["config"] = config
    dp["llm"] = LLMClient(config)
    dp["limiter"] = RateLimiter(
        config.rate_limit_requests, config.rate_limit_window, config.admin_ids
    )
    dp["journal"] = Journal()
    dp.include_router(router)

    log.info(
        "Lumina Tarot online. LLM: %s @ %s",
        ", ".join(config.llm_models),
        config.llm_base_url,
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
