"""Turn Quick, Draw! strokes into hand-drawn illustrations.

    doodle_image(...)  card art: each stroke in its own color + number at the start + arrow at the end = "copy me" stroke-order hints
    monster_image(...) enemies: thick ink lines + watercolor silhouette fill
    stroke_lengths / partial  drawing demo animation (strokes appear in order)
"""
from __future__ import annotations

import math
import random
from typing import List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from config import settings
from game.render.sketch import darker, lighter, pil_font

HINT_COLORS = [(214, 70, 58), (232, 146, 40), (196, 160, 30), (90, 160, 70), (50, 150, 160),
               (70, 110, 200), (140, 90, 190), (190, 80, 140), (120, 100, 80)]

QD = Sequence[Sequence[Sequence[int]]]


def _smooth(pts: List[Tuple[float, float]], k: int = 4) -> List[Tuple[float, float]]:
    """Catmull-Rom interpolation to round off the RDP-simplified polylines."""
    if len(pts) < 3:
        return pts
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(k):
            t = j / k
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[a]) + (-p0[a] + p2[a]) * t + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * t2
                                    + (-p0[a] + 3 * p1[a] - 3 * p2[a] + p3[a]) * t3) for a in (0, 1)))
    out.append(pts[-1])
    return out


def fit_strokes(drawing: QD, w: float, h: float, pad: float = 0.1, flip: bool = False) -> List[List[Tuple[float, float]]]:
    xs = [x for s in drawing for x in s[0]]
    ys = [y for s in drawing for y in s[1]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = min(w * (1 - 2 * pad) / max(x1 - x0, 1), h * (1 - 2 * pad) / max(y1 - y0, 1))
    ox = (w - (x1 - x0) * k) / 2
    oy = (h - (y1 - y0) * k) / 2
    out = []
    for sx, sy in drawing:
        pts = [((x - x0) * k + ox, (y - y0) * k + oy) for x, y in zip(sx, sy)]
        if flip:
            pts = [(w - x, y) for x, y in pts]
        out.append(_smooth(pts))
    return out


def _jitter(pts, amp, rng):
    if amp <= 0:
        return pts
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    return [(x + amp * math.sin(i * 0.7 + ph1), y + amp * math.cos(i * 0.5 + ph2)) for i, (x, y) in enumerate(pts)]


def stroke_lengths(strokes) -> List[float]:
    return [sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(s, s[1:])) for s in strokes]


def partial(strokes, progress: float) -> Tuple[List[List[Tuple[float, float]]], Optional[Tuple[float, float]]]:
    """Cut the strokes at a progress fraction of the total length (drawing demo animation). Returns (strokes, pen tip position)."""
    lens = stroke_lengths(strokes)
    remain = sum(lens) * max(0.0, min(1.0, progress))
    out, tip = [], None
    for s, L in zip(strokes, lens):
        if remain <= 0:
            break
        if remain >= L:
            out.append(s)
            tip = s[-1]
            remain -= L
            continue
        acc = 0.0
        part = [s[0]]
        for a, b in zip(s, s[1:]):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            if acc + d >= remain:
                t = (remain - acc) / d if d else 0
                p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                part.append(p)
                tip = p
                break
            part.append(b)
            acc += d
        out.append(part)
        remain = 0
    return out, tip


def _draw_stroke(d: ImageDraw.ImageDraw, pts, color, width):
    if len(pts) > 1:
        d.line(pts, fill=color, width=max(1, int(width)), joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def doodle_image(drawing: QD, w: int, h: int, ink=settings.INK, width: float = 3.0, hints: bool = True,
                 tint=None, seed: int = 0, ss: int = 3, pad: float = 0.12, progress: Optional[float] = None,
                 max_hints: int = 7) -> Image.Image:
    """Card art. hints=True: stroke-order numbers + direction arrows + one color per stroke."""
    rng = random.Random(seed)
    W, H = w * ss, h * ss
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    strokes = fit_strokes(drawing, W, H, pad)
    tip = None
    if progress is not None:
        strokes, tip = partial(strokes, progress)
    d = ImageDraw.Draw(img)
    wpx = width * ss
    # 1) colored underlay (slightly thicker, translucent) = which stroke this is
    if hints:
        under = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        du = ImageDraw.Draw(under)
        for i, s in enumerate(strokes):
            c = HINT_COLORS[i % len(HINT_COLORS)] if i < max_hints else (150, 140, 130)
            _draw_stroke(du, s, c + (150,), wpx * 2.4)
        img.alpha_composite(under.filter(ImageFilter.GaussianBlur(ss * 0.4)))
    elif tint:
        under = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        du = ImageDraw.Draw(under)
        for s in strokes:
            _draw_stroke(du, s, tuple(tint) + (90,), wpx * 3)
        img.alpha_composite(under.filter(ImageFilter.GaussianBlur(ss * 1.5)))
    # 2) ink lines (two passes, slightly offset = hand-drawn feel)
    for s in strokes:
        _draw_stroke(d, _jitter(s, 0.5 * ss, rng), tuple(ink) + (255,), wpx)
        _draw_stroke(d, _jitter(s, 0.9 * ss, rng), tuple(ink) + (120,), wpx * 0.5)
    # 3) start numbers (kept apart from each other) + end arrows
    if hints:
        r = min(W, H) * 0.055
        f = pil_font(int(r * 1.55), title=True)
        placed: List[Tuple[float, float]] = []
        for i, s in enumerate(strokes[:max_hints]):
            c = HINT_COLORS[i % len(HINT_COLORS)]
            if len(s) >= 2:
                _arrow(d, s, c, wpx * 1.1, r * 1.0)
            x, y = s[0]
            lx, ly = _label_pos(s, r, placed, W, H)
            placed.append((lx, ly))
            if math.hypot(lx - x, ly - y) > r * 0.5:
                d.line([(x, y), (lx, ly)], fill=c + (255,), width=max(1, int(ss * 1.2)))
            d.ellipse((x - wpx * 0.9, y - wpx * 0.9, x + wpx * 0.9, y + wpx * 0.9), fill=c + (255,))
            d.ellipse((lx - r, ly - r, lx + r, ly + r), fill=c + (255,), outline=tuple(ink) + (255,), width=max(1, ss))
            d.text((lx, ly + r * 0.06), str(i + 1), font=f, fill=(255, 252, 240, 255), anchor="mm")
    if tip is not None:
        x, y = tip
        r = wpx * 1.4
        d.ellipse((x - r, y - r, x + r, y + r), fill=(214, 70, 58, 255))
    return img.resize((w, h), Image.LANCZOS)


def _label_pos(s, r, placed, W, H):
    """Place the number circle "behind" the start point (opposite the stroke direction); if taken, rotate around the start point to find a free spot."""
    x, y = s[0]
    j = 1
    while j < len(s) - 1 and math.hypot(s[j][0] - x, s[j][1] - y) < r:
        j += 1
    ang = math.atan2(y - s[j][1], x - s[j][0])
    for step in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6):
        a = ang + step * math.radians(35)
        lx = min(max(x + math.cos(a) * r * 1.5, r), W - r)
        ly = min(max(y + math.sin(a) * r * 1.5, r), H - r)
        if all(math.hypot(lx - px, ly - py) > r * 2.05 for px, py in placed):
            return lx, ly
    return x, y


