"""Battle engine (pure logic, no pygame, unit-testable).

Turn flow:
    player turn start: Block = what Shield kept from last turn; boomerang second hits land; AP refilled; draw a full hand
    player plays:      play(card in hand, target, drawing quality)
    player turn end:   discard the hand -> enemy turn
    enemy turn:        clear enemy Block -> Burn ticks -> each enemy acts on its intent
    round end:         every status duration -1 -> next player turn

Every result is appended to self.events as a dict; the UI plays the animations in order.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from config import balance
from game.combat.entities import Enemy, Player, Snowman, Unit
from game.combat.status import PARALYZE_FAIL
from game.data.cards import CARDS, CardDef
from game.data.enemies import ENEMIES
from game.data.relics import CANDLE_BURN, STAR_REACTION_BONUS
from game.drawing.quality import Quality

ELECTRO_MULT = balance.ELECTRO_MULT      # numbers live in config/balance.py
MELT_BONUS = balance.MELT_BONUS


@dataclass(eq=False)
class CardInst:
    uid: int
    card_id: str

    @property
    def d(self) -> CardDef:
        return CARDS[self.card_id]


class Battle:
    def __init__(self, player: Player, deck: Sequence[str], enemy_ids: Sequence[str],
                 hp_scale: float = 1.0, dmg_scale: float = 1.0, seed: Optional[int] = None,
                 relics: Sequence[str] = ()):
        self.rng = random.Random(seed)
        self.relics = set(relics)
        self.player = player
        self.player.block = 0
        self.enemies: List[Enemy] = [Enemy(ENEMIES[e], hp_scale, dmg_scale, self.rng) for e in enemy_ids]
        if "candle" in self.relics:                               # relic: Candle
            for e in self.enemies:
                e.st.burn_per = CANDLE_BURN
        self.snowman: Optional[Snowman] = None
        self.draw_pile = [CardInst(i, cid) for i, cid in enumerate(deck)]
        self.rng.shuffle(self.draw_pile)
        self.hand: List[CardInst] = []
        self.discard: List[CardInst] = []
        self.set_aside: List[CardInst] = []  # held out of reshuffles until the end of this turn
        self.exhausted: List[CardInst] = []  # cards removed for this battle (exhaust, e.g. Coffee)
        self.turn = 0
        self.ap = 0
        self.max_ap = balance.AP_PER_TURN
        self.used_once: set = set()          # "once per turn" cards already used this turn
        self.block_carry = 0                 # Block kept for next turn
        self.pending: List[Tuple[Enemy, int, str]] = []   # damage dealt at the start of next turn (second part of two-stage attacks)
        self.cloud_active = False
        self.events: List[Dict] = []
        self.result = ""                     # "" / "win" / "lose"
        self.stats = {"damage": 0, "cards": 0, "reactions": 0}

    # ================================================================ helpers
    def emit(self, type_: str, **kw):
        kw["type"] = type_
        self.events.append(kw)

    def pop_events(self) -> List[Dict]:
        ev, self.events = self.events, []
        return ev

    def key_of(self, u: Unit) -> str:
        if u is self.player:
            return "player"
        if u is self.snowman:
            return "snowman"
        return f"e{self.enemies.index(u)}"

    def alive_enemies(self) -> List[Enemy]:
        return [e for e in self.enemies if e.alive]

    def _check_end(self):
        if not self.result:
            if not self.player.alive:
                self.result = "lose"
                self.emit("result", value="lose")
            elif not self.alive_enemies():
                self.result = "win"
                self.emit("result", value="win")

    # ================================================================ turns
    def start(self):
        self.start_player_turn()

    def _draw(self, n: int):
        for _ in range(n):
            if not self.draw_pile:
                if not self.discard:
                    return
                self.draw_pile, self.discard = self.discard, []
                self.rng.shuffle(self.draw_pile)
                self.emit("shuffle")
            self.hand.append(self.draw_pile.pop())

    def start_player_turn(self):
        self.turn += 1
        self.emit("turn", who="player", turn=self.turn)
        if self.player.block:
            self.emit("block_reset", target="player")
        self.player.block = self.block_carry
        if self.block_carry:
            self.emit("block", target="player", amount=self.block_carry, note="Shield carry-over")
        self.block_carry = 0
        self.cloud_active = False
        pend, self.pending = self.pending, []
        for enemy, dmg, card_id in pend:
            d = CARDS[card_id]
            tgt = enemy if enemy.alive else (self.alive_enemies() or [None])[0]
            if tgt is None:
                break
            self.emit("projectile", card=card_id, target=self.key_of(tgt), note="Returns!")
            self.damage_enemy(tgt, dmg, d.element, card=card_id)
        self._check_end()
        self.ap = self.max_ap
        self.used_once.clear()
        self._draw(balance.HAND_SIZE)

    def end_player_turn(self):
        if self.result:
            return
        self.discard.extend(self.set_aside)
        self.set_aside.clear()
        self.discard += self.hand
        self.hand = []
        self.enemy_phase()
        if not self.result:
            self.end_of_round()
            self.start_player_turn()

    def end_of_round(self):
        for e in self.enemies:
            if e.alive:
                e.st.end_of_round()

    # ================================================================ playing cards
    def can_play(self, inst: CardInst) -> Tuple[bool, str]:
        if self.result:
            return False, "Battle is over"
        if inst not in self.hand:
            return False, "Card is not in your hand"
        d = inst.d
        if d.cost > self.ap:
            return False, "Not enough AP"
        if d.once_per_turn and d.id in self.used_once:
            return False, "Used this turn"
        if d.kind == "summon" and self.snowman and self.snowman.alive:
            return False, "Snowman already out"
        return True, ""

    def find_in_hand(self, card_id: str, playable_only: bool = True) -> Optional[CardInst]:
        for inst in self.hand:
            if inst.card_id == card_id and (not playable_only or self.can_play(inst)[0]):
                return inst
        return None

    def play(self, inst: CardInst, target: Optional[int] = None, q: Optional[Quality] = None) -> bool:
        ok, why = self.can_play(inst)
        if not ok:
            self.emit("text", target="player", msg=why, color="grey")
            return False
        q = q or Quality.neutral()
        d = inst.d
        self.ap -= d.cost
        self.hand.remove(inst)
        if d.exhaust:
            self.exhausted.append(inst)
        elif d.set_aside:
            self.set_aside.append(inst)
        else:
            self.discard.append(inst)
        if d.once_per_turn:
            self.used_once.add(d.id)
        self.stats["cards"] += 1
        self.emit("play", card=d.id, grade=q.grade)

        alive = self.alive_enemies()
        tgt = None
        if alive:
            tgt = self.enemies[target] if target is not None and 0 <= target < len(self.enemies) \
                and self.enemies[target].alive else alive[0]

        if self.player.character == "mage" and d.owner == "mage" and d.kind == "attack":
            self._mage_attack(d, tgt, q)
        elif d.kind == "attack":
            self._hunter_attack(d, tgt, q)
        elif d.kind == "defend":
            gained = self._scale(d.block, q) + q.flat_bonus
            self.gain_block(gained)
            if d.block_carry:
                self.block_carry += math.floor(gained * d.block_carry)
                self.emit("text", target="player", msg=f"Keep {math.floor(gained * d.block_carry)} next turn", color="teal")
            if d.id == "cloud":
                self.cloud_active = True
                self.emit("text", target="player", msg="Cloud: attackers get Wet", color="water")
        elif d.kind == "skill":
            if d.heal:
                n = min(self.player.max_hp - self.player.hp, self._scale(d.heal, q) + q.flat_bonus)
                self.player.hp += n
                self.emit("heal", target="player", amount=n)
            if d.cleanse:
                cleaned = self.player.st.cleanse()
                self.emit("text", target="player", msg="Debuffs removed" if cleaned else "No debuffs", color="teal")
            if d.gain_ap:
                self.ap += d.gain_ap
                self.emit("text", target="player", msg=f"+{d.gain_ap} AP", color="gold")
            if d.draw:
                before = len(self.hand)
                self._draw(d.draw)
                self.emit("text", target="player", msg=f"Draw {len(self.hand) - before}", color="teal")
        elif d.kind == "summon":
            hp = self._scale(d.summon_hp, q) + q.flat_bonus
            self.snowman = Snowman("Snowman", hp)
            self.emit("summon", hp=hp)

        if d.exhaust:
            self.emit("text", target="player", msg=f"{d.name} exhausted", color="grey")
        if q.extra_block:
            self.gain_block(q.extra_block, note="Composition bonus")
        self._check_end()
        return True

    # ---------------------------------------------------------------- numbers
    @staticmethod
    def _scale(v: int, q: Quality) -> int:
        return max(0, round(v * q.multiplier))

    def _chance(self, base: float, q: Quality) -> bool:
        p = base if base >= 1.0 else min(1.0, base + q.chance_bonus)
        return self.rng.random() < p

    def gain_block(self, n: int, note: str = ""):
        if n > 0:
            self.player.block += n
            self.emit("block", target="player", amount=n, note=note)

    # ---------------------------------------------------------------- Hunter
    def _hunter_attack(self, d: CardDef, tgt: Optional[Enemy], q: Quality):
        targets = self.alive_enemies() if d.aoe else ([tgt] if tgt else [])
        for e in targets:
            for i, h in enumerate(d.hits):
                if not e.alive:
                    break
                self.damage_enemy(e, self._scale(h, q) + q.flat_bonus, d.element, card=d.id, seg=i,
                                  ignore_armor=d.pierce, ignore_block=d.pierce)
            if not e.alive:
                continue
            if "burn" in d.chances and self._chance(d.chances["burn"], q):
                e.st.add_burn()
                self.emit("status", target=self.key_of(e), status="burn", msg="Burn")
            if "stun" in d.chances and self._chance(d.chances["stun"], q):
                if e.st.can_stun():
                    e.st.stun = True
                    self.emit("status", target=self.key_of(e), status="stun", msg="Stunned!")
                else:
                    self.emit("text", target=self.key_of(e), msg="Stun immune", color="grey")
            for dmg in d.delayed:
                self.pending.append((e, self._scale(dmg, q) + q.flat_bonus, d.id))
                self.emit("text", target=self.key_of(e), msg=f"+{self._scale(dmg, q) + q.flat_bonus} next turn", color="gold")

    # ---------------------------------------------------------------- Mage (elemental reactions)
    def _star(self) -> int:
        """Relic: Star, bonus damage on every elemental reaction."""
        return STAR_REACTION_BONUS if "star" in self.relics else 0

    def _reaction(self, e: Enemy, name: str, desc: str):
        self.stats["reactions"] += 1
        if self._star():
            desc += f"  (Star +{self._star()})"
        self.emit("reaction", target=self.key_of(e), name=name, desc=desc)

    def _mage_attack(self, d: CardDef, e: Optional[Enemy], q: Quality):
        if e is None:
            return
        st = e.st
        dmg = self._scale(d.hits[0], q) + q.flat_bonus
        key = self.key_of(e)

        if d.id == "fire":
            burn = True
            if st.wet:
                st.wet = 0
                burn = False
                dmg += self._star()
                self._reaction(e, "Vaporize", "Wet boiled away, no Burn (misplay)")
            elif st.chill:
                st.chill = 0
                dmg += MELT_BONUS + self._star()
                self._reaction(e, "Melt", f"+{MELT_BONUS} bonus damage")
            self.damage_enemy(e, dmg, "fire", card=d.id)
            if burn and e.alive:
                st.add_burn()
                self.emit("status", target=key, status="burn", msg="Burn")

        elif d.id == "lightning":
            electro = bool(st.wet)
            if electro:
                st.wet = 0
                dmg = round(dmg * ELECTRO_MULT) + self._star()
                self._reaction(e, "Electro", f"Damage x{ELECTRO_MULT:g}, Paralyze guaranteed")
            self.damage_enemy(e, dmg, "lightning", card=d.id)
            if e.alive and (electro or self._chance(d.chances["paralyze"], q)):
                st.paralyze = True
                self.emit("status", target=key, status="paralyze", msg="Paralyzed")

        elif d.id == "water":
            self.damage_enemy(e, dmg, "water", card=d.id)
            if e.alive:
                st.add_wet()
                self.emit("status", target=key, status="wet", msg="Wet")

        elif d.id == "ice":
            react = "freeze" if st.chill and st.can_freeze() else "immune" if st.chill else "chill" if st.wet else ""
            if react in ("freeze", "chill"):
                dmg += self._star()
                if react == "freeze":
                    self._reaction(e, "Freeze", "Skips its next action")
                else:
                    self._reaction(e, "Chill", f"Attacks -{round((1 - balance.CHILL_DAMAGE_MULT) * 100)}% for {balance.CHILL_TURNS} turns")
            self.damage_enemy(e, dmg, "ice", card=d.id)
            if not e.alive:
                return
            if react == "freeze":
                st.chill = 0
                st.freeze = True
            elif react == "immune":
                self.emit("text", target=key, msg="Freeze immune", color="grey")
            elif react == "chill":
                st.wet = 0
                st.add_chill()

    # ---------------------------------------------------------------- damage
    def damage_enemy(self, e: Enemy, amount: int, element: str = "", card: str = "", seg: int = 0,
                     ignore_armor: bool = False, ignore_block: bool = False):
        if not e.alive:
            return
        dmg = amount if ignore_armor else max(1, amount - e.armor)
        absorbed = 0 if ignore_block else min(e.block, dmg)
        e.block -= absorbed
        dmg = min(e.hp, dmg - absorbed)
        e.hp -= dmg
        self.stats["damage"] += dmg
        self.emit("damage", target=self.key_of(e), amount=dmg, blocked=absorbed, element=element,
                  card=card, seg=seg, armor=0 if ignore_armor else min(e.armor, amount - 1))
        if not e.alive:
            self.pending = [p for p in self.pending if p[0] is not e]
            self.emit("death", target=self.key_of(e))
            self._check_end()

    def damage_player_side(self, attacker: Enemy, dmg: int):
        """One enemy hit: the Snowman takes it first if it is out."""
        if self.snowman and self.snowman.alive:
            s = self.snowman
            dmg = min(s.hp, dmg)
            s.hp -= dmg
            self.emit("damage", target="snowman", amount=dmg, blocked=0, element="", source=self.key_of(attacker))
            if not s.alive:
                self.emit("death", target="snowman")
                attacker.st.add_wet()
                self.emit("status", target=self.key_of(attacker), status="wet", msg="Snowman shattered: Wet")
                self.snowman = None
            return
        p = self.player
        absorbed = min(p.block, dmg)
        p.block -= absorbed
        hp_loss = min(p.hp, dmg - absorbed)
        p.hp -= hp_loss
        self.emit("damage", target="player", amount=hp_loss, blocked=absorbed, element="", source=self.key_of(attacker))
        if self.cloud_active and attacker.alive and not attacker.st.wet:
            attacker.st.add_wet()
            self.emit("status", target=self.key_of(attacker), status="wet", msg="Cloud: Wet")
        self._check_end()

    # ================================================================ enemy turn
    def enemy_phase(self):
        self.emit("turn", who="enemy", turn=self.turn)
        for e in self.alive_enemies():
            if e.block:
                self.emit("block_reset", target=self.key_of(e))
            e.block = 0
        for e in self.alive_enemies():
            if e.st.burn:
                self.emit("tick", target=self.key_of(e), status="burn")
                self.damage_enemy(e, e.st.burn_damage(), "fire", ignore_armor=True)
        if self.result:
            return
        for e in self.enemies:
            if not e.alive or self.result:
                continue
            self._enemy_act(e)
        self._check_end()

    def _enemy_act(self, e: Enemy):
        key = self.key_of(e)
        skip = e.st.consume_skip()
        if skip:
            self.emit("skip", target=key, msg="Frozen - can't act" if skip == "freeze" else "Stunned - can't act")
            e.next_intent()
            return
        if e.st.paralyze:
            e.st.paralyze = False
            if self.rng.random() < PARALYZE_FAIL:
                self.emit("skip", target=key, msg="Paralyzed - action failed")
                e.next_intent()
                return
            self.emit("text", target=key, msg="Shook off Paralyze", color="grey")
        it = e.intent
        self.emit("act", target=key, intent=it.kind, name=it.name)
        if it.kind in ("attack", "attack_block"):
            for _ in range(it.hits):
                if self.result or not e.alive:
                    break
                self.damage_player_side(e, e.hit_damage(it.value))
        if it.kind == "block":
            e.block += it.value
            self.emit("block", target=key, amount=it.value)
        if it.kind == "attack_block" and e.alive:
            e.block += it.extra
            self.emit("block", target=key, amount=it.extra)
        if it.kind == "buff":
            e.st.strength += it.value
            self.emit("status", target=key, status="strength", msg=f"Strength +{it.value}")
        e.next_intent()
