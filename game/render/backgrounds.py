"""Scene backgrounds (procedurally drawn, cached to data/cache/*.png).

    battle  dark cave: stone pillars, purple brick arch, tree roots, wooden floor in perspective
    cave    cave frame for the map / title: stalactites, rock silhouettes
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageFilter

from config import settings
from game.render.sketch import Canvas, noise_field

BG_VERSION = 3
W, H = settings.WIDTH, settings.HEIGHT
DARK_INK = (16, 20, 26)


def _gradient(top, bottom, h=H, w=W) -> np.ndarray:
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return (np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t) * np.ones((1, w, 1), np.float32)


def _finish(img: Image.Image, seed: int, vignette: float = 0.55, grain: float = 1.0) -> Image.Image:
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = 1 - vignette * np.clip(d - 0.45, 0, 1) ** 1.4
    n1 = noise_field(W, H, 90, seed)
    n2 = noise_field(W, H, 3, seed + 1)
    fine = np.random.default_rng(seed).random((H, W)).astype(np.float32)
    shade = v * (1 + ((n1 - 0.5) * 0.16 + (n2 - 0.5) * 0.07 + (fine - 0.5) * 0.05) * grain)
    return Image.fromarray(np.clip(a * shade[..., None], 0, 255).astype(np.uint8)).convert("RGBA")


def _root(c: Canvas, rng: random.Random, x, y, length, ang, width, color, depth=0):
    """Branches that fork like coral / tree roots (the dark reddish brown from the reference image)."""
    pts = [(x, y)]
    for _ in range(6):
        ang += rng.uniform(-0.25, 0.25)
        x += math.cos(ang) * length / 6
        y += math.sin(ang) * length / 6
        pts.append((x, y))
    c.line(pts, DARK_INK, width + 3, 1.0, passes=1)
    c.line(pts, color, width, 1.0, passes=1)
    if depth < 2:
        for k in (2, 4):
            if rng.random() < 0.8:
                bx, by = pts[k]
                _root(c, rng, bx, by, length * 0.55, ang + rng.choice((-1, 1)) * rng.uniform(0.4, 0.8),
                      width * 0.62, color, depth + 1)


def battle_bg(seed: int = 7) -> Image.Image:
    rng = random.Random(seed)
    base = Image.fromarray(_gradient((24, 34, 44), (40, 52, 64)).astype(np.uint8)).convert("RGBA")
    c = Canvas(W, H, ss=1, seed=seed)
    c.img = base
    horizon = 470
    # distant brick arch wall (purple tint)
    arch = [(470, horizon), (470, 210)] + Canvas.ellipse_pts(640, 210, 170, 110, 24, math.pi, 2 * math.pi) + \
           [(810, horizon)]
    c.shape(arch, fill=(64, 54, 84), outline=DARK_INK, width=4, alpha=255)
    for row, y in enumerate(range(150, horizon, 26)):
        c.line([(474, y), (806, y)], (44, 38, 60), 2, 1.0, passes=1, alpha=200)
        off = 0 if row % 2 else 30
        for x in range(480 + off, 800, 60):
            if y > 120 + abs(x - 640) * 0.3:
                c.line([(x, y), (x, y + 26)], (44, 38, 60), 2, 0.6, passes=1, alpha=200)
    c.ellipse(640, 230, 70, 70, fill=(80, 96, 120), outline=DARK_INK, width=4, alpha=200)
    c.ellipse(640, 230, 52, 52, fill=(60, 74, 96), outline=(40, 48, 60), width=3, alpha=220)
    # stone pillars + pipes on both sides
    for x0, x1 in ((80, 300), (980, 1200)):
        c.shape([(x0, 40), (x1, 40), (x1 + 10, horizon + 10), (x0 - 10, horizon + 10)], fill=(46, 58, 72),
                outline=DARK_INK, width=4, alpha=255)
        c.fill([((x0 + x1) / 2 + 40, 40), (x1, 40), (x1 + 10, horizon + 10), ((x0 + x1) / 2 + 50, horizon + 10)],
               (30, 40, 52), alpha=160, wash=False)
        for y in range(90, horizon, 70):
            c.line([(x0 + 4, y + rng.uniform(-6, 6)), (x1 - 4, y + rng.uniform(-6, 6))], (34, 44, 56), 3, 1.2, passes=1)
    c.shape([(560, 40), (600, 40), (604, 380), (650, 420), (650, 470), (612, 470), (612, 440), (560, 400)],
            fill=(56, 66, 84), outline=DARK_INK, width=4, alpha=255)
    # tree roots / coral
    for x, ln, ang in ((420, 260, -1.45), (360, 180, -1.9), (880, 280, -1.6), (930, 200, -1.25), (1150, 230, -1.7),
                       (40, 220, -1.3)):
        _root(c, rng, x, horizon + 10, ln, ang, 14, (112, 66, 48))
    # stalactites
    for x in range(0, W, 70):
        h = rng.uniform(30, 90)
        c.shape([(x, 0), (x + 46, 0), (x + 24 + rng.uniform(-8, 8), h)], fill=(18, 24, 30), outline=None, alpha=255,
                wash=False)
    # fog
    fog = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    from PIL import ImageDraw
    ImageDraw.Draw(fog).ellipse((-100, horizon - 70, W + 100, horizon + 60), fill=(110, 140, 150, 70))
    c.img.alpha_composite(fog.filter(ImageFilter.GaussianBlur(30)))
    # wooden floor in perspective
    vx, vy = W / 2, 230
    xs = list(range(-900, W + 900, 120))
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        def at(x, y):
            t = (y - vy) / (H - vy)
            return vx + (x - vx) * t, y
        poly = [at(a, horizon), at(b, horizon), at(b, H), at(a, H)]
        col = (46, 40, 56) if i % 2 else (40, 35, 50)
        c.fill(poly, col, alpha=255, wash=False, jitter=0)
        c.line([at(a, horizon), at(a, H)], (22, 18, 28), 3, 0.8, passes=1)
        for y in (horizon + 30 + (i * 37) % 60, horizon + 120 + (i * 53) % 80):
            p, q = at(a, y), at(b, y)
            c.line([p, q], (26, 22, 32), 2, 0.4, passes=1)
        # wood grain
        for k in range(2):
            ya = horizon + rng.uniform(20, 220)
            p, q = at(a + (b - a) * (0.3 + 0.3 * k), ya), at(a + (b - a) * (0.35 + 0.3 * k), ya + 30)
            c.line([p, q], (56, 50, 66), 1.4, 0.5, passes=1, alpha=160)
    c.line([(0, horizon), (W, horizon)], DARK_INK, 4, 1.0, passes=1)
    return _finish(c.img, seed)


def cave_bg(seed: int = 3) -> Image.Image:
    rng = random.Random(seed)
    base = Image.fromarray(_gradient((22, 32, 38), (30, 44, 50)).astype(np.uint8)).convert("RGBA")
    c = Canvas(W, H, ss=1, seed=seed)
    c.img = base
    for layer, col in enumerate(((34, 48, 56), (26, 38, 44))):
        for x in range(-40, W + 40, 90 - layer * 20):
            h = rng.uniform(80, 220) * (1 - layer * 0.35)
            c.shape([(x, 0), (x + 70, 0), (x + 35 + rng.uniform(-12, 12), h)], fill=col, outline=(16, 22, 26),
                    width=2, alpha=255, wash=False)
        for x in range(-60, W + 60, 140 - layer * 30):
            h = rng.uniform(60, 180) * (1 - layer * 0.3)
            c.shape([(x, H), (x + 120, H), (x + 60 + rng.uniform(-20, 20), H - h)], fill=col, outline=(16, 22, 26),
                    width=2, alpha=255, wash=False)
    return _finish(c.img, seed, vignette=0.7)


def cached(name: str) -> Image.Image:
    path = settings.CACHE / f"bg_{name}_v{BG_VERSION}.png"
    if path.exists():
        return Image.open(path).convert("RGBA")
    img = {"battle": battle_bg, "cave": cave_bg}[name]()
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return img