def _arrow(d: ImageDraw.ImageDraw, s, color, width, size):
    """Draw a small arrow at the end of a stroke to show its direction."""
    end = s[-1]
    # walk back to a point far enough away to get the direction
    for p in reversed(s[:-1]):
        if math.hypot(end[0] - p[0], end[1] - p[1]) > size * 1.2:
            break
    ang = math.atan2(end[1] - p[1], end[0] - p[0])
    a1, a2 = ang + math.radians(150), ang - math.radians(150)
    pts = [end, (end[0] + size * math.cos(a1), end[1] + size * math.sin(a1)),
           (end[0] + size * math.cos(a2), end[1] + size * math.sin(a2))]
    d.polygon(pts, fill=tuple(color) + (255,))


def silhouette(strokes, W, H, thickness: float, ss: int) -> Image.Image:
    """Dilate + close the strokes into a silhouette for the watercolor fill."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in strokes:
        _draw_stroke(d, s, 255, thickness)
        if len(s) > 2 and math.hypot(s[0][0] - s[-1][0], s[0][1] - s[-1][1]) < thickness * 3:
            d.polygon(s, fill=255)              # fill the inside of closed strokes
    m = m.filter(ImageFilter.GaussianBlur(thickness * 0.9)).point(lambda v: 255 if v > 60 else 0)
    return m.filter(ImageFilter.GaussianBlur(ss))


def monster_image(drawing: QD, w: int, h: int, color, seed: int = 0, ss: int = 3, flip: bool = False,
                  width: float = 3.4, ink=settings.INK, shadow: bool = True) -> Image.Image:
    rng = random.Random(seed)
    W, H = w * ss, h * ss
    strokes = fit_strokes(drawing, W, H * 0.9, 0.08, flip)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ys = [p[1] for s in strokes for p in s]
        xs = [p[0] for s in strokes for p in s]
        cy = max(ys) + H * 0.03
        cx = (min(xs) + max(xs)) / 2
        rx = (max(xs) - min(xs)) * 0.45
        ImageDraw.Draw(sh).ellipse((cx - rx, cy - H * 0.03, cx + rx, cy + H * 0.03), fill=(10, 12, 16, 110))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(ss * 4)))
    # watercolor silhouette (slightly offset, like misregistered printing)
    m = silhouette(strokes, W, H, min(W, H) * 0.045, ss)
    arr = np.asarray(m, dtype=np.float32) / 255
    blur = np.asarray(m.filter(ImageFilter.GaussianBlur(ss * 3)), dtype=np.float32) / 255
    edge = np.clip(arr - blur, 0, 1) * 2
    noise = np.asarray(Image.effect_noise((W // 8 + 1, H // 8 + 1), 60).resize((W, H), Image.BICUBIC),
                       dtype=np.float32) / 255
    rgb = np.empty((H, W, 3), np.float32)
    rgb[...] = color[:3]
    rgb *= (1 - edge * 0.4 + (noise - 0.5) * 0.25)[..., None]
    wash = Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), (arr * 215).astype(np.uint8)]), "RGBA")
    img.alpha_composite(wash, (int(-1.5 * ss), int(2 * ss)))
    # highlight
    hl_rgb = Image.new("RGBA", (W, H), lighter(color, 0.55) + (0,))
    hl_rgb.putalpha(Image.fromarray((np.clip(arr - np.roll(arr, 6 * ss, axis=0), 0, 1) * 90).astype(np.uint8)))
    img.alpha_composite(hl_rgb)
    d = ImageDraw.Draw(img)
    for s in strokes:
        _draw_stroke(d, _jitter(s, 0.5 * ss, rng), tuple(ink) + (255,), width * ss)
        _draw_stroke(d, _jitter(s, 1.0 * ss, rng), tuple(darker(color, 0.5)) + (140,), width * ss * 0.45)
    return img.resize((w, h), Image.LANCZOS)
