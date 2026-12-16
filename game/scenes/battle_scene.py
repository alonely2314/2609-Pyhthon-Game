"""Battle screen (reference image 2): hero on the left, enemies on the right (intents above their heads), fanned hand at the bottom, AP bottom-left, End Turn bottom-right.

Controls:
    click a card / number keys 1-9   draw the selected card to play it
    D                                open the drawing pad for free drawing (the model decides which card you drew)
    click an enemy                   choose the target
    E / End Turn button              end the turn
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from config import balance
from config import settings
from game.combat.battle import Battle, CardInst
from game.data.cards import CARDS, cards_of
from game.data.enemies import ENEMIES
from game.data.statuses import STATUS_INFO
from game.drawing.quality import Quality
from game.map import generator as g
from game.render.assets import ASSETS
from game.render.card_view import RATIO
from game.render.fonts import draw_text
from game.scenes.base import Scene
from game.ui.hud import TopBar
from game.ui.widgets import Banner, Button, Floater, hp_bar, tooltip

FEET_Y = 500
PLAYER_X = 300
SNOWMAN_X = 462
CARD_W = 128
CARD_BIG = 186
HAND_Y = settings.HEIGHT - 148
ELEMENT_FLOAT = {"fire": (255, 140, 60), "lightning": (200, 160, 255), "water": (120, 180, 255),
                 "ice": (170, 230, 255)}
REACTION_COLORS = {"Electro": (130, 90, 210), "Chill": (60, 150, 200), "Freeze": (70, 170, 220), "Melt": (220, 110, 40),
                   "Vaporize": (130, 130, 140)}
NAMED_COLORS = {"grey": (200, 200, 200), "teal": (120, 220, 210), "gold": settings.GOLD,
                "water": (120, 180, 255)}


class Projectile:
    def __init__(self, surf, a, b, dur=0.32, spin=0.0, arc=-60):
        self.surf, self.a, self.b, self.dur, self.spin, self.arc = surf, a, b, dur, spin, arc
        self.t = 0.0

    @property
    def done(self):
        return self.t >= self.dur

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        k = min(1.0, self.t / self.dur)
        x = self.a[0] + (self.b[0] - self.a[0]) * k
        y = self.a[1] + (self.b[1] - self.a[1]) * k + self.arc * math.sin(math.pi * k)
        img = self.surf
        if self.spin:
            img = pygame.transform.rotate(img, self.spin * k * 360)
        surf.blit(img, img.get_rect(center=(int(x), int(y))))


class CardGhost:
    """When a card is played it enlarges, floats up and fades out."""
    def __init__(self, card_id, start):
        self.img = ASSETS.card(card_id, CARD_BIG)
        self.start = start
        self.t = 0.0
        self.dur = 0.55

    @property
    def done(self):
        return self.t >= self.dur

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        k = min(1.0, self.t / self.dur)
        img = self.img.copy()
        img.set_alpha(int(255 * (1 - k)))
        x = self.start[0] + (PLAYER_X + 120 - self.start[0]) * min(1, k * 2)
        y = self.start[1] - 160 * min(1, k * 2)
        surf.blit(img, img.get_rect(center=(int(x), int(y))))


class BattleScene(Scene):
    def __init__(self, app, kind: str = g.ENEMY, enemies: Optional[Tuple[str, ...]] = None):
        super().__init__(app)
        run = app.run
        self.run = run
        self.kind = kind
        ids, hp_scale, dmg_scale = run.encounter_for(kind)
        if enemies:
            ids = enemies
        self.battle = Battle(run.make_player(), run.deck, ids, hp_scale, dmg_scale, seed=run.rng.randrange(1 << 30),
                             relics=run.relics)
        self.topbar = TopBar(app)
        self.target = 0
        self.queue: List[Dict] = []
        self.wait = 0.6
        self.fx: List = []
        self.banners: List[Banner] = []
        self.shake: Dict[str, float] = {}
        self.flash: Dict[str, float] = {}
        self.lunge: Dict[str, float] = {}
        self.hand_visible = False
        self.hover_card: Optional[int] = None
        self.finished = False
        self.result_timer = 0.0
        n = len(self.battle.enemies)
        xs = {1: [930], 2: [840, 1080], 3: [790, 965, 1140]}[min(n, 3)]
        self.enemy_x = xs
        self.shown: Dict[str, Dict] = {"player": {"hp": run.hp, "block": 0, "alive": True, "fade": 1.0}}
        for i, e in enumerate(self.battle.enemies):
            self.shown[f"e{i}"] = {"hp": e.hp, "block": 0, "alive": True, "fade": 1.0}
        self.end_btn = Button((1086, 590, 176, 58), "End Turn 1", self.end_turn, "gold", 22, hotkey=pygame.K_e)
        self.buttons = [self.end_btn]
        self.banners.append(Banner({g.BOSS: "Boss Fight", g.ELITE: "Elite Fight"}.get(kind, "Encounter"),
                                   settings.RED_DARK if kind != g.ENEMY else (70, 80, 110),
                                   "  ·  ".join(ENEMIES[i].name for i in ids), life=1.4, y=250))
        self.battle.start()
        self.queue += self.battle.pop_events()

    # ================================================================ layout
    def unit_pos(self, key: str) -> Tuple[int, int]:
        """Foot position of a unit."""
        if key == "player":
            return PLAYER_X, FEET_Y
        if key == "snowman":
            return SNOWMAN_X, FEET_Y
        return self.enemy_x[int(key[1:])], FEET_Y

    def enemy_size(self, i: int) -> Tuple[int, int]:
        sc = self.battle.enemies[i].d.scale
        return int(190 * sc), int(165 * sc)

    def unit_center(self, key: str) -> Tuple[int, int]:
        x, y = self.unit_pos(key)
        if key == "player":
            return x, y - 150
        if key == "snowman":
            return x, y - 60
        return x, y - self.enemy_size(int(key[1:]))[1] // 2

    def enemy_rect(self, i: int) -> pygame.Rect:
        w, h = self.enemy_size(i)
        x, y = self.unit_pos(f"e{i}")
        return pygame.Rect(x - w // 2, y - h, w, h + 40)

    def hand_layout(self) -> List[Tuple[pygame.Rect, float]]:
        hand = self.battle.hand
        n = len(hand)
        if not n:
            return []
        spacing = min(112, 640 / max(1, n))
        out = []
        for i in range(n):
            off = i - (n - 1) / 2
            x = 640 + off * spacing
            bend = off * min(1.0, 6 / max(1, n - 1))
            y = HAND_Y + bend * bend * 5
            ang = -bend * 3.2
            r = pygame.Rect(0, 0, CARD_W, int(CARD_W * RATIO))
            r.midtop = (int(x), int(y))
            out.append((r, ang))
        return out

    # ================================================================ input
    @property
    def busy(self) -> bool:
        return bool(self.queue) or self.wait > 0 or self.finished

    def handle(self, ev) -> bool:
        act = self.topbar.handle(ev)
        if act == "handled":
            return True
        if act:
            from game.scenes.map_scene import MapScene
            from game.scenes.overlays import DeckOverlay, PauseOverlay
            if act == "map":
                self.app.push(MapScene(self.app, view_only=True))
            elif act == "deck":
                self.app.push(DeckOverlay(self.app))
            else:
                self.app.push(PauseOverlay(self.app))
            return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            from game.scenes.overlays import PauseOverlay
            self.app.push(PauseOverlay(self.app))
            return True
        if self.busy:
            return False
        self.end_btn.enabled = True
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEMOTION:
            self.hover_card = self.card_at(ev.pos)
        if ev.type == pygame.KEYDOWN:
            if pygame.K_1 <= ev.key <= pygame.K_9:
                i = ev.key - pygame.K_1
                if i < len(self.battle.hand):
                    self.open_pad(self.battle.hand[i])
                return True
            if ev.key == pygame.K_d:
                self.open_pad(None)
                return True
            if ev.key == pygame.K_TAB:
                alive = [i for i, e in enumerate(self.battle.enemies) if e.alive]
                if alive:
                    self.target = alive[(alive.index(self.target) + 1) % len(alive)] if self.target in alive else alive[0]
                return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            ci = self.card_at(ev.pos)
            if ci is not None:
                self.open_pad(self.battle.hand[ci])
                return True
            for i, e in enumerate(self.battle.enemies):
                if e.alive and self.enemy_rect(i).collidepoint(ev.pos):
                    self.target = i
                    return True
        return False

    def card_at(self, p) -> Optional[int]:
        if not self.hand_visible:
            return None
        lay = self.hand_layout()
        if self.hover_card is not None and self.hover_card < len(lay):
            r = self.big_rect(self.hover_card)
            if r.collidepoint(p):
                return self.hover_card
        for i in reversed(range(len(lay))):
            if lay[i][0].collidepoint(p):
                return i
        return None

    def big_rect(self, i: int) -> pygame.Rect:
        r0 = self.hand_layout()[i][0]
        r = pygame.Rect(0, 0, CARD_BIG, int(CARD_BIG * RATIO))
        r.midbottom = (min(max(r0.centerx, CARD_BIG // 2 + 160), settings.WIDTH - CARD_BIG // 2 - 190), settings.HEIGHT - 4)
        return r

    def open_pad(self, inst: Optional[CardInst]):
        from game.scenes.drawing_pad import DrawingPad
        self.hover_card = None
        self.app.push(DrawingPad(self.app, self, inst))

    def end_turn(self):
        if self.busy:
            return
        self.hand_visible = False
        self.battle.end_player_turn()
        self.queue += self.battle.pop_events()

    # ---------------------------------------------------------------- drawing pad callback
    def candidates(self) -> List[str]:
        """The categories the model chooses from: cards in your deck (shop cards you haven't bought don't count)."""
        owned = set(self.run.deck)
        return sorted({c.category for c in cards_of(self.run.character) if c.id in owned})

    def card_for_category(self, category: str) -> Optional[str]:
        for c in cards_of(self.run.character):
            if c.category == category:
                return c.id
        return None

    def cast(self, card_id: str, q: Quality, preferred: Optional[CardInst] = None) -> bool:
        b = self.battle
        if preferred is not None:
            if preferred.card_id != card_id or not b.can_play(preferred)[0]:
                return False
            inst = preferred
        else:
            inst = b.find_in_hand(card_id)
            if inst is None:
                return False
        if not (0 <= self.target < len(b.enemies)) or not b.enemies[self.target].alive:
            alive = [i for i, e in enumerate(b.enemies) if e.alive]
            self.target = alive[0] if alive else 0
        ok = b.play(inst, self.target, q)
        self.run.stats["drawings"] += 1
        self.run.note_grade(q.grade)
        self.queue += b.pop_events()
        return ok

    # ================================================================ event playback
    def update(self, dt):
        super().update(dt)
        for lst in (self.fx, self.banners):
            for f in lst:
                f.update(dt)
            lst[:] = [f for f in lst if not f.done]
        for d in (self.shake, self.flash, self.lunge):
            for k in list(d):
                d[k] -= dt
                if d[k] <= 0:
                    del d[k]
        for k, s in self.shown.items():
            if not s["alive"]:
                s["fade"] = max(0.0, s["fade"] - dt * 1.5)
        if self.wait > 0:
            self.wait = max(0.0, self.wait - dt)
            if self.wait > 0:
                return
        while self.queue and self.wait <= 0:
            self.wait = self.play_event(self.queue.pop(0))
        if not self.queue and self.wait <= 0:
            self.sync()
            if self.battle.result and not self.finished:
                self.finished = True
                self.result_timer = 1.0
        if self.finished:
            self.result_timer -= dt
            if self.result_timer <= 0:
                self.finish()
                self.finished = False
                self.result_timer = 1e9
        self.end_btn.text = f"End Turn {self.battle.turn}"
        self.end_btn.enabled = not self.busy

    def sync(self):
        b = self.battle
        self.shown["player"]["hp"] = b.player.hp
        self.shown["player"]["block"] = b.player.block
        for i, e in enumerate(b.enemies):
            s = self.shown[f"e{i}"]
            s["hp"], s["block"] = e.hp, e.block
        if "snowman" in self.shown and b.snowman:
            self.shown["snowman"]["hp"] = b.snowman.hp

    def float_at(self, key, text, color, size=30, dy=0, delay=0.0):
        x, y = self.unit_center(key)
        self.fx.append(Floater(text, (x + random.randint(-18, 18), y - 30 + dy), color, size, delay=delay))

    def play_event(self, ev: Dict) -> float:
        t = ev["type"]
        key = ev.get("target")
        if t == "turn":
            if ev["who"] == "player":
                self.hand_visible = True
                self.banners.append(Banner(f"Turn {ev['turn']}", (60, 110, 120), "Your turn - draw your cards!", 1.0))
                return 0.5
            self.banners.append(Banner("Enemy Turn", settings.RED_DARK, "", 0.9))
            return 0.55
        if t == "play":
            lay = self.hand_layout()
            start = (640, HAND_Y + 60) if not lay else (640, HAND_Y + 40)
            self.fx.append(CardGhost(ev["card"], start))
            self.lunge["player"] = 0.25
            d = CARDS[ev["card"]]
            if d.kind == "attack":
                img = ASSETS.doodle(d.category, 74, 74, hints=False, width=3.4,
                                    tint=settings.ELEMENT_COLORS.get(d.element))
                tgts = ["e%d" % i for i, e in enumerate(self.battle.enemies)] if d.aoe else ["e%d" % self.target]
                for tk in tgts:
                    if self.shown.get(tk, {}).get("alive"):
                        self.fx.append(Projectile(img, self.unit_center("player"), self.unit_center(tk), 0.3,
                                                  spin=1.0 if d.id == "boomerang" else 0.0))
                return 0.32
            return 0.25
        if t == "projectile":
            d = CARDS[ev["card"]]
            img = ASSETS.doodle(d.category, 74, 74, hints=False, width=3.4, tint=settings.ELEMENT_COLORS.get(d.element))
            self.fx.append(Projectile(img, (self.unit_center(key)[0] + 260, 120), self.unit_center(key), 0.35, spin=1.5))
            self.float_at(key, ev.get("note", ""), settings.GOLD, 20, -30)
            return 0.36
        if t == "damage":
            s = self.shown.get(key)
            if s:
                s["hp"] = max(0, s["hp"] - ev["amount"])
                s["block"] = max(0, s["block"] - ev.get("blocked", 0))
            if ev["amount"] > 0:
                col = ELEMENT_FLOAT.get(ev.get("element"), (255, 90, 80))
                self.float_at(key, f"-{ev['amount']}", col, 34 if ev["amount"] >= 15 else 28)
                self.shake[key] = 0.25
                self.flash[key] = 0.12
            if ev.get("blocked"):
                self.float_at(key, f"Blocked {ev['blocked']}", (140, 210, 230), 20, 26)
            if ev.get("source"):
                self.lunge[ev["source"]] = 0.22
            return 0.2
        if t == "heal":
            s = self.shown.get(key)
            if s:
                s["hp"] += ev["amount"]
            self.float_at(key, f"+{ev['amount']} HP", (120, 230, 140), 28, 10)
            return 0.22
        if t == "block":
            s = self.shown.get(key)
            if s:
                s["block"] += ev["amount"]
            self.float_at(key, f"+{ev['amount']} Block", (130, 220, 230), 24, 10)
            if ev.get("note"):
                self.float_at(key, ev["note"], (200, 230, 230), 16, 40, delay=0.1)
            return 0.22
        if t == "block_reset":
            if key in self.shown:
                self.shown[key]["block"] = 0
            return 0.0
        if t == "status":
            col = STATUS_INFO.get(ev["status"], ("", (220, 220, 220)))[1]
            self.float_at(key, ev["msg"], col, 24, -40, delay=0.05)
            return 0.18
        if t == "reaction":
            col = REACTION_COLORS.get(ev["name"], settings.VIOLET)
            self.banners.append(Banner(ev["name"] + "!", col, ev.get("desc", ""), 1.1, y=210, size=60))
            self.float_at(key, ev["name"], col, 30, -60)
            return 0.35
        if t == "text":
            self.float_at(key, ev["msg"], NAMED_COLORS.get(ev.get("color"), (230, 230, 230)), 20, -50)
            return 0.12
        if t == "death":
            if key in self.shown:
                self.shown[key]["alive"] = False
                self.shown[key]["hp"] = 0
            self.float_at(key, "Shattered" if key == "snowman" else "Defeated", (240, 230, 210), 26, -70)
            return 0.35
        if t == "summon":
            self.shown["snowman"] = {"hp": ev["hp"], "max": ev["hp"], "block": 0, "alive": True, "fade": 1.0}
            self.float_at("snowman", "Snowman!", (230, 240, 255), 24, -40)
            return 0.3
        if t == "skip":
            self.float_at(key, ev["msg"], (200, 220, 240), 22, -50)
            self.shake[key] = 0.15
            return 0.55
        if t == "act":
            self.lunge[key] = 0.25
            if ev.get("name"):
                self.float_at(key, ev["name"], (240, 220, 200), 22, -90)
            return 0.3
        if t == "tick":
            self.float_at(key, "Burn", (255, 140, 60), 20, -70)
            return 0.15
        if t == "shuffle":
            self.fx.append(Floater("Shuffle", (70, 640), (230, 220, 200), 20))
            return 0.1
        if t == "result":
            return 0.6
        return 0.0

    def finish(self):
        from game.scenes.misc_scenes import GameOverScene, RewardScene
        b = self.battle
        self.run.hp = b.player.hp
        self.run.stats["damage"] += b.stats["damage"]
        self.run.stats["reactions"] += b.stats["reactions"]
        if b.result == "win":
            self.run.stats["battles"] += 1
            if self.kind == g.BOSS:
                self.app.reset(GameOverScene(self.app, True))
            else:
                self.app.reset(RewardScene(self.app, self.kind))
        else:
            self.app.reset(GameOverScene(self.app, False))

    # ================================================================ drawing
    def offset(self, key: str) -> Tuple[int, int]:
        dx = dy = 0
        if key in self.shake:
            dx += int(math.sin(self.shake[key] * 80) * 6)
        if key in self.lunge:
            k = math.sin(self.lunge[key] / 0.25 * math.pi)
            dx += int(k * (28 if key == "player" else -28))
        return dx, dy

    def draw(self, surf):
        surf.blit(ASSETS.bg("battle"), (0, 0))
        b = self.battle
        variant = int(self.t * 6) % 3
        bob = math.sin(self.t * 2.2) * 3
        mouse = pygame.mouse.get_pos()
        self.badge_rects = []          # (rect, unit, status key, value), for hover tooltips
        # target marker (red circle under the feet)
        if 0 <= self.target < len(b.enemies) and b.enemies[self.target].alive and self.hand_visible:
            x, y = self.unit_pos(f"e{self.target}")
            w = self.enemy_size(self.target)[0]
            rr = pygame.Rect(0, 0, int(w * 0.8), 26)
            rr.center = (x, y + 2)
            pulse = 2 + int(1.5 * math.sin(self.t * 6))
            pygame.draw.ellipse(surf, (210, 50, 50), rr, pulse)
        # hero
        dx, dy = self.offset("player")
        img = ASSETS.character(self.run.character, variant)
        surf.blit(img, (PLAYER_X - 100 + dx, FEET_Y - 272 + dy + bob))
        if "player" in self.flash:
            fl = ASSETS.custom(("flash", self.run.character, variant), lambda: _tint(img, (255, 80, 60)))
            surf.blit(fl, (PLAYER_X - 100 + dx, FEET_Y - 272 + dy + bob))
        sp = self.shown["player"]
        hp_bar(surf, (PLAYER_X, FEET_Y + 14), 170, sp["hp"], b.player.max_hp, sp["block"])
        if b.cloud_active:
            cloud = ASSETS.doodle("cloud", 70, 50, hints=False, width=2.6, tint=(120, 170, 220))
            surf.blit(cloud, (PLAYER_X - 110, FEET_Y - 300 + bob))
        if b.block_carry:
            draw_text(surf, f"Keeps {b.block_carry} Block next turn", (PLAYER_X, FEET_Y + 44), 15, (150, 220, 220), "center",
                      outline=2)
        # snowman
        sm = self.shown.get("snowman")
        if sm and sm["fade"] > 0:
            dx, dy = self.offset("snowman")
            simg = ASSETS.monster("snowman", (236, 244, 252), 110, 130, variant)
            if sm["fade"] < 1:
                simg = simg.copy()
                simg.set_alpha(int(255 * sm["fade"]))
            surf.blit(simg, (SNOWMAN_X - 55 + dx, FEET_Y - 126 + dy))
            if sm["alive"]:
                hp_bar(surf, (SNOWMAN_X, FEET_Y + 14), 90, sm["hp"], sm["max"], color=(120, 170, 220))
        # enemies
        for i, e in enumerate(b.enemies):
            key = f"e{i}"
            s = self.shown[key]
            if s["fade"] <= 0:
                continue
            x, y = self.unit_pos(key)
            w, h = self.enemy_size(i)
            dx, dy = self.offset(key)
            frozen = e.st.freeze
            color = (150, 200, 230) if frozen else e.d.color
            eimg = ASSETS.monster(e.d.category, color, w, h, variant, flip=True)
            ebob = math.sin(self.t * 2.0 + i) * 3
            if s["fade"] < 1:
                eimg = eimg.copy()
                eimg.set_alpha(int(255 * s["fade"]))
            surf.blit(eimg, (x - w // 2 + dx, y - h + dy + ebob))
            if key in self.flash:
                fl = ASSETS.custom(("flash", e.d.category, w, variant, frozen),
                                   lambda im=eimg: _tint(im, (255, 255, 255)))
                surf.blit(fl, (x - w // 2 + dx, y - h + dy + ebob))
            if not s["alive"]:
                continue
            bw = 150 if e.d.scale < 1.4 else 220
            hp_bar(surf, (x, y + 14), bw, s["hp"], e.max_hp, s["block"], e.armor)
            if i == self.target and self.hand_visible:
                surf.blit(ASSETS.icon("target", 28), (x - 14, y - h - 92 + ebob + math.sin(self.t * 5) * 3))
            self.draw_statuses(surf, e, (x - bw // 2, y + 38))
            self.draw_intent(surf, e, (x, y - h - 6 + ebob))
        # effects
        for f in self.fx:
            f.draw(surf)
        self.draw_bottom(surf)
        self.draw_hand(surf)
        for bn in self.banners:
            bn.draw(surf)
        self.topbar.draw(surf, f"Turn {b.turn}", hp=max(0, round(self.shown["player"]["hp"])))
        self.draw_tooltips(surf, mouse)
        self.topbar.draw_tooltips(surf)

    def draw_statuses(self, surf, e, pos):
        x, y = pos
        mouse = pygame.mouse.get_pos()
        for k, v in e.st.badges():
            r = pygame.Rect(x - 2, y - 2, 30, 30)
            self.badge_rects.append((r, e, k, v))
            if r.collidepoint(mouse):
                pygame.draw.circle(surf, (255, 240, 190), (x + 13, y + 13), 16, 2)
            surf.blit(ASSETS.status(k, 26), (x, y))
            if v:
                draw_text(surf, str(v), (x + 23, y + 22), 14, (255, 255, 255), "center", title=True, outline=2)
            x += 30

    def draw_intent(self, surf, e, pos):
        it = e.intent
        icon = {"attack": "intent_attack", "attack_block": "intent_attack", "block": "intent_block",
                "buff": "intent_buff"}[it.kind]
        x, y = pos
        bob = math.sin(self.t * 3) * 2
        will_skip = e.st.freeze or e.st.stun
        if will_skip:
            icon = "intent_skip"
        img = ASSETS.icon(icon, 40)
        surf.blit(img, (x - 34, y - 40 + bob))
        txt = "Skip" if will_skip else e.intent_preview()
        col = (255, 120, 100) if it.kind.startswith("attack") and not will_skip else (220, 240, 245)
        draw_text(surf, txt, (x + 8, y - 20 + bob), 26, col, "midleft", title=True, outline=2)
        if e.st.paralyze and not will_skip:
            draw_text(surf, "50% fail", (x + 8, y - 44 + bob), 14, (200, 170, 255), "midleft", outline=2)

    def draw_bottom(self, surf):
        b = self.battle
        orb = ASSETS.ap_orb(b.ap, b.max_ap, 104)
        surf.blit(orb, (30, 532))
        surf.blit(ASSETS.icon("draw_pile", 50), (12, 654))
        draw_text(surf, str(len(b.draw_pile)), (52, 698), 20, (255, 255, 255), "center", title=True, outline=2)
        surf.blit(ASSETS.icon("discard_pile", 50), (1216, 654))
        draw_text(surf, str(len(b.discard)), (1256, 698), 20, (255, 255, 255), "center", title=True, outline=2)
        self.draw_buttons(surf)
        if self.hand_visible and not self.busy:
            hint = "Click a card to draw it  ·  Click a monster to target  ·  Hover icons for details  ·  D: free draw  ·  E: end turn"
            draw_text(surf, hint, (640, settings.TOPBAR_H + 18), 16, (206, 214, 210), "center", outline=2,
                      ocolor=(12, 16, 20))

    def draw_hand(self, surf):
        if not self.hand_visible:
            return
        b = self.battle
        lay = self.hand_layout()
        for i, (inst, (r, ang)) in enumerate(zip(b.hand, lay)):
            if i == self.hover_card:
                continue
            ok, why = b.can_play(inst)
            img = ASSETS.custom(("handcard", inst.card_id, round(ang, 1), ok, why),
                                lambda c=inst.card_id, a=ang, ok=ok, why=why: _hand_card(c, a, ok, why))
            surf.blit(img, img.get_rect(center=r.center))
            draw_text(surf, str(i + 1), (r.centerx, r.y - 18), 22, (230, 222, 200), "center", title=True, outline=2)
        if self.hover_card is not None and self.hover_card < len(b.hand):
            inst = b.hand[self.hover_card]
            r = self.big_rect(self.hover_card)
            ok, why = b.can_play(inst)
            big = ASSETS.custom(("bigcard", inst.card_id, ok, why), lambda: _hand_card(inst.card_id, 0, ok, why, CARD_BIG))
            surf.blit(big, big.get_rect(center=r.center))
            d = inst.d
            tips = "\n".join(f"{k + 1}. {t}" for k, t in enumerate(d.tips))
            tooltip(surf, f"How to draw: {d.draw_word}", tips + "\nClick to start drawing", (r.right + 8, r.y + 10), 230,
                    title_color=(40, 90, 100))

    def draw_tooltips(self, surf, mouse):
        if self.hover_card is not None:
            return
        b = self.battle
        for r, unit, k, v in getattr(self, "badge_rects", []):
            if r.collidepoint(mouse):
                name, color, desc = STATUS_INFO[k]
                tooltip(surf, name, desc + "\n" + _status_detail(unit, k, v), (r.x - 40, r.y - 8), 250,
                        title_color=_darker(color), above=True)
                return
        for i, e in enumerate(b.enemies):
            if e.alive and self.enemy_rect(i).collidepoint(mouse):
                it = e.intent
                kinds = {"attack": f"attack {e.intent_preview()}", "block": f"gain {it.value} Block",
                         "buff": f"Strength +{it.value}", "attack_block": f"attack {e.intent_preview()}, gain {it.extra} Block"}
                lines = [f"Intent: {it.name} - {kinds[it.kind]}", f"Armor {e.armor} (each hit -{e.armor}, min 1)" if e.armor else "No armor"]
                lines.append(e.d.desc)
                for k, v in e.st.badges():
                    lines.append(f"[{STATUS_INFO[k][0]}] {STATUS_INFO[k][2]}")
                tooltip(surf, e.d.name, "\n".join(lines), (mouse[0] - 300, mouse[1] + 20), 290)
                return
        if pygame.Rect(PLAYER_X - 80, FEET_Y - 270, 160, 290).collidepoint(mouse):
            c = self.run.cdef
            tooltip(surf, c.name, c.blurb, (mouse[0] + 20, mouse[1]), 280)
        elif pygame.Rect(30, 532, 104, 104).collidepoint(mouse):
            tooltip(surf, "Action Points", f"{balance.AP_PER_TURN} per turn. Each card's cost is shown on the card.", (mouse[0] + 20, mouse[1] - 100))
        elif pygame.Rect(12, 654, 50, 60).collidepoint(mouse):
            tooltip(surf, "Draw Pile", _pile_text(b.draw_pile), (mouse[0] + 20, mouse[1] - 160))
        elif pygame.Rect(1216, 654, 50, 60).collidepoint(mouse):
            tooltip(surf, "Discard Pile", _pile_text(b.discard), (mouse[0] - 260, mouse[1] - 160))


def _darker(c, k=0.7):
    return tuple(int(x * k) for x in c)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _status_detail(unit, key: str, v: int) -> str:
    """Second line of a status icon tooltip: current stacks / turns left."""
    st = unit.st
    if key in ("wet", "chill"):
        return f"Now: {_plural(v, 'turn')} left."
    if key == "burn":
        left = ", ".join(str(t) for t in sorted(st.burn, reverse=True))
        return f"Now: {_plural(v, 'stack')}, {st.burn_damage()} damage next tick (turns left per stack: {left})."
    if key == "strength":
        return f"Now: +{v} damage per hit."
    if key in ("stun_immune", "freeze_immune"):
        return f"Now: {_plural(v, 'turn')} left."
    return "Now: triggers on its next action."


def _pile_text(pile) -> str:
    counts: Dict[str, int] = {}
    for inst in pile:
        counts[inst.d.name] = counts.get(inst.d.name, 0) + 1
    return "  ".join(f"{k} x{v}" for k, v in counts.items()) or "(empty)"


def _tint(img: pygame.Surface, color) -> pygame.Surface:
    s = img.copy()
    s.fill(color + (0,), special_flags=pygame.BLEND_RGBA_MAX)
    s.fill((255, 255, 255, 140), special_flags=pygame.BLEND_RGBA_MULT)
    return s


def _hand_card(card_id: str, ang: float, ok: bool, why: str, w: int = CARD_W) -> pygame.Surface:
    base = ASSETS.card(card_id, w).copy()
    if not ok:
        base.fill((120, 118, 128, 255), special_flags=pygame.BLEND_RGBA_MULT)
        draw_text(base, why, (base.get_width() // 2, base.get_height() // 2 - 10), 18 if w < 150 else 22,
                  (255, 230, 220), "center", title=True, outline=2)
    if ang:
        base = pygame.transform.rotozoom(base, ang, 1.0)
    return base
