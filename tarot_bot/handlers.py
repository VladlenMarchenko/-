from __future__ import annotations

import logging
from datetime import date, time

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from astro import AstroError, Place, calculate_chart, geocode, parse_date, parse_time
from config import Config
from keyboards import cancel_keyboard, main_menu, spreads_keyboard
from llm import LLMClient, RateLimiter, natal_prompt, split_message, tarot_prompt
from tarot import SPREADS, draw, format_cards

log = logging.getLogger(__name__)
router = Router()


class TarotStates(StatesGroup):
    waiting_question = State()


class NatalStates(StatesGroup):
    waiting_date = State()
    waiting_time = State()
    waiting_city = State()
    waiting_focus = State()


HELP = (
    "Я делаю расклады Таро и интерпретирую натальную карту через ИИ-модель.\n\n"
    "• 🔮 Расклад Таро — выберите схему, задайте вопрос (или пропустите), "
    "карты вытянутся случайно, ИИ их разберёт.\n"
    "• 🌌 Натальная карта — укажите дату, время и город рождения; "
    "положения планет считаются локально, ИИ только интерпретирует.\n\n"
    "Команды: /start /tarot /natal /help /cancel"
)


async def _reply_long(message: Message, text: str) -> None:
    for part in split_message(text):
        await message.answer(part)


