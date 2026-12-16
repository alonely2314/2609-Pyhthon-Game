"""Progress of one run: character, HP, gold, deck, map, position, planned route, map doodles."""
from __future__ import annotations

import random
import time
from typing import Dict, List, Optional, Tuple

from config import balance as B
from game.combat.entities import Player
from game.data.cards import CARDS, cards_of
from game.data.characters import CHARACTERS
from game.data.enemies import ENCOUNTERS
from game.data.relics import RELIC_CHANCE, RELICS, relics_for
from game.map import generator as mapgen


class RunState:
    def __init__(self, character: str, layers: int = 5, seed: Optional[int] = None):
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.rng = random.Random(self.seed)
        self.cdef = CHARACTERS[character]
        self.character = character
        self.max_hp = self.cdef.max_hp
        self.hp = self.max_hp
        self.gold = B.STARTING_GOLD
        self.deck: List[str] = list(self.cdef.starting_deck)
        self.map = mapgen.generate(layers, self.rng.randrange(1 << 30))
        self.current: int = self.map.start
        self.visited: List[int] = [self.map.start]
        self.planned: List[int] = []                  # the route planned by the player (node ids)
        self.map_ink: List[List[Tuple[float, float]]] = []   # hand-drawn marks on the map (0~1 coordinates)
        self.started = time.time()
        self.stats = {"battles": 0, "drawings": 0, "best_grade": "C", "damage": 0, "reactions": 0}
        self.relics: List[str] = []                   # relic ids owned (in order obtained)
        self._shop: Optional[Dict] = None             # shop stock (refreshed on each new floor)

    # ---------------------------------------------------------- relics
    def has_relic(self, rid: str) -> bool:
        return rid in self.relics

    def add_relic(self, rid: str):
        if rid in RELICS and rid not in self.relics:
            self.relics.append(rid)

    def roll_relic(self) -> Optional[str]:
        """After a won battle: with chance RELIC_CHANCE, one relic not owned yet (at most one), otherwise None."""
        pool = [r.id for r in relics_for(self.character) if r.id not in self.relics]
        if not pool or self.rng.random() >= RELIC_CHANCE:
            return None
        return self.rng.choice(pool)

    # ---------------------------------------------------------- shop (needs the Key relic)
    def shop_state(self) -> Dict:
        """Shop stock for the current floor; refreshed on a new floor.
        items = [[card id, price, sold, original price, on sale], ...]: regular cards + every shop-only card this character can buy, one random card on sale."""
        if self._shop is None or self._shop["floor"] != self.floor:
            items = [[cid, self.rng.randint(*B.SHOP_CARD_PRICE), False] for cid in self.card_choices(B.SHOP_CARD_COUNT)]
            items += [[c.id, c.price, False] for c in cards_of(self.character) if c.shop_only]   # shop cards are there on every floor
            sale = self.rng.randrange(len(items))
            for i, it in enumerate(items):
                it.append(it[1])                                      # original price
                it.append(i == sale)                                  # on sale?
                if i == sale:
                    it[1] = max(1, round(it[1] * B.SHOP_DISCOUNT))
            self._shop = {"floor": self.floor, "removed": False, "healed": False, "items": items}
        return self._shop

    # ---------------------------------------------------------- map
    @property
    def floor(self) -> int:
        return self.map.nodes[self.current].row

    def reachable(self) -> List[int]:
        return sorted(self.map.nodes[self.current].children)

    def move_to(self, nid: int):
        self.current = nid
        self.visited.append(nid)
        if nid in self.planned:
            self.planned = self.planned[self.planned.index(nid) + 1:]
        else:
            self.planned = []

    def plan_to(self, nid: int) -> bool:
        """Plan a route to nid (continuing from the current node or the end of the planned route). Clicking the planned end again undoes it."""
        if self.planned and self.planned[-1] == nid:
            self.planned.pop()
            return True
        base = self.planned[-1] if self.planned else self.current
        path = self.map.path_between(base, nid)
        if path is None:
            path = self.map.path_between(self.current, nid)
            if path is None:
                return False
            self.planned = []
        self.planned += path[1:]
        return True

    # ---------------------------------------------------------- battle
    def make_player(self) -> Player:
        return Player(self.cdef.name, self.hp, self.max_hp, self.character)

    def encounter_for(self, kind: str) -> Tuple[Tuple[str, ...], float, float]:
        """Returns (enemy ids, HP multiplier, damage multiplier)."""
        row = self.floor
        if kind == mapgen.BOSS:
            pool = ENCOUNTERS["boss"]
        elif kind == mapgen.ELITE:
            pool = ENCOUNTERS["elite"]
        else:
            pool = ENCOUNTERS["weak" if row <= B.WEAK_MAX_FLOOR else "normal"]
        enemies = self.rng.choice(pool)
        hp_scale = 1.0 + B.HP_SCALE_PER_FLOOR * max(0, row - 1)
        dmg_scale = 1.0 + B.DMG_SCALE_PER_FLOOR * max(0, row - 1)
        if kind == mapgen.BOSS:
            hp_scale = 1.0 + B.BOSS_HP_SCALE_PER_EXTRA_LAYER * (self.map.layers - 4)
            dmg_scale = 1.0
        return enemies, hp_scale, dmg_scale

    # ---------------------------------------------------------- rewards / events
    def card_choices(self, n: int = B.REWARD_CARD_CHOICES) -> List[str]:
        pool = [c.id for c in cards_of(self.character, include_shop=False)]
        return self.rng.sample(pool, min(n, len(pool)))

    def heal(self, n: int) -> int:
        before = self.hp
        self.hp = min(self.max_hp, self.hp + n)
        return self.hp - before

    def add_card(self, card_id: str):
        self.deck.append(card_id)

    def removal_error(self, price: int) -> str:
        if price < 0 or self.gold < price:
            return "Not enough gold."
        if len(self.deck) <= B.MIN_DECK_SIZE:
            return f"Keep at least {B.MIN_DECK_SIZE} cards in your deck."
        return ""

    def remove_card(self, card_id: str, price: int = 0) -> bool:
        if self.removal_error(price) or card_id not in self.deck:
            return False
        self.deck.remove(card_id)
        self.gold -= price
        return True

    def apply_event(self, effect: str, arg: int) -> Tuple[str, Optional[str]]:
        """Resolve an event option; returns (result text, follow-up). Follow-up: None / 'remove_card' / 'fight'."""
        if effect == "heal":
            return f"Healed {self.heal(arg)} HP.", None
        if effect == "max_hp":
            self.max_hp += arg
            self.hp += arg
            return f"Max HP +{arg}.", None
        if effect == "gold":
            self.gold += arg
            return f"Gained {arg} gold.", None
        if effect == "add_card":
            cid = self.rng.choice([c.id for c in cards_of(self.character, include_shop=False)])
            self.add_card(cid)
            return f"The painter gave you a {CARDS[cid].name} card.", None
        if effect == "practice":
            self.hp = max(1, self.hp - arg)
            cid = self.rng.choice([c.id for c in cards_of(self.character, include_shop=False)])
            self.add_card(cid)
            return f"Lost {arg} HP, but learned a {CARDS[cid].name} card.", None
        if effect == "remove_card":
            error = self.removal_error(arg)
            if error:
                return error, None
            return "Choose a card to remove.", "remove_card"
        if effect == "gamble":
            if self.rng.random() < B.EVENT_CHEST_GOLD_CHANCE:
                self.gold += B.EVENT_CHEST_GOLD
                return f"The chest held {B.EVENT_CHEST_GOLD} gold!", None
            return "The chest bares its fangs!", "fight"
        if effect == "fight":
            return "To battle!", "fight"
        return "You quietly move on.", None

    @property
    def elapsed(self) -> str:
        s = int(time.time() - self.started)
        return f"{s // 60:02d}:{s % 60:02d}"

    def note_grade(self, grade: str):
        order = "CBAS"
        if order.index(grade) > order.index(self.stats["best_grade"]):
            self.stats["best_grade"] = grade
