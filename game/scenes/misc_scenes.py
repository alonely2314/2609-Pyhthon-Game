"""Non-battle scenes for map nodes + post-battle rewards + results screen."""
from __future__ import annotations

import math
from typing import List, Optional

import pygame

from config import balance as B
from config import settings
from game.data.cards import CARDS
from game.data.events import EVENTS
from game.data.relics import BANDAGE_HEAL, RELICS
from game.map import generator as g
from game.render.assets import ASSETS
from game.render.card_view import RATIO
from game.render.fonts import draw_text, font, wrap
from game.scenes.base import Scene
from game.ui.hud import TopBar
from game.ui.widgets import Button, dim

PANEL = pygame.Rect(190, 86, 900, 600)


class NodeScene(Scene):
    """Shared: cave background + paper panel in the middle + top bar."""
    bg = "cave"
    title = ""

    def __init__(self, app):
        super().__init__(app)
        self.run = app.run
        self.topbar = TopBar(app)
        self.note = ""

    def handle(self, ev) -> bool:
        act = self.topbar.handle(ev)
        if act == "handled":
            return True
        if act:
            from game.scenes.map_scene import MapScene
            from game.scenes.overlays import DeckOverlay, PauseOverlay
            self.app.push({"map": lambda: MapScene(self.app, True), "deck": lambda: DeckOverlay(self.app),
                           "menu": lambda: PauseOverlay(self.app)}[act]())
            return True
        return super().handle(ev)

    def draw_frame(self, surf, title: str):
        surf.blit(ASSETS.bg(self.bg), (0, 0))
        if self.bg == "battle":
            dim(surf, 120)
        surf.blit(ASSETS.paper(PANEL.w, PANEL.h, settings.PAPER, seed=sum(map(ord, title)) % 97, torn=10, burn=0.4), PANEL.topleft)
        draw_text(surf, title, (PANEL.centerx, PANEL.y + 46), 40, settings.RED_DARK, "center", title=True)

    def draw_top(self, surf, text=""):
        self.topbar.draw(surf, text)
        self.topbar.draw_tooltips(surf)

    def card_row(self, ids: List[str], y: int, w: int = 170):
        gap = 40
        x0 = PANEL.centerx - (len(ids) * w + (len(ids) - 1) * gap) // 2
        return [pygame.Rect(x0 + i * (w + gap), y, w, int(w * RATIO)) for i in range(len(ids))]


# ================================================================ post-battle rewards
class RewardScene(NodeScene):
    bg = "battle"

    def __init__(self, app, kind: str):
        super().__init__(app)
        rng = self.run.rng
        self.gold = rng.randint(*B.ELITE_REWARD_GOLD) if kind == g.ELITE else rng.randint(*B.REWARD_GOLD)
        self.run.gold += self.gold
        self.choices = self.run.card_choices(B.REWARD_CARD_CHOICES)
        self.kind = kind
        if kind == g.ELITE:
            self.heal = self.run.heal(B.ELITE_HEAL)
        else:
            self.heal = 0
        self.bandage = self.run.heal(BANDAGE_HEAL) if self.run.has_relic("bandage") else 0   # relic: Bandage
        self.relic = self.run.roll_relic()            # a relic appears with chance RELIC_CHANCE (may be None)
        self.relic_note = ""
        self.offered = False
        self.buttons = [Button((PANEL.centerx - 90, PANEL.bottom - 80, 180, 52), "Skip", self.app.goto_map, "paper", 22,
                               pygame.K_ESCAPE)]

    def update(self, dt):
        super().update(dt)
        if self.relic and not self.offered and self.t > 0.35:
            self.offered = True
            self.app.push(RelicOffer(self.app, self.relic, self.relic_result))

    def relic_result(self, got: Optional[bool]):
        rel = RELICS[self.relic]
        self.relic_note = {True: f"Relic obtained: {rel.name}!", False: f"The {rel.name} slipped away...",
                           None: f"You left the {rel.name} behind."}[got]

    def handle(self, ev) -> bool:
        if self.relic and not self.offered:
            # Wait for the pending offer before accepting a card or skipping rewards.
            return True
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for cid, r in zip(self.choices, self.card_row(self.choices, 290)):
                if r.collidepoint(ev.pos):
                    self.run.add_card(cid)
                    self.app.goto_map()
                    return True
        return False

    def draw(self, surf):
        self.draw_frame(surf, "Victory!")
        line = f"+{self.gold} gold" + (f"  ·  Elite spoils: healed {self.heal} HP" if self.heal else "") + \
            (f"  ·  Bandage: +{self.bandage} HP" if self.bandage else "")
        surf.blit(ASSETS.icon("coin", 34), (PANEL.centerx - 160, PANEL.y + 92))
        draw_text(surf, line, (PANEL.centerx - 118, PANEL.y + 110), 24, settings.GOLD_DARK, "midleft", title=True)
        if self.relic_note:
            draw_text(surf, self.relic_note, (PANEL.centerx, PANEL.y + 144), 20, settings.GOLD_DARK, "center", title=True)
        draw_text(surf, "Choose a card to add to your deck", (PANEL.centerx, PANEL.y + 184), 24, settings.INK, "center", title=True)
        mouse = pygame.mouse.get_pos()
        for cid, r in zip(self.choices, self.card_row(self.choices, 290)):
            lift = -10 if r.collidepoint(mouse) else 0
            surf.blit(ASSETS.card(cid, r.w), (r.x, r.y + lift))
        self.draw_buttons(surf)
        self.draw_top(surf, "Rewards")


