from __future__ import annotations

import random
from dataclasses import dataclass

MAJOR_ARCANA = [
    "Шут", "Маг", "Верховная Жрица", "Императрица", "Император", "Иерофант",
    "Влюблённые", "Колесница", "Сила", "Отшельник", "Колесо Фортуны",
    "Справедливость", "Повешенный", "Смерть", "Умеренность", "Дьявол",
    "Башня", "Звезда", "Луна", "Солнце", "Суд", "Мир",
]

SUITS = ["Жезлов", "Кубков", "Мечей", "Пентаклей"]
RANKS = [
    "Туз", "Двойка", "Тройка", "Четвёрка", "Пятёрка", "Шестёрка", "Семёрка",
    "Восьмёрка", "Девятка", "Десятка", "Паж", "Рыцарь", "Королева", "Король",
]


def build_deck() -> list[str]:
    deck = list(MAJOR_ARCANA)
    deck += [f"{rank} {suit}" for suit in SUITS for rank in RANKS]
    return deck


DECK = build_deck()


@dataclass(frozen=True)
class Spread:
    key: str
    title: str
    emoji: str
    positions: tuple[str, ...]
    needs_question: bool = True


SPREADS: dict[str, Spread] = {
    s.key: s
    for s in [
        Spread("day", "Карта дня", "🌅", ("Энергия дня",), needs_question=False),
        Spread("yesno", "Да / Нет", "❓", ("Ответ на вопрос",)),
        Spread("three", "Прошлое — Настоящее — Будущее", "🔮", ("Прошлое", "Настоящее", "Будущее")),
        Spread(
            "situation",
            "Ситуация — Препятствие — Совет",
            "🧭",
            ("Суть ситуации", "Препятствие", "Совет карт"),
        ),
        Spread(
            "love",
            "Отношения",
            "💞",
            ("Вы", "Партнёр", "Что вас связывает", "Что мешает", "Перспектива"),
        ),
        Spread(
            "career",
            "Работа и деньги",
            "💼",
            ("Текущее положение", "Скрытые возможности", "Риски", "Совет", "Результат"),
        ),
        Spread(
            "horseshoe",
            "Подкова",
            "🧲",
            (
                "Прошлое", "Настоящее", "Скрытое влияние", "Вы и ваше отношение",
                "Окружение и люди", "Что делать", "Итог",
            ),
        ),
        Spread(
            "celtic",
            "Кельтский крест",
            "✝️",
            (
                "Суть ситуации", "Что пересекает (вызов)", "Основа / корни", "Недавнее прошлое",
                "Возможное будущее (сознательное)", "Ближайшее будущее", "Вы сами",
                "Внешние влияния", "Надежды и страхи", "Итог",
            ),
        ),
    ]
}


@dataclass(frozen=True)
class DrawnCard:
    position: str
    name: str
    reversed: bool

    @property
    def label(self) -> str:
        return f"{self.name} (перевёрнутая)" if self.reversed else self.name


def draw(spread: Spread, reversed_chance: float = 0.3, rng: random.Random | None = None) -> list[DrawnCard]:
    rng = rng or random.SystemRandom()
    names = rng.sample(DECK, len(spread.positions))
    return [
        DrawnCard(position=pos, name=name, reversed=rng.random() < reversed_chance)
        for pos, name in zip(spread.positions, names)
    ]


def format_cards(cards: list[DrawnCard]) -> str:
    return "\n".join(f"{i}. {c.position}: {c.label}" for i, c in enumerate(cards, 1))
