"""Top bar (the dark teal stone strip from the reference image): portrait, HP, gold, floor, timer, shop, map, deck, settings;
the row below it shows the relics owned (hover / click to see their bonus)."""
from __future__ import annotations

from typing import Optional

import pygame

from config import settings
from game.data.relics import RELICS
from game.map import generator as g
from game.render.assets import ASSETS
from game.render.fonts import draw_text
from game.render.sketch import Canvas
from game.ui.widgets import tooltip

H = settings.TOPBAR_H
RELIC_SIZE = 36
RELIC_Y = H + 4


def relic_badge(rid: str, size: int = RELIC_SIZE) -> pygame.Surface:
    """Small relic badge: parchment disc + gold rim + relic doodle."""
    def make():
        c = Canvas(size, size, ss=3, seed=sum(map(ord, rid)))
        c.ellipse(size / 2, size / 2, size / 2 - 2, size / 2 - 2, fill=(246, 236, 210), outline=settings.GOLD_DARK,
                  width=2.2)
        s = c.to_surface()
        inner = size - 10
        big = ASSETS.doodle(RELICS[rid].category, inner * 3, inner * 3, hints=False, width=3 * max(1.7, inner * 0.03),
                            tint=(64, 44, 34), style="card")
        s.blit(pygame.transform.smoothscale(big, (inner, inner)), (5, 5))     # downscale a big image: keeps thin lines crisp
        return s
    return ASSETS.custom(("relic_badge", rid, size), make)