# ================================================================ relic appears
class RelicOffer(Scene):
    """Relic that appears after battle: draw it (at RELIC_GRADES) to claim it, or skip it. on_done(True / False / None=skipped)."""
    overlay = True
    RECT = pygame.Rect(330, 150, 620, 430)

    def __init__(self, app, relic_id: str, on_done):
        super().__init__(app)
        self.rid = relic_id
        self.on_done = on_done
        r = self.RECT
        self.buttons = [
            Button((r.right - 250, r.bottom - 80, 200, 56), "Draw It!", self.draw_it, "gold", 26, pygame.K_RETURN),
            Button((r.x + 50, r.bottom - 80, 150, 56), "Pass", self.give_up, "paper", 20, pygame.K_ESCAPE),
        ]

    def draw_it(self):
        from game.scenes.drawing_pad import RelicPad

        def done(got):
            self.app.pop(self)
            self.on_done(got)
        self.app.push(RelicPad(self.app, self.rid, done))

    def give_up(self):
        self.app.pop(self)
        self.on_done(None)

    def draw(self, surf):
        from game.ui.hud import relic_badge
        dim(surf, 150)
        r = self.RECT
        rel = RELICS[self.rid]
        surf.blit(ASSETS.paper(r.w, r.h, settings.PAPER, seed=77, torn=9, burn=0.4), r.topleft)
        draw_text(surf, "A relic appeared!", (r.centerx, r.y + 44), 34, settings.GOLD_DARK, "center", title=True)
        k = 1 + 0.03 * math.sin(self.t * 3)
        badge = pygame.transform.rotozoom(relic_badge(self.rid, 150), math.sin(self.t * 1.6) * 4, k)
        surf.blit(badge, badge.get_rect(center=(r.x + 150, r.y + 190)))
        x = r.x + 270
        draw_text(surf, rel.name, (x, r.y + 100), 36, settings.INK, title=True)
        who = {"hunter": "Hunter relic", "mage": "Mage relic"}.get(rel.owner, "Relic")
        draw_text(surf, f"{who}  ·  draw: {rel.category}", (x, r.y + 146), 17, settings.INK_SOFT)
        draw_text(surf, wrap(rel.desc, 20, 300, title=True), (x, r.y + 180), 20, settings.RED_DARK, title=True)
        draw_text(surf, "Match the relic and earn A or S. You get one try.",
                  (r.centerx, r.bottom - 112), 17, settings.INK, "center")
        self.draw_buttons(surf)


