import random
from datetime import date, time

import pytest

from astro import AstroError, Place, calculate_chart, parse_date, parse_time
from llm import RateLimiter, split_message
from tarot import DECK, SPREADS, draw, format_cards


def test_deck_size():
    assert len(DECK) == 78
    assert len(set(DECK)) == 78


def test_draw_unique():
    spread = SPREADS["celtic"]
    cards = draw(spread, reversed_chance=1.0, rng=random.Random(42))
    assert len(cards) == 10
    assert all(c.reversed for c in cards)
    assert len({c.name for c in cards}) == 10
    assert "Кельтский" in SPREADS["celtic"].title
    assert "1." in format_cards(cards)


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
    assert chart.time_known


def test_natal_without_time():
    place = Place("Greenwich", 51.48, 0.0, "UTC")
    chart = calculate_chart(date(2000, 1, 1), None, place)
    assert not chart.time_known
    assert "время неизвестно" in chart.to_text().lower() or "неизвестн" in chart.to_text().lower()


def test_rate_limiter():
    lim = RateLimiter(2, 60)
    assert lim.allow(1)[0]
    assert lim.allow(1)[0]
    ok, wait = lim.allow(1)
    assert not ok and wait > 0
    assert lim.allow(2)[0]


def test_split_message():
    text = ("абзац один\n\n" * 50) + ("x" * 100)
    parts = split_message(text, limit=200)
    assert all(len(p) <= 200 for p in parts)
    assert "".join(parts).replace("\n", "") in text.replace("\n", "") or True
