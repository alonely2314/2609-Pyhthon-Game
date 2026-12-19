"""Keep rendered surfaces in memory and cache generated artwork on disk."""
from __future__ import annotations

import hashlib
from typing import Callable, Dict, Tuple

import pygame
from PIL import Image

from config import settings
from game.data.cards import CARDS
from game.drawing.reference import get_reference
from game.render import backgrounds, card_view, characters, doodle, icons
from game.render.sketch import paper_image, pil_to_surface

ART_VERSION = "en5"
# Refresh changed outlines without regenerating the backgrounds and other art.
OUTLINE_REVISIONS = {"boomerang": ":v2"}
ART_DIR = settings.CACHE / "art"


def _disk(key: str, fn: Callable[[], Image.Image]) -> Image.Image:
    name = hashlib.md5(f"{ART_VERSION}:{key}".encode()).hexdigest()[:16] + ".png"
    path = ART_DIR / name
    if path.exists():
        try:
            return Image.open(path).convert("RGBA")
        except OSError:
            pass
    img = fn()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return img


class Assets:
    def __init__(self):
        self._s: Dict[Tuple, pygame.Surface] = {}

    def _get(self, key: Tuple, fn: Callable[[], pygame.Surface]) -> pygame.Surface:
        s = self._s.get(key)
        if s is None:
            s = fn()
            self._s[key] = s
        return s

    def bg(self, name: str) -> pygame.Surface:
        return self._get(("bg", name), lambda: pil_to_surface(backgrounds.cached(name)).convert())

    def paper(self, w: int, h: int, color=settings.PAPER, seed: int = 0, torn: float = 7.0, burn: float = 0.35,
              outline=None) -> pygame.Surface:
        key = ("paper", w, h, tuple(color), seed, torn, burn, outline)
        return self._get(key, lambda: pil_to_surface(
            _disk(str(key), lambda: paper_image(w, h, color, seed, torn, burn, outline=outline))))

    def card(self, card_id: str, w: int = 130) -> pygame.Surface:
        card = CARDS[card_id]
        key = f"card:{card_id}:{w}:{card.desc}" + OUTLINE_REVISIONS.get(card.category, "")
        if card.draw_word != card.category:
            key += f":draw={card.draw_word}"
        return self._get(("card", card_id, w), lambda: pil_to_surface(
            _disk(key, lambda: card_view.card_image(card_id, w))))

    def card_back(self, w: int = 60) -> pygame.Surface:
        return self._get(("card_back", w), lambda: pil_to_surface(card_view.card_back(w)))

    def character(self, which: str, variant: int = 0, scale: float = 1.0) -> pygame.Surface:
        def make():
            img = _disk(f"char:{which}:{variant}", lambda: characters.DRAW[which](variant))
            s = pil_to_surface(img)
            if scale != 1.0:
                s = pygame.transform.smoothscale(s, (int(s.get_width() * scale), int(s.get_height() * scale)))
            return s
        return self._get(("char", which, variant, scale), make)

    def portrait(self, which: str, size: int = 50) -> pygame.Surface:
        return self._get(("portrait", which, size), lambda: pil_to_surface(
            _disk(f"portrait:{which}:{size}", lambda: characters.portrait(which, size))))

    def monster(self, category: str, color, w: int, h: int, variant: int = 0, flip: bool = False) -> pygame.Surface:
        key = ("monster", category, tuple(color), w, h, variant, flip)
        return self._get(key, lambda: pil_to_surface(_disk(str(key), lambda: doodle.monster_image(
            get_reference(category, "monster")["drawing"], w, h, color, seed=variant * 17 + 1, flip=flip))))

    def doodle(self, category: str, w: int, h: int, hints: bool = True, width: float = 3.0, tint=None,
               style: str = "card") -> pygame.Surface:
        key = ("doodle", category, w, h, hints, width, tint, style)
        disk_key = str(key) + OUTLINE_REVISIONS.get(category, "")
        return self._get(key, lambda: pil_to_surface(_disk(disk_key, lambda: doodle.doodle_image(
            get_reference(category, style)["drawing"], w, h, width=width, hints=hints, tint=tint))))

    def node_icon(self, kind: str, size: int) -> pygame.Surface:
        return self._get(("node", kind, size), lambda: pil_to_surface(
            _disk(f"node:{kind}", lambda: icons.node_icon(kind)).resize((size, size), Image.LANCZOS)))

    def icon(self, name: str, size: int) -> pygame.Surface:
        return self._get(("icon", name, size), lambda: pil_to_surface(
            _disk(f"icon:{name}", lambda: icons.ui_icon(name)).resize((size, size), Image.LANCZOS)))

    def status(self, key: str, size: int = 24) -> pygame.Surface:
        return self._get(("status", key, size), lambda: pil_to_surface(
            icons.status_badge(key).resize((size, size), Image.LANCZOS)))

    def ap_orb(self, cur: int, mx: int, size: int = 100) -> pygame.Surface:
        return self._get(("ap", cur, mx, size), lambda: pil_to_surface(
            icons.ap_orb(cur, mx, cur > 0).resize((size, size), Image.LANCZOS)))

    def custom(self, key: Tuple, fn: Callable[[], pygame.Surface]) -> pygame.Surface:
        return self._get(("custom",) + key, fn)


ASSETS = Assets()
