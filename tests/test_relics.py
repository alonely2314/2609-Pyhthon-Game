"""Check relic offers, drawing grades, combat effects and shop access."""
import itertools
import unittest

from config import settings
from game.combat.battle import Battle
from game.combat.entities import Player
from game.data.characters import CHARACTERS
from game.drawing.quality import FLUENCY_TIERS, evaluate
from game.map import generator as g
from game.recognition import Drawing
from game.recognition.template_knn import iter_samples
from game.run_state import RunState
from game.scenes.drawing_pad import judge_relic
from game.data.relics import RELICS, relics_for
from tests.test_combat import FixedRng, play
from tests.test_recognition import as_drawing


def make(character, enemies, relics=(), roll=0.99):
    hp = CHARACTERS[character].max_hp
    b = Battle(Player("p", hp, hp, character), [], enemies, seed=1, relics=relics)
    b.rng = FixedRng(roll)
    for e in b.enemies:
        e.rng = b.rng
    b.start()
    b.ap = 99
    return b


class RelicCombatTests(unittest.TestCase):
    def test_candle_burn_per_stack(self):
        b = make("hunter", ["snail"], relics=["candle"], roll=0.0)   # roll 0 -> Cannon always Burns
        e = b.enemies[0]
        play(b, "cannon")
        self.assertEqual(e.st.burn_damage(), 3)
        self.assertEqual(make("hunter", ["snail"]).enemies[0].st.burn_per, 2)

    def test_cannon_is_instant_again(self):
        b = make("hunter", ["bat", "bat"], roll=0.0)
        hp = [e.hp for e in b.enemies]
        play(b, "cannon")
        self.assertEqual([h - e.hp for h, e in zip(hp, b.enemies)], [8, 8])

    def test_star_adds_damage_to_each_reaction(self):
        plain = make("mage", ["spider"])
        star = make("mage", ["spider"], relics=["star"])
        for b in (plain, star):
            play(b, "water"); play(b, "lightning"); play(b, "fire")    # Electro (no Vaporize: the Wet was already used up)
        self.assertEqual((plain.enemies[0].max_hp - plain.enemies[0].hp) + 2,
                         star.enemies[0].max_hp - star.enemies[0].hp)
        # Ice: Wet -> Chill (reaction) +2; Ice again -> Freeze (reaction) +2
        plain = make("mage", ["snail"]); star = make("mage", ["snail"], relics=["star"])
        for b in (plain, star):
            play(b, "water"); play(b, "ice"); play(b, "ice")
        self.assertEqual(star.enemies[0].max_hp - star.enemies[0].hp - (plain.enemies[0].max_hp - plain.enemies[0].hp), 4)
        self.assertTrue(star.enemies[0].st.freeze)

    def test_no_star_bonus_without_reaction(self):
        plain = make("mage", ["spider"]); star = make("mage", ["spider"], relics=["star"])
        for b in (plain, star):
            play(b, "lightning")
        self.assertEqual(plain.enemies[0].hp, star.enemies[0].hp)


class RelicQualityTests(unittest.TestCase):
    def slow_drawing(self, secs):
        return Drawing([[(100, 100, 0), (300, 300, secs * 1000)]], (440, 440))

    def test_hourglass_relaxes_time(self):
        d = self.slow_drawing(6.5)
        self.assertLess(evaluate(d, 0.9, None, 1).dims[1].score, 1.0)
        self.assertEqual(evaluate(d, 0.9, None, 1, ["hourglass"]).dims[1].score, 1.0)

    def test_feather_one_tier_up(self):
        d = self.slow_drawing(9)
        base = evaluate(d, 0.9, None, 1).dims[1].tier
        self.assertGreater(base, 0)
        self.assertEqual(evaluate(d, 0.9, None, 1, ["feather"]).dims[1].tier, base - 1)
        self.assertEqual(evaluate(d, 0.9, None, 1, ["feather"]).dims[1].word, FLUENCY_TIERS[base - 1][1])

    def test_judge_relic_needs_A(self):
        run = RunState("hunter", seed=3)
        good = bad = 0
        for d in itertools.islice(iter_samples(settings.QD_STROKES / "star.ndjson"), 1000, 1030):
            good += judge_relic(run, as_drawing(d["drawing"], t_step=5), RELICS["star"]).status == "relic_ok"
        for d in itertools.islice(iter_samples(settings.QD_STROKES / "sword.ndjson"), 1000, 1030):
            bad += judge_relic(run, as_drawing(d["drawing"], t_step=5), RELICS["star"]).status == "relic_ok"
        self.assertGreater(good, 15)      # most real star drawings claim it
        self.assertLess(bad, 5)           # drawing something else almost never does


