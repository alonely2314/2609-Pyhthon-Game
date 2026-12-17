"""Build enemy definitions and intent sequences from the balance tables.

For attack_block, value is damage and extra is the Block gained.
For buff, value is the Strength added to each subsequent hit.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

from config import balance as B


@dataclass(frozen=True)
class Intent:
    kind: str
    value: int = 0
    hits: int = 1
    extra: int = 0
    name: str = ""


@dataclass(frozen=True)
class EnemyDef:
    id: str
    name: str
    category: str                # Quick, Draw! category
    hp: int
    armor: int
    color: Tuple[int, int, int]  # watercolor base color
    scale: float                 # display size multiplier
    pattern: Tuple[Intent, ...]
    mode: str = "cycle"          # Random patterns exclude the previous action.
    desc: str = ""


def _enemy(id: str, name: str, color, scale: float, desc: str) -> EnemyDef:
    s = B.ENEMIES[id]
    pattern = tuple(Intent(*t) for t in s["pattern"])
    return EnemyDef(id, name, id, s["hp"], s["armor"], color, scale, pattern, s.get("mode", "cycle"),
                    desc.format(armor=s["armor"], cycle=len(pattern), max_hits=max(i.hits for i in pattern)))


ENEMIES: Dict[str, EnemyDef] = {e.id: e for e in [
    _enemy("spider", "Ink Spider", (140, 104, 176), 1.0, "No armor. Weak to multi-hits."),
    _enemy("bat", "Cave Bat", (126, 136, 190), 0.85, "Low HP. Comes in flocks."),
    _enemy("crab", "Iron Crab", (190, 90, 60), 1.0, "Armor {armor}: every hit is reduced by {armor}."),
    _enemy("snail", "Moss Snail", (110, 150, 80), 1.05, "Armor {armor}. Hides in its shell."),
    _enemy("skull", "Restless Skull", (160, 160, 150), 0.9, "Keeps gaining Strength."),
    _enemy("scorpion", "Venom Scorpion", (160, 60, 80), 1.2, "Elite. Armor {armor}."),
    _enemy("octopus", "Abyss Octopus", (170, 96, 190), 1.25, "Elite. Its {max_hits}-hit flurry hurts."),
    _enemy("dragon", "Ember Dragon", (190, 70, 40), 1.55, "Boss. Armor {armor}. Breathes fire every {cycle} turns."),
]}

# encounter pools, grouped by map floor
ENCOUNTERS = B.ENCOUNTERS

ENEMY_CATEGORIES = sorted({e.category for e in ENEMIES.values()})
