"""Отправка карт фотографиями в Telegram."""
from __future__ import annotations

import logging

from aiogram.types import BufferedInputFile, InputMediaPhoto, Message

from cards_art import card_png_bytes, collage_png_bytes
from tarot import DrawnCard, Spread

log = logging.getLogger(__name__)


async def send_spread_photos(
    message: Message,
    spread: Spread,
    cards: list[DrawnCard],
    question: str | None = None,
) -> None:
    """Коллаж всегда; для 2–4 карт дополнительно альбом крупных карт."""
    caption_bits = [f"{spread.emoji} {spread.title}"]
    if question:
        caption_bits.append(question[:150])
    caption = "\n".join(caption_bits)

    try:
        collage = collage_png_bytes(cards)
        await message.answer_photo(
            BufferedInputFile(collage, filename=f"spread_{spread.key}.png"),
            caption=caption[:1024],
        )
    except Exception:  # noqa: BLE001
        log.exception("collage send failed")
        return

    if len(cards) == 1 or len(cards) > 4:
        return

    media: list[InputMediaPhoto] = []
    files: list[BufferedInputFile] = []
    for i, card in enumerate(cards):
        raw = card_png_bytes(card)
        bio = BufferedInputFile(raw, filename=f"card_{i}_{card.name}.png")
        files.append(bio)
        cap = f"{card.position}: {card.label}" if i == 0 else f"{card.position}: {card.label}"
        media.append(InputMediaPhoto(media=bio, caption=cap[:1024] if i < 2 else None))
    try:
        await message.answer_media_group(media)
    except Exception:  # noqa: BLE001
        log.exception("media group failed; sending one by one")
        for i, card in enumerate(cards):
            await message.answer_photo(
                BufferedInputFile(card_png_bytes(card), filename=f"card_{i}.png"),
                caption=f"{card.position}: {card.label}"[:1024],
            )