async def _guard_limit(message: Message, limiter: RateLimiter, user_id: int) -> bool:
    ok, wait = limiter.allow(user_id)
    if not ok:
        mins = max(wait // 60, 1)
        await message.answer(
            f"Слишком много запросов к ИИ. Подождите около {mins} мин. "
            "или попросите админа поднять лимит в .env."
        )
    return ok


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Привет! Я бот для раскладов Таро и натальных карт.\n"
        "Выберите действие на клавиатуре ниже.",
        reply_markup=main_menu(),
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def cmd_help(message: Message) -> None:
    await message.answer(HELP, reply_markup=main_menu())


@router.message(Command("cancel"))
@router.message(F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ок, отменил. Выберите действие:", reply_markup=main_menu())


@router.message(Command("tarot"))
@router.message(F.text == "🔮 Расклад Таро")
async def tarot_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Выберите тип расклада:", reply_markup=spreads_keyboard())


@router.callback_query(F.data == "menu")
async def cb_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("Меню:", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data.startswith("spread:"))
async def cb_spread(
    callback: CallbackQuery,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
) -> None:
    key = callback.data.split(":", 1)[1]
    spread = SPREADS.get(key)
    if not spread:
        await callback.answer("Неизвестный расклад", show_alert=True)
        return
    await state.set_data({"spread": key})
    if spread.needs_question:
        await state.set_state(TarotStates.waiting_question)
        await callback.message.answer(
            f"{spread.emoji} Расклад «{spread.title}»\n"
            "Напишите вопрос или тему. Можно отправить «-», чтобы сделать общий расклад.",
            reply_markup=cancel_keyboard(),
        )
    else:
        await callback.message.answer(f"{spread.emoji} Делаю «{spread.title}»…")
        await _run_tarot(
            callback.message,
            state,
            question=None,
            user_id=callback.from_user.id,
            llm=llm,
            limiter=limiter,
            config=config,
        )
    await callback.answer()


@router.message(TarotStates.waiting_question)
async def tarot_question(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
) -> None:
    question = None if message.text.strip() in {"-", "—", "нет", "общий"} else message.text
    await _run_tarot(
        message,
        state,
        question=question,
        user_id=message.from_user.id,
        llm=llm,
        limiter=limiter,
        config=config,
    )


async def _run_tarot(
    message: Message,
    state: FSMContext,
    question: str | None,
    user_id: int,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
) -> None:
    data = await state.get_data()
    await state.clear()
    spread = SPREADS[data["spread"]]
    if not await _guard_limit(message, limiter, user_id):
        await message.answer("Выберите действие:", reply_markup=main_menu())
        return

    cards = draw(spread, config.reversed_chance)
    cards_block = format_cards(cards)
    await message.answer(
        f"{spread.emoji} <b>{spread.title}</b>\n\n"
        f"<b>Карты:</b>\n{cards_block}\n\nЖду интерпретацию от ИИ…",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )
    try:
        text = await llm.complete(tarot_prompt(spread.title, cards_block, question))
        await _reply_long(message, text)
    except Exception as exc:  # noqa: BLE001
        log.exception("tarot llm failed")
        await message.answer(
            f"Карты выпали, но ИИ не ответил: {exc}\n"
            "Проверьте LLM_API_KEY / LLM_MODEL в .env и попробуйте снова."
        )


@router.message(Command("natal"))
@router.message(F.text == "🌌 Натальная карта")
async def natal_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NatalStates.waiting_date)
    await message.answer(
        "Введите дату рождения в формате ДД.ММ.ГГГГ\nПример: 24.08.1995",
        reply_markup=cancel_keyboard(),
    )


@router.message(NatalStates.waiting_date)
async def natal_date(message: Message, state: FSMContext) -> None:
    try:
        birth_date = parse_date(message.text)
    except AstroError as exc:
        await message.answer(str(exc))
        return
    await state.update_data(birth_date=birth_date.isoformat())
    await state.set_state(NatalStates.waiting_time)
    await message.answer(
        "Введите время рождения (ЧЧ:ММ), например 14:30.\n"
        "Если не знаете — напишите «не знаю»."
    )


@router.message(NatalStates.waiting_time)
async def natal_time(message: Message, state: FSMContext) -> None:
    try:
        birth_time = parse_time(message.text)
    except AstroError as exc:
        await message.answer(str(exc))
        return
    await state.update_data(birth_time=birth_time.isoformat() if birth_time else None)
    await state.set_state(NatalStates.waiting_city)
    await message.answer("Введите город рождения, например: Москва")


@router.message(NatalStates.waiting_city)
async def natal_city(message: Message, state: FSMContext) -> None:
    try:
        place = await geocode(message.text)
    except AstroError as exc:
        await message.answer(str(exc))
        return
    await state.update_data(
        place_name=place.name,
        lat=place.latitude,
        lon=place.longitude,
        tz=place.timezone,
    )
    await state.set_state(NatalStates.waiting_focus)
    await message.answer(
        f"Нашёл: {place.name}\n"
        "О чём рассказать подробнее? Например: характер, отношения, карьера.\n"
        "Или отправьте «-» для общего обзора."
    )


@router.message(NatalStates.waiting_focus)
async def natal_focus(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
) -> None:
    data = await state.get_data()
    await state.clear()
    if not await _guard_limit(message, limiter, message.from_user.id):
        await message.answer("Выберите действие:", reply_markup=main_menu())
        return

    birth_date = date.fromisoformat(data["birth_date"])
    birth_time = time.fromisoformat(data["birth_time"]) if data.get("birth_time") else None
    place = Place(data["place_name"], data["lat"], data["lon"], data["tz"])
    focus = None if message.text.strip() in {"-", "—", "общий"} else message.text

    try:
        chart = calculate_chart(birth_date, birth_time, place)
    except AstroError as exc:
        await message.answer(str(exc), reply_markup=main_menu())
        return

    await message.answer(
        f"<b>Расчёт готов</b>\n\n<code>{chart.to_text()}</code>\n\nЖду интерпретацию от ИИ…",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )
    try:
        text = await llm.complete(natal_prompt(chart.to_text(), focus))
        await _reply_long(message, text)
    except Exception as exc:  # noqa: BLE001
        log.exception("natal llm failed")
        await message.answer(
            f"Карта посчитана, но ИИ не ответил: {exc}\n"
            "Проверьте LLM_API_KEY / LLM_MODEL в .env и попробуйте снова."
        )


@router.message()
async def fallback(message: Message) -> None:
    await message.answer("Выберите действие на клавиатуре или /help", reply_markup=main_menu())
