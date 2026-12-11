"""UI widgets: hand-drawn buttons, tooltips, HP bars, dashed lines, ink lines, floating text."""
from __future__ import annotations

import math
from typing import Callable, Optional, Sequence, Tuple

import pygame

from config import settings
from game.render.assets import ASSETS
from game.render.fonts import draw_text, font, wrap
from game.render.sketch import Canvas, darker, lighter

STYLES = {
    "gold": (settings.GOLD, (70, 40, 16)),
    "red": (settings.RED, (255, 246, 232)),
    "paper": (settings.PAPER, settings.INK),
    "teal": (settings.TEAL_DARK, (240, 250, 246)),
    "dark": (settings.FRAME_LIGHT, (232, 226, 210)),
    "violet": (settings.VIOLET, (255, 248, 240)),
}


def _button_surface(w: int, h: int, style: str, text: str, size: int, state: str) -> pygame.Surface:
    fill, fg = STYLES[style]
    if state == "hover":
        fill = lighter(fill, 0.18)
    elif state == "disabled":
        fill, fg = (120, 118, 116), (200, 196, 190)
    c = Canvas(w + 8, h + 10, ss=3, seed=w * 7 + h + len(text))
    c.rrect(5, 7, w + 3, h + 7, min(14, h / 2.6), fill=(10, 12, 16), outline=None, alpha=110, wash=False)
    c.rrect(4, 4, w + 2, h + 2, min(14, h / 2.6), fill=fill, width=2.4)
    c.line([(12, 9), (w - 6, 9)], lighter(fill, 0.4), 1.4, 0.4, passes=1, alpha=150)
    c.text((w / 2 + 3, h / 2 + 3.5), text, size, fg, title=True)
    return c.to_surface()


class Button:
    def __init__(self, rect, text: str, on_click: Optional[Callable] = None, style: str = "paper",
                 size: int = 20, hotkey: Optional[int] = None, enabled: bool = True, tooltip: str = ""):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.on_click = on_click
        self.style = style
        self.size = size
        self.hotkey = hotkey
        self.enabled = enabled
        self.tooltip = tooltip
        self.hover = False
        self.visible = True

    def surface(self, state: str) -> pygame.Surface:
        key = ("btn", self.rect.w, self.rect.h, self.style, self.text, self.size, state)
        return ASSETS.custom(key, lambda: _button_surface(self.rect.w, self.rect.h, self.style, self.text,
                                                           self.size, state))

    def handle(self, ev) -> bool:
        if not self.visible or not self.enabled:
            return False
        if ev.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(ev.pos)
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos):
            if self.on_click:
                self.on_click()
            return True
        if ev.type == pygame.KEYDOWN and self.hotkey is not None and ev.key == self.hotkey:
            if self.on_click:
                self.on_click()
            return True
        return False

    def draw(self, surf: pygame.Surface):
        if not self.visible:
            return
        self.hover = self.enabled and self.rect.collidepoint(pygame.mouse.get_pos())
        state = "disabled" if not self.enabled else ("hover" if self.hover else "normal")
        s = self.surface(state)
        dy = -2 if state == "hover" else 0
        surf.blit(s, (self.rect.x - 4, self.rect.y - 4 + dy))


# ================================================================ tooltips
def tooltip(surf: pygame.Surface, title: str, body: str, pos: Tuple[int, int], width: int = 260,
            title_color=settings.RED_DARK, above: bool = False):
    """above=True: pos is the tooltip's bottom-left corner (shown above the target)."""
    body = wrap(body, 15, width - 28) if body else ""
    lh = font(15).get_linesize()
    h = 18 + (30 if title else 0) + (lh * (body.count("\n") + 1) if body else 0) + 8
    hb = (h + 19) // 20 * 20
    x = min(max(8, pos[0]), settings.WIDTH - width - 8)
    y = min(max(60, pos[1] - hb if above else pos[1]), settings.HEIGHT - hb - 8)
    surf.blit(ASSETS.paper(width, hb, settings.PAPER, seed=hb, torn=4, burn=0.25), (x, y))
    yy = y + 12
    if title:
        draw_text(surf, title, (x + 14, yy), 19, title_color, title=True)
        yy += 30
    if body:
        draw_text(surf, body, (x + 14, yy), 15, settings.INK)


def panel(surf, rect, color=settings.PAPER, seed=0, torn=6.0, burn=0.3):
    r = pygame.Rect(rect)
    surf.blit(ASSETS.paper(r.w, r.h, color, seed, torn, burn), r.topleft)


def dim(surf, alpha=150, color=(8, 10, 14)):
    s = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    s.fill(color + (alpha,))
    surf.blit(s, (0, 0))