# ================================================================ rest
class RestScene(NodeScene):
    def __init__(self, app):
        super().__init__(app)
        self.done = False
        heal = math.ceil(self.run.max_hp * B.REST_HEAL_PCT)
        self.buttons = [
            Button((PANEL.x + 120, PANEL.bottom - 150, 300, 60), f"Rest: heal {heal} HP", lambda: self.pick("rest"),
                   "gold", 22),
            Button((PANEL.right - 420, PANEL.bottom - 150, 300, 60), f"Meditate: Max HP +{B.REST_MAX_HP}", lambda: self.pick("max"),
                   "teal", 22),
        ]

    def pick(self, which):
        if which == "rest":
            n = self.run.heal(math.ceil(self.run.max_hp * B.REST_HEAL_PCT))
            self.note = f"You nap by the fire and heal {n} HP."
        else:
            self.run.max_hp += B.REST_MAX_HP
            self.run.hp += B.REST_MAX_HP
            self.note = f"You meditate quietly. Max HP +{B.REST_MAX_HP}."
        self.buttons = [Button((PANEL.centerx - 90, PANEL.bottom - 90, 180, 54), "Move On", self.app.goto_map, "gold", 22,
                               pygame.K_RETURN)]

    def draw(self, surf):
        self.draw_frame(surf, "Campfire")
        flick = 1 + 0.04 * math.sin(self.t * 9)
        fire = ASSETS.doodle("campfire", 220, 220, hints=False, width=4.2, tint=(240, 120, 40))
        fire = pygame.transform.rotozoom(fire, math.sin(self.t * 5) * 2, flick)
        surf.blit(fire, fire.get_rect(midbottom=(PANEL.centerx + 70, PANEL.y + 350)))
        img = ASSETS.character(self.run.character, int(self.t * 5) % 3, 0.9)
        surf.blit(img, (PANEL.centerx - 290, PANEL.y + 90))
        draw_text(surf, self.note or "The warm firelight puts you at ease. What will you do?", (PANEL.centerx, PANEL.y + 380), 22, settings.INK,
                  "center", title=True)
        self.draw_buttons(surf)
        self.draw_top(surf, "Rest")


# ================================================================ shop
class ShopScene(NodeScene):
    def __init__(self, app):
        super().__init__(app)
        self.state = self.run.shop_state()
        self.items = self.state["items"]
        self.buttons = [
            Button((PANEL.x + 60, PANEL.bottom - 86, 230, 52), f"Remove a card · {B.SHOP_REMOVE_PRICE}g", self.remove, "paper", 19),
            Button((PANEL.x + 310, PANEL.bottom - 86, 230, 52), f"Heal {B.SHOP_POTION_HEAL} HP · {B.SHOP_POTION_PRICE}g", self.heal, "paper", 19),
            Button((PANEL.right - 210, PANEL.bottom - 86, 160, 52), "Leave", lambda: self.app.pop(self), "gold", 22,
                   pygame.K_ESCAPE),
        ]

    def remove(self):
        from game.scenes.overlays import DeckOverlay
        self.note = "Only one removal per floor" if self.state["removed"] else self.run.removal_error(B.SHOP_REMOVE_PRICE)
        if self.note:
            return

        def pick(cid):
            if not self.state["removed"] and self.run.remove_card(cid, B.SHOP_REMOVE_PRICE):
                self.state["removed"] = True
                self.note = f"Removed {CARDS[cid].name}"
            else:
                self.note = "No card removed."
        self.app.push(DeckOverlay(self.app, "remove", pick))

    def heal(self):
        if self.state["healed"] or self.run.gold < B.SHOP_POTION_PRICE:
            self.note = "Not enough gold" if self.run.gold < B.SHOP_POTION_PRICE else "Only one potion per floor"
            return
        healed = self.run.heal(B.SHOP_POTION_HEAL)
        if not healed:
            self.note = "Already at full HP."
            return
        self.run.gold -= B.SHOP_POTION_PRICE
        self.state["healed"] = True
        self.note = f"Healed {healed} HP."

    def handle(self, ev) -> bool:
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for item, r in zip(self.items, self.item_rects()):
                if r.collidepoint(ev.pos) and not item[2]:
                    if self.run.gold >= item[1]:
                        self.run.gold -= item[1]
                        self.run.add_card(item[0])
                        item[2] = True
                        self.note = f"Bought {CARDS[item[0]].name}"
                    else:
                        self.note = "Not enough gold"
                    return True
        return False

    def item_rects(self):
        w, gap = 148, 26
        n = len(self.items)
        x0 = PANEL.centerx - (n * w + (n - 1) * gap) // 2
        return [pygame.Rect(x0 + i * (w + gap), 196, w, int(w * RATIO)) for i in range(n)]

    def draw(self, surf):
        self.draw_frame(surf, "Wandering Merchant")
        draw_text(surf, f"Stock refreshes on every new floor  ·  one card is {round((1 - B.SHOP_DISCOUNT) * 100)}% off",
                  (PANEL.centerx, PANEL.y + 400), 17,
                  settings.INK_SOFT, "center")
        surf.blit(ASSETS.node_icon(g.MERCHANT, 70), (PANEL.x + 60, PANEL.y + 20))
        mouse = pygame.mouse.get_pos()
        for item, r in zip(self.items, self.item_rects()):
            img = ASSETS.card(item[0], r.w)
            lift = -8 if r.collidepoint(mouse) and not item[2] else 0
            if item[2]:
                img = img.copy()
                img.set_alpha(80)
            surf.blit(img, (r.x, r.y + lift))
            if item[2]:
                draw_text(surf, "SOLD", r.center, 34, settings.RED, "center", title=True, outline=2, ocolor=(255, 250, 240))
            else:
                sale = item[4]
                surf.blit(ASSETS.icon("coin", 26), (r.centerx - 34, r.bottom + 8))
                col = settings.RED if self.run.gold < item[1] else (46, 150, 70) if sale else settings.GOLD_DARK
                pr = draw_text(surf, str(item[1]), (r.centerx - 2, r.bottom + 21), 24, col, "midleft", title=True)
                if sale:                                       # green discount: original price struck through + DISCOUNT tag
                    old = draw_text(surf, str(item[3]), (pr.right + 8, r.bottom + 23), 17, settings.INK_SOFT, "midleft")
                    pygame.draw.line(surf, settings.RED, (old.x - 1, old.centery), (old.right + 1, old.centery), 2)
                    pygame.draw.rect(surf, (52, 170, 80), r.move(0, lift).inflate(10, 10), 4, border_radius=14)
                    label = f"DISCOUNT -{round((1 - B.SHOP_DISCOUNT) * 100)}%"
                    tag = pygame.Rect(0, 0, font(15, True).size(label)[0] + 22, 26)
                    tag.midbottom = (r.centerx, r.y + lift - 8)
                    pygame.draw.rect(surf, (52, 160, 78), tag, border_radius=8)
                    pygame.draw.rect(surf, (24, 90, 40), tag, 2, border_radius=8)
                    draw_text(surf, label, tag.center, 15, (255, 255, 240), "center", title=True)
            if CARDS[item[0]].shop_only and not item[2]:
                draw_text(surf, "Shop exclusive", (r.centerx, r.bottom + 40), 14, settings.INK_SOFT, "midtop")
        if self.note:
            draw_text(surf, self.note, (PANEL.centerx, PANEL.bottom - 112), 20, settings.RED_DARK, "center", title=True)
        self.draw_buttons(surf)
        self.draw_top(surf, "Merchant")


