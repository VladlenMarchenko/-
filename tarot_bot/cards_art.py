"""Генерация PNG-карт Таро для отправки в Telegram (офлайн, без внешних URL)."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from meanings import MAJOR
from tarot import MAJOR_ARCANA, DrawnCard

ASSETS = Path(__file__).resolve().parent / "assets"
W, H = 420, 720
MARGIN = 26

SUIT_COLORS = {
    "Жезлов": ((42, 14, 10), (168, 64, 36), (255, 214, 160)),
    "Кубков": ((10, 24, 48), (48, 110, 168), (190, 220, 255)),
    "Мечей": ((16, 18, 28), (100, 112, 130), (230, 236, 245)),
    "Пентаклей": ((14, 32, 18), (58, 128, 70), (210, 230, 175)),
}
MAJOR_BG = ((14, 8, 26), (96, 58, 150), (245, 220, 150))
ROMAN = [
    "0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI",
]


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for name in names:
        path = ASSETS / name
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=size)
            except OSError:
                pass
    for path in (
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _palette(name: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    if name in MAJOR:
        return MAJOR_BG
    for suit, colors in SUIT_COLORS.items():
        if name.endswith(suit):
            return colors
    return MAJOR_BG


def _gradient(size: tuple[int, int], c1: tuple[int, int, int], c2: tuple[int, int, int]) -> Image.Image:
    w, h = size
    base = Image.new("RGB", size, c1)
    top = Image.new("RGB", size, c2)
    mask = Image.linear_gradient("L").resize(size)
    return Image.composite(top, base, mask)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [text]


def render_card(card: DrawnCard) -> Image.Image:
    bg, accent, ink = _palette(card.name)
    img = _gradient((W, H), bg, tuple(min(255, c + 35) for c in accent))
    # soft vignette
    vignette = Image.new("L", (W, H), 0)
    vdraw = ImageDraw.Draw(vignette)
    vdraw.ellipse((-40, -40, W + 40, H + 40), fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(40))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.composite(img, dark, vignette)

    draw = ImageDraw.Draw(img)
    frame = (MARGIN, MARGIN, W - MARGIN, H - MARGIN)
    draw.rounded_rectangle(frame, radius=32, outline=ink, width=3)
    draw.rounded_rectangle(
        (MARGIN + 10, MARGIN + 10, W - MARGIN - 10, H - MARGIN - 10),
        radius=26,
        outline=accent,
        width=1,
    )

    title_font = _font(34, bold=True)
    small = _font(20)
    huge = _font(64, bold=True)
    pos_font = _font(18)

    if card.name in MAJOR_ARCANA:
        badge = ROMAN[MAJOR_ARCANA.index(card.name)]
        subtitle = "Старший Аркан"
    else:
        parts = card.name.split(" ", 1)
        badge = parts[0]
        subtitle = parts[1] if len(parts) > 1 else ""

    draw.text((W // 2, 78), badge, font=huge, fill=ink, anchor="mt")
    if subtitle:
        draw.text((W // 2, 155), subtitle.upper(), font=small, fill=accent, anchor="mt")

    cx, cy = W // 2, H // 2 - 10
    for r, width in ((120, 2), (88, 2), (52, 3)):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ink, width=width)
    draw.polygon([(cx, cy - 46), (cx + 46, cy), (cx, cy + 46), (cx - 46, cy)], outline=ink)
    # inner spark
    draw.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=ink)

    name_lines = _wrap(draw, card.name, title_font, W - 2 * MARGIN - 36)
    y = H - 210
    for line in name_lines[:3]:
        draw.text((W // 2, y), line, font=title_font, fill=ink, anchor="mt")
        y += 40

    orient = "ПЕРЕВЁРНУТАЯ" if card.reversed else "ПРЯМАЯ"
    draw.text((W // 2, H - 95), orient, font=small, fill=accent, anchor="mt")
    draw.text((W // 2, H - 62), card.position, font=pos_font, fill=ink, anchor="mt")

    if card.reversed:
        img = img.rotate(180, expand=False)
    return img


def card_png_bytes(card: DrawnCard) -> bytes:
    buf = io.BytesIO()
    render_card(card).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def collage_png_bytes(cards: list[DrawnCard], columns: int | None = None) -> bytes:
    n = len(cards)
    if n == 0:
        raise ValueError("no cards")
    if n == 1:
        return card_png_bytes(cards[0])

    cols = columns or (2 if n <= 4 else 3 if n <= 9 else 5)
    rows = (n + cols - 1) // cols
    pad = 20
    thumb_w, thumb_h = W // 2, H // 2
    canvas_w = cols * thumb_w + (cols + 1) * pad
    canvas_h = rows * thumb_h + (rows + 1) * pad + 72
    canvas = _gradient((canvas_w, canvas_h), (10, 8, 18), (36, 22, 58))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (canvas_w // 2, 26),
        "LUMINA TAROT",
        font=_font(26, bold=True),
        fill=(235, 210, 150),
        anchor="mt",
    )

    for i, card in enumerate(cards):
        r, c = divmod(i, cols)
        x = pad + c * (thumb_w + pad)
        y = 64 + pad + r * (thumb_h + pad)
        thumb = render_card(card).resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        canvas.paste(thumb, (x, y))

    buf = io.BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
