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


def build_deck(major_only: bool = False) -> list[str]:
    deck = list(MAJOR_ARCANA)
    if not major_only:
        deck += [f"{rank} {suit}" for suit in SUITS for rank in RANKS]
    return deck


DECK = build_deck()
MAJOR_DECK = build_deck(major_only=True)


@dataclass(frozen=True)
class Spread:
    key: str
    title: str
    emoji: str
    positions: tuple[str, ...]
    needs_question: bool = True
    major_only: bool = False
    blurb: str = ""


SPREADS: dict[str, Spread] = {
    s.key: s
    for s in [
        Spread("day", "Карта дня", "🌅", ("Энергия дня",), needs_question=False,
               blurb="Одна карта — тон дня и маленький совет."),
        Spread("yesno", "Да / Нет", "❓", ("Ответ на вопрос",),
               blurb="Честный наклон: да, нет или «пока не время»."),
        Spread("three", "Прошлое — Настоящее — Будущее", "🔮",
               ("Прошлое", "Настоящее", "Будущее"),
               blurb="Классика на динамику ситуации."),
        Spread("situation", "Ситуация — Совет", "🧭",
               ("Суть ситуации", "Препятствие", "Совет карт"),
               blurb="Быстрый разбор узла."),
        Spread("love", "Отношения", "💞",
               ("Вы", "Партнёр / интерес", "Связь", "Трение", "Перспектива"),
               blurb="Пять карт о живых чувствах."),
        Spread("career", "Работа и деньги", "💼",
               ("Положение", "Возможность", "Риск", "Совет", "Результат"),
               blurb="Практичный взгляд на дела."),
        Spread("shadow", "Тень недели", "🌑",
               ("Что прячется", "Почему сейчас", "Как встретить тень", "Дар внутри"),
               blurb="Мягкая работа с теневой стороной."),
        Spread("choice", "Развилка", "🔀",
               ("Путь А", "Путь Б", "Чего вы боитесь", "Скрытый ресурс", "Совет сердца"),
               blurb="Когда нужно выбрать между двумя дорогами."),
        Spread("horseshoe", "Подкова", "🧲",
               ("Прошлое", "Настоящее", "Скрытое", "Вы", "Окружение", "Действие", "Итог"),
               blurb="Семь карт — объёмная картина."),
        Spread("celtic", "Кельтский крест", "✝️",
               (
                   "Суть", "Вызов", "Основа", "Прошлое", "Возможное",
                   "Ближайшее", "Вы", "Внешнее", "Надежды/страхи", "Итог",
               ),
               blurb="Большой расклад на сложный вопрос."),
        Spread("major_path", "Путь Старших Арканов", "🌟",
               ("Где вы", "Урок пути", "Испытание", "Союзник", "Горизонт"),
               needs_question=True, major_only=True,
               blurb="Только Старшие Арканы — архетипический сюжет."),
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

    def as_dict(self) -> dict:
        return {"position": self.position, "name": self.name, "reversed": self.reversed}


def draw(
    spread: Spread,
    reversed_chance: float = 0.3,
    rng: random.Random | None = None,
) -> list[DrawnCard]:
    rng = rng or random.SystemRandom()
    pool = MAJOR_DECK if spread.major_only else DECK
    names = rng.sample(pool, len(spread.positions))
    return [
        DrawnCard(position=pos, name=name, reversed=rng.random() < reversed_chance)
        for pos, name in zip(spread.positions, names)
    ]


def draw_one(reversed_chance: float = 0.3, major_only: bool = False, rng: random.Random | None = None) -> DrawnCard:
    rng = rng or random.SystemRandom()
    pool = MAJOR_DECK if major_only else DECK
    name = rng.choice(pool)
    return DrawnCard("Энергия дня", name, rng.random() < reversed_chance)


def format_cards(cards: list[DrawnCard]) -> str:
    return "\n".join(f"{i}. {c.position}: {c.label}" for i, c in enumerate(cards, 1))
