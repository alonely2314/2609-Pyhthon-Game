"""Hand-drawn icons: map nodes, top bar, intents, tools. All drawn in a 100x100 coordinate system, then scaled as needed."""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image

from config import settings
from game.render.sketch import Canvas, darker, lighter

INK = settings.INK
SEPIA = (70, 52, 44)


def _c(seed=0) -> Canvas:
    return Canvas(100, 100, ss=3, seed=seed)


def _star(cx, cy, r1, r2, n=5, rot=-90):
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(rot + i * 180 / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


# ================================================================ map nodes
def enemy(c: Canvas, col=SEPIA, eye=(240, 230, 210), big=False):
    k = 1.0 if not big else 1.08
    c.shape([(22, 40), (14, 12), (36, 28)], fill=col, width=2.4)
    c.shape([(78, 40), (86, 12), (64, 28)], fill=col, width=2.4)
    c.ellipse(50, 56, 34 * k, 32 * k, fill=col, width=2.6)
    c.shape([(30, 46), (46, 54), (32, 58)], fill=eye, outline=None, alpha=255, wash=False)
    c.shape([(70, 46), (54, 54), (68, 58)], fill=eye, outline=None, alpha=255, wash=False)
    c.shape([(30, 68), (38, 76), (44, 68), (50, 76), (56, 68), (62, 76), (70, 68), (64, 82), (36, 82)],
            fill=eye, outline=None, alpha=255, wash=False)


def node_icon(kind: str, seed: int = 0) -> Image.Image:
    c = _c(seed)
    if kind == "enemy":
        enemy(c)
    elif kind == "elite":
        c.glow(50, 54, 28, (220, 60, 120), 120)
        for x0, x1 in ((10, 30), (90, 70)):
            c.shape([(x0, 44), (x0 + (x1 - x0) * 0.2, 4), (x1, 30)], fill=(220, 90, 70), width=2.2)
        enemy(c, col=(122, 40, 86), eye=(255, 214, 90), big=True)
    elif kind == "unknown":
        c.ellipse(50, 50, 38, 38, fill=(196, 160, 104), width=2.6)
        c.ellipse(50, 50, 30, 30, fill=None, outline=darker((196, 160, 104), 0.7), width=1.4)
        c.text((50, 52), "?", 56, SEPIA, title=True)
    elif kind == "merchant":
        c.shape([(28, 40), (72, 40), (88, 70), (78, 90), (22, 90), (12, 70)], fill=(116, 142, 70), width=2.4)
        c.shape([(34, 40), (40, 22), (50, 30), (60, 22), (66, 40)], fill=(116, 142, 70), width=2.2)
        c.line([(30, 40), (70, 40)], width=3.2)
        c.ellipse(50, 66, 14, 14, fill=settings.GOLD, width=2.0)
        c.text((50, 68), "$", 18, SEPIA, title=True)
    elif kind == "chest":
        c.shape([(14, 46), (86, 46), (86, 86), (14, 86)], fill=(170, 116, 58), width=2.4)
        c.shape([(14, 46), (16, 30), (30, 20), (70, 20), (84, 30), (86, 46)], fill=(190, 134, 70), width=2.4)
        for x in (26, 74):
            c.shape([(x - 4, 22), (x + 4, 22), (x + 4, 86), (x - 4, 86)], fill=(120, 120, 130), width=1.4)
        c.shape([(43, 40), (57, 40), (57, 58), (43, 58)], fill=settings.GOLD, width=2.0)
    elif kind == "rest":
        c.glow(50, 58, 26, (255, 150, 60), 130)
        c.shape([(14, 82), (20, 74), (86, 88), (80, 96)], fill=(120, 80, 50), width=2.2)
        c.shape([(86, 82), (80, 74), (14, 88), (20, 96)], fill=(140, 92, 56), width=2.2)
        c.shape([(50, 8), (66, 40), (72, 58), (62, 80), (38, 80), (28, 58), (36, 40), (42, 50)], fill=(226, 84, 40), width=2.2)
        c.shape([(50, 40), (60, 58), (56, 76), (44, 76), (40, 60)], fill=(250, 200, 70), outline=None, alpha=255)
    elif kind == "start":
        c.shape([(8, 88), (50, 14), (92, 88)], fill=(84, 70, 62), width=2.6)
        c.shape([(36, 88), (50, 52), (64, 88)], fill=(36, 28, 30), width=2.0)
        c.line([(50, 14), (50, 2)], width=2.2)
        c.shape([(50, 2), (68, 7), (50, 12)], fill=settings.RED, width=1.6)
        c.line([(4, 90), (96, 90)], width=2.4)
    elif kind == "boss":
        c.glow(50, 54, 28, (240, 80, 40), 140)
        enemy(c, col=(150, 46, 34), eye=(255, 220, 80), big=True)
    return c.to_image()


# ================================================================ top bar / UI
def ui_icon(name: str, seed: int = 0) -> Image.Image:
    c = _c(seed)
    if name == "heart":
        pts = [(50, 88)] + Canvas.ellipse_pts(30, 38, 22, 22, 12, math.radians(135), math.radians(325)) + \
              Canvas.ellipse_pts(70, 38, 22, 22, 12, math.radians(215), math.radians(405))
        c.shape(pts, fill=(214, 46, 52), width=3.0)
        c.ellipse(32, 32, 7, 5, fill=(255, 190, 190), outline=None, alpha=200, wash=False)
    elif name == "coin":
        c.ellipse(50, 50, 40, 40, fill=settings.GOLD, width=3.0)
        c.ellipse(50, 50, 30, 30, fill=lighter(settings.GOLD, 0.15), outline=darker(settings.GOLD, 0.6), width=2.0)
        c.shape([(50, 30), (66, 62), (34, 62)], fill=None, outline=darker(settings.GOLD, 0.5), width=3.2)
    elif name == "stairs":
        c.shape([(10, 88), (10, 70), (32, 70), (32, 50), (54, 50), (54, 30), (76, 30), (76, 10), (92, 10), (92, 88)],
                fill=(196, 222, 206), width=2.6)
    elif name == "deck":
        c.rrect(30, 14, 86, 84, 8, fill=(232, 222, 200), width=2.4)
        c.rrect(14, 22, 70, 92, 8, fill=(244, 236, 218), width=2.6)
        c.shape(_star(42, 56, 16, 7), fill=settings.RED, width=1.6)
    elif name == "map":
        c.shape([(12, 22), (36, 12), (64, 22), (88, 12), (88, 80), (64, 90), (36, 80), (12, 90)], fill=(226, 208, 168), width=2.6)
        c.line([(36, 12), (36, 80)], width=1.4)
        c.line([(64, 22), (64, 90)], width=1.4)
        c.line([(22, 70), (36, 56), (50, 62), (66, 42)], settings.RED, width=2.2, jitter=0.4)
        c.text((74, 36), "×", 30, settings.RED_DARK, title=True)
    elif name == "gear":
        pts = []
        for i in range(32):
            r = 42 if (i // 2) % 2 == 0 else 32
            a = math.radians(i * 360 / 32)
            pts.append((50 + r * math.cos(a), 50 + r * math.sin(a)))
        c.shape(pts, fill=(180, 186, 190), width=2.4)
        c.ellipse(50, 50, 13, 13, fill=settings.TOPBAR, width=2.2)
    elif name == "clock":
        c.ellipse(50, 54, 36, 36, fill=(238, 226, 196), width=3.0)
        c.shape([(42, 8), (58, 8), (58, 18), (42, 18)], fill=settings.GOLD, width=2.0)
        c.line([(50, 54), (50, 32)], width=3.0)
        c.line([(50, 54), (66, 60)], width=3.0)
    elif name == "quill":
        c.shape([(80, 8), (92, 14), (60, 52), (30, 76), (26, 72), (48, 44)], fill=(232, 226, 212), width=2.4)
        c.line([(86, 12), (30, 74)], width=1.4)
        c.line([(28, 74), (12, 92)], width=3.4)
    elif name == "eraser":
        c.shape([(14, 66), (52, 24), (86, 54), (48, 94)], fill=(232, 150, 160), width=2.6)
        c.shape([(14, 66), (30, 48), (64, 80), (48, 94)], fill=(236, 236, 240), width=2.2)
        c.line([(8, 96), (60, 96)], width=1.6)
    elif name == "broom":
        c.line([(84, 8), (46, 54)], (140, 96, 60), width=5.0)
        c.shape([(40, 46), (58, 62), (40, 94), (8, 92), (14, 70)], fill=(226, 190, 100), width=2.4)
        for x in (18, 26, 34):
            c.line([(x + 10, 66), (x - 2, 90)], width=1.2)
    elif name == "intent_attack":
        c.shape([(18, 86), (14, 82), (66, 24), (86, 12), (76, 34), (22, 90)], fill=(220, 220, 228), width=2.6)
        c.shape([(14, 70), (30, 86), (24, 92), (8, 76)], fill=(150, 90, 50), width=2.2)
        c.shape([(26, 64), (40, 82), (36, 86), (20, 68)], fill=settings.GOLD, width=2.0)
    elif name == "intent_block":
        c.shape([(50, 8), (88, 22), (84, 60), (50, 94), (16, 60), (12, 22)], fill=(110, 170, 190), width=3.0)
        c.shape([(50, 20), (76, 30), (73, 58), (50, 82)], fill=(160, 210, 222), outline=None, alpha=200)
    elif name == "intent_buff":
        c.shape([(50, 6), (88, 50), (64, 50), (64, 94), (36, 94), (36, 50), (12, 50)], fill=(222, 80, 60), width=3.0)
    elif name == "intent_skip":
        c.ellipse(50, 50, 38, 38, fill=(170, 200, 230), width=2.6)
        c.text((50, 52), "Zz", 40, INK, title=True)
    elif name == "target":
        c.ellipse(50, 50, 40, 40, fill=(214, 46, 52), width=2.6)
        c.ellipse(50, 50, 26, 26, fill=(250, 240, 230), width=2.2)
        c.ellipse(50, 50, 12, 12, fill=(214, 46, 52), width=2.0)
    elif name == "draw_pile":
        c.rrect(22, 10, 84, 90, 8, fill=(236, 226, 204), width=2.6)
        c.rrect(14, 16, 76, 96, 8, fill=(246, 238, 220), width=2.6)
        c.shape([(45, 30), (60, 58), (52, 58), (56, 82), (38, 50), (46, 50)], fill=settings.RED, width=1.8)
    elif name == "discard_pile":
        c.rrect(22, 10, 84, 90, 8, fill=(196, 190, 200), width=2.6)
        c.rrect(14, 16, 76, 96, 8, fill=(214, 208, 218), width=2.6)
        c.line([(28, 34), (62, 76)], (120, 110, 130), width=3.0)
        c.line([(62, 34), (28, 76)], (120, 110, 130), width=3.0)
    elif name == "pen":
        c.shape([(70, 10), (90, 30), (36, 84), (16, 88), (20, 66)], fill=(232, 176, 58), width=2.6)
        c.shape([(20, 66), (36, 84), (16, 88)], fill=(70, 52, 44), width=1.8)
        c.line([(62, 18), (82, 38)], width=2.0)
    return c.to_image()


def ap_orb(cur: int, mx: int, active: bool = True, seed: int = 0) -> Image.Image:
    c = Canvas(110, 110, 3, seed)
    col = settings.GOLD if active else (140, 130, 110)
    c.glow(55, 55, 36, (255, 210, 90) if active else (90, 90, 90), 120)
    pts = [(55 + 44 * math.cos(math.radians(a)), 55 + 46 * math.sin(math.radians(a))) for a in range(-90, 270, 45)]
    c.shape(pts, fill=col, width=3.2)
    inner = [(55 + 30 * math.cos(math.radians(a)), 55 + 31 * math.sin(math.radians(a))) for a in range(-90, 270, 45)]
    c.shape(inner, fill=lighter(col, 0.25), outline=darker(col, 0.6), width=1.6)
    for (a, b) in zip(pts, inner):
        c.line([a, b], darker(col, 0.6), 1.2, 0.2, passes=1)
    c.text((55, 57), f"{cur}/{mx}", 32, (60, 40, 20), title=True, stroke=1.5, stroke_color=(255, 240, 200))
    return c.to_image()


@lru_cache(maxsize=None)
def status_badge(key: str, seed: int = 0) -> Image.Image:
    """Status icons: colored circle + small white symbol (drop / snowflake / flame / bolt / star / ice cube / shield / arrow)."""
    from game.data.statuses import STATUS_INFO
    _, color, _ = STATUS_INFO[key]
    c = _c(seed)
    c.ellipse(50, 50, 44, 44, fill=color, width=3.6)
    W = (255, 252, 240)
    ink = darker(color, 0.45)
    if key == "wet":
        c.shape([(50, 16)] + Canvas.ellipse_pts(50, 58, 20, 20, 16, math.radians(-30), math.radians(210)) + [(50, 16)],
                fill=W, outline=ink, width=2.6)
    elif key == "chill":
        for a in (0, 60, 120):
            r = math.radians(a)
            c.line([(50 - 30 * math.cos(r), 50 - 30 * math.sin(r)), (50 + 30 * math.cos(r), 50 + 30 * math.sin(r))],
                   W, 7, 0.4, passes=1)
    elif key == "burn":
        c.shape([(50, 14), (64, 40), (72, 60), (62, 82), (38, 82), (28, 60), (36, 42), (44, 52)], fill=W, outline=ink, width=2.6)
    elif key == "paralyze":
        c.shape([(58, 12), (30, 54), (48, 54), (40, 88), (72, 42), (54, 42)], fill=W, outline=ink, width=2.6)
    elif key == "stun":
        c.shape(_star(50, 50, 32, 13), fill=W, outline=ink, width=2.6)
    elif key == "freeze":
        c.shape([(26, 30), (70, 22), (76, 68), (32, 76)], fill=W, outline=ink, width=2.6)
        c.line([(36, 38), (50, 35)], color, 4, 0.3, passes=1)
    elif key in ("stun_immune", "freeze_immune"):
        c.shape([(50, 16), (76, 26), (72, 58), (50, 84), (28, 58), (24, 26)], fill=W, outline=ink, width=2.6)
        c.line([(36, 66), (64, 34)], ink, 5, 0.3, passes=1)
    elif key == "strength":
        c.shape([(50, 14), (78, 46), (60, 46), (60, 84), (40, 84), (40, 46), (22, 46)], fill=W, outline=ink, width=2.6)
    return c.to_image()
