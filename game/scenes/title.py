"""Title + character select + map length select; plus the loading screen at startup."""
from __future__ import annotations

import math
import random

import pygame

from config import settings
from game.data.cards import cards_of
from game.data.characters import CHARACTERS
from game.render.assets import ASSETS
from game.render.fonts import draw_text
from game.run_state import RunState
from game.scenes.base import Scene
from game.ui.widgets import Button

PANELS = {"hunter": pygame.Rect(170, 190, 440, 400), "mage": pygame.Rect(670, 190, 440, 400)}


class TitleScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.choice = "hunter"
        self.layers = settings.DEFAULT_MAP_LAYERS
        self.buttons = [
            Button((540, 626, 200, 60), "Start Quest", self.start, "gold", 28, pygame.K_RETURN),
            Button((170, 630, 150, 50), "How to Play", self.help, "paper", 20, pygame.K_h),
            Button((960, 630, 150, 50), "Quit", self.quit, "dark", 20),
        ]
        rng = random.Random(4)
        cats = [c.category for c in cards_of("hunter") + cards_of("mage")]
        self.floaters = [(rng.choice(cats), rng.uniform(0, 1280), rng.uniform(80, 700), rng.uniform(8, 20),
                          rng.uniform(0, 6.28)) for _ in range(16)]

    def start(self):
        self.app.run = RunState(self.choice, self.layers)
        self.app.goto_map()

    def help(self):
        from game.scenes.overlays import HelpOverlay
        self.app.push(HelpOverlay(self.app))

    def quit(self):
        self.app.running = False

    def layer_rects(self):
        return [(n, pygame.Rect(476 + i * 120, 596, 104, 26)) for i, n in enumerate(settings.MAP_LAYERS_CHOICES)]

    def handle(self, ev) -> bool:
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for k, r in PANELS.items():
                if r.collidepoint(ev.pos):
                    self.choice = k
                    return True
            for n, r in self.layer_rects():
                if r.collidepoint(ev.pos):
                    self.layers = n
                    return True
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.choice = "mage" if self.choice == "hunter" else "hunter"
        return False

    def draw(self, surf):
        surf.blit(ASSETS.bg("cave"), (0, 0))
        # doodles floating in the background
        for cat, x, y, sp, ph in self.floaters:
            yy = (y - self.t * sp) % 760 - 30
            img = ASSETS.doodle(cat, 70, 70, hints=False, width=2.2, tint=None)
            ghost = ASSETS.custom(("ghostdoodle", cat), lambda im=img: _faint(im))
            surf.blit(ghost, (x + math.sin(self.t * 0.6 + ph) * 12, yy))
        surf.blit(ASSETS.paper(640, 140, settings.PAPER, seed=1, torn=10, burn=0.45), (320, 26))
        draw_text(surf, "Doodle Quest", (640, 80), 76, settings.INK, "center", title=True)
        draw_text(surf, "What you draw is what you play", (640, 136), 20, settings.RED_DARK, "center", title=True)
        mouse = pygame.mouse.get_pos()
        for k, r in PANELS.items():
            c = CHARACTERS[k]
            sel = self.choice == k
            hov = r.collidepoint(mouse)
            lift = -8 if sel or hov else 0
            rr = r.move(0, lift)
            surf.blit(ASSETS.paper(r.w, r.h, settings.PAPER if sel else (206, 198, 186), seed=3 if k == "hunter" else 4,
                                   torn=8, burn=0.4), rr.topleft)
            if sel:
                pygame.draw.rect(surf, c.color, rr.inflate(-14, -14), 3, border_radius=16)
            img = ASSETS.character(k, int(self.t * 5) % 3 if sel else 0)
            surf.blit(img, (rr.x + 2, rr.y + 40))
            draw_text(surf, c.name, (rr.x + 216, rr.y + 20), 40, c.color if sel else settings.INK_SOFT, title=True)
            draw_text(surf, c.title, (rr.x + 218, rr.y + 68), 17, settings.INK_SOFT)
            surf.blit(ASSETS.icon("heart", 24), (rr.x + 330, rr.y + 66))
            draw_text(surf, f"HP {c.max_hp}", (rr.x + 358, rr.y + 78), 20, settings.RED, "midleft", title=True)
            draw_text(surf, c.blurb, (rr.x + 218, rr.y + 100), 16, settings.INK)
            draw_text(surf, "Cards to draw:", (rr.x + 218, rr.y + 212), 16, settings.INK_SOFT)
            for i, cd in enumerate(cards_of(k, include_shop=False)):
                x = rr.x + 214 + (i % 3) * 72
                y = rr.y + 236 + (i // 3) * 72
                surf.blit(ASSETS.doodle(cd.category, 50, 50, hints=False, width=2.4), (x + 9, y))
                draw_text(surf, cd.name, (x + 34, y + 50), 15, settings.INK, "midtop")
            if sel:
                draw_text(surf, "Selected", (rr.x + 100, rr.bottom - 16), 20, c.color, "midbottom", title=True)
        # number of map floors
        draw_text(surf, "Map floors", (400, 609), 20, (220, 214, 200), "midright", title=True)
        for n, r in self.layer_rects():
            sel = n == self.layers
            pygame.draw.rect(surf, settings.GOLD if sel else (60, 76, 82), r, border_radius=10)
            pygame.draw.rect(surf, (20, 24, 28), r, 2, border_radius=10)
            draw_text(surf, f"{n} floors", r.center, 18, (40, 30, 20) if sel else (220, 220, 210), "center", title=True)
        self.draw_buttons(surf)


def _faint(img):
    s = img.copy()
    s.fill((150, 190, 190, 0), special_flags=pygame.BLEND_RGBA_MAX)
    s.set_alpha(40)
    return s


class LoadingScene(Scene):
    """First launch builds the recognition templates, picks reference drawings and paints the backgrounds (cached afterwards). One step per frame, with progress."""
    def __init__(self, app):
        super().__init__(app)
        from game.data.cards import CARD_CATEGORIES, CARDS
        from game.data.enemies import ENEMIES
        from game.drawing.reference import get_reference
        from game.recognition import get_recognizer
        self.steps = [("Preparing the recognizer", get_recognizer), ("Painting the cave", lambda: ASSETS.bg("cave")),
                      ("Painting the battlefield", lambda: ASSETS.bg("battle"))]
        for c in CARD_CATEGORIES:
            self.steps.append((f"Picking reference doodle · {c}", lambda c=c: get_reference(c)))
        for e in ENEMIES.values():
            self.steps.append((f"Summoning monster · {e.name}", lambda c=e.category: get_reference(c, "monster")))
        self.steps.append(("Summoning monster · Snowman", lambda: get_reference("snowman", "monster")))
        for k in ("hunter", "mage"):
            self.steps.append((f"Sketching hero · {k}", lambda k=k: ASSETS.character(k, 0)))
        for cid in CARDS:
            self.steps.append((f"Drawing card · {CARDS[cid].name}", lambda cid=cid: ASSETS.card(cid, 128)))
        self.total = len(self.steps)
        self.label = "Grinding the ink..."
        self.frame = 0

    def update(self, dt):
        super().update(dt)
        self.frame += 1
        if self.frame < 3:
            return
        if self.steps:
            self.label, fn = self.steps.pop(0)
            fn()
        else:
            self.app.reset(TitleScene(self.app))

    def draw(self, surf):
        surf.fill(settings.FRAME)
        done = self.total - len(self.steps)
        draw_text(surf, "Doodle Quest", (640, 290), 72, (230, 222, 200), "center", title=True)
        w = 520
        pygame.draw.rect(surf, (50, 64, 70), (640 - w // 2, 380, w, 18), border_radius=9)
        pygame.draw.rect(surf, settings.GOLD, (640 - w // 2, 380, int(w * done / max(1, self.total)), 18), border_radius=9)
        draw_text(surf, self.label, (640, 420), 18, (180, 190, 186), "midtop")
        draw_text(surf, "The first launch takes a few seconds to paint the art; after that it loads from cache", (640, 680), 15, (120, 134, 136), "center")
