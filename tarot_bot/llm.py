from __future__ import annotations

import logging
from collections import deque
from time import monotonic

from openai import APIError, AsyncOpenAI, RateLimitError

from config import Config

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты — опытный таролог и астролог. Пиши по-русски, тёплым и ясным языком.
Не пугай, не обещай чудес и «гарантированных» исходов. Не давай медицинских, юридических
и финансовых советов. Если вопрос про здоровье/закон/деньги — мягко направь к специалисту.
Структура ответа: краткое введение → разбор по пунктам → короткий практический вывод.
Форматируй для Telegram: короткие абзацы, без Markdown-таблиц, без эмодзи-спама."""


class RateLimiter:
    def __init__(self, limit: int, window: float, admins: frozenset[int] = frozenset()):
        self.limit = max(limit, 1)
        self.window = max(window, 1.0)
        self.admins = admins
        self._hits: dict[int, deque[float]] = {}

    def allow(self, user_id: int) -> tuple[bool, int]:
        if user_id in self.admins:
            return True, 0
        now = monotonic()
        q = self._hits.setdefault(user_id, deque())
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            wait = int(self.window - (now - q[0])) + 1
            return False, max(wait, 1)
        q.append(now)
        return True, 0


class LLMClient:
    def __init__(self, config: Config):
        self.config = config
        # Для Ollama/локальных OpenAI-совместимых серверов ключ не нужен —
        # SDK всё равно требует непустую строку.
        self.client = AsyncOpenAI(
            api_key=config.llm_api_key or "local-no-key",
            base_url=config.llm_base_url,
            timeout=config.llm_timeout,
        )

    async def complete(self, user_prompt: str) -> str:
        last_error: Exception | None = None
        for model in self.config.llm_models:
            try:
                resp = await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=self.config.llm_temperature,
                    max_tokens=self.config.llm_max_tokens,
                )
                text = (resp.choices[0].message.content or "").strip()
                if not text:
                    raise RuntimeError(f"Пустой ответ модели {model}")
                return text
            except RateLimitError as exc:
                last_error = exc
                log.warning("Лимит модели %s: %s", model, exc)
            except APIError as exc:
                last_error = exc
                log.warning("Ошибка модели %s: %s", model, exc)
            except Exception as exc:  # noqa: BLE001 — хотим попробовать следующую модель
                last_error = exc
                log.warning("Сбой модели %s: %s", model, exc)
        raise RuntimeError(f"Не удалось получить ответ ИИ: {last_error}")


def split_message(text: str, limit: int = 4000) -> list[str]:
    text = text.strip()
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    while text:
        if len(text) <= limit:
            parts.append(text)
            break
        cut = text.rfind("\n\n", 0, limit)
        if cut < limit // 3:
            cut = text.rfind("\n", 0, limit)
        if cut < limit // 3:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return parts


def tarot_prompt(spread_title: str, cards_block: str, question: str | None) -> str:
    q = question.strip() if question else "Вопрос не задан — сделай общий расклад на текущую энергию."
    return (
        f"Сделай расклад Таро «{spread_title}».\n"
        f"Вопрос/тема: {q}\n\n"
        f"Выпавшие карты (позиции уже заданы, не меняй их и не добавляй новые):\n"
        f"{cards_block}\n\n"
        "Интерпретируй каждую позицию с учётом прямого/перевёрнутого положения, "
        "затем свяжи карты в цельную историю и дай мягкий практический совет."
    )


def natal_prompt(chart_text: str, focus: str | None) -> str:
    focus = (focus or "общий обзор характера, сильных сторон и зон роста").strip()
    return (
        "Ниже рассчитанная натальная карта (тропический зодиак, дома по целым знакам). "
        "Положения планет уже посчитаны — не меняй градусы и знаки, только интерпретируй.\n\n"
        f"{chart_text}\n\n"
        f"Фокус интерпретации: {focus}\n\n"
        "Структура: 1) общий портрет; 2) Солнце, Луна, Асцендент (если есть); "
        "3) ключевые планеты и аспекты; 4) сильные стороны; 5) зоны внимания; "
        "6) мягкий вывод. Если время неизвестно — честно скажи, что дома и Асцендент "
        "ненадёжны, и опирайся на планеты в знаках."
    )
