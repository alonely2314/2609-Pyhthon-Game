"""Check combat rules and expected values for individual card effects."""
import unittest

from game.combat.battle import Battle, CardInst
from game.combat.entities import Player
from game.data.characters import CHARACTERS, MAGE_COMBO_DAMAGE


class FixedRng:
    """random() always returns v, to control chance effects."""
    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v

    def shuffle(self, x):
        pass

    def choice(self, x):
        return x[0]

    def randrange(self, n):
        return 0


def make(character, enemies, roll=0.99):
    hp = CHARACTERS[character].max_hp
    p = Player("p", hp, hp, character)
    b = Battle(p, [], enemies, seed=1)
    b.rng = FixedRng(roll)
    for e in b.enemies:
        e.rng = b.rng
    b.start()
    b.ap = 99
    return b


def play(b, card_id, target=0):
    inst = CardInst(1000 + len(b.discard) + len(b.hand), card_id)
    b.hand.append(inst)
    assert b.play(inst, target), b.events
    return inst


class HunterTests(unittest.TestCase):
    def test_sword_minus_armor_and_chain(self):
        b = make("hunter", ["crab"])                      # Armor 2
        hp = b.enemies[0].hp
        play(b, "sword"); play(b, "sword")
        self.assertEqual(hp - b.enemies[0].hp, 2 * (10 - 2))

    def test_rifle_four_segments_each_minus_armor_once_per_turn(self):
        b = make("hunter", ["snail"])   # armor 1, above the per-hit minimum
        hp = b.enemies[0].hp
        play(b, "rifle")
        self.assertEqual(hp - b.enemies[0].hp, 4 * (3 - 1))
        inst = CardInst(5, "rifle"); b.hand.append(inst)
        self.assertFalse(b.can_play(inst)[0])

    def test_min_one_damage_per_segment(self):
        b = make("hunter", ["crab"])
        b.enemies[0].armor = 10
        hp = b.enemies[0].hp
        play(b, "rifle")
        self.assertEqual(hp - b.enemies[0].hp, 4)

    def test_boomerang_two_stages_and_stun(self):
        b = make("hunter", ["spider"], roll=0.1)          # 0.1 < 20% -> Stun
        e = b.enemies[0]; hp = e.hp
        play(b, "boomerang")
        self.assertEqual(hp - e.hp, 4)
        self.assertTrue(e.st.stun)
        b.end_player_turn()                               # the enemy is stunned and skips
        self.assertEqual(b.player.hp, 30)
        self.assertEqual(hp - e.hp, 10)                   # another 6 at the start of next turn
        self.assertGreater(e.st.stun_immune, 0)           # then immune for 1 turn
        play(b, "boomerang")
        self.assertFalse(e.st.stun)

    def test_boomerang_return_hits_new_block(self):
        b = make("hunter", ["spider"])
        e = b.enemies[0]
        e.intent = e.d.pattern[2]                        # Weave Web: 4 Block
        hp = e.hp
        play(b, "boomerang")
        b.end_player_turn()
        self.assertEqual(hp - e.hp, 4 + (6 - 4))
        self.assertEqual(e.block, 0)
        self.assertEqual(b.pending, [])

    def test_cannon_hits_all(self):
        b = make("hunter", ["bat", "bat"], roll=0.0)
        hps = [e.hp for e in b.enemies]
        play(b, "cannon")
        self.assertEqual([h - e.hp for h, e in zip(hps, b.enemies)], [8, 8])
        self.assertTrue(all(len(e.st.burn) == 1 for e in b.enemies))

    def test_wheel_keeps_half(self):
        b = make("hunter", ["spider"])
        play(b, "wheel")
        self.assertEqual(b.player.block, 6)
        b.enemies[0].intent = b.enemies[0].d.pattern[2]   # Weave Web (no attack)
        b.end_player_turn()
        self.assertEqual(b.player.block, 3)