class RelicRunTests(unittest.TestCase):
    def test_relic_pool_per_character(self):
        self.assertIn("candle", [r.id for r in relics_for("hunter")])
        self.assertNotIn("star", [r.id for r in relics_for("hunter")])
        self.assertIn("star", [r.id for r in relics_for("mage")])

    def test_roll_relic_chance_and_no_duplicates(self):
        run = RunState("mage", seed=5)
        got = [run.roll_relic() for _ in range(2000)]
        rate = sum(x is not None for x in got) / len(got)
        self.assertAlmostEqual(rate, 0.70, delta=0.04)
        for rid in [r.id for r in relics_for("mage")]:
            run.add_relic(rid)
        self.assertIsNone(run.roll_relic())

    def test_no_merchant_on_map(self):
        for seed in range(40):
            m = g.generate(6, seed)
            self.assertNotIn(g.MERCHANT, {n.kind for n in m.nodes.values()})

    def test_shop_stock_refreshes_per_floor(self):
        run = RunState("hunter", seed=7)
        s1 = run.shop_state()
        self.assertIs(run.shop_state(), s1)
        run.move_to(sorted(run.map.nodes[run.current].children)[0])
        self.assertIsNot(run.shop_state(), s1)


if __name__ == "__main__":
    unittest.main()


class ShopCardTests(unittest.TestCase):
    def test_axe_ignores_armor_and_block(self):
        b = make("hunter", ["crab"])                 # Armor 2
        e = b.enemies[0]
        e.block = 10
        hp = e.hp
        ap = b.ap
        play(b, "axe")
        self.assertEqual(hp - e.hp, 10)
        self.assertEqual(e.block, 10)                # Block was not used up
        self.assertEqual(ap - b.ap, 2)               # cost 2

    def test_inspiration_gives_ap_and_draws(self):
        b = make("mage", ["spider"])
        b.ap = 1
        from game.combat.battle import CardInst
        b.draw_pile = [CardInst(500 + i, "fire") for i in range(5)]
        n = len(b.hand)
        play(b, "inspiration")                       # cost 0
        self.assertEqual(b.ap, 2)
        self.assertEqual(len(b.hand), n + 2)

    def test_shop_only_cards(self):
        run = RunState("hunter", seed=11)
        for _ in range(50):
            self.assertNotIn("axe", run.card_choices(3))
        self.assertIn("axe", [i[0] for i in run.shop_state()["items"]])
        run = RunState("mage", seed=11)
        self.assertIn("inspiration", [i[0] for i in run.shop_state()["items"]])


class GeneralShopCardTests(unittest.TestCase):
    def test_coffee_ap_cleanse_exhaust(self):
        b = make("hunter", ["spider"])
        b.ap = 1
        b.player.st.add_wet(); b.player.st.add_burn()
        inst = play(b, "coffee")
        self.assertEqual(b.ap, 1)                    # cost 1, +1 AP
        self.assertEqual((b.player.st.wet, b.player.st.burn), (0, []))
        self.assertIn(inst, b.exhausted)
        self.assertNotIn(inst, b.discard)

    def test_syringe_heals_capped(self):
        b = make("mage", ["spider"])
        b.player.hp = 16
        play(b, "syringe")
        self.assertEqual(b.player.hp, 19)
        b.player.hp = b.player.max_hp - 2
        play(b, "syringe")
        self.assertEqual(b.player.hp, b.player.max_hp)

    def test_general_cards_in_both_shops_with_prices_and_one_discount(self):
        from config import balance as B
        for ch, own in (("hunter", "axe"), ("mage", "inspiration")):
            run = RunState(ch, seed=21)
            items = run.shop_state()["items"]
            ids = [i[0] for i in items]
            for cid in (own, "coffee", "syringe"):
                self.assertIn(cid, ids)
            self.assertEqual(sum(1 for i in items if i[4]), 1)
            for cid, price, sold, orig, sale in items:
                self.assertEqual(price, round(orig * B.SHOP_DISCOUNT) if sale else orig)
                self.assertTrue(30 <= orig <= 70, (cid, orig))