# ================================================================ treasure chest
class TreasureScene(NodeScene):
    def __init__(self, app):
        super().__init__(app)
        self.opened = False
        self.gold = 0
        self.card = None
        self.buttons = [Button((PANEL.centerx - 90, PANEL.bottom - 100, 180, 56), "Open Chest", self.open, "gold", 24,
                               pygame.K_RETURN)]

    def open(self):
        self.opened = True
        self.gold = self.run.rng.randint(*B.TREASURE_GOLD)
        self.run.gold += self.gold
        self.card = self.run.card_choices(1)[0]
        self.buttons = [
            Button((PANEL.centerx - 200, PANEL.bottom - 90, 180, 54), "Take the Card", self.take, "gold", 22, pygame.K_RETURN),
            Button((PANEL.centerx + 20, PANEL.bottom - 90, 180, 54), "No Thanks", self.app.goto_map, "paper", 22,
                   pygame.K_ESCAPE),
        ]

    def take(self):
        self.run.add_card(self.card)
        self.app.goto_map()

    def draw(self, surf):
        self.draw_frame(surf, "Treasure")
        if not self.opened:
            bob = math.sin(self.t * 3) * 6
            icon = ASSETS.node_icon(g.CHEST, 200)
            surf.blit(icon, icon.get_rect(center=(PANEL.centerx, PANEL.y + 290 + bob)))
            draw_text(surf, "A heavy treasure chest.", (PANEL.centerx, PANEL.y + 420), 22, settings.INK, "center", title=True)
        else:
            draw_text(surf, f"+{self.gold} gold, and a card:", (PANEL.centerx, PANEL.y + 110), 24, settings.GOLD_DARK,
                      "center", title=True)
            img = ASSETS.card(self.card, 190)
            surf.blit(img, img.get_rect(center=(PANEL.centerx, PANEL.y + 300)))
        self.draw_buttons(surf)
        self.draw_top(surf, "Treasure")


