"""Overlays: deck view / card removal, pause menu, rules help."""
from __future__ import annotations

from typing import Callable, Optional

import pygame

from config import balance as B
from config import settings
from game.data.cards import CARDS, cards_of
from game.data.characters import CHARACTERS, MAGE_COMBO_DAMAGE
from game.data.relics import RELIC_CHANCE, RELIC_GRADES, RELICS
from game.data.statuses import REACTIONS, STATUS_INFO
from game.drawing.quality import COMPOSITION_TIERS, FLUENCY_TIERS, LIKENESS_TIERS
from game.render.assets import ASSETS
from game.render.card_view import RATIO
from game.render.fonts import draw_text
from game.scenes.base import Scene
from game.ui.widgets import Button, dim


class DeckOverlay(Scene):
    overlay = True
    CW = 150
    VIEW = pygame.Rect(0, 116, settings.WIDTH, settings.HEIGHT - 116 - 90)

    def __init__(self, app, mode: str = "view", on_pick: Optional[Callable[[str], None]] = None, title: str = ""):
        super().__init__(app)
        self.mode, self.on_pick = mode, on_pick
        self.title = title or ("Your Deck" if mode == "view" else "Choose a card to remove")
        self.scroll = 0
        self.buttons = [Button((settings.WIDTH - 170, settings.HEIGHT - 70, 150, 50), "Close", self.close, "paper", 20,
                               pygame.K_ESCAPE)]

    def close(self):
        self.app.pop(self)

    def cards(self):
        order = {c.id: i for i, c in enumerate(CARDS.values())}
        return sorted(self.app.run.deck, key=lambda c: order[c])

    def rects(self):
        out = []
        cols = 6
        gap = 26
        x0 = (settings.WIDTH - cols * self.CW - (cols - 1) * gap) // 2
        for i, cid in enumerate(self.cards()):
            y = self.VIEW.top + 8 + (i // cols) * (int(self.CW * RATIO) + 24) - self.scroll
            r = pygame.Rect(x0 + (i % cols) * (self.CW + gap), y, self.CW, int(self.CW * RATIO))
            out.append((cid, r))
        return out

    def handle(self, ev) -> bool:
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEWHEEL:
            rows = (len(self.app.run.deck) + 5) // 6
            max_scroll = max(0, 8 + rows * (int(self.CW * RATIO) + 24) - self.VIEW.height)
            self.scroll = min(max(0, self.scroll - ev.y * 40), max_scroll)
        if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.mode == "remove"
                and self.VIEW.collidepoint(ev.pos)):
            for cid, r in self.rects():
                if r.collidepoint(ev.pos):
                    self.app.pop(self)
                    if self.on_pick:
                        self.on_pick(cid)
                    return True
        return True

    def draw(self, surf):
        dim(surf, 200)
        draw_text(surf, self.title, (settings.WIDTH // 2, 70), 38, (240, 230, 210), "center", title=True, outline=2)
        draw_text(surf, f"{len(self.app.run.deck)} cards  ·  scroll to browse", (settings.WIDTH // 2, 100), 16, (180, 180, 170), "center")
        mouse = pygame.mouse.get_pos()
        previous_clip = surf.get_clip()
        surf.set_clip(previous_clip.clip(self.VIEW))
        for cid, r in self.rects():
            if not self.VIEW.colliderect(r):
                continue
            hovered = self.VIEW.collidepoint(mouse) and r.collidepoint(mouse)
            lift = -8 if hovered and self.mode == "view" else 0
            surf.blit(ASSETS.card(cid, self.CW), (r.x, r.y + lift))
            if self.mode == "remove" and hovered:
                draw_text(surf, "Remove", r.center, 32, settings.RED, "center", title=True, outline=3, ocolor=(255, 250, 240))
        surf.set_clip(previous_clip)
        self.draw_buttons(surf)


class PauseOverlay(Scene):
    overlay = True

    def __init__(self, app):
        super().__init__(app)
        x = settings.WIDTH // 2 - 120
        self.buttons = [
            Button((x, 230, 240, 56), "Resume", lambda: self.app.pop(self), "gold", 24, pygame.K_ESCAPE),
            Button((x, 300, 240, 56), "How to Play", lambda: self.app.push(HelpOverlay(self.app)), "paper", 22),
            Button((x, 370, 240, 56), "Abandon Run (Title)", self.to_title, "dark", 20),
            Button((x, 440, 240, 56), "Quit Game", self.quit, "red", 22),
        ]

    def to_title(self):
        from game.scenes.title import TitleScene
        self.app.run = None
        self.app.reset(TitleScene(self.app))

    def quit(self):
        self.app.running = False

    def handle(self, ev) -> bool:
        super().handle(ev)
        return True

    def draw(self, surf):
        dim(surf, 170)
        surf.blit(ASSETS.paper(360, 380, settings.PAPER, seed=71, torn=8), (settings.WIDTH // 2 - 180, 150))
        draw_text(surf, "Paused", (settings.WIDTH // 2, 192), 36, settings.RED_DARK, "center", title=True)
        self.draw_buttons(surf)


class HelpOverlay(Scene):
    overlay = True
    TABS = ["Basics", "Hunter", "Mage", "Reactions", "Statuses", "Drawing", "Relics"]

    def __init__(self, app):
        super().__init__(app)
        self.tab = 0
        self.rect = pygame.Rect(140, 70, 1000, 590)
        self.buttons = [Button((self.rect.right - 150, self.rect.bottom - 66, 120, 46), "Close", lambda: self.app.pop(self),
                               "paper", 20, pygame.K_ESCAPE)]
        for i, name in enumerate(self.TABS):
            self.buttons.append(Button((self.rect.x + 30 + i * 134, self.rect.y + 76, 124, 42), name,
                                       lambda i=i: setattr(self, "tab", i), "teal", 18))

    def handle(self, ev) -> bool:
        super().handle(ev)
        return True

    def text(self) -> str:
        if self.tab == 0:
            boom = CARDS["boomerang"]
            return (f"· You get {B.AP_PER_TURN} Action Points (AP) per turn. Each card's AP cost is shown on the card.\n"
                    f"· Two-stage damage (e.g. {boom.hits[0]} + {boom.delayed[0]}): the first part hits when played, "
                    "the second at the start of next turn.\n"
                    "· Armor: each hit is reduced by the enemy's armor, but always deals at least 1 (multi-hits hate armor).\n"
                    f"· Draw {B.HAND_SIZE} cards each turn; your hand is discarded at the end of the turn.\n\n"
                    "· Click a card or press 1-9 to draw it. If the drawing doesn't match, redraw for free.\n"
                    "  Press D for free draw. You can confirm the recognized card or try again.\n"
                    "  The better your drawing, the bigger the bonus.\n"
                    "· Map: travel from the bottom up; after 4-6 floors comes the boss. Click far nodes to plan a route.\n"
                    "· Shop: the shop button in the top bar opens only once you own the Key relic (not during battle).")
        if self.tab in (1, 2):
            owner = "hunter" if self.tab == 1 else "mage"
            hp = CHARACTERS[owner].max_hp
            lines = [f"HP {hp}\n"]
            for c in cards_of(owner):
                desc = c.desc.replace("\n", " ")
                shop = "  (SHOP ONLY)" if c.shop_only else ""
                lines.append(f"[{c.name}]  draw: {c.draw_word}  ·  cost {c.cost}{shop}  -  {desc}")
            if owner == "mage":
                chill = round((1 - B.CHILL_DAMAGE_MULT) * 100)
                lines.append(f"\nCombos: Water > Lightning > Fire = {MAGE_COMBO_DAMAGE} dmg + Paralyze + Burn;  "
                             f"Water > Ice > Cloud = -{chill}% damage + {CARDS['cloud'].block} Block;\n"
                             "Water > Ice, then Ice next turn = Freeze")
            return "\n".join(lines)
        if self.tab == 3:
            lines = ["Every reaction consumes the status that triggered it: one Wet can only be used once.\n"]
            for a, b, name, eff in REACTIONS:
                lines.append(f"Enemy has [{a}] + hit by [{b}]  ->  {name}: {eff}")
            lines.append("\nPriority: Fire checks Wet first (Vaporize), then Chill (Melt);\n"
                         "Ice checks Chill first (Freeze), then Wet (Chill).")
            return "\n".join(lines)
        if self.tab == 4:
            keys = ["stun", "burn", "paralyze", "wet", "chill", "freeze", "strength"]
            return "\n".join(f"[{STATUS_INFO[k][0]}]  {STATUS_INFO[k][2]}" for k in keys) + \
                "\n\nBurn ticks at the start of the enemy turn and ignores armor and Block."
        if self.tab == 6:
            lines = [f"After each battle you win, a relic appears {int(RELIC_CHANCE * 100)}% of the time (at most one, "
                     "never one you already own).",
                     f"Match the relic and earn grade {' or '.join(RELIC_GRADES)} to claim it. One try only.",
                     "Owned relics sit under the top bar: hover or click one to see its bonus.\n"]
            for rel in RELICS.values():
                who = {"hunter": "  (Hunter only)", "mage": "  (Mage only)"}.get(rel.owner, "")
                lines.append(f"[{rel.name}]  draw: {rel.category}{who}\n    {rel.desc}")
            return "\n".join(lines)
        threshold = settings.FAIL_SIMILARITY
        lk = "  ".join(f"{w} (>={max(t, threshold):.0%}) x{m}" for t, w, m in LIKENESS_TIERS)
        fl = "  ".join(f"{w} +{int(c * 100)}% / +{f}" for t, w, c, f in FLUENCY_TIERS)
        cp = "  ".join(f"{w} +{b}" for t, w, b in COMPOSITION_TIERS)
        return ("After each drawing you get three ratings:\n\n"
                f"[Likeness]  similarity from the model -> value multiplier (damage / Block / Snowman HP)\n    {lk}\n\n"
                f"[Fluency]  how economical your strokes are (vs. most people) + how fast you drew "
                f"(under {B.FLUENCY_TIME_LIMIT:g}s is best)\n"
                f"    -> cards with a chance effect: proc chance bonus; other cards: +N per hit / Block\n    {fl}\n\n"
                f"[Composition]  good size and centered on the paper -> extra Block\n    {cp}\n\n"
                f"Below {threshold:.0%} similarity, a scribble, or a different card? Redraw for free. No AP spent.")

    def draw(self, surf):
        dim(surf, 180)
        r = self.rect
        surf.blit(ASSETS.paper(r.w, r.h, settings.PAPER, seed=81, torn=9), r.topleft)
        draw_text(surf, "How to Play", (r.x + 34, r.y + 22), 36, settings.RED_DARK, title=True)
        self.draw_buttons(surf)
        b = self.buttons[1 + self.tab]
        pygame.draw.rect(surf, settings.GOLD, b.rect.inflate(6, 6), 3, border_radius=12)
        draw_text(surf, self.text(), (r.x + 40, r.y + 140), 19, settings.INK)
