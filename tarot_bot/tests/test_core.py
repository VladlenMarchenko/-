import random
from datetime import date, time
from pathlib import Path

import pytest

from astro import AstroError, Place, calculate_chart, parse_date, parse_time
from llm import RateLimiter, split_message
from meanings import meaning
from memory import Journal
from ritual import moon_line, offline_interpretation
from tarot import DECK, MAJOR_DECK, SPREADS, draw, format_cards


def test_deck_size():
    assert len(DECK) == 78
    assert len(set(DECK)) == 78
    assert len(MAJOR_DECK) == 22


def test_draw_unique():
    spread = SPREADS["celtic"]
    cards = draw(spread, reversed_chance=1.0, rng=random.Random(42))
    assert len(cards) == 10
    assert all(c.reversed for c in cards)
    assert len({c.name for c in cards}) == 10
    assert "1." in format_cards(cards)


def test_major_path_uses_majors_only():
    cards = draw(SPREADS["major_path"], reversed_chance=0, rng=random.Random(0))
    assert all(c.name in MAJOR_DECK for c in cards)


def test_parse_date_time():
    assert parse_date("24.08.1995") == date(1995, 8, 24)
    assert parse_time("14:30") == time(14, 30)
    assert parse_time("не знаю") is None
    with pytest.raises(AstroError):
        parse_date("99.99.9999")


def test_natal_chart_smoke():
    place = Place("Greenwich", 51.48, 0.0, "UTC")
    chart = calculate_chart(date(2000, 1, 1), time(12, 0), place)
    text = chart.to_text()
    assert "Солнце:" in text
    assert "Асцендент:" in text


def test_meanings_and_offline():
    assert "начало" in meaning("Шут", False).lower() or "путь" in meaning("Шут", False).lower()
    cards = draw(SPREADS["three"], rng=random.Random(1))
    text = offline_interpretation(SPREADS["three"], cards, "вопрос")
    assert "Офлайн" in text
    assert moon_line()


def test_journal(tmp_path: Path):
    j = Journal(tmp_path / "j.sqlite3")
    rid = j.save_reading(7, "tarot", "Тест", "q", [{"name": "Шут"}], "answer")
    assert rid > 0
    rows = j.last_readings(7)
    assert rows[0].title == "Тест"
    streak, again = j.save_daily(7, "Шут", False)
    assert streak >= 1 and again is False
    streak2, again2 = j.save_daily(7, "Маг", True)
    assert again2 is True


def test_rate_limiter():
    lim = RateLimiter(2, 60)
    assert lim.allow(1)[0]
    assert lim.allow(1)[0]
    ok, wait = lim.allow(1)
    assert not ok and wait > 0


def test_split_message():
    parts = split_message("абзац\n\n" * 40, limit=100)
    assert all(len(p) <= 100 for p in parts)


def test_card_images():
    from cards_art import card_png_bytes, collage_png_bytes

    cards = draw(SPREADS["three"], rng=random.Random(3))
    one = card_png_bytes(cards[0])
    many = collage_png_bytes(cards)
    assert one[:8] == b"\x89PNG\r\n\x1a\n"
    assert many[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(many) > len(one)
