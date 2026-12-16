"""Drawing pad (click a card / press D for free drawing / draw a relic after battle) + grading popup (three quality ratings and bonuses).

Playing a card:  predict among deck categories plus scribble -> match the selected card or redraw
                 (free draw has no selection)
                 -> Likeness / Fluency / Composition ratings -> popup -> cast / redraw / cancel
Relic:           draw -> match the relic's category -> three ratings -> claimed at RELIC_GRADES (one try only)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional

import pygame

from config import settings
from game.combat.battle import CardInst
from game.data.cards import CARDS, CardDef
from game.data.relics import RELIC_GRADES, RELICS, RelicDef
from game.data.statuses import STATUS_INFO
from game.drawing.quality import Quality, evaluate
from game.drawing.reference import get_reference
from game.recognition import ALL_CATEGORIES, SCRIBBLE, Drawing, RecognitionResult, get_recognizer
from game.render.assets import ASSETS
from game.render.doodle import HINT_COLORS, fit_strokes, partial
from game.render.fonts import draw_text, wrap
from game.render.sketch import Canvas
from game.scenes.base import Scene
from game.ui.widgets import Button, dim, ink_polyline

CANVAS = pygame.Rect(424, 92, 432, 432)
LEFT = pygame.Rect(36, 80, 360, 600)
RIGHT = pygame.Rect(884, 80, 360, 600)
INK = (36, 28, 34)


# ================================================================ recognition result
@dataclass
class Verdict:
    status: str                    # ok / fail / not_in_hand / cant_play / empty
    message: str
    card_id: Optional[str]
    similarity: float
    result: Optional[RecognitionResult]
    quality: Optional[Quality]
    drawing: Drawing
    chosen: Optional[CardInst]
    relic: Optional[str] = None    # relic mode: relic id (status = relic_ok / relic_fail)


def _valid_scores(result: RecognitionResult, similarity: float) -> bool:
    return 0 <= similarity <= 1 and all(0 <= p <= 1 for _, p in result.ranking)


def judge(scene, drawing: Drawing, chosen: Optional[CardInst]) -> Verdict:
    if drawing.is_empty:
        return Verdict("empty", "Draw something on the paper first!", None, 0, None, None, drawing, chosen)
    res = get_recognizer().predict(drawing, scene.candidates())
    cat = res.top
    if cat == SCRIBBLE:
        return Verdict("fail", "Looks like a scribble. Try drawing the card again. No AP spent.",
                       None, 0, res, None, drawing, chosen)
    card_id = scene.card_for_category(cat) if cat else None
    if card_id is None:
        return Verdict("fail", "No matching card. Try again. No AP spent.", None, 0, res, None, drawing, chosen)
    sim = res.similarity_of(cat)
    if not _valid_scores(res, sim):
        return Verdict("fail", "Invalid recognition score. Redraw for free.", None, 0, None, None, drawing, chosen)
    d = CARDS[card_id]
    if chosen is not None and chosen.card_id != card_id:
        return Verdict("fail", f"Selected {chosen.d.name}, recognized {d.name}. No AP spent.",
                       None, 0, res, None, drawing, chosen)
    q = evaluate(drawing, sim, d, get_reference(cat)["median_strokes"], scene.app.run.relics)
    b = scene.battle
    if sim < settings.FAIL_SIMILARITY:
        return Verdict("fail", "Can't tell what that is... try again? (no AP spent)", card_id, sim, res, q, drawing, chosen)
    inst = chosen or b.find_in_hand(card_id) or b.find_in_hand(card_id, playable_only=False)
    if inst is None or inst not in b.hand:
        return Verdict("not_in_hand", f"Looks like {d.name}, but it's not in your hand", card_id, sim, res, q, drawing, chosen)
    ok, why = b.can_play(inst)
    if not ok:
        return Verdict("cant_play", f"Can't play {d.name} right now: {why}", card_id, sim, res, q, drawing, chosen)
    return Verdict("ok", "", card_id, sim, res, q, drawing, chosen)


def effect_preview(d: CardDef, q: Quality) -> str:
    parts = []
    if d.hits:
        per = [max(0, round(h * q.multiplier)) + q.flat_bonus for h in d.hits]
        s = f"{len(per)} x {per[0]} damage" if len(per) > 1 else f"{per[0]} damage"
        parts.append(("ALL enemies: " if d.aoe else "") + s + (" (ignores Armor & Block)" if d.pierce else ""))
    for h in d.delayed:
        parts.append(f"+{max(0, round(h * q.multiplier)) + q.flat_bonus} next turn")
    if d.block:
        parts.append(f"{round(d.block * q.multiplier) + q.flat_bonus} Block")
    if d.summon_hp:
        parts.append(f"Snowman {round(d.summon_hp * q.multiplier) + q.flat_bonus} HP")
    if d.heal:
        parts.append(f"Heal {round(d.heal * q.multiplier) + q.flat_bonus} HP")
    if d.gain_ap:
        parts.append(f"+{d.gain_ap} AP")
    if d.cleanse:
        parts.append("remove debuffs")
    if d.exhaust:
        parts.append("exhaust")
    if d.draw:
        parts.append(f"draw up to {d.draw}")
    for k, p in d.chances.items():
        if p < 1:
            parts.append(f"{STATUS_INFO[k][0]} {int(min(1, p + q.chance_bonus) * 100)}%")
    if q.extra_block:
        parts.append(f"Extra Block +{q.extra_block}")
    return ", ".join(parts)


# ================================================================ drawing pad
class DrawingPad(Scene):
    overlay = True

    def __init__(self, app, battle_scene, inst: Optional[CardInst]):
        super().__init__(app)
        self.bs = battle_scene
        self.inst = inst
        self.strokes: List[List] = []
        self.cur = None
        self.t0 = pygame.time.get_ticks()
        self.ink = pygame.Surface((CANVAS.w * 2, CANVAS.h * 2), pygame.SRCALPHA)
        self.ink_small = None
        self.ghost = False
        self.msg = ""
        self.msg_t = 0.0
        self.demo_t = 0.0
        self.category = inst.d.category if inst else None
        self.tips = inst.d.tips if inst else ()
        self.demo = fit_strokes(get_reference(self.category)["drawing"], 300, 180, 0.1) if self.category else None
        y = CANVAS.bottom + 22
        self.buttons = [
            Button((CANVAS.x, y, 96, 46), "Undo Z", self.undo, "paper", 18, pygame.K_z),
            Button((CANVAS.x + 106, y, 96, 46), "Clear C", self.clear, "paper", 18, pygame.K_c),
            Button((CANVAS.x + 212, y, 86, 46), "Cancel", self.cancel, "dark", 18, pygame.K_ESCAPE),
            Button((CANVAS.right - 124, y, 124, 46), "Done", self.finish, "gold", 22, pygame.K_RETURN),
        ]
        if self.category:
            self.buttons.append(Button((LEFT.x + 196, LEFT.y + 220, 150, 38), "Trace Mode G", self.toggle_ghost,
                                       "teal", 16, pygame.K_g))

    # ---------------------------------------------------------- actions
    def toggle_ghost(self):
        self.ghost = not self.ghost

    def undo(self):
        self.cur = None
        if self.strokes:
            self.strokes.pop()
            self.redraw()

    def clear(self):
        self.cur = None
        self.strokes = []
        self.t0 = pygame.time.get_ticks()
        self.redraw()

    def cancel(self):
        self.app.pop(self)

    def redraw(self):
        self.ink.fill((0, 0, 0, 0))
        for s in self.strokes:
            ink_polyline(self.ink, INK, [(x * 2, y * 2) for x, y, _ in s], 11)
        self.ink_small = None

    def drawing(self) -> Drawing:
        return Drawing([list(s) for s in self.strokes], (CANVAS.w, CANVAS.h))

    def judge(self) -> "Verdict":
        return judge(self.bs, self.drawing(), self.inst)

    def title(self) -> str:
        return f"Draw: {self.inst.d.draw_word}" if self.inst else "Free draw: draw any card in your hand"

    def finish(self):
        if self.cur:
            return
        v = self.judge()
        if v.status == "empty":
            self.msg, self.msg_t = v.message, 2.0
            return
        self.app.push(QualityPopup(self.app, self, v))

    def handle(self, ev) -> bool:
        if self.cur is not None and (ev.type == pygame.WINDOWFOCUSLOST or
                                     (ev.type == pygame.MOUSEMOTION and not ev.buttons[0])):
            # The release may have happened outside the window. Keep only visible strokes.
            if len(self.cur) == 1:
                self.strokes.pop()
            self.cur = None
            return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
            self.finish()
            return True
        if super().handle(ev):
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and CANVAS.collidepoint(ev.pos):
            t = pygame.time.get_ticks() - self.t0
            if not self.strokes:
                self.t0 = pygame.time.get_ticks()
                t = 0
            self.cur = [(ev.pos[0] - CANVAS.x, ev.pos[1] - CANVAS.y, float(t))]
            self.strokes.append(self.cur)
            return True
        if ev.type == pygame.MOUSEMOTION and self.cur is not None:
            x = min(max(ev.pos[0], CANVAS.x), CANVAS.right) - CANVAS.x
            y = min(max(ev.pos[1], CANVAS.y), CANVAS.bottom) - CANVAS.y
            lx, ly, _ = self.cur[-1]
            if math.hypot(x - lx, y - ly) >= 2:
                self.cur.append((x, y, float(pygame.time.get_ticks() - self.t0)))
                ink_polyline(self.ink, INK, [(lx * 2, ly * 2), (x * 2, y * 2)], 11)
                self.ink_small = None
            return True
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.cur is not None:
            if len(self.cur) == 1:                     # a single click also counts as a point
                x, y, t = self.cur[0]
                self.cur.append((x + 1, y + 1, t + 1))
                ink_polyline(self.ink, INK, [(x * 2, y * 2)], 11)
                self.ink_small = None
            self.cur = None
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self.finish()
            return True
        return True                                   # swallow all input so the battle underneath doesn't react

    def update(self, dt):
        super().update(dt)
        self.demo_t += dt
        self.msg_t = max(0, self.msg_t - dt)

    # ---------------------------------------------------------- drawing
    def draw(self, surf):
        dim(surf, 170)
        surf.blit(ASSETS.paper(CANVAS.w + 36, CANVAS.h + 36, (244, 238, 224), seed=31, torn=8, burn=0.25),
                  (CANVAS.x - 18, CANVAS.y - 18))
        draw_text(surf, self.title(), (CANVAS.centerx, CANVAS.y - 40), 28, (240, 230, 210), "center", title=True, outline=2)
        # crosshair guides
        for k in (1, 2):
            x = CANVAS.x + CANVAS.w * k // 3
            y = CANVAS.y + CANVAS.h * k // 3
            pygame.draw.line(surf, (226, 216, 196), (x, CANVAS.y + 8), (x, CANVAS.bottom - 8), 1)
            pygame.draw.line(surf, (226, 216, 196), (CANVAS.x + 8, y), (CANVAS.right - 8, y), 1)
        if self.ghost and self.category:
            g = ASSETS.custom(("ghost", self.category), lambda: _ghost(self.category))
            surf.blit(g, CANVAS.topleft)
        if self.ink_small is None:
            self.ink_small = pygame.transform.smoothscale(self.ink, CANVAS.size)
        surf.blit(self.ink_small, CANVAS.topleft)
        # timer / stroke count
        n = sum(1 for s in self.strokes if len(s) > 1)
        secs = (pygame.time.get_ticks() - self.t0) / 1000 if self.strokes else 0
        draw_text(surf, f"{n} stroke{'s' if n != 1 else ''} · {secs:.1f}s", (CANVAS.right - 10, CANVAS.bottom - 10), 16, (150, 136, 120),
                  "bottomright")
        if self.msg_t > 0:
            draw_text(surf, self.msg, (CANVAS.centerx, CANVAS.centery), 24, settings.RED, "center", title=True,
                      outline=2, ocolor=(255, 250, 240))
        self.draw_left(surf)
        self.draw_right(surf)
        self.draw_buttons(surf)
        draw_text(surf, "Enter / Space / Right-click = Done", (CANVAS.centerx, CANVAS.bottom + 86), 15, (190, 186, 176), "center")

    def draw_left(self, surf):
        r = LEFT
        if self.category:
            self.draw_target(surf, r)
            draw_text(surf, "How to Draw", (r.x + 196, r.y + 10), 24, (240, 230, 210), "topleft", title=True)
            for i, t in enumerate(self.tips):
                c = HINT_COLORS[i % len(HINT_COLORS)]
                pygame.draw.circle(surf, c, (r.x + 208, r.y + 60 + i * 50), 10)
                draw_text(surf, str(i + 1), (r.x + 208, r.y + 61 + i * 50), 15, (255, 255, 255), "center", title=True)
                draw_text(surf, wrap(t, 15, r.w - 224), (r.x + 224, r.y + 50 + i * 50), 15, (230, 224, 210))
            # drawing demo animation
            box = pygame.Rect(r.x, r.y + 280, 346, 230)
            surf.blit(ASSETS.paper(box.w, box.h, (244, 238, 224), seed=41, torn=5, burn=0.25), box.topleft)
            draw_text(surf, "Stroke Order", (box.x + 14, box.y + 10), 18, settings.RED_DARK, title=True)
            prog = (self.demo_t % 4.0) / 3.0
            strokes, tip = partial(self.demo, min(1.0, prog))
            ox, oy = box.x + 23, box.y + 36
            for i, s in enumerate(self.demo):
                ink_polyline(surf, (222, 212, 196), [(x + ox, y + oy) for x, y in s], 3)
            for i, s in enumerate(strokes):
                c = HINT_COLORS[i % len(HINT_COLORS)]
                ink_polyline(surf, c, [(x + ox, y + oy) for x, y in s], 5)
                x0, y0 = s[0]
                pygame.draw.circle(surf, c, (int(x0 + ox), int(y0 + oy)), 9)
                draw_text(surf, str(i + 1), (x0 + ox, y0 + oy + 1), 13, (255, 255, 255), "center", title=True)
            if tip:
                pygame.draw.circle(surf, settings.RED, (int(tip[0] + ox), int(tip[1] + oy)), 6)
            draw_text(surf, f"Most people use {len(self.demo)} stroke{'s' if len(self.demo) > 1 else ''}", (box.right - 12, box.bottom - 12), 14,
                      settings.INK_SOFT, "bottomright")
        else:
            draw_text(surf, "Free Draw", (r.x + 10, r.y + 10), 30, (240, 230, 210), "topleft", title=True)
            draw_text(surf, "Draw any card in your hand.\nCheck the result, then cast or redraw.\n\nThe better the drawing, the bigger the bonus:\n"
                            "· Likeness -> value multiplier\n· Fluency -> proc chance / extra value\n· Composition -> extra Block",
                      (r.x + 10, r.y + 60), 17, (226, 220, 206))

    def draw_target(self, surf, r):
        surf.blit(ASSETS.card(self.inst.d.id, 180), (r.x, r.y))

    def draw_right(self, surf):
        r = RIGHT
        heading = "Match the highlighted card" if self.inst else "Your hand"
        draw_text(surf, heading, (r.x, r.y + 10), 20, (240, 230, 210), "topleft", title=True)
        b = self.bs.battle
        step = min(74, (r.h - 86) // max(1, len(b.hand)))
        for i, inst in enumerate(b.hand):
            y = r.y + 50 + i * step
            ok, why = b.can_play(inst)
            sel = self.inst is inst
            box = pygame.Rect(r.x, y, 330, step - 5)
            pygame.draw.rect(surf, (54, 66, 72) if not sel else (96, 84, 50), box, border_radius=10)
            pygame.draw.rect(surf, settings.GOLD if sel else (90, 104, 110), box, 2, border_radius=10)
            if step < 70:
                size = box.h - 6
                surf.blit(ASSETS.doodle(inst.d.category, size, size, hints=False, width=2.4), (box.x + 5, y + 3))
                draw_text(surf, f"{i + 1}. {inst.d.name}", (box.x + size + 12, box.centery), 17,
                          (245, 236, 216), "midleft", title=True)
                draw_text(surf, f"{inst.d.cost} AP" if ok else why, (box.right - 10, box.centery), 15,
                          settings.GOLD if ok else (230, 150, 140), "midright")
                continue
            surf.blit(ASSETS.doodle(inst.d.category, 56, 56, hints=False, width=2.4), (r.x + 6, y + 5))
            draw_text(surf, f"{i + 1}. {inst.d.name}", (r.x + 72, y + 8), 20, (245, 236, 216), title=True)
            draw_text(surf, f"Draw: {inst.d.draw_word}", (r.x + 72, y + 38), 14, (190, 200, 196))
            draw_text(surf, "Playable" if ok else why, (box.right - 10, y + 12), 14,
                      (150, 220, 160) if ok else (230, 150, 140), "topright")
            draw_text(surf, f"Cost {inst.d.cost}", (box.right - 10, y + 40), 14, settings.GOLD, "topright")
        draw_text(surf, f"AP {b.ap}/{b.max_ap}", (r.x, r.y + 60 + len(b.hand) * step), 20, settings.GOLD, title=True)


def judge_relic(run, drawing: Drawing, relic: RelicDef) -> Verdict:
    if drawing.is_empty:
        return Verdict("empty", "Draw something on the paper first!", None, 0, None, None, drawing, None, relic.id)
    res = get_recognizer().predict(drawing, ALL_CATEGORIES)
    sim = 0.0 if res.top == SCRIBBLE else res.similarity_of(relic.category)
    if not _valid_scores(res, sim):
        return Verdict("relic_fail", "Invalid recognition score. The relic fades away.",
                       None, 0, res, None, drawing, None, relic.id)
    q = evaluate(drawing, sim, None, get_reference(relic.category)["median_strokes"], run.relics)
    if res.top == SCRIBBLE:
        return Verdict("relic_fail", f"Looks like a scribble. The {relic.name} fades away...",
                       None, sim, res, q, drawing, None, relic.id)
    if res.top != relic.category:
        return Verdict("relic_fail", f"Drawing did not match the {relic.name}. It fades away...",
                       None, sim, res, q, drawing, None, relic.id)
    if q.grade in RELIC_GRADES:
        return Verdict("relic_ok", f"Grade {q.grade}: the {relic.name} is yours!", None, sim, res, q, drawing, None, relic.id)
    return Verdict("relic_fail", f"Grade {q.grade}: you need A or better. The {relic.name} fades away...",
                   None, sim, res, q, drawing, None, relic.id)


class RelicPad(DrawingPad):
    """Draw a relic after battle: one try only, claimed at RELIC_GRADES. on_done(claimed: bool) is called after the popup closes."""

    def __init__(self, app, relic_id: str, on_done):
        super().__init__(app, None, None)
        self.relic = RELICS[relic_id]
        self.on_done = on_done
        self.category = self.relic.category
        self.tips = self.relic.tips
        self.demo = fit_strokes(get_reference(self.category)["drawing"], 300, 180, 0.1)
        self.buttons.append(Button((LEFT.x + 196, LEFT.y + 220, 150, 38), "Trace Mode G", self.toggle_ghost,
                                   "teal", 16, pygame.K_g))

    def judge(self) -> Verdict:
        return judge_relic(self.app.run, self.drawing(), self.relic)

    def title(self) -> str:
        return f"Draw the relic: {self.relic.category}"

    def draw_target(self, surf, r):
        from game.ui.hud import relic_badge
        surf.blit(ASSETS.paper(180, 252, (246, 238, 218), seed=71, torn=5, burn=0.3), (r.x, r.y))
        surf.blit(relic_badge(self.relic.id, 150), (r.x + 15, r.y + 16))
        draw_text(surf, self.relic.name, (r.x + 90, r.y + 178), 26, settings.GOLD_DARK, "center", title=True)
        draw_text(surf, "Relic", (r.x + 90, r.y + 206), 16, settings.INK_SOFT, "center")

    def draw_right(self, surf):
        r = RIGHT
        draw_text(surf, "Relic", (r.x, r.y + 10), 30, settings.GOLD, "topleft", title=True)
        draw_text(surf, self.relic.name, (r.x, r.y + 52), 26, (245, 236, 216), "topleft", title=True)
        draw_text(surf, wrap(self.relic.desc, 18, 330), (r.x, r.y + 92), 18, (226, 220, 206))
        draw_text(surf, "To claim it:\n· Match this relic and earn grade A or S\n· You only get ONE try\n"
                        "· Grade = 60% Likeness + 20% Fluency\n   + 20% Composition",
                  (r.x, r.y + 180), 17, (200, 210, 206))


def _ghost(category: str) -> pygame.Surface:
    s = ASSETS.doodle(category, CANVAS.w, CANVAS.h, hints=True, width=4.0).copy()
    s.set_alpha(70)
    return s


# ================================================================ grading popup
class QualityPopup(Scene):
    overlay = True
    W, H = 760, 540

    def __init__(self, app, pad: DrawingPad, v: Verdict):
        super().__init__(app)
        self.pad, self.v = pad, v
        height = 406 if not v.quality and not v.relic else self.H
        self.rect = pygame.Rect((settings.WIDTH - self.W) // 2, (settings.HEIGHT - height) // 2 + 10, self.W, height)
        x, y = self.rect.x, self.rect.bottom - 70
        ok = v.status == "ok"
        self.thumb = _thumb(v.drawing)
        if v.relic:                                    # relic: one try, no redraw
            got = v.status == "relic_ok"
            self.buttons = [Button((x + self.W - 210, y, 170, 52), "Claim!" if got else "Close", self.finish_relic,
                                   "gold" if got else "paper", 24, pygame.K_RETURN)]
            return
        self.buttons = [
            Button((x + self.W - 210, y, 170, 52), "Cast!" if ok else "Redraw", self.confirm if ok else self.retry,
                   "gold" if ok else "teal", 24, pygame.K_RETURN),
            Button((x + self.W - 330, y, 106, 52), "Redraw R" if ok else "Cancel", self.retry if ok else self.cancel,
                   "paper", 18, pygame.K_r if ok else pygame.K_ESCAPE),
        ]
        if ok:
            self.buttons.append(Button((x + self.W - 430, y, 86, 52), "Cancel", self.cancel, "dark", 18, pygame.K_ESCAPE))

    def finish_relic(self):
        got = self.v.status == "relic_ok"
        if got:
            self.app.run.add_relic(self.v.relic)
        if self.v.quality is not None:
            self.app.run.note_grade(self.v.quality.grade)
        self.app.pop(self)
        self.app.pop(self.pad)
        self.pad.on_done(got)

    def confirm(self):
        if self.v.status != "ok":
            return
        self.app.pop(self)
        self.app.pop(self.pad)
        self.pad.bs.cast(self.v.card_id, self.v.quality, self.v.chosen)

    def retry(self):
        self.app.pop(self)
        self.pad.clear()

    def cancel(self):
        self.app.pop(self)
        self.app.pop(self.pad)

    def handle(self, ev) -> bool:
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_r and not self.v.relic and self.v.status != "ok":
            self.retry()
            return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
            if self.v.relic:
                self.finish_relic()
            else:
                (self.confirm if self.v.status == "ok" else self.retry)()
            return True
        super().handle(ev)
        return True

    def draw(self, surf):
        dim(surf, 120)
        r = self.rect
        v = self.v
        surf.blit(ASSETS.paper(r.w, r.h, settings.PAPER, seed=51, torn=9, burn=0.4), r.topleft)
        draw_text(surf, "Verdict", (r.x + 36, r.y + 26), 36, settings.RED_DARK, title=True)
        d = CARDS[v.card_id] if v.card_id else None
        rel = RELICS[v.relic] if v.relic else None
        name, cat = (d.name, d.category) if d else (rel.name, rel.category) if rel else (None, None)
        # On a mismatch show the selected card's reference, not the other card's effects.
        target = v.chosen.d if v.chosen and not d and v.result and v.result.top != SCRIBBLE else None
        if target:
            cat = target.category
        # two images: your drawing vs the reference
        ty = r.y + 82
        surf.blit(ASSETS.paper(170, 170, (248, 244, 232), seed=61, torn=3, burn=0.2), (r.x + 36, ty))
        surf.blit(self.thumb, (r.x + 41, ty + 5))
        draw_text(surf, "Your drawing", (r.x + 121, ty + 178), 16, settings.INK_SOFT, "midtop")
        if cat:
            surf.blit(ASSETS.paper(170, 170, (248, 244, 232), seed=62, torn=3, burn=0.2), (r.x + 236, ty))
            surf.blit(ASSETS.doodle(cat, 160, 160, hints=False, width=3.0), (r.x + 241, ty + 5))
            draw_text(surf, "How most people draw it", (r.x + 321, ty + 178), 16, settings.INK_SOFT, "midtop")
            draw_text(surf, "vs", (r.x + 221, ty + 84), 22, settings.INK_SOFT, "center", title=True)
        # model's verdict
        rx = r.x + 436
        if target:
            draw_text(surf, "Selected card", (rx, ty), 18, settings.INK_SOFT)
            draw_text(surf, target.name, (rx, ty + 26), 40, settings.INK, title=True)
            draw_text(surf, f"Draw: {target.draw_word}", (rx, ty + 86), 22, settings.TEAL_DARK, title=True)
        elif cat:
            draw_text(surf, "Relic" if rel else "The model sees", (rx, ty), 18, settings.INK_SOFT)
            nr = draw_text(surf, f"{name}", (rx, ty + 26), 44, settings.INK, title=True)
            if cat.casefold() != name.casefold():
                draw_text(surf, cat, (nr.right + 10, ty + 48), 18, settings.INK_SOFT)
            draw_text(surf, f"Similarity {int(v.similarity * 100)}%", (rx, ty + 86), 22, settings.TEAL_DARK, title=True)
            if rel:
                txt = f"Needs a match and A or S  ·  Guess: {_name(v.result.top) if v.result.top else 'Unknown'}"
            else:
                txt = "  ".join(f"{_name(c)} {int(p * 100)}%" for c, p in v.result.ranking[:4])
            draw_text(surf, wrap(txt, 14, r.right - rx - 18), (rx, ty + 120), 14, settings.INK_SOFT)
        elif v.result and v.result.top == SCRIBBLE:
            draw_text(surf, "The model sees", (r.x + 250, ty + 36), 18, settings.INK_SOFT)
            draw_text(surf, "Scribble", (r.x + 250, ty + 62), 44, settings.INK, title=True)
        # three quality ratings
        if v.quality and v.status not in ("fail",):
            for i, dim_ in enumerate(v.quality.dims):
                y = r.y + 296 + i * 44
                draw_text(surf, dim_.name, (r.x + 40, y + 2), 21, settings.INK, title=True)
                bx = r.x + 186
                pygame.draw.rect(surf, (214, 202, 180), (bx, y + 8, 160, 16), border_radius=8)
                k = dim_.score * min(1.0, max(0.0, (self.t - i * 0.15) / 0.4))
                col = [(196, 60, 48), (222, 150, 50), (120, 136, 120), (140, 140, 140)][min(dim_.tier, 3)]
                pygame.draw.rect(surf, col, (bx, y + 8, int(160 * k), 16), border_radius=8)
                pygame.draw.rect(surf, settings.INK, (bx, y + 8, 160, 16), 2, border_radius=8)
                if self.t > 0.3 + i * 0.15:
                    stamp = ASSETS.custom(("stamp", dim_.word, dim_.tier), lambda w=dim_.word, t=dim_.tier: _stamp(w, t))
                    surf.blit(stamp, (r.x + 360, y - 6))
                    draw_text(surf, dim_.bonus, (r.x + 520, y + 2), 19, settings.RED_DARK if dim_.tier == 0 else settings.INK,
                              title=True)
            # overall grade stamp
            if self.t > 0.8:
                seal = ASSETS.custom(("seal", v.quality.grade), lambda: _seal(v.quality.grade))
                k = max(1.0, 1.6 - (self.t - 0.8) * 3)
                img = pygame.transform.rotozoom(seal, -12, k)
                surf.blit(img, img.get_rect(center=(r.right - 80, r.y + 64)))
        # conclusion
        y = r.bottom - 112
        if v.relic:
            col = settings.GOLD_DARK if v.status == "relic_ok" else settings.RED
            draw_text(surf, v.message, (r.x + 40, y + 4), 22, col, title=True)
        elif v.status == "ok":
            line = f"Play {d.name}: {effect_preview(d, v.quality)}"
            draw_text(surf, line, (r.x + 40, y), 19, settings.INK, title=True)
        else:
            draw_text(surf, v.message, (r.x + 40, y + 4), 20, settings.RED, title=True)
        self.draw_buttons(surf)


def _name(category: str) -> str:
    for c in CARDS.values():
        if c.category == category:
            return c.name
    for rel in RELICS.values():
        if rel.category == category:
            return rel.name
    return category


def _thumb(drawing: Drawing) -> pygame.Surface:
    s = pygame.Surface((160, 160), pygame.SRCALPHA)
    bb = drawing.bbox()
    if not bb:
        return s
    w, h = max(bb[2] - bb[0], 1), max(bb[3] - bb[1], 1)
    k = 136 / max(w, h)
    ox = 80 - (bb[0] + w / 2) * k
    oy = 80 - (bb[1] + h / 2) * k
    big = pygame.Surface((320, 320), pygame.SRCALPHA)
    for st in drawing.strokes:
        ink_polyline(big, INK, [((x * k + ox) * 2, (y * k + oy) * 2) for x, y, _ in st], 7)
    return pygame.transform.smoothscale(big, (160, 160))


def _stamp(word: str, tier: int) -> pygame.Surface:
    col = [(190, 40, 36), (200, 110, 40), (110, 110, 110), (120, 120, 130)][min(tier, 3)]
    c = Canvas(150, 40, ss=3, seed=len(word) + tier)
    c.rrect(4, 4, 146, 36, 6, fill=None, outline=col, width=2.4, jitter=0.9)
    c.text((75, 21), word, 18, col, title=True)
    return c.to_surface()


def _seal(grade: str) -> pygame.Surface:
    col = {"S": (200, 40, 36), "A": (210, 90, 40), "B": (70, 120, 140), "C": (120, 120, 120)}[grade]
    c = Canvas(110, 110, ss=3, seed=ord(grade))
    c.ellipse(55, 55, 48, 48, fill=None, outline=col, width=4, jitter=1.2)
    c.ellipse(55, 55, 40, 40, fill=col, outline=None, alpha=60, wash=False)
    c.text((55, 58), grade, 62, col, title=True)
    return c.to_surface()