class MageTests(unittest.TestCase):
    def test_burst_water_lightning_fire(self):
        b = make("mage", ["spider"])  # no armor
        e = b.enemies[0]; hp = e.hp
        play(b, "water"); play(b, "lightning"); play(b, "fire")
        self.assertEqual(MAGE_COMBO_DAMAGE, 20)
        self.assertEqual(hp - e.hp, MAGE_COMBO_DAMAGE)
        self.assertTrue(e.st.paralyze)
        self.assertEqual(len(e.st.burn), 1)
        self.assertEqual(e.st.wet, 0)

    def test_vaporize_is_a_misplay(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        play(b, "water"); play(b, "fire")
        self.assertEqual(e.st.wet, 0)
        self.assertEqual(e.st.burn, [])

    def test_control_chill_halves_attack(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        play(b, "water"); play(b, "ice"); play(b, "cloud")
        self.assertEqual(e.st.chill, 2)
        self.assertEqual(b.player.block, 4)
        from game.data.enemies import Intent
        e.intent = Intent("attack", 20)
        self.assertEqual(e.hit_damage(20), 10)

    def test_freeze_next_turn(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        play(b, "water"); play(b, "ice")
        b.end_player_turn()
        self.assertEqual(e.st.chill, 1)                    # 1 turn left
        b.ap = 99
        play(b, "ice")
        self.assertTrue(e.st.freeze)
        self.assertEqual(e.st.chill, 0)
        hp = b.player.hp
        b.end_player_turn()
        self.assertEqual(b.player.hp, hp)                  # action skipped
        self.assertGreater(e.st.freeze_immune, 0)

    def test_melt(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        play(b, "water"); play(b, "ice")
        hp = e.hp
        play(b, "fire")
        self.assertEqual(hp - e.hp, 12)
        self.assertEqual(e.st.chill, 0)

    def test_electro_guarantees_paralyze(self):
        b = make("mage", ["spider"], roll=0.99)     # normally the 50% doesn't trigger
        e = b.enemies[0]
        play(b, "lightning")
        self.assertFalse(e.st.paralyze)
        play(b, "water"); play(b, "lightning")
        self.assertTrue(e.st.paralyze)

    def test_snowman_taunts_and_wets_attacker(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        play(b, "snowman")
        self.assertEqual(b.snowman.hp, 8)
        inst = CardInst(77, "snowman"); b.hand.append(inst)
        self.assertFalse(b.can_play(inst)[0])              # at most 1
        from game.data.enemies import Intent
        e.intent = Intent("attack", 20)
        b.end_player_turn()
        self.assertIsNone(b.snowman)
        self.assertEqual(b.player.hp, 24)
        self.assertGreater(e.st.wet, 0)

    def test_cloud_wets_attacker(self):
        b = make("mage", ["spider"])
        e = b.enemies[0]
        from game.data.enemies import Intent
        e.intent = Intent("attack", 5)
        play(b, "cloud")
        b.end_player_turn()
        self.assertGreater(e.st.wet, 0)

    def test_snowman_costs_two(self):
        b = make("mage", ["spider"])
        b.ap = 1
        inst = CardInst(9, "snowman"); b.hand.append(inst)
        self.assertFalse(b.can_play(inst)[0])


class StatusTests(unittest.TestCase):
    def test_burn_per_layer_3_turns(self):
        b = make("mage", ["snail"])
        e = b.enemies[0]
        play(b, "fire")
        hp = e.hp
        for _ in range(4):
            b.end_player_turn()
            b.ap = 0
        self.assertEqual(hp - e.hp, 6)                     # 3 turns x 2, ignores armor

    def test_burn_max_three_layers(self):
        b = make("mage", ["dragon"])
        for _ in range(5):
            play(b, "fire")
        self.assertEqual(len(b.enemies[0].st.burn), 3)

    def test_wet_lasts_two_turns(self):
        b = make("mage", ["snail"])
        play(b, "water")
        b.end_player_turn()
        self.assertEqual(b.enemies[0].st.wet, 1)
        b.end_player_turn()
        self.assertEqual(b.enemies[0].st.wet, 0)


if __name__ == "__main__":
    unittest.main()
