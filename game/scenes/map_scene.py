"""Map screen (reference image 1): parchment map + dashed paths + legend + pen tools in the bottom-left.

    left-click an adjacent node        travel there and enter it
    left / right-click a distant node  plan a route (gold dashed line); clicking the planned end again undoes the last step
    quill / eraser / broom             doodle marks on the map / erase / clear
"""
from __future__ import annotations

import math
from typing import Optional, Tuple

import pygame

from config import settings
from game.map import generator as g
from game.render.assets import ASSETS
from game.render.fonts import draw_text
from game.render.sketch import Canvas
from game.scenes.base import Scene
from game.ui.hud import TopBar
from game.ui.widgets import Button, dashed_line, ink_polyline, tooltip

PAPER = pygame.Rect(232, 64, 776, 598)
AREA = pygame.Rect(282, 104, 676, 520)       # area the node coordinates are mapped into
LEGEND = pygame.Rect(1032, 236, 222, 360)
TOOLS = pygame.Rect(18, 640, 196, 66)
SEPIA = (92, 70, 62)
INK_MARK = (150, 40, 36)


def _circle_mark(r: int) -> pygame.Surface:
    c = Canvas(r * 2 + 12, r * 2 + 12, ss=3, seed=r)
    pts = Canvas.ellipse_pts(r + 6, r + 6, r, r * 0.92, 30, -0.4, 2 * math.pi + 0.5)
    c.line(pts, INK_MARK, 2.6, 1.4, passes=2)
    return c.to_surface()


