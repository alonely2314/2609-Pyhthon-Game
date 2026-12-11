"""Scene base class. App keeps a scene stack: scenes with overlay=True are drawn on top of the ones below (popups / drawing pad)."""
from __future__ import annotations

from typing import List

import pygame

from game.ui.widgets import Button


class Scene:
    overlay = False

    def __init__(self, app):
        self.app = app
        self.buttons: List[Button] = []
        self.t = 0.0

    def on_enter(self):
        pass

    def on_resume(self):
        pass

    def handle(self, ev: pygame.event.Event) -> bool:
        for b in list(self.buttons):
            if b.handle(ev):
                return True
        return False

    def update(self, dt: float):
        self.t += dt

    def draw(self, surf: pygame.Surface):
        pass

    def draw_buttons(self, surf):
        for b in self.buttons:
            b.draw(surf)
