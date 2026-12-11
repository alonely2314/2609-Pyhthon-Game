"""Stroke preprocessing: player strokes / Quick, Draw! strokes -> common format -> bitmap / feature vector.

Player drawings and dataset samples must go through the same pipeline, or recognition accuracy drops noticeably.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

XY = Tuple[float, float]


def rdp(points: Sequence[XY], eps: float) -> List[XY]:
    """Ramer-Douglas-Peucker polyline simplification (Quick, Draw! uses epsilon=2.0)."""
    if len(points) < 3:
        return list(points)
    pts = np.asarray(points, dtype=np.float64)
    keep = np.zeros(len(pts), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        p, q = pts[a], pts[b]
        seg = q - p
        n = np.hypot(*seg)
        sub = pts[a + 1:b]
        if n == 0:
            d = np.hypot(*(sub - p).T)
        else:
            d = np.abs(seg[0] * (sub[:, 1] - p[1]) - seg[1] * (sub[:, 0] - p[0])) / n
        i = int(np.argmax(d))
        if d[i] > eps:
            m = a + 1 + i
            keep[m] = True
            stack += [(a, m), (m, b)]
    return [tuple(map(float, pt)) for pt in pts[keep]]


def to_quickdraw_format(strokes: Sequence[Sequence[XY]], eps: float = 2.0) -> List[List[List[int]]]:
    """Align to the top-left -> scale uniformly to 0..255 -> RDP simplify. Matches the official simplified data processing."""
    strokes = [s for s in strokes if len(s) > 1]
    if not strokes:
        return []
    allp = np.array([p for s in strokes for p in s], dtype=np.float64)
    mn = allp.min(0)
    span = max((allp.max(0) - mn).max(), 1.0)
    out = []
    for s in strokes:
        pts = (np.asarray(s, dtype=np.float64) - mn) * (255.0 / span)
        pts = rdp([tuple(p) for p in pts], eps)
        if len(pts) >= 2:
            xs = [int(round(p[0])) for p in pts]
            ys = [int(round(p[1])) for p in pts]
            out.append([xs, ys])
    return out


def strokes_to_bitmap(qd: Sequence[Sequence[Sequence[int]]], size: int = 28, center: bool = True,
                      line: int = 14, margin: float = 0.06) -> np.ndarray:
    """Quick, Draw! strokes -> size x size uint8 (white lines on black). Drawn on a 256 canvas first, then downscaled with antialiasing."""
    W = 256
    img = Image.new("L", (W, W), 0)
    if qd:
        xs = np.concatenate([np.asarray(s[0], float) for s in qd])
        ys = np.concatenate([np.asarray(s[1], float) for s in qd])
        span = max(xs.max() - xs.min(), ys.max() - ys.min(), 1.0)
        inner = W * (1 - 2 * margin) - line
        k = inner / span
        if center:
            ox = (W - (xs.max() - xs.min()) * k) / 2 - xs.min() * k
            oy = (W - (ys.max() - ys.min()) * k) / 2 - ys.min() * k
        else:
            ox = oy = W * margin + line / 2
        d = ImageDraw.Draw(img)
        r = line / 2
        for sx, sy in qd:
            pts = [(x * k + ox, y * k + oy) for x, y in zip(sx, sy)]
            if len(pts) > 1:
                d.line(pts, fill=255, width=line, joint="curve")
            for x, y in (pts[0], pts[-1]):
                d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return np.asarray(img.resize((size, size), Image.BOX), dtype=np.uint8)


def feature_vector(bitmap: np.ndarray, blur: float = 1.0) -> np.ndarray:
    """28x28 -> Gaussian blur -> flatten -> L2 normalize (for template matching; the blur makes matching more tolerant of position offsets)."""
    img = Image.fromarray(bitmap)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    v = np.asarray(img, dtype=np.float32).ravel()
    n = float(np.linalg.norm(v))
    return v / n if n else v