# ================================================================ HP bar
def hp_bar(surf, center: Tuple[int, int], w: int, hp: float, max_hp: int, block: int = 0, armor: int = 0,
           color=(206, 46, 46)):
    x, y = center[0] - w // 2, center[1]
    h = 14
    frame = ASSETS.custom(("hpframe", w), lambda: _bar_frame(w, h))
    pygame.draw.rect(surf, (30, 24, 28), (x + 2, y + 2, w - 4, h - 4), border_radius=6)
    frac = max(0.0, min(1.0, hp / max(1, max_hp)))
    if frac > 0:
        col = (90, 150, 200) if block else color
        pygame.draw.rect(surf, col, (x + 3, y + 3, int((w - 6) * frac), h - 6), border_radius=5)
        pygame.draw.rect(surf, lighter(col, 0.35), (x + 5, y + 4, max(0, int((w - 10) * frac)), 2), border_radius=2)
    surf.blit(frame, (x - 3, y - 3))
    draw_text(surf, f"{max(0, round(hp))}/{max_hp}", (center[0], y + h // 2 + 1), 17, (255, 238, 228), "center",
              title=True, outline=2, ocolor=(60, 14, 14))
    if block:
        ic = ASSETS.icon("intent_block", 30)
        surf.blit(ic, (x - 26, y - 8))
        draw_text(surf, str(block), (x - 11, y + 7), 15, (255, 255, 255), "center", title=True, outline=2,
                  ocolor=(20, 50, 60))
    if armor:
        r = draw_text(surf, f"Armor {armor}", (x + w + 6, y + 7), 14, (230, 230, 236), "midleft", outline=2,
                      ocolor=(40, 40, 50))
        return r
    return None


def _bar_frame(w, h):
    c = Canvas(w + 6, h + 6, ss=3, seed=w)
    c.rrect(3, 3, w + 3, h + 3, 6, fill=None, outline=(24, 18, 22), width=2.2)
    return c.to_surface()


# ================================================================ lines
def dashed_line(surf, color, a, b, width=3, dash=9, gap=7, phase=0.0, dots=True):
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    if L < 1:
        return
    ux, uy = (bx - ax) / L, (by - ay) / L
    t = -phase % (dash + gap)
    while t < L:
        t0, t1 = max(0, t), min(L, t + dash)
        if t1 > t0:
            if dots:
                m = (t0 + t1) / 2
                pygame.draw.circle(surf, color, (int(ax + ux * m), int(ay + uy * m)), width)
            else:
                pygame.draw.line(surf, color, (ax + ux * t0, ay + uy * t0), (ax + ux * t1, ay + uy * t1), width)
        t += dash + gap


def ink_polyline(surf, color, pts: Sequence[Tuple[float, float]], width: int = 5):
    if not pts:
        return
    r = max(1, width // 2)
    if len(pts) == 1:
        pygame.draw.circle(surf, color, (int(pts[0][0]), int(pts[0][1])), r)
        return
    for a, b in zip(pts, pts[1:]):
        pygame.draw.line(surf, color, a, b, width)
        pygame.draw.circle(surf, color, (int(b[0]), int(b[1])), r)
    pygame.draw.circle(surf, color, (int(pts[0][0]), int(pts[0][1])), r)


# ================================================================ floating text / banner
class Floater:
    def __init__(self, text, pos, color, size=28, life=1.1, vy=-60, delay=0.0, outline_color=(20, 14, 16)):
        self.text, self.x, self.y = text, pos[0], pos[1]
        self.color, self.size, self.life, self.vy = color, size, life, vy
        self.t = -delay
        self.oc = outline_color

    @property
    def done(self):
        return self.t >= self.life

    def update(self, dt):
        self.t += dt
        if self.t > 0:
            self.y += self.vy * dt
            self.vy *= 0.94

    def draw(self, surf):
        if self.t < 0:
            return
        k = self.t / self.life
        alpha = 255 if k < 0.65 else int(255 * (1 - (k - 0.65) / 0.35))
        pop = 1 + max(0, 0.35 - self.t) * 1.2
        draw_text(surf, self.text, (self.x, self.y), int(self.size * pop), self.color, "center", title=True,
                  outline=3, ocolor=self.oc, alpha=max(0, alpha))


class Banner:
    """Big banner text in the middle of the screen (turn start, elemental reactions)."""
    def __init__(self, text, color, sub: str = "", life=1.3, y=230, size=56):
        self.text, self.color, self.sub, self.life, self.y, self.size = text, color, sub, life, y, size
        self.t = 0.0

    @property
    def done(self):
        return self.t >= self.life

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        k = self.t / self.life
        alpha = int(255 * min(1, self.t / 0.15, (1 - k) / 0.25))
        x = settings.WIDTH // 2 + (1 - min(1, self.t / 0.2)) * -80
        stripe = ASSETS.custom(("banner", self.color), lambda: _banner_strip(self.color))
        stripe.set_alpha(max(0, alpha))
        surf.blit(stripe, (settings.WIDTH // 2 - stripe.get_width() // 2, self.y - stripe.get_height() // 2))
        draw_text(surf, self.text, (x, self.y - (8 if self.sub else 0)), self.size, (255, 250, 240), "center",
                  title=True, outline=4, ocolor=darker(self.color, 0.4), alpha=max(0, alpha))
        if self.sub:
            draw_text(surf, self.sub, (x, self.y + 34), 18, (255, 250, 240), "center", outline=2,
                      ocolor=darker(self.color, 0.35), alpha=max(0, alpha))


def _banner_strip(color):
    c = Canvas(760, 120, ss=2, seed=sum(color))
    c.fill([(20, 30), (740, 18), (720, 96), (36, 104)], color, alpha=200, jitter=3)
    c.fill([(60, 40), (700, 30), (690, 86), (70, 92)], lighter(color, 0.2), alpha=120, jitter=3)
    return c.to_surface()
