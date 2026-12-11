"""Relics: after a won battle one may appear (or not); draw it well enough to claim it.

Each relic = one Quick, Draw! category; its drawing tips are shown on the drawing pad.
Effects are resolved in several places, always via run.has_relic(id) / battle.relics:
    key        unlocks the Shop button in the top bar          game/ui/hud.py
    bandage    heal after every won battle                     game/scenes/misc_scenes.py RewardScene
    feather    Fluency rating one tier higher                  game/drawing/quality.py
    hourglass  longer Fluency time limit                       game/drawing/quality.py
    candle     (Hunter) more Burn damage per stack            game/combat/battle.py
    star       (Mage) bonus damage on every reaction          game/combat/battle.py

Numbers (appear chance, size of each effect) are set in config/balance.py.
"""
from dataclasses import dataclass
from typing import Optional, Tuple

from config.balance import (BANDAGE_HEAL, BURN_DAMAGE, CANDLE_BURN, FLUENCY_TIME_LIMIT,  # noqa: F401
                            HOURGLASS_SECONDS, RELIC_CHANCE, RELIC_GRADES, STAR_REACTION_BONUS)


@dataclass(frozen=True)
class RelicDef:
    id: str
    name: str
    category: str                 # Quick, Draw! category
    owner: Optional[str]          # None = shared; "hunter" / "mage" = character only
    desc: str
    tips: Tuple[str, str, str]


RELICS = {r.id: r for r in [
    RelicDef("key", "Key", "key", None,
             "Unlocks the Shop button in the top bar.",
             ("A small circle for the handle", "A long straight shaft", "Two or three teeth at the end")),
    RelicDef("bandage", "Bandage", "bandage", None,
             f"Heal {BANDAGE_HEAL} HP after every battle you win.",
             ("A long rounded strip", "A square pad in the middle", "A few dots on the pad")),
    RelicDef("feather", "Feather", "feather", None,
             "Your Fluency rating is one tier higher.",
             ("One long curved spine", "Short slanted lines on both sides", "Taper the tip to a point")),
    RelicDef("hourglass", "Hourglass", "hourglass", None,
             f"Fluency time limit: {FLUENCY_TIME_LIMIT:g}s -> {HOURGLASS_SECONDS:g}s.",
             ("Two triangles meeting at the tips", "Flat caps at the top and bottom", "A little sand at the bottom")),
    RelicDef("candle", "Candle", "candle", "hunter",
             f"Burn deals {CANDLE_BURN} per stack (instead of {BURN_DAMAGE}).",
             ("A tall rectangle", "A short wick on top", "A teardrop flame above it")),
    RelicDef("star", "Star", "star", "mage",
             f"Every elemental reaction deals +{STAR_REACTION_BONUS} damage.",
             ("Five sharp points", "Draw it in one stroke", "End where you started")),
]}

RELIC_CATEGORIES = sorted({r.category for r in RELICS.values()})


def relics_for(character: str):
    return [r for r in RELICS.values() if r.owner in (None, character)]
