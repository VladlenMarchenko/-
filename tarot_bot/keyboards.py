from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from tarot import SPREADS


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🌅 Карта дня"), KeyboardButton(text="🔮 Расклад")],
            [KeyboardButton(text="🌌 Натал"), KeyboardButton(text="📖 Значение карты")],
            [KeyboardButton(text="📓 Журнал"), KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
    )


def spreads_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for s in SPREADS.values():
        rows.append(
            [InlineKeyboardButton(text=f"{s.emoji} {s.title}", callback_data=f"spread:{s.key}")]
        )
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def after_reading_keyboard(reading_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔎 Углубить расклад",
                    callback_data=f"deepen:{reading_id}",
                )
            ],
            [
                InlineKeyboardButton(text="🔮 Новый расклад", callback_data="open_spreads"),
                InlineKeyboardButton(text="🌅 Карта дня", callback_data="open_day"),
            ],
        ]
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
