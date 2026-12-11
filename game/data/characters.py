"""The two playable characters: Hunter / Mage. HP and starting decks are set in CHARACTERS in config/balance.py."""
from dataclasses import dataclass
from typing import Tuple

from config import balance as B


@dataclass(frozen=True)
class CharacterDef:
    id: str
    name: str
    max_hp: int
    color: Tuple[int, int, int]
    title: str
    blurb: str
    starting_deck: Tuple[str, ...]


def _hits(card: str) -> int:
    return B.CARDS[card]["hits"][0]


# total damage of Water > Lightning (Electro, uses up Wet) > Fire (no Wet left, so no Vaporize)
MAGE_COMBO_DAMAGE = _hits("water") + round(_hits("lightning") * B.ELECTRO_MULT) + _hits("fire")
_SHIELD_KEEP = round(B.CARDS["wheel"]["block_carry"] * 100)


def _char(id: str, name: str, color, title: str, blurb: str) -> CharacterDef:
    s = B.CHARACTERS[id]
    return CharacterDef(id, name, s["max_hp"], color, title, blurb, tuple(s["starting_deck"]))


CHARACTERS = {
    "hunter": _char(
        "hunter", "Hunter", (150, 112, 60), "Wild Hunter",
        "Tough and hard-hitting.\nSword can be chained;\nRifle, Boomerang, Cannon:\nonce per turn each.\n"
        f"Shield keeps {_SHIELD_KEEP}% of its Block.",
    ),
    "mage": _char(
        "mage", "Mage", (96, 104, 190), "Elemental Mage",
        f"Fragile, but masters reactions.\nWater > Lightning > Fire: {MAGE_COMBO_DAMAGE} dmg\n"
        "Water > Ice, Ice again: Freeze\nCloud + Snowman: counterattack",
    ),
}
