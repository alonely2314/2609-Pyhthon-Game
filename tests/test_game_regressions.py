"""Exercise input through the real scene stack without opening a game window."""
import unittest
from unittest.mock import patch

import pygame

from config import balance as B, settings
from game.app import App
from game.combat.battle import Battle, CardInst
from game.combat.entities import Snowman
from game.data.events import EVENTS
from game.data.relics import RELICS
from game.map import generator as g
from game.recognition import Drawing, RecognitionResult
from game.run_state import RunState
from game.scenes.battle_scene import BattleScene
from game.scenes.drawing_pad import DrawingPad, QualityPopup, judge_relic
from game.scenes.map_scene import MapScene
from game.scenes.misc_scenes import EventScene, RelicOffer, RewardScene, ShopScene
from game.scenes.overlays import DeckOverlay, HelpOverlay


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code)


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.app = App.__new__(App)
        self.app.stack = []
        self.run = self.app.run = RunState("hunter", seed=12)

    def painter(self):
        scene = EventScene(self.app)
        scene.ev = next(event for event in EVENTS if event["id"] == "lost_painter")
        scene.make_option_buttons()
        self.app.reset(scene)
        return scene

    def test_painter_cancel_then_confirm_only_pays_once(self):
        scene = self.painter()
        gold, deck = self.run.gold, self.run.deck.copy()
        for cancel in (True, False):
            scene.handle(click(scene.buttons[0].rect.center))
            overlay = self.app.top
            self.assertIsInstance(overlay, DeckOverlay)
            self.assertEqual(self.run.gold, gold)
            if cancel:
                overlay.handle(key(pygame.K_ESCAPE))
                self.assertEqual(self.run.deck, deck)
                self.assertEqual(scene.result, "")
                self.assertEqual(len(scene.buttons), len(scene.ev["options"]))
            else:
                cid, rect = overlay.rects()[0]
                overlay.handle(click(rect.center))
                deck.remove(cid)
                self.assertEqual(self.run.deck, deck)
                self.assertEqual(self.run.gold, gold - B.EVENT_PAINTER_REMOVE_PRICE)
                self.assertEqual([b.text for b in scene.buttons], ["Continue"])
            self.assertIs(self.app.top, scene)

    def test_removal_at_minimum_or_without_funds(self):
        for gold, size in ((100, B.MIN_DECK_SIZE), (0, B.MIN_DECK_SIZE + 1)):
            self.run.gold = gold
            self.run.deck = ["sword"] * size
            scene = self.painter()
            scene.handle(click(scene.buttons[0].rect.center))
            self.assertIs(self.app.top, scene)
            self.assertGreater(len(scene.buttons), 1)
            shop = ShopScene(self.app)
            self.app.reset(shop)
            shop.remove()
            self.assertIs(self.app.top, shop)
            self.assertFalse(shop.state["removed"])
            self.assertFalse(self.run.remove_card("sword", 1))
            self.assertEqual((self.run.gold, len(self.run.deck)), (gold, size))

    def test_shop_rechecks_payment_and_keeps_quota_until_success(self):
        shop = ShopScene(self.app)
        self.app.push(shop)
        gold, size = self.run.gold, len(self.run.deck)
        self.assertFalse(self.run.remove_card("ice", 1))
        shop.remove()
        self.app.top.handle(key(pygame.K_ESCAPE))
        self.assertEqual(self.run.gold, gold)
        shop.remove()
        self.run.gold = 0
        self.app.top.handle(click(self.app.top.rects()[0][1].center))
        self.assertFalse(shop.state["removed"])
        self.assertEqual((self.run.gold, len(self.run.deck)), (0, size))
        self.run.gold = gold
        shop.remove()
        self.app.top.handle(click(self.app.top.rects()[0][1].center))
        self.assertTrue(shop.state["removed"])
        shop.remove()
        self.assertIs(self.app.top, shop)
        self.assertEqual((self.run.gold, len(self.run.deck)), (gold - B.SHOP_REMOVE_PRICE, size - 1))

    def test_shop_potion_costs_nothing_at_full_hp_and_only_charges_once(self):
        shop = ShopScene(self.app)
        self.app.push(shop)
        gold = self.run.gold
        buy = click(shop.buttons[1].rect.center)
        shop.handle(buy)
        self.assertEqual(self.run.gold, gold)
        self.assertFalse(shop.state["healed"])
        self.run.hp -= 1
        shop.handle(buy)
        self.assertEqual(self.run.hp, self.run.max_hp)
        self.assertTrue(shop.state["healed"])
        self.run.hp -= 2
        shop.handle(buy)
        self.assertEqual(self.run.hp, self.run.max_hp - 2)
        self.assertEqual(self.run.gold, gold - B.SHOP_POTION_PRICE)

    def test_scrolled_cards_cannot_be_removed_through_header_or_footer(self):
        self.run.deck += ["sword"] * 10
        shop = ShopScene(self.app)
        self.app.push(shop)
        shop.remove()
        deck = self.app.top
        gold, size = self.run.gold, len(self.run.deck)
        deck.handle(pygame.event.Event(pygame.MOUSEWHEEL, y=-6))
        for pos in ((680, 55), (200, 665)):
            self.assertTrue(any(rect.collidepoint(pos) for _, rect in deck.rects()))
            deck.handle(click(pos))
            self.assertIs(self.app.top, deck)
            self.assertFalse(shop.state["removed"])
            self.assertEqual((self.run.gold, len(self.run.deck)), (gold, size))
        deck.handle(pygame.event.Event(pygame.MOUSEWHEEL, y=-100))
        last, rect = deck.rects()[-1]
        self.assertTrue(deck.VIEW.contains(rect))
        count = self.run.deck.count(last)
        deck.handle(click(rect.center))
        self.assertIs(self.app.top, shop)
        self.assertEqual(self.run.deck.count(last), count - 1)
        self.assertEqual(self.run.gold, gold - B.SHOP_REMOVE_PRICE)

    def test_pending_relic_precedes_card_or_skip(self):
        with patch.object(self.run, "roll_relic", return_value="key"):
            reward = RewardScene(self.app, g.ENEMY)
        self.app.push(reward)
        size = len(self.run.deck)
        choose = click(reward.card_row(reward.choices, 290)[0].center)
        reward.update(0.1)
        for event in (choose, key(pygame.K_ESCAPE), click(reward.buttons[0].rect.center)):
            self.app.top.handle(event)
            self.assertIs(self.app.top, reward)
            self.assertEqual(len(self.run.deck), size)
        reward.update(0.3)
        self.assertIsInstance(self.app.top, RelicOffer)
        self.app.top.handle(key(pygame.K_ESCAPE))
        self.assertIs(self.app.top, reward)
        reward.update(1)
        self.app.top.handle(choose)
        self.assertIsInstance(self.app.top, MapScene)
        self.assertEqual(len(self.run.deck), size + 1)

    def test_no_relic_allows_skip_immediately(self):
        with patch.object(self.run, "roll_relic", return_value=None):
            self.app.push(RewardScene(self.app, g.ENEMY))
        self.app.top.handle(key(pygame.K_ESCAPE))
        self.assertIsInstance(self.app.top, MapScene)

    def test_undo_and_clear_during_drag_do_not_leave_ink(self):
        for code in (pygame.K_z, pygame.K_c):
            pad = DrawingPad(self.app, None, None)
            for cancel in (True, False):
                pad.handle(click((500, 200)))
                if cancel:
                    pad.handle(key(code))
                pad.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(640, 400), buttons=(1, 0, 0)))
                pad.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(640, 400), button=1))
                self.assertEqual(pad.drawing().is_empty, cancel)
                self.assertEqual(pygame.mask.from_surface(pad.ink).count() == 0, cancel)

    def test_focus_loss_or_missed_release_finishes_only_visible_ink(self):
        motion = pygame.event.Event(pygame.MOUSEMOTION, pos=(640, 400), buttons=(0, 0, 0))
        for lost in (pygame.event.Event(pygame.WINDOWFOCUSLOST), motion):
            pad = DrawingPad(self.app, None, None)
            pad.handle(click((500, 200)))
            pad.handle(lost)
            self.assertEqual(pad.strokes, [])
            pad.handle(click((500, 200)))
            pad.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(600, 290), buttons=(1, 0, 0)))
            ink = pad.drawing().strokes
            pad.handle(lost)
            pad.handle(motion)
            self.assertIsNone(pad.cur)
            self.assertEqual(pad.strokes, ink)
            self.assertFalse(pad.drawing().is_empty)

    def test_invalid_relic_prediction_cannot_grant_or_retry(self):
        drawing = Drawing([[(60, 60, 0), (380, 300, 100), (180, 380, 180)]])
        with patch("game.scenes.drawing_pad.get_recognizer") as rec:
            rec.return_value.predict.return_value = RecognitionResult([("feather", 0.9)], {"feather": float("nan")})
            v = judge_relic(self.run, drawing, RELICS["feather"])
        self.assertEqual(v.status, "relic_fail")
        results = []
        pad = DrawingPad(self.app, None, None)
        pad.on_done = results.append
        self.app.push(pad)
        popup = QualityPopup(self.app, pad, v)
        self.app.push(popup)
        popup.handle(key(pygame.K_r))
        self.assertIs(self.app.top, popup)
        popup.handle(key(pygame.K_RETURN))
        self.assertEqual(results, [False])
        self.assertFalse(self.run.has_relic("feather"))

    def test_wrong_relic_class_fails_even_with_high_grade(self):
        drawing = Drawing([[(60, 60, 0), (380, 300, 100), (180, 380, 180)]])
        with patch("game.scenes.drawing_pad.get_recognizer") as rec, \
                patch("game.scenes.drawing_pad.get_reference", return_value={"median_strokes": 1}):
            rec.return_value.predict.return_value = RecognitionResult([("lightning", 0.9)], {"feather": 0.9})
            v = judge_relic(self.run, drawing, RELICS["feather"])
        self.assertIn(v.quality.grade, ("A", "S"))
        self.assertEqual(v.status, "relic_fail")

    def test_help_uses_current_redraw_threshold(self):
        help_scene = HelpOverlay(self.app)
        help_scene.tab = 5
        with patch.object(settings, "FAIL_SIMILARITY", 0.27):
            self.assertIn("Barely There (>=27%)", help_scene.text())
            self.assertIn("Below 27%", help_scene.text())

    def test_turn_events_apply_carry_and_delayed_hp_loss_once(self):
        scene = BattleScene(self.app, enemies=("crab",))
        b = scene.battle
        scene.wait = 0
        scene.queue.clear()
        e = b.enemies[0]
        old_hp = e.hp
        b.pending.append((e, B.CARDS["boomerang"]["delayed"][0], "boomerang"))
        shield = B.CARDS["wheel"]
        carry = int(shield["block"] * shield["block_carry"])
        b.block_carry = carry
        b.start_player_turn()
        scene.queue = b.pop_events()
        scene.update(0.01)
        self.assertEqual((scene.shown["e0"]["hp"], scene.shown["player"]["block"]), (old_hp, 0))
        with patch("game.scenes.battle_scene.ASSETS.doodle", return_value=pygame.Surface((4, 4))):
            for _ in range(100):
                scene.update(0.05)
                self.assertIn(scene.shown["e0"]["hp"], (old_hp, e.hp))
                self.assertIn(scene.shown["player"]["block"], (0, carry))
                if not scene.busy:
                    break
        self.assertFalse(scene.busy)
        self.assertEqual(scene.shown["e0"]["hp"], e.hp)
        self.assertEqual(scene.shown["player"]["block"], carry)

    def test_last_wait_syncs_before_unlocking_input(self):
        scene = BattleScene(self.app, enemies=("spider",))
        scene.queue.clear()
        scene.wait = 0.01
        scene.battle.player.hp -= 1
        scene.update(0.02)
        self.assertFalse(scene.busy)
        self.assertEqual(scene.shown["player"]["hp"], scene.battle.player.hp)


