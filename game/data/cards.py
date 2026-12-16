"""Card definitions (from the design doc "General rules / Hunter / Mage").

Each card = one Quick, Draw! category. The player draws that category, the model recognizes it, and the card is played.
Numbers (cost / damage / Block / chances ...) are set in CARDS in config/balance.py; this file only holds names, rule flags, card text and drawing tips.
{hit}, {total} etc. in the card text are replaced with the numbers from balance. Effects are resolved in game/combat/battle.py.
"""
import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from config import balance as B


@dataclass(frozen=True)
class CardDef:
    id: str                      # unique id (= the name used in decks)
    name: str                    # display name
    owner: str                   # "hunter" / "mage" / "any" (shared)
    category: str                # Quick, Draw! category name (model label)
    draw_word: str               # "what to draw" hint on the card (English category name)
    cost: int
    kind: str                    # attack / defend / summon / skill
    element: str                 # color & elemental reactions
    hits: Tuple[int, ...] = ()   # damage of each hit dealt right away
    delayed: Tuple[int, ...] = ()  # damage dealt at the start of next turn (second part of a two-stage attack)
    aoe: bool = False            # hits every enemy
    block: int = 0
    block_carry: float = 0.0     # fraction of Block kept next turn
    summon_hp: int = 0
    once_per_turn: bool = False
    chances: Dict[str, float] = field(default_factory=dict)   # status -> chance to apply
    desc: str = ""
    tips: Tuple[str, ...] = ()   # drawing tips (card face + drawing pad)
    pierce: bool = False         # ignores Armor and Block
    gain_ap: int = 0             # skill: gain AP
    draw: int = 0                # skill: draw cards
    shop_only: bool = False      # only sold in the shop (never in battle rewards / chests / events)
    price: int = 0               # shop price for shop-only cards (0 = regular card, priced by SHOP_CARD_PRICE)
    heal: int = 0                # skill: restore HP
    cleanse: bool = False        # skill: remove your own debuffs
    exhaust: bool = False        # removed for the rest of the battle when played (not discarded)
    set_aside: bool = False      # delay discarding this copy until the turn ends


CARDS: Dict[str, CardDef] = {}


def _desc_fields(s: dict) -> dict:
    """Placeholders available in card text."""
    hits, delayed = tuple(s.get("hits", ())), tuple(s.get("delayed", ()))
    block = s.get("block", 0)
    f = dict(
        hit=hits[0] if hits else 0,                 # first hit
        n=len(hits),                                # number of hits
        total=sum(hits) + sum(delayed),             # total damage
        later=delayed[0] if delayed else 0,         # damage next turn
        block=block,
        keep=math.floor(block * s.get("block_carry", 0.0)),   # Block kept next turn
        hp=s.get("summon_hp", 0),
        ap=s.get("gain_ap", 0),
        draw=s.get("draw", 0),
        heal=s.get("heal", 0),
    )
    for status, p in s.get("chances", {}).items():  # {burn} {stun} {paralyze} {wet} = chance in percent
        f[status] = round(p * 100)
    return f


def _add(id: str, name: str, owner: str, category: str, kind: str, element: str,
         desc: str, tips: Tuple[str, ...], **flags):
    s = B.CARDS[id]
    CARDS[id] = CardDef(
        id, name, owner, category, category, s["cost"], kind, element,
        hits=tuple(s.get("hits", ())), delayed=tuple(s.get("delayed", ())),
        block=s.get("block", 0), block_carry=s.get("block_carry", 0.0), summon_hp=s.get("summon_hp", 0),
        chances=dict(s.get("chances", {})), gain_ap=s.get("gain_ap", 0), draw=s.get("draw", 0),
        heal=s.get("heal", 0), price=s.get("price", 0),
        desc=desc.format(**_desc_fields(s)), tips=tips, **flags)


# ============================================================== Hunter
_add("sword", "Sword", "hunter", "sword", "attack", "steel",
     "Deal {hit} damage.\nCan be chained.",
     ("A long vertical line (blade)", "A short crossbar near the bottom", "A small handle with a round end"))
