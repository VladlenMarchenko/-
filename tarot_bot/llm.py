from __future__ import annotations

import logging
from collections import deque
from time import monotonic

from openai import APIError, AsyncOpenAI, RateLimitError

from config import Config
from meanings import meaning_block
from ritual import moon_line
from tarot import DrawnCard

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты — мастер Таро и тонкий астролог с голосом тёплого старшего друга.
Пиши по-русски, живо, без канцелярита и без эзотерического тумана ради тумана.
Правила:
- Не пугай, не обещай «гарантий судьбы», не ставь диагнозы.
- Не давай медицинских, юридических и финансовых инструкций; при таких вопросах мягко направь к специалисту.
- Уважай прямое и перевёрнутое положение карт.
- Связыва карты в историю, а не в набор словарных статей.
- В конце — один конкретный мягкий шаг на сегодня.
Формат Telegram: короткие абзацы, можно лёгкие эмодзи (умеренно), без Markdown-таблиц и без HTML-тегов."""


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
        self.client = AsyncOpenAI(
            api_key=config.llm_api_key or "local-no-key",
            base_url=config.llm_base_url,
            timeout=config.llm_timeout,
        )

    async def complete(self, user_prompt: str, system: str | None = None) -> str:
        last_error: Exception | None = None
        for model in self.config.llm_models:
            try:
                resp = await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system or SYSTEM_PROMPT},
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
            except Exception as exc:  # noqa: BLE001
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


def _meanings_for_prompt(cards: list[DrawnCard]) -> str:
    return "\n".join(meaning_block(c.name, c.reversed) for c in cards)


def tarot_prompt(
    spread_title: str,
    cards: list[DrawnCard],
    question: str | None,
    cards_block: str,
) -> str:
    q = question.strip() if question else "Вопрос не задан — общий расклад на текущую энергию."
    return (
        f"{moon_line()}\n"
        f"Расклад Таро «{spread_title}».\n"
        f"Вопрос/тема: {q}\n\n"
        f"Карты по позициям:\n{cards_block}\n\n"
        f"Краткие ключи значений (используй как опору, не копируй дословно):\n"
        f"{_meanings_for_prompt(cards)}\n\n"
        "Структура ответа:\n"
        "1) короткое атмосферное вступление (1–2 предложения);\n"
        "2) разбор каждой позиции;\n"
        "3) общая история расклада;\n"
        "4) один практический шаг на сегодня.\n"
        "Не меняй названия карт и позиции."
    )


def followup_prompt(previous: str, question: str) -> str:
    return (
        "Ниже предыдущий расклад Таро. Пользователь хочет углубить тему.\n"
        "Ответь по делу, опираясь на уже выпавшие карты, не вытягивай новые.\n\n"
        f"Предыдущий ответ:\n{previous[:3500]}\n\n"
        f"Уточнение пользователя: {question}\n\n"
        "Дай ясный развёрнутый ответ и мягкий следующий шаг."
    )


def natal_prompt(chart_text: str, focus: str | None) -> str:
    focus = (focus or "общий обзор характера, сильных сторон и зон роста").strip()
    return (
        f"{moon_line()}\n"
        "Натальная карта уже рассчитана (тропический зодиак, дома — целые знаки). "
        "Градусы и знаки не меняй — только интерпретируй.\n\n"
        f"{chart_text}\n\n"
        f"Фокус: {focus}\n\n"
        "Структура: портрет → Солнце/Луна/Асц → ключевые аспекты → силы → зоны роста → мягкий вывод. "
        "Если времени рождения нет — честно скажи про дома."
    )
