"""Hand-drawn style toolkit (PIL supersampled drawing -> pygame Surface).

    Canvas.line / shape / fill / ellipse   jittery ink lines + watercolor fill (pigment pooling at edges, paper grain)
    paper_image                            torn-edge, aged paper
    pil_to_surface                         PIL -> pygame

All static art (characters, cards, icons, backgrounds) is drawn with this, so the brushwork stays consistent.
"""
from __future__ import annotations

import math
import random
from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pygame
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import settings
from game.render.fonts import font_file

Pt = Tuple[float, float]


def pil_to_surface(img: Image.Image) -> pygame.Surface:
    img = img.convert("RGBA")
    s = pygame.image.fromstring(img.tobytes(), img.size, "RGBA")
    return s.convert_alpha() if pygame.display.get_surface() else s


def noise_field(w: int, h: int, cell: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((max(2, h // cell + 2), max(2, w // cell + 2)))
    img = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def darker(c, k=0.7):
    return tuple(max(0, int(v * k)) for v in c[:3])


def lighter(c, k=0.3):
    return tuple(min(255, int(v + (255 - v) * k)) for v in c[:3])


def pil_font(size: int, title: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(font_file(title), size)


class Canvas:
    def __init__(self, w: int, h: int, ss: int = 3, seed: int = 0):
        self.w, self.h, self.ss = w, h, ss
        self.img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        self.rng = random.Random(seed)

    # ---------------------------------------------------------- path jitter
    def _sc(self, pts: Iterable[Pt]) -> List[Pt]:
        return [(x * self.ss, y * self.ss) for x, y in pts]

    def wobble(self, pts: Sequence[Pt], amp: float, closed: bool = False, step: float = 6.0) -> List[Pt]:
        pts = list(pts)
        if closed:
            pts = pts + [pts[0]]
        if amp <= 0 or len(pts) < 2:
            return pts
        out = []
        f1, f2 = self.rng.uniform(0.02, 0.05), self.rng.uniform(0.1, 0.2)
        p1, p2 = self.rng.uniform(0, 6.28), self.rng.uniform(0, 6.28)
        dist = 0.0
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            L = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(L / step))
            nx, ny = (-(y1 - y0) / L, (x1 - x0) / L) if L else (0, 0)
            for k in range(n):
                t = k / n
                d = dist + L * t
                o = amp * (0.65 * math.sin(d * f1 + p1) + 0.35 * math.sin(d * f2 + p2))
                out.append((x0 + (x1 - x0) * t + nx * o, y0 + (y1 - y0) * t + ny * o))
            dist += L
        out.append(pts[-1] if not closed else out[0])
        return out

    # ---------------------------------------------------------- ink lines
    def line(self, pts: Sequence[Pt], color=settings.INK, width: float = 2.0, jitter: float = 0.7,
             passes: int = 2, closed: bool = False, alpha: int = 255, overshoot: float = 0.0):
        pts = list(pts)
        if len(pts) < 2:
            return
        if overshoot and not closed:          # hand-drawn strokes overshoot slightly at start/end
            (ax, ay), (bx, by) = pts[0], pts[1]
            L = math.hypot(bx - ax, by - ay) or 1
            pts[0] = (ax - (bx - ax) / L * overshoot, ay - (by - ay) / L * overshoot)
            (ax, ay), (bx, by) = pts[-1], pts[-2]
            L = math.hypot(bx - ax, by - ay) or 1
            pts[-1] = (ax - (bx - ax) / L * overshoot, ay - (by - ay) / L * overshoot)
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        col = tuple(color[:3]) + (alpha,)
        for p in range(passes):
            w = width if p == 0 else width * 0.55
            path = self._sc(self.wobble(pts, jitter * (1 if p == 0 else 1.6), closed))
            wpx = max(1, int(round(w * self.ss)))
            d.line(path, fill=col, width=wpx, joint="curve")
            r = wpx / 2
            for x, y in (path[0], path[-1]):
                d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        self.img.alpha_composite(layer)

    # ---------------------------------------------------------- watercolor fill
    def fill(self, pts: Sequence[Pt], color, alpha: int = 240, jitter: float = 0.8, wash: bool = True,
             offset: Pt = (0, 0), grain: float = 0.12):
        pts = [(x + offset[0], y + offset[1]) for x, y in pts]
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(self._sc(self.wobble(pts, jitter, closed=True)), fill=255)
        self._fill_mask(mask, color, alpha, wash, grain)

    def _fill_mask(self, mask: Image.Image, color, alpha: int, wash: bool, grain: float):
        W, H = self.img.size
        m = np.asarray(mask, dtype=np.float32) / 255.0
        rgb = np.empty((H, W, 3), dtype=np.float32)
        rgb[...] = color[:3]
        if wash:
            blur = np.asarray(mask.filter(ImageFilter.GaussianBlur(2.2 * self.ss)), dtype=np.float32) / 255.0
            edge = np.clip(m - blur, 0, 1) * 2.2                         # pigment pools at the edges
            n = noise_field(W, H, 14 * self.ss, self.rng.randrange(1 << 30))
            shade = 1 - edge * 0.35 + (n - 0.5) * grain
            rgb *= shade[..., None]
        a = (m * alpha).astype(np.uint8)
        layer = Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), a]), "RGBA")
        self.img.alpha_composite(layer)

    def shape(self, pts: Sequence[Pt], fill=None, outline=settings.INK, width: float = 2.2,
              jitter: float = 0.8, alpha: int = 240, closed: bool = True, wash: bool = True):
        if fill is not None:
            self.fill(pts, fill, alpha=alpha, jitter=jitter * 0.6, wash=wash)
        if outline is not None and width > 0:
            self.line(pts, outline, width, jitter, closed=closed)

    @staticmethod
    def ellipse_pts(cx, cy, rx, ry, n: int = 36, a0: float = 0.0, a1: float = 2 * math.pi) -> List[Pt]:
        return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n))
                for i in range(n + (0 if a1 - a0 >= 2 * math.pi - 1e-6 else 1))]

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=settings.INK, width: float = 2.2, jitter: float = 0.6,
                alpha: int = 240, wash: bool = True):
        self.shape(self.ellipse_pts(cx, cy, rx, ry), fill, outline, width, jitter, alpha, wash=wash)

    def rrect_pts(self, x0, y0, x1, y1, r) -> List[Pt]:
        pts = []
        for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(7):
                t = math.radians(a + 15 * i)
                pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
        return pts

    def rrect(self, x0, y0, x1, y1, r=8, fill=None, outline=settings.INK, width=2.2, jitter=0.6, alpha=245,
              wash=True):
        self.shape(self.rrect_pts(x0, y0, x1, y1, r), fill, outline, width, jitter, alpha, wash=wash)

    def glow(self, cx, cy, r, color, alpha=150):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        s = self.ss
        d.ellipse(((cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s), fill=tuple(color[:3]) + (alpha,))
        self.img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(r * s * 0.3)))

    def text(self, xy, s: str, size: int, color=settings.INK, title: bool = False, anchor: str = "mm",
             stroke: int = 0, stroke_color=(255, 255, 255)):
        d = ImageDraw.Draw(self.img)
        d.text((xy[0] * self.ss, xy[1] * self.ss), s, font=pil_font(int(size * self.ss), title),
               fill=tuple(color[:3]) + (255,), anchor=anchor, stroke_width=int(stroke * self.ss),
               stroke_fill=tuple(stroke_color[:3]) + (255,))

    def paste(self, img: Image.Image, xy):
        """Paste another RGBA image (already at target resolution x ss)."""
        self.img.alpha_composite(img, (int(xy[0] * self.ss), int(xy[1] * self.ss)))

    def to_image(self) -> Image.Image:
        return self.img.resize((self.w, self.h), Image.LANCZOS)

    def to_surface(self) -> pygame.Surface:
        return pil_to_surface(self.to_image())


