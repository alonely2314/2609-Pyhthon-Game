"""Combat units: player, snowman, enemies."""
from __future__ import annotations

import random
from typing import Optional

from game.combat.status import CHILL_DAMAGE_MULT, Statuses
from game.data.enemies import EnemyDef, Intent


class Unit:
    def __init__(self, name: str, hp: int, max_hp: Optional[int] = None):
        self.name = name
        self.max_hp = max_hp or hp
        self.hp = hp
        self.block = 0

    @property
    def alive(self) -> bool:
        return self.hp > 0


class Player(Unit):
    def __init__(self, name: str, hp: int, max_hp: int, character: str):
        super().__init__(name, hp, max_hp)
        self.character = character
        self.st = Statuses()          # the player's own statuses (enemies don't apply any yet; used by Coffee's "remove debuffs")


class Snowman(Unit):
    pass


class Enemy(Unit):
    def __init__(self, d: EnemyDef, hp_scale: float = 1.0, dmg_scale: float = 1.0, rng: random.Random = None):
        hp = max(1, round(d.hp * hp_scale))
        super().__init__(d.name, hp)
        self.d = d
        self.armor = d.armor
        self.dmg_scale = dmg_scale
        self.st = Statuses()
        self.rng = rng or random.Random()
        self._i = self.rng.randrange(len(d.pattern)) if d.mode == "random" else 0
        self.intent: Intent = d.pattern[self._i]

    def next_intent(self):
        pat = self.d.pattern
        if self.d.mode == "random" and len(pat) > 1:
            choices = [i for i in range(len(pat)) if i != self._i]
            self._i = self.rng.choice(choices)
        else:
            self._i = (self._i + 1) % len(pat)
        self.intent = pat[self._i]

    def hit_damage(self, base: int) -> int:
        """Actual damage of one hit: scaled value + Strength, times CHILL_DAMAGE_MULT when Chilled (rounded down)."""
        dmg = round(base * self.dmg_scale) + self.st.strength
        if self.st.chill:
            dmg = int(dmg * CHILL_DAMAGE_MULT)
        return max(0, dmg)

    def intent_preview(self) -> str:
        it = self.intent
        if it.kind in ("attack", "attack_block"):
            d = self.hit_damage(it.value)
            return f"{d}×{it.hits}" if it.hits > 1 else f"{d}"
        if it.kind == "block":
            return f"{it.value}"
        if it.kind == "buff":
            return f"+{it.value}"
        return ""
