"""Fonts and text drawing (pygame)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

import pygame

from config import settings


def _font_path(title: bool) -> Optional[str]:
    p = settings.FONT_TITLE if title else settings.FONT_BODY
    if Path(p).exists():
        return str(p)
    for f in settings.FONT_FALLBACKS:
        if Path(f).exists():
            return f
    return None


def font_file(title: bool = False) -> Optional[str]:
    return _font_path(title)


@lru_cache(maxsize=128)
def font(size: int, title: bool = False) -> pygame.font.Font:
    return pygame.font.Font(_font_path(title), size)


@lru_cache(maxsize=1024)
def _render(text: str, size: int, color: Tuple[int, int, int], title: bool,
            outline: int, ocolor: Tuple[int, int, int]) -> pygame.Surface:
    f = font(size, title)
    base = f.render(text, True, color)
    if not outline:
        return base
    w, h = base.get_width() + outline * 2, base.get_height() + outline * 2
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    edge = f.render(text, True, ocolor)
    for dx in range(-outline, outline + 1):
        for dy in range(-outline, outline + 1):
            if dx * dx + dy * dy <= outline * outline + 1:
                out.blit(edge, (dx + outline, dy + outline))
    out.blit(base, (outline, outline))
    return out


def text_surface(text: str, size: int, color=settings.INK, title: bool = False,
                 outline: int = 0, ocolor=(20, 16, 18)) -> pygame.Surface:
    return _render(str(text), size, tuple(color), title, outline, tuple(ocolor))


def draw_text(surf: pygame.Surface, text: str, pos, size: int = 18, color=settings.INK, anchor: str = "topleft",
              title: bool = False, outline: int = 0, ocolor=(20, 16, 18), alpha: int = 255) -> pygame.Rect:
    """Multi-line text (split on \\n). anchor is a pygame.Rect attribute name, e.g. center / midtop / topright."""
    lines = str(text).split("\n")
    surfs = [text_surface(l, size, color, title, outline, ocolor) for l in lines]
    lh = int(font(size, title).get_linesize() * 1.02)
    w = max(s.get_width() for s in surfs)
    h = lh * (len(surfs) - 1) + surfs[-1].get_height()
    rect = pygame.Rect(0, 0, w, h)
    setattr(rect, anchor, pos)
    for i, s in enumerate(surfs):
        if alpha < 255:
            s = s.copy()
            s.set_alpha(alpha)
        x = rect.x + (w - s.get_width()) // 2 if "mid" in anchor or anchor == "center" else \
            (rect.right - s.get_width() if "right" in anchor else rect.x)
        surf.blit(s, (x, rect.y + i * lh))
    return rect


def wrap(text: str, size: int, width: int, title: bool = False):
    """Wrap by pixel width: break on words, keep leading indentation; a single overlong word is split by characters."""
    f = font(size, title)
    out = []
    for para in text.split("\n"):
        indent = para[:len(para) - len(para.lstrip(" "))]
        line = ""
        for word in para.lstrip(" ").split(" "):
            cand = (line + " " + word) if line else indent + word
            if f.size(cand)[0] <= width or not line:
                line = cand
            else:
                out.append(line)
                line = indent + word
            while f.size(line)[0] > width and len(line) > len(indent) + 1:   # overlong word
                cut = len(line)
                while cut > len(indent) + 1 and f.size(line[:cut])[0] > width:
                    cut -= 1
                out.append(line[:cut])
                line = indent + line[cut:]
        out.append(line)
    return "\n".join(out)