class MapScene(Scene):
    def __init__(self, app, view_only: bool = False):
        super().__init__(app)
        self.view_only = view_only
        self.overlay = view_only
        self.run = app.run
        self.topbar = TopBar(app)
        self.tool: Optional[str] = None
        self.drawing_stroke = None
        self.hover: Optional[int] = None
        self.entering: Optional[Tuple[int, float]] = None
        self.buttons = [Button((26, 574, 176, 40), "Clear Route", self.clear_plan, "paper", 18)]
        if view_only:
            self.buttons.append(Button((20, 470, 182, 56), "Back to Battle", lambda: self.app.pop(self), "red", 24,
                                       hotkey=pygame.K_ESCAPE))

    # ---------------------------------------------------------- coordinates
    def pos(self, nid: int) -> Tuple[int, int]:
        n = self.run.map.nodes[nid]
        return int(AREA.x + n.x * AREA.w), int(AREA.y + n.y * AREA.h)

    @staticmethod
    def node_size(kind: str) -> int:
        return {g.START: 84, g.BOSS: 112, g.ELITE: 54}.get(kind, 46)

    def node_at(self, p) -> Optional[int]:
        best, bd = None, 1e9
        for nid, n in self.run.map.nodes.items():
            x, y = self.pos(nid)
            d = math.hypot(p[0] - x, p[1] - y)
            if d < self.node_size(n.kind) * 0.6 and d < bd:
                best, bd = nid, d
        return best

    def to_norm(self, p):
        return ((p[0] - PAPER.x) / PAPER.w, (p[1] - PAPER.y) / PAPER.h)

    def from_norm(self, p):
        return (PAPER.x + p[0] * PAPER.w, PAPER.y + p[1] * PAPER.h)

    # ---------------------------------------------------------- actions
    def clear_plan(self):
        self.run.planned = []

    def tool_rects(self):
        return {name: pygame.Rect(TOOLS.x + 12 + i * 62, TOOLS.y + 9, 48, 48)
                for i, name in enumerate(("quill", "eraser", "broom"))}

    def handle(self, ev) -> bool:
        if self.entering:
            return True
        if super().handle(ev):
            return True
        act = self.topbar.handle(ev)
        if act:
            if act != "handled":
                self.open_topbar(act)
            return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            if self.tool:
                self.tool = None
            elif not self.view_only:
                from game.scenes.overlays import PauseOverlay
                self.app.push(PauseOverlay(self.app))
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 1:
                for name, r in self.tool_rects().items():
                    if r.collidepoint(ev.pos):
                        if name == "broom":
                            self.run.map_ink = []
                        else:
                            self.tool = None if self.tool == name else name
                        return True
            if self.tool and ev.button == 1 and PAPER.collidepoint(ev.pos):
                if self.tool == "quill":
                    self.drawing_stroke = [self.to_norm(ev.pos)]
                    self.run.map_ink.append(self.drawing_stroke)
                else:
                    self.erase(ev.pos)
                return True
            nid = self.node_at(ev.pos)
            if nid is not None:
                if ev.button == 1 and not self.view_only and nid in self.run.reachable():
                    self.entering = (nid, 0.0)
                elif ev.button in (1, 3) and nid != self.run.current and \
                        self.run.map.nodes[nid].row > self.run.floor:
                    self.run.plan_to(nid)
                return True
        if ev.type == pygame.MOUSEMOTION:
            self.hover = self.node_at(ev.pos)
            if ev.buttons[0] and self.tool == "quill" and self.drawing_stroke is not None and PAPER.collidepoint(ev.pos):
                p = self.to_norm(ev.pos)
                q = self.drawing_stroke[-1]
                if math.hypot((p[0] - q[0]) * PAPER.w, (p[1] - q[1]) * PAPER.h) > 3:
                    self.drawing_stroke.append(p)
            elif ev.buttons[0] and self.tool == "eraser":
                self.erase(ev.pos)
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.drawing_stroke = None
        return False

    def erase(self, p):
        keep = []
        for s in self.run.map_ink:
            if any(math.hypot(self.from_norm(q)[0] - p[0], self.from_norm(q)[1] - p[1]) < 16 for q in s):
                continue
            keep.append(s)
        self.run.map_ink = keep

    def open_topbar(self, act):
        from game.scenes.overlays import DeckOverlay, PauseOverlay
        if act == "deck":
            self.app.push(DeckOverlay(self.app))
        elif act == "menu" and not self.view_only:
            self.app.push(PauseOverlay(self.app))
        elif act == "map" and self.view_only:
            self.app.pop(self)

    def update(self, dt):
        super().update(dt)
        if self.entering:
            nid, t = self.entering
            t += dt
            self.entering = (nid, t)
            if t > 0.45:
                self.entering = None
                kind = self.run.map.nodes[nid].kind
                self.run.move_to(nid)
                self.app.enter_node(kind)

    # ---------------------------------------------------------- drawing
    def draw(self, surf):
        surf.blit(ASSETS.bg("cave"), (0, 0))
        surf.blit(ASSETS.paper(PAPER.w, PAPER.h, settings.PAPER_MAP, seed=21, torn=10, burn=0.45), PAPER.topleft)
        run, m = self.run, self.run.map
        visited_edges = set(zip(run.visited, run.visited[1:]))
        plan = [run.current] + run.planned
        plan_edges = set(zip(plan, plan[1:]))
        preview = set()
        if self.hover is not None and m.nodes[self.hover].row > run.floor:
            base = run.planned[-1] if run.planned else run.current
            path = m.path_between(base, self.hover) or m.path_between(run.current, self.hover) or []
            preview = set(zip(path, path[1:]))
        # links
        for a, b in m.edges():
            pa, pb = self.pos(a), self.pos(b)
            ra = self.node_size(m.nodes[a].kind) * 0.42
            rb = self.node_size(m.nodes[b].kind) * 0.42
            L = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) or 1
            ux, uy = (pb[0] - pa[0]) / L, (pb[1] - pa[1]) / L
            pa2 = (pa[0] + ux * ra, pa[1] + uy * ra)
            pb2 = (pb[0] - ux * rb, pb[1] - uy * rb)
            if (a, b) in visited_edges:
                dashed_line(surf, INK_MARK, pa2, pb2, 4, 6, 6)
            elif (a, b) in plan_edges:
                dashed_line(surf, settings.GOLD_DARK, pa2, pb2, 5, 8, 6, phase=self.t * 30)
                dashed_line(surf, settings.GOLD, pa2, pb2, 3, 8, 6, phase=self.t * 30)
            elif (a, b) in preview:
                dashed_line(surf, (200, 170, 100), pa2, pb2, 3, 7, 7, phase=self.t * 30)
            else:
                dashed_line(surf, SEPIA, pa2, pb2, 3, 7, 8)
        # nodes
        reach = set(run.reachable()) if not self.view_only else set()
        for nid, n in m.nodes.items():
            x, y = self.pos(nid)
            size = self.node_size(n.kind)
            scale = 1.0
            if nid in reach:
                scale = 1.0 + 0.1 * (0.5 + 0.5 * math.sin(self.t * 5))
                if nid == self.hover:
                    scale = 1.22
                glow = ASSETS.custom(("mapglow", size), lambda s=size: _glow(s))
                surf.blit(glow, glow.get_rect(center=(x, y)))
            if self.entering and self.entering[0] == nid:
                scale = 1.25 + self.entering[1]
            icon = ASSETS.node_icon(n.kind, int(size * scale)) if scale != 1.0 else ASSETS.node_icon(n.kind, size)
            if n.row <= run.floor and nid not in run.visited:
                icon = icon.copy()
                icon.set_alpha(90)
            surf.blit(icon, icon.get_rect(center=(x, y)))
            if nid in run.visited and n.kind != g.START:
                mark = ASSETS.custom(("circle", size), lambda s=size: _circle_mark(int(s * 0.62)))
                surf.blit(mark, mark.get_rect(center=(x, y)))
            if nid in run.planned:
                k = run.planned.index(nid) + 1
                draw_text(surf, str(k), (x + size // 2, y - size // 2), 18, settings.GOLD, "center", title=True,
                          outline=2)
        # current position arrow
        cx, cy = self.pos(run.current)
        bob = math.sin(self.t * 4) * 5
        arrow_y = cy - self.node_size(m.nodes[run.current].kind) * 0.65 - 16 + bob
        pygame.draw.polygon(surf, settings.GOLD_DARK, [(cx - 13, arrow_y - 12), (cx + 13, arrow_y - 12), (cx, arrow_y + 8)])
        pygame.draw.polygon(surf, settings.GOLD, [(cx - 9, arrow_y - 10), (cx + 9, arrow_y - 10), (cx, arrow_y + 4)])
        # hand-drawn marks on the map
        for s in run.map_ink:
            ink_polyline(surf, INK_MARK, [self.from_norm(p) for p in s], 4)
        self.draw_legend(surf)
        self.draw_side(surf)
        self.draw_tools(surf)
        # hint at the bottom
        hint = "Left-click a glowing node to travel    ·    Click a far node to plan a route    ·    Quill: mark the map" if not self.view_only \
            else "Viewing the map  ·  you can still plan routes  ·  Esc to return"
        bar = pygame.Surface((800, 40), pygame.SRCALPHA)
        bar.fill((14, 20, 24, 200))
        surf.blit(bar, (240, 670))
        draw_text(surf, hint, (640, 690), 17, (214, 206, 190), "center")
        self.draw_buttons(surf)
        self.topbar.draw(surf, "Choose Your Path" if not self.view_only else "Map")
        if self.hover is not None and not self.tool:
            n = m.nodes[self.hover]
            x, y = self.pos(self.hover)
            tip = {g.ENEMY: "A regular fight", g.ELITE: "Tough foe, better rewards", g.UNKNOWN: "A random event",
                   g.CHEST: "Gold and a card", g.REST: "Heal or grow stronger",
                   g.BOSS: "The final boss", g.START: "Where you set out"}[n.kind]
            extra = ""
            if n.row > run.floor:
                extra = "\nClick to travel" if self.hover in reach else "\nClick to plan a route here"
            tooltip(surf, g.KIND_NAMES[n.kind], tip + extra, (x + 34, y - 20), 210)
        self.topbar.draw_tooltips(surf)

    def draw_legend(self, surf):
        surf.blit(ASSETS.paper(LEGEND.w, LEGEND.h, settings.SKY, seed=5, torn=9, burn=0.3), LEGEND.topleft)
        draw_text(surf, "Legend", (LEGEND.centerx, LEGEND.y + 44), 40, (40, 52, 64), "center", title=True)
        for i, kind in enumerate(g.LEGEND + [g.BOSS]):
            y = LEGEND.y + 92 + i * 37
            surf.blit(ASSETS.node_icon(kind, 32), (LEGEND.x + 46, y - 16))
            draw_text(surf, g.KIND_NAMES[kind], (LEGEND.x + 94, y), 24, (40, 52, 64), "midleft", title=True)

    def draw_side(self, surf):
        run = self.run
        r = pygame.Rect(18, 104, 196, 446 if not self.view_only else 356)   # leave room for the relic bar under the top bar
        surf.blit(ASSETS.paper(r.w, 280, settings.PAPER, seed=8, torn=6, burn=0.35), (r.x, r.y))
        draw_text(surf, "Route Plan", (r.centerx, r.y + 28), 26, settings.RED_DARK, "center", title=True)
        draw_text(surf, f"Current floor: {run.floor}", (r.centerx, r.y + 58), 17, settings.INK_SOFT, "center")
        if not run.planned:
            draw_text(surf, "Right-click a far\nnode on the map\nto plan a route", (r.centerx, r.y + 130), 18, settings.INK_SOFT,
                      "center")
        else:
            counts = {}
            for nid in run.planned:
                k = run.map.nodes[nid].kind
                counts[k] = counts.get(k, 0) + 1
            x0, y0 = r.x + 18, r.y + 84
            for i, nid in enumerate(run.planned[:12]):
                k = run.map.nodes[nid].kind
                xx = x0 + (i % 4) * 42
                yy = y0 + (i // 4) * 42
                surf.blit(ASSETS.node_icon(k, 34), (xx, yy))
            summary = "  ".join(f"{g.KIND_NAMES[k]} x{v}" for k, v in counts.items())
            draw_text(surf, summary, (r.centerx, r.y + 222), 15, settings.INK, "center")
            draw_text(surf, f"{len(run.planned)} step{'s' if len(run.planned) != 1 else ''}", (r.centerx, r.y + 246), 16, settings.INK_SOFT, "center")
        # small character portrait
        if not self.view_only:
            img = ASSETS.character(run.character, int(self.t * 5) % 3, 0.62)
            surf.blit(img, (r.centerx - img.get_width() // 2, 392))

    def draw_tools(self, surf):
        pygame.draw.rect(surf, (20, 28, 32), TOOLS, border_radius=14)
        pygame.draw.rect(surf, (60, 76, 82), TOOLS, 2, border_radius=14)
        for name, r in self.tool_rects().items():
            if self.tool == name:
                pygame.draw.circle(surf, settings.GOLD, r.center, 27, 3)
            surf.blit(ASSETS.icon(name, 44), (r.x + 2, r.y + 2))
        if self.tool:
            draw_text(surf, {"quill": "Quill: drag to draw marks", "eraser": "Eraser: drag over marks"}[self.tool],
                      (TOOLS.x + 4, TOOLS.y - 14), 15, settings.GOLD, "midleft", outline=2)


def _glow(size):
    c = Canvas(size * 2, size * 2, ss=2, seed=size)
    c.glow(size, size, size * 0.5, (255, 214, 120), 190)
    return c.to_surface()