_add("rifle", "Rifle", "hunter", "rifle", "attack", "gun",
     "Deal {hit} damage {n} times\n({total} total).\nOnce per turn.",
     ("A long horizontal barrel", "A grip and trigger underneath", "A triangle stock at the back"),
     once_per_turn=True)
_add("boomerang", "Boomerang", "hunter", "boomerang", "attack", "wood",
     "Deal {hit} now and {later} at\nthe start of next turn.\n{stun}% Stun. Once per turn.",
     ("One stroke: a bent V shape", "Round off both ends", "Trace the inner curve"),
     once_per_turn=True)
_add("cannon", "Cannon", "hunter", "cannon", "attack", "blast",
     "Deal {hit} to ALL enemies.\n{burn}% Burn on each hit.\nOnce per turn.",
     ("A tube angled upward", "A big wheel under the barrel", "A stand below the wheel"),
     aoe=True, once_per_turn=True)
_add("wheel", "Shield", "hunter", "wheel", "defend", "shield",
     "Gain {block} Block.\nKeep {keep} next turn.",
     ("One big circle", "A small circle in the center", "Spokes from the center outward"))

# ============================================================== Mage
_add("fire", "Fire", "mage", "campfire", "attack", "fire",
     "Deal {hit} damage.\nApply 1 Burn.",
     ("Two crossed logs at the bottom", "Spiky flames on top", "A smaller flame inside"))
_add("lightning", "Lightning", "mage", "lightning", "attack", "lightning",
     "Deal {hit} damage.\n{paralyze}% Paralyze.",
     ("Start at the top right", "One zigzag stroke down-left", "End in a sharp point"))
_add("water", "Water", "mage", "rain", "attack", "water",
     "Deal {hit} damage.\nApply Wet.",
     ("Draw a cloud first", "Vertical lines beneath it", "Rain lines don't need to touch"))
_add("ice", "Ice", "mage", "snowflake", "attack", "ice",
     "Deal {hit} damage.\nWet -> Chill.\nChill -> Freeze.",
     ("An asterisk of 4 crossing lines", "Lines radiate from the center", "Keep it symmetric"))
_add("cloud", "Cloud", "mage", "cloud", "defend", "cloud",
     "Gain {block} Block. Enemies\nthat attack you this\nturn become Wet.",
     ("One continuous bumpy line", "Puffy like cotton candy", "Close it into a cloud"))
_add("snowman", "Snowman", "mage", "snowman", "summon", "snow",
     "Summon a {hp} HP Snowman\n(max 1) to take hits.\nBreaks: attacker Wet.",
     ("A big circle at the bottom", "A smaller circle on top", "Eyes, a nose and stick arms"))

# ============================================================== shop only (needs the Key relic)
_add("axe", "Axe", "hunter", "axe", "attack", "steel",
     "Deal {hit} damage.\nIgnores Armor\nand Block.",
     ("A long straight handle", "A wide blade at the top", "Curve the cutting edge"),
     pierce=True, shop_only=True)
_add("inspiration", "Inspiration", "mage", "light bulb", "skill", "idea",
     "Gain {ap} AP. Draw up to\n{draw} cards. Each copy\nonce per turn.",
     ("A big round bulb", "A narrow neck below it", "Two or three lines for the base"),
     shop_only=True, set_aside=True)

# shared (both characters can buy these in the shop)
_add("coffee", "Coffee", "any", "coffee cup", "skill", "coffee",
     "Gain {ap} AP this turn.\nRemove your debuffs.\nExhaust.",
     ("A boxy cup body", "A flat line for the rim", "A round handle on one side"),
     cleanse=True, exhaust=True, shop_only=True)
_add("syringe", "Syringe", "any", "syringe", "skill", "medic",
     "Heal {heal} HP.",
     ("A thin barrel with tick marks", "A plunger with a flat top", "A long needle at the bottom"),
     shop_only=True)


def cards_of(owner: str, include_shop: bool = True) -> List[CardDef]:
    """Cards a character can use (shared cards included). include_shop=False: no shop-only cards (for rewards / chests / events)."""
    return [c for c in CARDS.values() if c.owner in (owner, "any") and (include_shop or not c.shop_only)]


CARD_CATEGORIES = sorted({c.category for c in CARDS.values()})
