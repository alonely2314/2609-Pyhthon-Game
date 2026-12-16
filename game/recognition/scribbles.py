"""Mix human Quick, Draw! squiggles with reproducible, untargeted pen strokes."""
from __future__ import annotations

import hashlib
import json
import random
from math import cos, pi, sin
from pathlib import Path

import numpy as np

from config import settings
from game.recognition.preprocess import strokes_to_bitmap


def random_strokes(rng: random.Random):
    """Return polylines in [xs, ys] format. The game rasterizer centers and scales them."""
    style = rng.randrange(6)
    if style == 0:  # cross the canvas repeatedly
        n = rng.randint(6, 35)
        return [[rng.choices(range(256), k=n), rng.choices(range(256), k=n)]]
    if style == 1:  # separate dashes and short, unrelated marks
        strokes = []
        for _ in range(rng.randint(3, 12)):
            x, y = rng.randrange(256), rng.randrange(256)
            n = rng.randint(1, 3)
            strokes.append([[x] + [x + rng.randint(-90, 90) for _ in range(n)],
                            [y] + [y + rng.randint(-90, 90) for _ in range(n)]])
        return strokes

    # Orient the whole stroke at random, including nearly horizontal and vertical scrawls.
    angle = rng.uniform(0, 2 * pi)
    c, s = cos(angle), sin(angle)
    xs, ys = [], []
    if style == 2:  # back and forth
        for i in range(rng.randint(7, 25)):
            xs.append(i * rng.uniform(7, 13))
            ys.append((-1) ** i * rng.uniform(30, 110))
    elif style == 3:  # drifting loops
        phase, drift = rng.uniform(0, 2 * pi), rng.uniform(0, 4)
        stretch = rng.uniform(0.25, 1.2)
        for i in range(rng.randint(32, 105)):
            phase += rng.uniform(0.26, 0.6)
            radius = 65 + 20 * sin(i * 0.2) + rng.uniform(-5, 5)
            xs.append(radius * cos(phase) + drift * i)
            ys.append(radius * sin(phase) * stretch + 15 * cos(i * 0.15))
    else:  # wandering curves and short scratches
        x = y = turn = 0.0
        for _ in range(rng.randint(3, 9) if style == 4 else rng.randint(12, 65)):
            xs.append(x)
            ys.append(y)
            turn += rng.uniform(-1.15, 1.15)
            x += 18 * cos(turn)
            y += 18 * sin(turn)
    return [[[round(c*x - s*y) for x, y in zip(xs, ys)],
             [round(s*x + c*y) for x, y in zip(xs, ys)]]]


def scribble_bitmaps(count: int, source: Path, seed: int = 42):
    """Yield unique 28x28 images. Use one human squiggle in four while available."""
    rng = random.Random(seed)
    seen = set()
    with source.open(encoding="utf-8") as stream:
        human = (d["drawing"] for d in map(json.loads, stream) if d.get("recognized"))
        for i in range(count):
            while True:
                strokes = next(human, None) if i % 4 == 0 else None
                bitmap = strokes_to_bitmap(strokes or random_strokes(rng))
                key = hashlib.blake2b(bitmap, digest_size=16).digest()
                if key not in seen and bitmap.any():
                    seen.add(key)
                    yield bitmap
                    break


def make_scribbles(count: int) -> np.ndarray:
    """Same row format as Quick, Draw! numpy_bitmap, with a fixed source seed."""
    rows = np.empty((count, 784), dtype=np.uint8)
    for i, bitmap in enumerate(scribble_bitmaps(count, settings.QD_STROKES / "squiggle.ndjson")):
        rows[i] = bitmap.ravel()
    return rows