class BattleTests(unittest.TestCase):
    def battle(self, deck):
        b = Battle(RunState("mage", seed=1).make_player(), deck, ["spider"], seed=2, relics=["star"])
        b.start()
        return b

    def test_inspiration_copies_are_reusable_next_turn_only(self):
        b = self.battle(["inspiration"] * 2 + ["ice"] * 3)
        for _ in range(2):
            for _ in range(2):
                card = b.find_in_hand("inspiration")
                self.assertTrue(b.play(card))
                self.assertNotIn(card, b.hand)
            self.assertIsNone(b.find_in_hand("inspiration"))
            self.assertEqual((b.ap, len(b.hand)), (B.AP_PER_TURN + 2, 3))
            b.end_player_turn()

    def test_stale_card_cannot_spend_ap_or_replace_a_copy(self):
        b = self.battle(["ice"])
        actual = b.hand[0]
        for stale in (CardInst(999, "ice"), CardInst(actual.uid, "ice")):
            self.assertFalse(b.play(stale))
            self.assertEqual((b.ap, b.stats["cards"], b.hand), (B.AP_PER_TURN, 0, [actual]))

    def test_lethal_ice_reactions_count_without_new_statuses_or_overkill(self):
        for status, name in (("wet", "Chill"), ("chill", "Freeze")):
            b = self.battle(["ice"])
            e = b.enemies[0]
            e.hp = 1
            setattr(e.st, status, 1)
            b.play(b.hand[0])
            self.assertEqual((b.stats["damage"], b.stats["reactions"]), (1, 1))
            self.assertEqual([ev["amount"] for ev in b.events if ev["type"] == "damage"], [1])
            self.assertEqual([ev["name"] for ev in b.events if ev["type"] == "reaction"], [name])
            self.assertFalse(e.st.freeze)
            if status == "wet":
                self.assertFalse(e.st.chill)

    def test_player_and_snowman_damage_events_show_hp_actually_lost(self):
        b = self.battle([])
        b.snowman = Snowman("Snowman", 3)
        b.player.hp, b.player.block = 2, 4
        for _ in range(2):
            b.damage_player_side(b.enemies[0], 20)
        self.assertEqual([(ev["amount"], ev["blocked"]) for ev in b.events if ev["type"] == "damage"],
                         [(3, 0), (2, 4)])