# ================================================================ paper
def torn_mask(w: int, h: int, depth: float, seed: int, ss: int = 2) -> Image.Image:
    rng = random.Random(seed)
    pts = []

    def edge(x0, y0, x1, y1, nx, ny):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(L / 5))
        ph = rng.uniform(0, 6.28)
        for i in range(n):
            t = i / n
            d = depth * (0.55 + 0.3 * math.sin(t * L * 0.03 + ph) + 0.35 * rng.random())
            pts.append(((x0 + (x1 - x0) * t + nx * d) * ss, (y0 + (y1 - y0) * t + ny * d) * ss))

    edge(0, 0, w, 0, 0, 1)
    edge(w, 0, w, h, -1, 0)
    edge(w, h, 0, h, 0, -1)
    edge(0, h, 0, 0, 1, 0)
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def paper_image(w: int, h: int, color=settings.PAPER, seed: int = 0, torn: float = 7.0, burn: float = 0.35,
                grain: float = 1.0, outline: Optional[Tuple[int, int, int]] = None) -> Image.Image:
    """Aged paper: large water stains + fine grain + torn edges + darkened border."""
    rng = np.random.default_rng(seed)
    n1 = noise_field(w, h, max(10, min(w, h) // 5), seed)
    n2 = noise_field(w, h, 4, seed + 7)
    fine = rng.random((h, w)).astype(np.float32)
    shade = 1 + ((n1 - 0.5) * 0.12 + (n2 - 0.5) * 0.06 + (fine - 0.5) * 0.035) * grain
    rgb = np.empty((h, w, 3), dtype=np.float32)
    rgb[...] = color[:3]
    rgb *= shade[..., None]
    if torn > 0:
        mask = torn_mask(w, h, torn, seed)
    else:
        mask = Image.new("L", (w, h), 255)
    if burn > 0:
        b = np.asarray(mask.filter(ImageFilter.GaussianBlur(max(3, min(w, h) * 0.035))), dtype=np.float32) / 255
        edge = np.clip(1 - b, 0, 1) ** 0.8
        rgb *= (1 - edge * burn)[..., None]
        rgb[..., 2] *= (1 - edge * burn * 0.25)
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), np.asarray(mask)]), "RGBA")
    if outline:
        edge_img = mask.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
        line = Image.new("RGBA", (w, h), tuple(outline) + (0,))
        line.putalpha(edge_img.filter(ImageFilter.GaussianBlur(0.6)).point(lambda v: min(255, v * 2)))
        img.alpha_composite(line)
    return img
