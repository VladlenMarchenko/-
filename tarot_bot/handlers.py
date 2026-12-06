from __future__ import annotations

import asyncio
import logging
from datetime import date, time
from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from astro import AstroError, Place, calculate_chart, geocode, parse_date, parse_time
from config import Config
from keyboards import (
    after_reading_keyboard,
    cancel_keyboard,
    main_menu,
    spreads_keyboard,
)
from llm import LLMClient, RateLimiter, followup_prompt, natal_prompt, split_message, tarot_prompt
from meanings import card_emoji, meaning, meaning_block
from memory import Journal
from photos import send_spread_photos
from ritual import SHUFFLE_FRAMES, format_reading_html, moon_line, offline_interpretation
from tarot import DECK, SPREADS, DrawnCard, draw, draw_one, format_cards

log = logging.getLogger(__name__)
router = Router()


class TarotStates(StatesGroup):
    waiting_question = State()
    waiting_deepen = State()


class NatalStates(StatesGroup):
    waiting_date = State()
    waiting_time = State()
    waiting_city = State()
    waiting_focus = State()


class LexiconStates(StatesGroup):
    waiting_card = State()


HELP = (
    "✦ <b>Lumina Tarot</b> — живые расклады с атмосферой ритуала.\n\n"
    "🌅 <b>Карта дня</b> — одна карта + стрик дней подряд\n"
    "🔮 <b>Расклад</b> — 11 схем, от да/нет до кельтского креста\n"
    "🌌 <b>Натал</b> — расчёт карты + интерпретация\n"
    "📖 <b>Значение карты</b> — справочник без ИИ\n"
    "📓 <b>Журнал</b> — последние расклады\n\n"
    f"{moon_line()}\n\n"
    "Если ИИ недоступен, бот всё равно даст офлайн-толкование по словарю.\n"
    "Команды: /start /day /tarot /natal /lexicon /journal /help /cancel"
)


async def _reply_long(message: Message, text: str) -> None:
    for part in split_message(text):
        await message.answer(part)


