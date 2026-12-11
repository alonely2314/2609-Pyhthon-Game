"""The two procedurally drawn heroes: Hunter / Mage (same ink line + watercolor brush).

200x290 coordinate system, feet at (100, 272). Each variant has different ink jitter; cycling them gives the "boiling line" hand-drawn animation.
"""
from __future__ import annotations

from PIL import Image

from config import settings
from game.render.sketch import Canvas, darker

W, H = 200, 290
SKIN = (238, 204, 166)


def _shadow(c: Canvas):
    c.ellipse(100, 274, 56, 9, fill=(10, 12, 16), outline=None, alpha=90, wash=False)


def _face(c: Canvas, cx, cy, r, eye=(250, 240, 180), brim_y=None):
    c.ellipse(cx, cy, r, r * 1.02, fill=SKIN, width=2.0)
    # shadow under the hat brim + glowing eyes: mysterious, and easier to read at small sizes
    c.ellipse(cx, cy - r * 0.25, r * 0.95, r * 0.45, fill=(60, 46, 52), outline=None, alpha=150, wash=False)
    c.glow(cx - r * 0.36, cy - r * 0.12, r * 0.35, eye, 160)
    c.glow(cx + r * 0.36, cy - r * 0.12, r * 0.35, eye, 160)
    c.ellipse(cx - r * 0.36, cy - r * 0.12, r * 0.13, r * 0.16, fill=eye, outline=None, alpha=255, wash=False)
    c.ellipse(cx + r * 0.36, cy - r * 0.12, r * 0.13, r * 0.16, fill=eye, outline=None, alpha=255, wash=False)
    c.ellipse(cx - r * 0.5, cy + r * 0.38, r * 0.18, r * 0.1, fill=(230, 140, 130), outline=None, alpha=120, wash=False)
    c.ellipse(cx + r * 0.5, cy + r * 0.38, r * 0.18, r * 0.1, fill=(230, 140, 130), outline=None, alpha=120, wash=False)


def hunter(variant: int = 0) -> Image.Image:
    c = Canvas(W, H, 3, seed=100 + variant)
    coat = (172, 128, 72)
    cape = (74, 96, 66)
    _shadow(c)
    # cape (behind)
    c.shape([(70, 116), (132, 116), (152, 248), (120, 262), (84, 262), (50, 248)], fill=cape)
    # legs + boots
    c.shape([(80, 218), (97, 218), (96, 258), (79, 258)], fill=(96, 84, 64))
    c.shape([(104, 218), (121, 218), (122, 258), (105, 258)], fill=(96, 84, 64))
    c.shape([(74, 250), (99, 250), (100, 272), (68, 272), (68, 262)], fill=(82, 56, 40))
    c.shape([(103, 250), (127, 250), (136, 262), (136, 272), (103, 272)], fill=(82, 56, 40))
    # rifle on the back
    c.shape([(46, 206), (52, 200), (164, 104), (170, 110)], fill=(110, 76, 48), width=1.8)
    c.shape([(118, 148), (122, 143), (176, 98), (180, 103)], fill=(130, 130, 140), width=1.6)
    # coat
    body = [(72, 118), (128, 118), (140, 232), (100, 242), (60, 232)]
    c.shape(body, fill=coat)
    c.fill([(112, 120), (128, 118), (140, 232), (114, 238)], darker(coat, 0.75), alpha=110, wash=False)
    c.line([(100, 132), (101, 238)], width=1.4)
    c.line([(86, 210), (84, 236)], width=1.0, alpha=150)
    c.line([(116, 210), (119, 236)], width=1.0, alpha=150)
    # belt + buckle + pouch
    c.shape([(64, 180), (136, 180), (137, 192), (63, 192)], fill=(80, 56, 40))
    c.shape([(94, 178), (106, 178), (106, 194), (94, 194)], fill=settings.GOLD, width=1.6)
    c.shape([(68, 190), (84, 190), (84, 208), (68, 208)], fill=(130, 92, 56), width=1.6)
    # arms
    c.shape([(73, 122), (60, 128), (52, 176), (66, 182), (78, 142)], fill=coat)
    c.ellipse(59, 184, 7, 7, fill=SKIN, width=1.6)
    c.shape([(126, 122), (140, 128), (152, 158), (142, 166), (124, 142)], fill=coat)
    c.ellipse(149, 162, 7, 7, fill=SKIN, width=1.6)
    # boomerang hanging at the hip
    c.shape([(132, 196), (150, 186), (156, 190), (140, 200), (150, 216), (144, 220)], fill=(186, 140, 80), width=1.6)
    # scarf
    c.shape([(72, 110), (128, 110), (132, 126), (68, 126)], fill=settings.RED)
    c.shape([(76, 122), (90, 124), (82, 164), (70, 160)], fill=settings.RED)
    # head + hat + feather
    _face(c, 100, 94, 20, eye=(236, 244, 170))
    c.shape([(116, 68), (136, 44), (156, 30), (146, 50), (124, 74)], fill=settings.GOLD, width=1.6)
    c.line([(120, 70), (150, 36)], width=1.0)
    c.ellipse(100, 78, 42, 9, fill=(92, 104, 62))
    c.shape([(79, 78), (82, 50), (97, 42), (116, 44), (122, 78)], fill=(92, 104, 62))
    c.shape([(80, 70), (121, 70), (122, 78), (79, 78)], fill=(58, 46, 36), width=1.6)
    return c.to_image()


