"""Statuses on a unit. Durations count in rounds and drop by 1 at the end of each round (player turn + enemy turn).

    wet       lasts WET_TURNS rounds, used to trigger reactions
    chill     attack damage x CHILL_DAMAGE_MULT, lasts CHILL_TURNS rounds
    burn      BURN_DAMAGE per stack per round, each stack lasts BURN_TURNS rounds, max BURN_MAX stacks (ticks at the start of the enemy turn)
    paralyze  next action fails with chance PARALYZE_FAIL
    stun      skips its next action, then immune to Stun for STUN_IMMUNE rounds
    freeze    skips its next action, then immune to Freeze for FREEZE_IMMUNE rounds

All numbers are in config/balance.py.
"""
from __future__ import annotations

from typing import List, Tuple

from config.balance import (BURN_DAMAGE, BURN_MAX, BURN_TURNS, CHILL_DAMAGE_MULT, CHILL_TURNS,  # noqa: F401
                            FREEZE_IMMUNE, PARALYZE_FAIL, STUN_IMMUNE, WET_TURNS)


class Statuses:
    def __init__(self):
        self.wet = 0
        self.chill = 0
        self.burn: List[int] = []      # rounds left on each stack
        self.burn_per = BURN_DAMAGE    # Burn damage per stack (the Candle relic changes it to CANDLE_BURN)
        self.paralyze = False
        self.stun = False
        self.freeze = False
        self.stun_immune = 0
        self.freeze_immune = 0
        self.strength = 0

    # ---------------------------------------------------------- apply
    def add_wet(self):
        self.wet = WET_TURNS

    def add_chill(self):
        self.chill = CHILL_TURNS

    def add_burn(self):
        if len(self.burn) < BURN_MAX:
            self.burn.append(BURN_TURNS)
        else:                                   # at max stacks: refresh the oldest stack
            self.burn[self.burn.index(min(self.burn))] = BURN_TURNS

    def can_stun(self) -> bool:
        return not self.stun and self.stun_immune <= 0

    def can_freeze(self) -> bool:
        return not self.freeze and self.freeze_immune <= 0

    def cleanse(self) -> bool:
        """Remove debuffs (Wet / Chill / Burn / Paralyze / Stun / Freeze); returns whether anything was removed."""
        had = bool(self.wet or self.chill or self.burn or self.paralyze or self.stun or self.freeze)
        self.wet = self.chill = 0
        self.burn = []
        self.paralyze = self.stun = self.freeze = False
        return had

    # ---------------------------------------------------------- resolve
    def burn_damage(self) -> int:
        return self.burn_per * len(self.burn)

    def consume_skip(self) -> str:
        """Called before an enemy acts: returns 'freeze' / 'stun' / '' and sets immunity (+1 because it drops by 1 at the end of this round)."""
        if self.freeze:
            self.freeze = False
            self.freeze_immune = FREEZE_IMMUNE + 1
            return "freeze"
        if self.stun:
            self.stun = False
            self.stun_immune = STUN_IMMUNE + 1
            return "stun"
        return ""

    def end_of_round(self):
        self.wet = max(0, self.wet - 1)
        self.chill = max(0, self.chill - 1)
        self.burn = [b - 1 for b in self.burn if b > 1]
        self.stun_immune = max(0, self.stun_immune - 1)
        self.freeze_immune = max(0, self.freeze_immune - 1)

    # ---------------------------------------------------------- display
    def badges(self) -> List[Tuple[str, int]]:
        """List of (status key, value) for drawing the little icons."""
        out = []
        if self.strength:
            out.append(("strength", self.strength))
        if self.wet:
            out.append(("wet", self.wet))
        if self.chill:
            out.append(("chill", self.chill))
        if self.burn:
            out.append(("burn", len(self.burn)))
        if self.paralyze:
            out.append(("paralyze", 0))
        if self.stun:
            out.append(("stun", 0))
        if self.freeze:
            out.append(("freeze", 0))
        if self.stun_immune > 1 or (self.stun_immune == 1 and not self.stun):
            out.append(("stun_immune", self.stun_immune))
        if self.freeze_immune:
            out.append(("freeze_immune", self.freeze_immune))
        return out
