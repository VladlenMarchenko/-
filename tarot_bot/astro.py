"""Расчёт натальной карты (тропический зодиак, знаки-дома) на библиотеке ephem.

ИИ-модель не умеет считать положения планет, поэтому позиции считаются здесь,
а модели передаётся готовая таблица для интерпретации.
"""
from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import aiohttp
import ephem

SIGNS = [
    "Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
    "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы",
]

PLANETS = [
    ("Солнце", ephem.Sun),
    ("Луна", ephem.Moon),
    ("Меркурий", ephem.Mercury),
    ("Венера", ephem.Venus),
    ("Марс", ephem.Mars),
    ("Юпитер", ephem.Jupiter),
    ("Сатурн", ephem.Saturn),
    ("Уран", ephem.Uranus),
    ("Нептун", ephem.Neptune),
    ("Плутон", ephem.Pluto),
]

ASPECTS = [
    ("соединение", 0, 8),
    ("секстиль", 60, 4),
    ("квадрат", 90, 6),
    ("трин", 120, 6),
    ("оппозиция", 180, 8),
]

GEOCODER_URL = "https://geocoding-api.open-meteo.com/v1/search"


class AstroError(Exception):
    pass


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float
    timezone: str


@dataclass(frozen=True)
class Point:
    name: str
    longitude: float
    retrograde: bool = False
    house: int | None = None

    @property
    def sign(self) -> str:
        return SIGNS[int(self.longitude // 30) % 12]

    @property
    def degree(self) -> float:
        return self.longitude % 30

    def fmt(self) -> str:
        deg = int(self.degree)
        minutes = int((self.degree - deg) * 60)
        retro = " ℞" if self.retrograde else ""
        house = f", {self.house} дом" if self.house else ""
        return f"{self.name}: {self.sign} {deg}°{minutes:02d}'{retro}{house}"


@dataclass(frozen=True)
class NatalChart:
    birth: str
    place: Place
    utc: datetime
    time_known: bool
    points: list[Point]
    angles: list[Point]
    aspects: list[str]

    def to_text(self) -> str:
        lines = [
            f"Дата и время рождения: {self.birth}",
            f"Место: {self.place.name} ({self.place.latitude:.2f}, {self.place.longitude:.2f}), "
            f"часовой пояс {self.place.timezone}",
            "",
            "Планеты:",
            *[p.fmt() for p in self.points],
        ]
        if self.time_known:
            lines += ["", "Углы карты (дома по системе целых знаков):", *[p.fmt() for p in self.angles]]
        else:
            lines += [
                "",
                "Время рождения неизвестно: асцендент, дома и точное положение Луны определить нельзя.",
            ]
        lines += ["", "Аспекты:", *(self.aspects or ["значимых аспектов нет"])]
        return "\n".join(lines)


def _norm(deg: float) -> float:
    return deg % 360.0


def _ecliptic_lon(body_cls, dt: datetime) -> float:
    body = body_cls()
    body.compute(dt, epoch=dt)
    return _norm(math.degrees(ephem.Ecliptic(body).lon))


def _mean_node(dt: datetime) -> float:
    jd = ephem.julian_date(dt)
    t = (jd - 2451545.0) / 36525.0
    return _norm(125.04452 - 1934.136261 * t)


def _angles(dt: datetime, lat: float, lon: float) -> tuple[float, float]:
    """Возвращает (асцендент, MC) в градусах эклиптической долготы."""
    obs = ephem.Observer()
    obs.date = dt
    obs.lon = math.radians(lon)
    obs.lat = math.radians(lat)
    ramc = obs.sidereal_time()
    t = (ephem.julian_date(dt) - 2451545.0) / 36525.0
    eps = math.radians(23.439291 - 0.0130042 * t)
    phi = math.radians(lat)
    asc = math.atan2(math.cos(ramc), -(math.sin(ramc) * math.cos(eps) + math.tan(phi) * math.sin(eps)))
    mc = math.atan2(math.sin(ramc), math.cos(ramc) * math.cos(eps))
    return _norm(math.degrees(asc)), _norm(math.degrees(mc))


def _angular_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


def _find_aspects(points: list[Point]) -> list[str]:
    result = []
    for i, a in enumerate(points):
        for b in points[i + 1:]:
            diff = _angular_diff(a.longitude, b.longitude)
            for name, angle, orb in ASPECTS:
                off = abs(diff - angle)
                if off <= orb:
                    result.append((off, f"{a.name} - {name} - {b.name} (орбис {off:.1f}°)"))
                    break
    result.sort(key=lambda x: x[0])
    return [r[1] for r in result]


def calculate_chart(birth_date: date, birth_time: time | None, place: Place) -> NatalChart:
    time_known = birth_time is not None
    local = datetime.combine(birth_date, birth_time or time(12, 0))
    try:
        local = local.replace(tzinfo=ZoneInfo(place.timezone))
    except Exception as exc:
        raise AstroError(f"Неизвестный часовой пояс: {place.timezone}") from exc
    utc = local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)

    asc = mc = None
    asc_sign_index = 0
    if time_known:
        asc, mc = _angles(utc, place.latitude, place.longitude)
        asc_sign_index = int(asc // 30)

    def house_of(lon: float) -> int | None:
        if not time_known:
            return None
        return (int(lon // 30) - asc_sign_index) % 12 + 1

    points: list[Point] = []
    for name, cls in PLANETS:
        lon = _ecliptic_lon(cls, utc)
        later = _ecliptic_lon(cls, utc + timedelta(days=1))
        delta = (later - lon + 180) % 360 - 180
        retro = name not in ("Солнце", "Луна") and delta < 0
        points.append(Point(name, lon, retro, house_of(lon)))
    node = _mean_node(utc)
    points.append(Point("Северный узел", node, False, house_of(node)))

    angles: list[Point] = []
    if time_known:
        angles = [Point("Асцендент", asc, house=1), Point("MC (середина неба)", mc, house=house_of(mc))]

    aspect_points = [p for p in points if p.name != "Северный узел"] + angles[:1]
    chart_birth = f"{birth_date:%d.%m.%Y} {birth_time:%H:%M}" if birth_time else f"{birth_date:%d.%m.%Y} (время неизвестно)"
    return NatalChart(chart_birth, place, utc, time_known, points, angles, _find_aspects(aspect_points))


async def geocode(city: str, session: aiohttp.ClientSession | None = None) -> Place:
    params = {"name": city.strip(), "count": 1, "language": "ru", "format": "json"}
    headers = {"User-Agent": "tarot-telegram-bot/1.0"}
    own = session is None
    session = session or aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
    try:
        async with session.get(GEOCODER_URL, params=params, headers=headers) as resp:
            if resp.status != 200:
                raise AstroError("Сервис поиска городов сейчас недоступен, попробуйте позже.")
            data = await resp.json()
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise AstroError("Сервис поиска городов сейчас недоступен, попробуйте позже.") from exc
    finally:
        if own:
            await session.close()
    results = data.get("results") or []
    if not results:
        raise AstroError("Не нашёл такой город. Попробуйте написать иначе, например: Казань или Minsk.")
    r = results[0]
    parts = [r.get("name"), r.get("admin1"), r.get("country")]
    name = ", ".join(dict.fromkeys(p for p in parts if p))
    return Place(name, r["latitude"], r["longitude"], r.get("timezone", "UTC"))


def parse_date(text: str) -> date:
    text = text.strip().replace("/", ".").replace("-", ".").replace(" ", ".")
    try:
        d = datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError as exc:
        raise AstroError("Не понял дату. Формат: ДД.ММ.ГГГГ, например 24.08.1995") from exc
    if d.year < 1900 or d > date.today():
        raise AstroError("Дата должна быть между 1900 годом и сегодняшним днём.")
    return d


def parse_time(text: str) -> time | None:
    t = text.strip().lower()
    if t in {"не знаю", "неизвестно", "нет", "-", "?", "незнаю"}:
        return None
    t = t.replace(".", ":").replace("-", ":").replace(" ", ":")
    try:
        return datetime.strptime(t, "%H:%M").time()
    except ValueError as exc:
        raise AstroError("Не понял время. Формат: ЧЧ:ММ, например 14:30. Или напишите «не знаю».") from exc
