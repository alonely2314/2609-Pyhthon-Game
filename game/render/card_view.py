"""Card rendering. The heart of a card is the "how to draw" hint: a real Quick, Draw! doodle + stroke-order numbers + direction arrows + what to draw.

Layout (width w, height 1.42w):
    +(cost)--[ name ]---------+
    |  +-- art (stroke hints)-+ |
    |  +----------------------+ |
    |   draw > snowman · 3 strokes|
    |      effect text...       |
    +------[ attack ]-----------+
"""
from __future__ import annotations

from PIL import Image

from config import settings
from game.data.cards import CARDS, CardDef
from game.drawing.reference import get_reference
from game.render.doodle import doodle_image
from game.render.sketch import Canvas, darker, lighter

RATIO = 1.42
KIND_NAMES = {"attack": "Attack", "defend": "Defend", "summon": "Summon", "skill": "Skill"}


def frame_color(d: CardDef):
    if d.owner == "hunter":
        return {"attack": (168, 76, 52), "defend": (58, 128, 124)}.get(d.kind, (120, 120, 120))
    return darker(settings.ELEMENT_COLORS.get(d.element, (120, 120, 160)), 0.86)


def card_image(card_id: str, w: int = 150, seed: int = 0) -> Image.Image:
    d = CARDS[card_id]
    h = int(w * RATIO)
    k = w / 150.0
    c = Canvas(w, h, ss=3, seed=seed + sum(map(ord, card_id)))
    fc = frame_color(d)
    # frame + inner paper
    c.rrect(3 * k, 3 * k, w - 3 * k, h - 3 * k, 12 * k, fill=fc, width=2.6 * k)
    c.rrect(9 * k, 24 * k, w - 9 * k, h - 10 * k, 7 * k, fill=settings.PAPER, outline=darker(fc, 0.55), width=1.4 * k)
    # art window
    ax0, ay0, ax1, ay1 = 15 * k, 33 * k, w - 15 * k, 128 * k
    c.rrect(ax0, ay0, ax1, ay1, 5 * k, fill=(246, 240, 226), outline=darker(fc, 0.5), width=1.3 * k, wash=False)
    ref = get_reference(d.category)
    art = doodle_image(ref["drawing"], int((ax1 - ax0) * 3), int((ay1 - ay0) * 3), width=3.0 * k * 3,
                       hints=True, seed=seed, ss=1, pad=0.11)
    c.paste(art, (ax0, ay0))
    # name banner
    c.shape([(26 * k, 7 * k), (w - 12 * k, 7 * k), (w - 16 * k, 17 * k), (w - 12 * k, 28 * k), (26 * k, 28 * k)],
            fill=lighter(settings.PAPER, 0.3), width=1.8 * k)
    c.text((w / 2 + 6 * k, 18 * k), d.name, 15 * k, settings.INK, title=True)
    # cost gem
    c.ellipse(16 * k, 17 * k, 13 * k, 13 * k, fill=settings.GOLD, width=2.2 * k)
    c.text((16 * k, 18.5 * k), str(d.cost), 17 * k, (70, 40, 16), title=True)
    # once per turn
    if d.once_per_turn:
        c.shape([(ax1 - 30 * k, ay0 + 3 * k), (ax1 - 3 * k, ay0 + 3 * k), (ax1 - 3 * k, ay0 + 15 * k), (ax1 - 30 * k, ay0 + 15 * k)],
                fill=settings.RED, width=1.0 * k)
        c.text((ax1 - 16.5 * k, ay0 + 9.5 * k), "1/turn", 8 * k, (255, 245, 230))
    if d.exhaust:                     # removed after playing (exhaust)
        c.shape([(ax1 - 38 * k, ay0 + 3 * k), (ax1 - 3 * k, ay0 + 3 * k), (ax1 - 3 * k, ay0 + 15 * k), (ax1 - 38 * k, ay0 + 15 * k)],
                fill=(110, 110, 120), width=1.0 * k)
        c.text((ax1 - 20.5 * k, ay0 + 9.5 * k), "Exhaust", 8 * k, (255, 245, 230))
    # what to draw
    n = len(ref["drawing"])
    c.text((w / 2, 137 * k), f"Draw: {d.draw_word} · {n} stroke{'s' if n > 1 else ''}", 9.2 * k, darker(fc, 0.6))
    c.line([(22 * k, 145 * k), (w - 22 * k, 145 * k)], darker(fc, 0.5), 0.8 * k, 0.5, passes=1, alpha=120)
    # effect text
    lines = d.desc.split("\n")
    size = 10.4 * k if len(lines) <= 3 else 9.6 * k
    y = 156 * k
    for line in lines:
        c.text((w / 2, y), line, size, settings.INK)
        y += size * 1.32
    # type label
    kind = KIND_NAMES.get(d.kind, "")
    c.shape([(w / 2 - 22 * k, h - 16 * k), (w / 2 + 22 * k, h - 16 * k), (w / 2 + 26 * k, h - 9 * k),
             (w / 2 + 22 * k, h - 2 * k), (w / 2 - 22 * k, h - 2 * k), (w / 2 - 26 * k, h - 9 * k)],
            fill=lighter(fc, 0.15), width=1.6 * k)
    c.text((w / 2, h - 9 * k), kind, 9 * k, (255, 248, 236))
    return c.to_image()


def card_back(w: int = 150, seed: int = 0) -> Image.Image:
    h = int(w * RATIO)
    k = w / 150
    c = Canvas(w, h, ss=3, seed=seed)
    c.rrect(3 * k, 3 * k, w - 3 * k, h - 3 * k, 12 * k, fill=(70, 60, 90), width=2.6 * k)
    c.rrect(14 * k, 14 * k, w - 14 * k, h - 14 * k, 8 * k, fill=(90, 80, 116), outline=settings.GOLD, width=1.6 * k)
    c.text((w / 2, h / 2), "DQ", 40 * k, settings.GOLD, title=True)
    return c.to_image()
