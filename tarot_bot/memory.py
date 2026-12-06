"""Журнал раскладов и карта дня (SQLite, без внешних сервисов)."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent / "data" / "journal.sqlite3"


@dataclass
class ReadingRecord:
    id: int
    created_at: str
    kind: str
    title: str
    question: str
    cards_json: str
    answer: str


class Journal:
    def __init__(self, path: Path | None = None):
        self.path = path or DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    question TEXT NOT NULL DEFAULT '',
                    cards_json TEXT NOT NULL DEFAULT '[]',
                    answer TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS daily (
                    user_id INTEGER NOT NULL,
                    day TEXT NOT NULL,
                    card_name TEXT NOT NULL,
                    reversed INTEGER NOT NULL,
                    streak INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (user_id, day)
                );
                CREATE INDEX IF NOT EXISTS idx_readings_user ON readings(user_id, id DESC);
                """
            )

    def save_reading(
        self,
        user_id: int,
        kind: str,
        title: str,
        question: str,
        cards: list[dict],
        answer: str,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO readings(user_id, created_at, kind, title, question, cards_json, answer)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, now, kind, title, question or "", json.dumps(cards, ensure_ascii=False), answer),
            )
            return int(cur.lastrowid)

    def last_readings(self, user_id: int, limit: int = 5) -> list[ReadingRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, kind, title, question, cards_json, answer
                FROM readings WHERE user_id = ? ORDER BY id DESC LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [ReadingRecord(**dict(r)) for r in rows]

    def get_reading(self, user_id: int, reading_id: int) -> ReadingRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, created_at, kind, title, question, cards_json, answer
                FROM readings WHERE user_id = ? AND id = ?
                """,
                (user_id, reading_id),
            ).fetchone()
        return ReadingRecord(**dict(row)) if row else None

    def save_daily(self, user_id: int, card_name: str, reversed: bool) -> tuple[int, bool]:
        """Возвращает (streak, already_drawn_today)."""
        today = date.today().isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT card_name, reversed, streak FROM daily WHERE user_id=? AND day=?",
                (user_id, today),
            ).fetchone()
            if existing:
                return int(existing["streak"]), True

            yesterday = date.fromordinal(date.today().toordinal() - 1).isoformat()
            prev = conn.execute(
                "SELECT streak FROM daily WHERE user_id=? AND day=?",
                (user_id, yesterday),
            ).fetchone()
            streak = int(prev["streak"]) + 1 if prev else 1
            conn.execute(
                "INSERT INTO daily(user_id, day, card_name, reversed, streak) VALUES (?,?,?,?,?)",
                (user_id, today, card_name, int(reversed), streak),
            )
            return streak, False

    def today_card(self, user_id: int) -> tuple[str, bool, int] | None:
        today = date.today().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT card_name, reversed, streak FROM daily WHERE user_id=? AND day=?",
                (user_id, today),
            ).fetchone()
        if not row:
            return None
        return row["card_name"], bool(row["reversed"]), int(row["streak"])
