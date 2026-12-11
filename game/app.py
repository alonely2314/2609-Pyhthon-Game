"""Main loop + scene stack."""
from __future__ import annotations

from typing import List

import pygame

from config import settings


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(settings.TITLE)
        self.screen = pygame.display.set_mode((settings.WIDTH, settings.HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        pygame.key.set_repeat(0)
        self.clock = pygame.time.Clock()
        self.stack: List = []
        self.run = None          # the current RunState
        self.running = True

    # ---------------------------------------------------------- scene stack
    @property
    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, scene):
        self.stack.append(scene)
        scene.on_enter()

    def pop(self, scene=None):
        if not self.stack:
            return
        if scene is not None and scene in self.stack:
            self.stack.remove(scene)
        else:
            self.stack.pop()
        if self.stack:
            self.stack[-1].on_resume()

    def replace(self, scene):
        if self.stack:
            self.stack.pop()
        self.push(scene)

    def reset(self, scene):
        self.stack = []
        self.push(scene)

    # ---------------------------------------------------------- flow
    def goto_map(self):
        from game.scenes.map_scene import MapScene
        self.reset(MapScene(self))

    def enter_node(self, kind: str):
        from game.map import generator as g
        from game.scenes.battle_scene import BattleScene
        from game.scenes.misc_scenes import EventScene, RestScene, TreasureScene
        if kind in (g.ENEMY, g.ELITE, g.BOSS):
            self.reset(BattleScene(self, kind))
        elif kind == g.UNKNOWN:
            self.reset(EventScene(self))
        elif kind == g.CHEST:
            self.reset(TreasureScene(self))
        elif kind == g.REST:
            self.reset(RestScene(self))

    # ---------------------------------------------------------- main loop
    def main(self, first_scene):
        self.push(first_scene)
        while self.running and self.stack:
            dt = min(self.clock.tick(settings.FPS) / 1000.0, 0.05)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                    break
                if self.top:
                    self.top.handle(ev)
            if not self.running or not self.stack:
                break
            self.top.update(dt)
            # draw from the topmost non-overlay scene upwards
            start = len(self.stack) - 1
            while start > 0 and self.stack[start].overlay:
                start -= 1
            for s in self.stack[start:]:
                s.draw(self.screen)
            pygame.display.flip()
        pygame.quit()
