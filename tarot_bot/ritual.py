"""Атмосфера расклада: Луна, визуал карт, офлайн-толкование."""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape

import ephem

from meanings import card_emoji, meaning, meaning_block
from tarot import DrawnCard, Spread


def moon_phase(now: datetime | None = None) -> tuple[str, str]:
    now = now or datetime.now(timezone.utc)
    phase = ephem.Moon(now).phase  # 0..100 illuminated
    # Approximate cycle position via age
    previous = ephem.previous_new_moon(now)
    age = now.replace(tzinfo=None) - previous.datetime()
    days = age.total_seconds() / 86400.0
    if days < 1.5:
        return "🌑", "новолуние — хорошее время сеять намерение"
    if days < 6.5:
        return "🌒", "растущий серп — энергия набора силы"
    if days < 9.5:
        return "🌓", "первая четверть — пора действовать"
    if days < 13.5:
        return "🌔", "растущая луна — усиление процессов"
    if days < 16.5:
        return "🌕", "полнолуние — пик ясности и чувств"
    if days < 20.5:
        return "🌖", "убывающая луна — время отпускать"
    if days < 23.5:
        return "🌗", "последняя четверть — пересмотр и чистка"
    if days < 27.5:
        return "🌘", "тонкий серп — тихая подготовка"
    return "🌑", "новолуние — хорошее время сеять намерение"


def moon_line() -> str:
    emo, text = moon_phase()
    return f"{emo} Сегодня: {text}"


SHUFFLE_FRAMES = (
    "🂠  тасую колоду…",
    "🂠🂠  слушаю ваш вопрос…",
    "✨  карты отвечают…",
)


def card_frame(card: DrawnCard) -> str:
    emo = card_emoji(card.name)
    orient = "↻ перевёрнутая" if card.reversed else "↑ прямая"
    name = escape(card.name)
    pos = escape(card.position)
    return (
        f"<code>┌──────────────┐</code>\n"
        f"<code>│</code> {emo} <b>{name}</b>\n"
        f"<code>│</code> {orient}\n"
        f"<code>│</code> <i>{pos}</i>\n"
        f"<code>└──────────────┘</code>"
    )


def format_reading_html(spread: Spread, cards: list[DrawnCard], question: str | None = None) -> str:
    lines = [
        f"{spread.emoji} <b>{escape(spread.title)}</b>",
        moon_line(),
    ]
    if question:
        lines.append(f"💬 <i>{escape(question)}</i>")
    lines.append("")
    lines.append(spread_layout(spread, cards))
    lines.append("")
    for c in cards:
        lines.append(card_frame(c))
        lines.append("")
    return "\n".join(lines).rstrip()


def spread_layout(spread: Spread, cards: list[DrawnCard]) -> str:
    """Компактная схема расклада в monospace."""
    labels = [f"{card_emoji(c.name)}{('↻' if c.reversed else '')}" for c in cards]
    key = spread.key
    if key in {"day", "yesno"} and labels:
        body = f"    [{labels[0]}]"
    elif key in {"three", "situation"} and len(labels) >= 3:
        body = f"{labels[0]}  —  {labels[1]}  —  {labels[2]}"
    elif key == "love" and len(labels) >= 5:
        body = (
            f"  {labels[0]}   ♡   {labels[1]}\n"
            f"      {labels[2]}\n"
            f"  {labels[3]}       {labels[4]}"
        )
    elif key == "celtic" and len(labels) >= 10:
        body = (
            f"      {labels[4]}\n"
            f"  {labels[3]} {labels[0]}|{labels[1]} {labels[5]}\n"
            f"      {labels[2]}\n"
            f"  {labels[6]}\n  {labels[7]}\n  {labels[8]}\n  {labels[9]}"
        )
    else:
        body = " · ".join(labels)
    return f"<code>{body}</code>"


def offline_interpretation(spread: Spread, cards: list[DrawnCard], question: str | None) -> str:
    """Работает без ИИ — всегда есть ответ."""
    parts = [
        f"📜 Офлайн-толкование «{spread.title}»",
        moon_line(),
    ]
    if question:
        parts.append(f"Вопрос: {question}")
    parts.append("")
    for i, c in enumerate(cards, 1):
        parts.append(f"{i}. {c.position}")
        parts.append(f"   {meaning_block(c.name, c.reversed)}")
        parts.append("")
    # Soft synthesis from first/last
    first, last = cards[0], cards[-1]
    parts.append("Нить расклада:")
    parts.append(
        f"Отправная точка — {first.name}: {meaning(first.name, first.reversed)}. "
        f"К финалу ведёт {last.name}: {meaning(last.name, last.reversed)}. "
        "Держите совет простым: одно честное действие сегодня важнее десятка планов."
    )
    parts.append("")
    parts.append("ℹ️ Полный живой разбор ИИ недоступен — показано словарное толкование.")
    return "\n".join(parts)


def html_to_plainish(text: str) -> str:
    return (
        text.replace("<b>", "")
        .replace("</b>", "")
        .replace("<i>", "")
        .replace("</i>", "")
        .replace("<code>", "")
        .replace("</code>", "")
    )