def mage(variant: int = 0) -> Image.Image:
    c = Canvas(W, H, 3, seed=200 + variant)
    robe = (92, 100, 186)
    hat = (66, 70, 146)
    _shadow(c)
    # staff (behind)
    c.shape([(146, 60), (152, 60), (158, 272), (152, 272)], fill=(120, 82, 50), width=1.8)
    c.glow(149, 46, 22, (120, 220, 250), 170)
    c.ellipse(149, 46, 11, 11, fill=(130, 214, 240), width=2.0)
    c.ellipse(146, 42, 3.5, 3.5, fill=(250, 255, 255), outline=None, alpha=255, wash=False)
    c.shape([(138, 58), (149, 52), (160, 58), (156, 64), (142, 64)], fill=(120, 82, 50), width=1.6)
    # robe
    body = [(78, 118), (122, 118), (152, 264), (48, 264)]
    c.shape(body, fill=robe)
    c.fill([(108, 118), (122, 118), (152, 264), (118, 264)], darker(robe, 0.7), alpha=120, wash=False)
    c.shape([(52, 250), (148, 250), (152, 264), (48, 264)], fill=settings.GOLD, width=1.6)
    for (sx, sy, r) in ((78, 206, 6), (108, 172, 5), (126, 226, 6), (68, 238, 4), (96, 228, 4)):
        c.shape([(sx, sy - r), (sx + r * 0.3, sy - r * 0.3), (sx + r, sy), (sx + r * 0.3, sy + r * 0.3),
                 (sx, sy + r), (sx - r * 0.3, sy + r * 0.3), (sx - r, sy), (sx - r * 0.3, sy - r * 0.3)],
                fill=(250, 214, 110), width=1.0)
    # sleeves + hands
    c.shape([(80, 122), (60, 166), (46, 198), (74, 198), (88, 150)], fill=darker(robe, 0.88))
    c.ellipse(60, 200, 6.5, 6.5, fill=SKIN, width=1.6)
    c.shape([(118, 122), (142, 148), (154, 170), (140, 178), (116, 150)], fill=darker(robe, 0.88))
    c.ellipse(150, 170, 7, 7, fill=SKIN, width=1.6)
    # face + beard
    _face(c, 100, 92, 18, eye=(150, 236, 255))
    c.shape([(84, 100), (116, 100), (112, 126), (100, 152), (88, 126)], fill=(242, 238, 228), width=1.8)
    c.line([(92, 112), (100, 108), (108, 112)], width=1.2)
    # pointed hat (tip bent over)
    c.ellipse(100, 76, 46, 9, fill=hat)
    c.shape([(76, 76), (90, 42), (104, 22), (134, 10), (118, 30), (124, 76)], fill=hat)
    c.shape([(80, 66), (122, 66), (124, 76), (77, 76)], fill=settings.GOLD, width=1.6)
    c.shape([(104, 38), (106, 44), (112, 46), (106, 48), (104, 54), (102, 48), (96, 46), (102, 44)],
            fill=(250, 220, 120), width=1.0)
    return c.to_image()


def portrait(which: str, size: int = 64) -> Image.Image:
    """Top-bar portrait: crop of the head."""
    img = hunter(0) if which == "hunter" else mage(0)
    box = (52, 4, 152, 124) if which == "hunter" else (50, 2, 150, 122)
    return img.crop(box).resize((size, int(size * 1.2)), Image.LANCZOS)


DRAW = {"hunter": hunter, "mage": mage}