async def _guard_limit(message: Message, limiter: RateLimiter, user_id: int) -> bool:
    ok, wait = limiter.allow(user_id)
    if not ok:
        mins = max(wait // 60, 1)
        await message.answer(
            f"⏳ Слишком много запросов к ИИ. Подождите около {mins} мин.\n"
            "Справочник карт и журнал работают без лимита."
        )
    return ok


async def _ritual_pause(message: Message) -> None:
    status = await message.answer(SHUFFLE_FRAMES[0])
    for frame in SHUFFLE_FRAMES[1:]:
        await asyncio.sleep(0.55)
        try:
            await status.edit_text(frame)
        except Exception:  # noqa: BLE001
            break
    await asyncio.sleep(0.35)
    try:
        await status.delete()
    except Exception:  # noqa: BLE001
        pass


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    name = escape(message.from_user.first_name or "странник")
    await message.answer(
        f"✦ Добро пожаловать, <b>{name}</b>.\n"
        f"Я — <b>Lumina</b>: таро, натал и тихий ритуал в Telegram.\n\n"
        f"{moon_line()}\n\n"
        "Выберите действие на клавиатуре — или просто почувствуйте, какая кнопка зовёт.",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def cmd_help(message: Message) -> None:
    await message.answer(HELP, parse_mode="HTML", reply_markup=main_menu())


@router.message(Command("cancel"))
@router.message(F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ритуал остановлен. Что дальше?", reply_markup=main_menu())


@router.message(Command("tarot"))
@router.message(F.text == "🔮 Расклад")
@router.message(F.text == "🔮 Расклад Таро")
async def tarot_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        f"🔮 Выберите расклад\n{moon_line()}",
        reply_markup=spreads_keyboard(),
    )


@router.callback_query(F.data == "menu")
async def cb_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("Меню:", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "open_spreads")
async def cb_open_spreads(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("🔮 Выберите расклад:", reply_markup=spreads_keyboard())
    await callback.answer()


@router.callback_query(F.data == "open_day")
async def cb_open_day(
    callback: CallbackQuery,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
) -> None:
    await state.clear()
    await _run_daily(callback.message, callback.from_user.id, llm, limiter, config, journal)
    await callback.answer()


@router.callback_query(F.data.startswith("spread:"))
async def cb_spread(
    callback: CallbackQuery,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
) -> None:
    key = callback.data.split(":", 1)[1]
    spread = SPREADS.get(key)
    if not spread:
        await callback.answer("Неизвестный расклад", show_alert=True)
        return
    await state.set_data({"spread": key})
    if spread.needs_question:
        await state.set_state(TarotStates.waiting_question)
        blurb = f"\n<i>{escape(spread.blurb)}</i>" if spread.blurb else ""
        await callback.message.answer(
            f"{spread.emoji} <b>{escape(spread.title)}</b>{blurb}\n\n"
            "Сформулируйте вопрос одним-двумя предложениями.\n"
            "Или отправьте «-» для общего расклада.",
            parse_mode="HTML",
            reply_markup=cancel_keyboard(),
        )
    else:
        await _run_tarot(
            callback.message,
            state,
            question=None,
            user_id=callback.from_user.id,
            llm=llm,
            limiter=limiter,
            config=config,
            journal=journal,
        )
    await callback.answer()


@router.message(TarotStates.waiting_question)
async def tarot_question(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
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
        journal=journal,
    )


async def _run_tarot(
    message: Message,
    state: FSMContext,
    question: str | None,
    user_id: int,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
) -> None:
    data = await state.get_data()
    await state.clear()
    spread = SPREADS[data["spread"]]
    use_llm = await _guard_limit(message, limiter, user_id)

    await _ritual_pause(message)
    cards = draw(spread, config.reversed_chance)
    cards_block = format_cards(cards)
    await send_spread_photos(message, spread, cards, question)
    await message.answer(
        format_reading_html(spread, cards, question),
        parse_mode="HTML",
        reply_markup=main_menu(),
    )

    answer = ""
    if use_llm:
        await message.answer("🕯️ Слушаю карты…")
        try:
            answer = await llm.complete(
                tarot_prompt(spread.title, cards, question, cards_block)
            )
            await _reply_long(message, answer)
        except Exception as exc:  # noqa: BLE001
            log.exception("tarot llm failed")
            answer = offline_interpretation(spread, cards, question)
            await message.answer(
                f"ИИ сейчас молчит ({escape(str(exc)[:180])}).\n"
                "Держите словарное толкование:",
                parse_mode="HTML",
            )
            await _reply_long(message, answer)
    else:
        answer = offline_interpretation(spread, cards, question)
        await _reply_long(message, answer)

    rid = journal.save_reading(
        user_id,
        "tarot",
        spread.title,
        question or "",
        [c.as_dict() for c in cards],
        answer,
    )
    await message.answer(
        "Можно углубить этот расклад уточняющим вопросом.",
        reply_markup=after_reading_keyboard(rid),
    )


@router.callback_query(F.data.startswith("deepen:"))
async def cb_deepen(callback: CallbackQuery, state: FSMContext) -> None:
    rid = int(callback.data.split(":", 1)[1])
    await state.set_state(TarotStates.waiting_deepen)
    await state.update_data(deepen_id=rid)
    await callback.message.answer(
        "🔎 Что хотите прояснить в этом раскладе?\n"
        "Например: «что с работой?» или «как мне поступить?»",
        reply_markup=cancel_keyboard(),
    )
    await callback.answer()


@router.message(TarotStates.waiting_deepen)
async def deepen_answer(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    journal: Journal,
) -> None:
    data = await state.get_data()
    await state.clear()
    rec = journal.get_reading(message.from_user.id, int(data["deepen_id"]))
    if not rec:
        await message.answer("Расклад не найден в журнале.", reply_markup=main_menu())
        return
    if not await _guard_limit(message, limiter, message.from_user.id):
        await message.answer("Попробуйте позже или откройте 📖 Значение карты.", reply_markup=main_menu())
        return
    await message.answer("🕯️ Углубляю…")
    try:
        text = await llm.complete(followup_prompt(rec.answer, message.text))
        await _reply_long(message, text)
        journal.save_reading(
            message.from_user.id,
            "deepen",
            f"Углубление: {rec.title}",
            message.text,
            [],
            text,
        )
    except Exception as exc:  # noqa: BLE001
        await message.answer(
            f"ИИ не ответил: {exc}\nМожно открыть 📖 справочник или новый расклад.",
            reply_markup=main_menu(),
        )
        return
    await message.answer("Готово.", reply_markup=main_menu())


# --- Daily card ---
@router.message(Command("day"))
@router.message(F.text == "🌅 Карта дня")
async def daily_card(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
) -> None:
    await state.clear()
    await _run_daily(message, message.from_user.id, llm, limiter, config, journal)


async def _run_daily(
    message: Message,
    user_id: int,
    llm: LLMClient,
    limiter: RateLimiter,
    config: Config,
    journal: Journal,
) -> None:
    existing = journal.today_card(user_id)
    if existing:
        name, rev, streak = existing
        card = DrawnCard("Энергия дня", name, rev)
        await message.answer(
            f"🌅 Карта дня уже вытянута.\n"
            f"🔥 Стрик: <b>{streak}</b> дн.\n\n"
            f"{card_emoji(name)} <b>{escape(name)}</b> "
            f"({'перевёрнутая' if rev else 'прямая'})\n"
            f"<i>{escape(meaning(name, rev))}</i>\n\n"
            f"{moon_line()}",
            parse_mode="HTML",
            reply_markup=main_menu(),
        )
        return

    await _ritual_pause(message)
    card = draw_one(config.reversed_chance)
    streak, _ = journal.save_daily(user_id, card.name, card.reversed)
    spread = SPREADS["day"]
    await send_spread_photos(message, spread, [card])
    await message.answer(
        format_reading_html(spread, [card])
        + f"\n\n🔥 Стрик: <b>{streak}</b> дн. подряд",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )

    use_llm = await _guard_limit(message, limiter, user_id)
    answer = meaning_block(card.name, card.reversed)
    if use_llm:
        try:
            answer = await llm.complete(
                tarot_prompt(spread.title, [card], "Какова энергия моего дня?", format_cards([card]))
            )
            await _reply_long(message, answer)
        except Exception:  # noqa: BLE001
            await _reply_long(message, offline_interpretation(spread, [card], None))
            answer = offline_interpretation(spread, [card], None)
    else:
        await _reply_long(message, offline_interpretation(spread, [card], None))
        answer = offline_interpretation(spread, [card], None)

    journal.save_reading(
        user_id, "daily", "Карта дня", "", [card.as_dict()], answer
    )


# --- Lexicon ---
@router.message(Command("lexicon"))
@router.message(F.text == "📖 Значение карты")
async def lexicon_start(message: Message, state: FSMContext) -> None:
    await state.set_state(LexiconStates.waiting_card)
    await message.answer(
        "📖 Напишите название карты, например:\n"
        "<code>Шут</code>, <code>Тройка Кубков</code>, <code>Королева Мечей</code>\n\n"
        "Можно добавить слово «перевёрнутая».",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


@router.message(LexiconStates.waiting_card)
async def lexicon_lookup(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = message.text.strip()
    rev = "перевёр" in text.lower()
    name = (
        text.replace("(перевёрнутая)", "")
        .replace("перевёрнутая", "")
        .replace("перевернутая", "")
        .strip(" -—")
    )
    # fuzzy: case-insensitive match against deck
    match = next((c for c in DECK if c.lower() == name.lower()), None)
    if not match:
        # partial
        cands = [c for c in DECK if name.lower() in c.lower()]
        if len(cands) == 1:
            match = cands[0]
        elif cands:
            preview = ", ".join(cands[:8])
            await message.answer(
                f"Уточните карту. Похожие: {preview}",
                reply_markup=main_menu(),
            )
            return
    if not match:
        await message.answer(
            "Не нашёл карту. Пример: <code>Звезда</code> или <code>Паж Пентаклей</code>",
            parse_mode="HTML",
            reply_markup=main_menu(),
        )
        return
    from aiogram.types import BufferedInputFile
    from cards_art import card_png_bytes

    preview = DrawnCard("Справочник", match, rev)
    await message.answer_photo(
        BufferedInputFile(card_png_bytes(preview), filename=f"{match}.png"),
        caption=f"{match} ({'перевёрнутая' if rev else 'прямая'})",
    )
    await message.answer(
        f"{card_emoji(match)} <b>{escape(match)}</b>\n"
        f"<b>Прямая:</b> {escape(meaning(match, False))}\n"
        f"<b>Перевёрнутая:</b> {escape(meaning(match, True))}\n\n"
        f"{'Сейчас смотрим перевёрнутый акцент.' if rev else moon_line()}",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


# --- Journal ---
@router.message(Command("journal"))
@router.message(F.text == "📓 Журнал")
async def journal_view(message: Message, journal: Journal) -> None:
    rows = journal.last_readings(message.from_user.id, limit=5)
    if not rows:
        await message.answer("Журнал пуст — сделайте первый расклад 🔮", reply_markup=main_menu())
        return
    lines = ["📓 <b>Последние расклады</b>\n"]
    for r in rows:
        q = escape(r.question[:60]) if r.question else "—"
        lines.append(
            f"#{r.id} · {escape(r.title)}\n"
            f"<i>{escape(r.created_at)}</i>\n"
            f"Вопрос: {q}\n"
        )
    await message.answer("\n".join(lines), parse_mode="HTML", reply_markup=main_menu())


# --- Natal ---
@router.message(Command("natal"))
@router.message(F.text.in_({"🌌 Натал", "🌌 Натальная карта"}))
async def natal_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NatalStates.waiting_date)
    await message.answer(
        f"🌌 Натальная карта\n{moon_line()}\n\n"
        "Дата рождения: ДД.ММ.ГГГГ\nПример: 24.08.1995",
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
        "Время рождения (ЧЧ:ММ), например 14:30.\n"
        "Если не знаете — «не знаю»."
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
    await message.answer("Город рождения, например: Москва")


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
        "Фокус: характер / отношения / карьера — или «-» для общего обзора."
    )


@router.message(NatalStates.waiting_focus)
async def natal_focus(
    message: Message,
    state: FSMContext,
    llm: LLMClient,
    limiter: RateLimiter,
    journal: Journal,
) -> None:
    data = await state.get_data()
    await state.clear()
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
        f"<b>Расчёт готов</b>\n{moon_line()}\n\n<code>{escape(chart.to_text())}</code>",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )

    answer = chart.to_text()
    if await _guard_limit(message, limiter, message.from_user.id):
        await message.answer("🕯️ Читаю натал…")
        try:
            answer = await llm.complete(natal_prompt(chart.to_text(), focus))
            await _reply_long(message, answer)
        except Exception as exc:  # noqa: BLE001
            await message.answer(
                f"ИИ не ответил: {exc}\nНиже сырой расчёт — можете сохранить его.",
                reply_markup=main_menu(),
            )
    journal.save_reading(
        message.from_user.id, "natal", "Натальная карта", focus or "", [], answer
    )


@router.message()
async def fallback(message: Message) -> None:
    await message.answer(
        "Выберите действие на клавиатуре или /help",
        reply_markup=main_menu(),
    )