class TopBar:
    def __init__(self, app):
        self.app = app
        self.rects = {
            "shop": pygame.Rect(1046, 6, 44, 44),
            "map": pygame.Rect(1104, 6, 44, 44),
            "deck": pygame.Rect(1160, 6, 44, 44),
            "menu": pygame.Rect(1222, 6, 44, 44),
        }
        self.pinned: Optional[str] = None        # relic whose description is pinned after a click
        self.note, self.note_t = "", 0           # hint shown when the shop can't be opened

    # ---------------------------------------------------------- relic bar
    def relic_rects(self):
        run = self.app.run
        if not run:
            return []
        return [(rid, pygame.Rect(12 + i * (RELIC_SIZE + 6), RELIC_Y, RELIC_SIZE, RELIC_SIZE))
                for i, rid in enumerate(run.relics)]

    # ---------------------------------------------------------- shop
    def shop_block_reason(self) -> str:
        from game.scenes.battle_scene import BattleScene
        from game.scenes.misc_scenes import ShopScene
        run = self.app.run
        if not run.has_relic("key"):
            return "Locked: find the Key relic first"
        if any(isinstance(s, BattleScene) for s in self.app.stack):
            return "Can't shop during a battle"
        if any(isinstance(s, ShopScene) for s in self.app.stack):
            return "You're already in the shop"
        return ""

    def open_shop(self):
        from game.scenes.misc_scenes import ShopScene
        why = self.shop_block_reason()
        if why:
            self.note, self.note_t = why, pygame.time.get_ticks()
            return
        self.app.push(ShopScene(self.app))

    # ---------------------------------------------------------- input
    def handle(self, ev) -> Optional[str]:
        """Returns "map" / "deck" / "menu" for the scene to handle; shop and relic clicks are handled here and return "handled"."""
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for rid, r in self.relic_rects():
                if r.collidepoint(ev.pos):
                    self.pinned = None if self.pinned == rid else rid
                    return "handled"
            self.pinned = None
            for k, r in self.rects.items():
                if r.collidepoint(ev.pos):
                    if k == "shop":
                        self.open_shop()
                        return "handled"
                    return k
        return None

    # ---------------------------------------------------------- drawing
    def draw(self, surf, center_text: str = "", hp: Optional[int] = None):
        run = self.app.run
        bar = ASSETS.paper(settings.WIDTH + 20, H + 16, settings.TOPBAR, seed=11, torn=6, burn=0.5)
        surf.blit(bar, (-10, -12))
        if not run:
            return
        # portrait
        pygame.draw.rect(surf, (22, 30, 34), (8, 3, 54, 52), border_radius=10)
        pygame.draw.rect(surf, run.cdef.color, (8, 3, 54, 52), 2, border_radius=10)
        surf.blit(ASSETS.portrait(run.character, 46), (12, 3), area=pygame.Rect(0, 0, 46, 50))
        # HP / gold / floor
        surf.blit(ASSETS.icon("heart", 34), (74, 11))
        hp = run.hp if hp is None else hp
        draw_text(surf, f"{hp}/{run.max_hp}", (112, 29), 28, (236, 84, 76), "midleft", title=True, outline=2)
        surf.blit(ASSETS.icon("coin", 32), (236, 12))
        draw_text(surf, str(run.gold), (274, 29), 28, settings.GOLD, "midleft", title=True, outline=2)
        surf.blit(ASSETS.icon("stairs", 30), (370, 13))
        draw_text(surf, f"{run.floor}", (406, 29), 28, (206, 232, 214), "midleft", title=True, outline=2)
        draw_text(surf, f"/ {run.map.layers + 1}", (428, 31), 18, (150, 176, 170), "midleft", title=True)
        draw_text(surf, run.cdef.name, (486, 29), 22, run.cdef.color, "midleft", title=True, outline=2)
        if center_text:
            draw_text(surf, center_text, (settings.WIDTH // 2 + 40, 29), 24, (190, 206, 204), "center", title=True)
        # right side
        surf.blit(ASSETS.icon("clock", 30), (896, 13))
        draw_text(surf, run.elapsed, (932, 29), 26, settings.GOLD, "midleft", title=True, outline=2)
        mouse = pygame.mouse.get_pos()
        for k, r in self.rects.items():
            lift = -2 if r.collidepoint(mouse) else 0
            if k == "shop":
                self.draw_shop(surf, r, lift)
                continue
            name = {"map": "map", "deck": "deck", "menu": "gear"}[k]
            surf.blit(ASSETS.icon(name, 44), (r.x, r.y + lift))
        draw_text(surf, str(len(run.deck)), (1196, 44), 18, (255, 255, 255), "center", title=True, outline=2)
        # relic bar
        for rid, r in self.relic_rects():
            if r.collidepoint(mouse) or rid == self.pinned:
                pygame.draw.circle(surf, settings.GOLD, r.center, RELIC_SIZE // 2 + 3, 2)
            surf.blit(relic_badge(rid), r.topleft)

    def draw_shop(self, surf, r, lift):
        locked = bool(self.shop_block_reason()) and not self.app.run.has_relic("key")
        icon = ASSETS.node_icon(g.MERCHANT, 44)
        if locked:
            icon = ASSETS.custom(("shop_locked",), lambda: _greyed(ASSETS.node_icon(g.MERCHANT, 44)))
        surf.blit(icon, (r.x, r.y + lift))
        if locked:                                     # small lock
            lx, ly = r.right - 14, r.bottom - 14
            pygame.draw.arc(surf, (210, 200, 180), (lx - 6, ly - 12, 12, 14), 0, 3.15, 3)
            pygame.draw.rect(surf, (210, 200, 180), (lx - 8, ly - 5, 16, 12), border_radius=3)
            pygame.draw.rect(surf, (60, 50, 40), (lx - 8, ly - 5, 16, 12), 1, border_radius=3)

    def draw_tooltips(self, surf):
        run = self.app.run
        if not run:
            return
        mouse = pygame.mouse.get_pos()
        shop_tip = ("Shop", "Buy cards, remove a card, heal. Stock refreshes every floor.")
        if not run.has_relic("key"):
            shop_tip = ("Shop (locked)", "You need the Key relic to open the shop.\nRelics can appear after a battle.")
        tips = {"shop": shop_tip, "map": ("Map", "View your route (you stay where you are)"),
                "deck": ("Deck", "View all your cards"), "menu": ("Menu", "Rules / back to title / quit")}
        noting = self.note and pygame.time.get_ticks() - self.note_t < 1800
        for k, r in self.rects.items():
            if r.collidepoint(mouse) and not (k == "shop" and noting):
                tooltip(surf, tips[k][0], tips[k][1], (r.x - 200, r.bottom + 6), 240)
        # relic description: on hover or pinned by a click
        show = self.pinned
        for rid, r in self.relic_rects():
            if r.collidepoint(mouse):
                show = rid
        if show:
            rel = RELICS[show]
            r = dict(self.relic_rects()).get(show)
            if r:
                who = {"hunter": "Hunter only", "mage": "Mage only"}.get(rel.owner, "Any hero")
                tooltip(surf, f"Relic: {rel.name}", f"{rel.desc}\n({who} · drawn as: {rel.category})",
                        (r.x, r.bottom + 8), 270, title_color=settings.GOLD_DARK)
        # hint when the shop can't be opened
        if noting:
            r = self.rects["shop"]
            draw_text(surf, self.note, (r.centerx - 60, r.bottom + 22), 18, (255, 150, 130), "center", title=True,
                      outline=2, ocolor=(20, 16, 18))


def _greyed(s: pygame.Surface) -> pygame.Surface:
    out = s.copy()
    out.fill((110, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
    out.fill((40, 40, 40, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return out