# ================================================================ unknown event
class EventScene(NodeScene):
    def __init__(self, app):
        super().__init__(app)
        pool = [e for e in EVENTS if e["id"] != "ambush"] if self.run.rng.random() < 0.8 else EVENTS
        self.ev = self.run.rng.choice(pool)
        self.result = ""
        self.make_option_buttons()

    def make_option_buttons(self):
        self.buttons = []
        for i, (label, effect, arg) in enumerate(self.ev["options"]):
            self.buttons.append(Button((PANEL.x + 120, PANEL.y + 330 + i * 66, PANEL.w - 240, 54), label,
                                       lambda e=effect, a=arg: self.choose(e, a), "teal", 20))

    def choose(self, effect, arg):
        text, follow = self.run.apply_event(effect, arg)
        self.result = text
        if effect == "remove_card" and not follow:
            return  # Keep the other options available when removal isn't possible.
        if follow == "fight":
            from game.scenes.battle_scene import BattleScene
            self.buttons = [Button((PANEL.centerx - 90, PANEL.bottom - 90, 180, 54), "Fight!",
                                   lambda: self.app.reset(BattleScene(self.app, g.ENEMY)), "red", 24, pygame.K_RETURN)]
            return
        if follow == "remove_card":
            from game.scenes.overlays import DeckOverlay
            self.result = ""  # Closing the overlay leaves this event unresolved.

            def pick(cid):
                if self.run.remove_card(cid, arg):
                    self.result = f"The painter erased your {CARDS[cid].name}."
                    self.show_continue()
                else:
                    self.result = "No card removed."
            self.app.push(DeckOverlay(self.app, "remove", pick))
            return
        self.show_continue()

    def show_continue(self):
        self.buttons = [Button((PANEL.centerx - 90, PANEL.bottom - 90, 180, 54), "Continue", self.app.goto_map, "gold", 22,
                               pygame.K_RETURN)]

    def draw(self, surf):
        self.draw_frame(surf, self.ev["title"])
        surf.blit(ASSETS.node_icon(g.UNKNOWN, 80), (PANEL.x + 50, PANEL.y + 20))
        draw_text(surf, wrap(self.ev["text"], 22, PANEL.w - 200), (PANEL.centerx, PANEL.y + 120), 22, settings.INK,
                  "midtop")
        if self.result:
            draw_text(surf, self.result, (PANEL.centerx, PANEL.y + 300), 24, settings.RED_DARK, "center", title=True)
        self.draw_buttons(surf)
        self.draw_top(surf, "Unknown")


# ================================================================ results
class GameOverScene(Scene):
    def __init__(self, app, victory: bool):
        super().__init__(app)
        self.victory = victory
        self.run = app.run
        x = settings.WIDTH // 2
        self.buttons = [Button((x - 210, 590, 200, 56), "Play Again", self.again, "gold", 24, pygame.K_RETURN),
                        Button((x + 10, 590, 200, 56), "Quit", self.quit, "paper", 22, pygame.K_ESCAPE)]

    def again(self):
        from game.scenes.title import TitleScene
        self.app.run = None
        self.app.reset(TitleScene(self.app))

    def quit(self):
        self.app.running = False

    def draw(self, surf):
        surf.blit(ASSETS.bg("cave"), (0, 0))
        r = pygame.Rect(290, 60, 700, 600)
        surf.blit(ASSETS.paper(r.w, r.h, settings.PAPER, seed=99, torn=10, burn=0.45), r.topleft)
        title = "Quest Complete!" if self.victory else "You Fell..."
        draw_text(surf, title, (r.centerx, r.y + 60), 54, settings.RED_DARK if self.victory else settings.INK_SOFT,
                  "center", title=True)
        run = self.run
        img = ASSETS.character(run.character, int(self.t * 5) % 3, 0.8)
        if not self.victory:
            img = pygame.transform.rotate(img, 80)
        surf.blit(img, img.get_rect(center=(r.x + 160, r.y + 320)))
        st = run.stats
        lines = [("Character", run.cdef.name), ("Floor reached", f"{run.floor} / {run.map.layers + 1}"),
                 ("Battles won", str(st["battles"])), ("Drawings", str(st["drawings"])), ("Best grade", st["best_grade"]),
                 ("Damage dealt", str(st["damage"])), ("Reactions", str(st["reactions"])), ("Time", run.elapsed)]
        for i, (k, v) in enumerate(lines):
            y = r.y + 150 + i * 46
            draw_text(surf, k, (r.x + 310, y), 24, settings.INK_SOFT, title=True)
            draw_text(surf, v, (r.x + 530, y), 26, settings.INK, title=True)
        self.draw_buttons(surf)
