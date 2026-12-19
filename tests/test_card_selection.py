"""Selected card draws must match. Free draws can still pick a card."""
import unittest
from unittest.mock import Mock, patch

import pygame

from game.combat.battle import CardInst
from game.drawing.quality import Quality
from game.recognition import Drawing, RecognitionResult
from game.run_state import RunState
from game.scenes.battle_scene import BattleScene
from game.scenes.drawing_pad import DrawingPad, QualityPopup, judge
from game.scenes.title import LoadingScene


class CardSelectionTests(unittest.TestCase):
    def setUp(self):
        self.app = Mock(run=RunState("hunter", seed=1))
        self.scene = BattleScene(self.app, enemies=("spider",))
        self.battle = self.scene.battle
        self.shield = CardInst(50, "wheel")
        self.sword = CardInst(51, "sword")
        self.battle.hand = [self.sword, CardInst(52, "sword"), self.shield]
        self.drawing = Drawing([[(90, 140, 0), (300, 90, 100), (170, 240, 200), (195, 230, 240)]])

    def verdict(self, chosen, category="sword", similarity=0.66):
        with patch("game.scenes.drawing_pad.get_recognizer") as rec, \
                patch("game.scenes.drawing_pad.get_reference", return_value={"median_strokes": 3}):
            other = "wheel" if category == "sword" else "sword"
            rec.return_value.predict.return_value = RecognitionResult(
                [(category, 0.41), ("boomerang", 0.29), ("rifle", 0.20), ("scribble", 0.06), (other, 0.04)],
                {category: similarity})
            result = judge(self.scene, self.drawing, chosen)
            rec.return_value.predict.assert_called_once_with(self.drawing, self.scene.candidates())
            return result

    def test_shield_recognized_as_sword_only_allows_redraw_or_cancel(self):
        v = self.verdict(self.shield)
        self.assertEqual(v.status, "fail")
        self.assertIsNone(v.card_id)
        self.assertIsNone(v.quality)
        self.assertEqual(v.result.top, "sword")
        self.assertIn("Shield", v.message)
        self.assertIn("Sword", v.message)
        for key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
            with self.subTest(key=key):
                pad = Mock()
                popup = QualityPopup(self.app, pad, v)
                self.assertEqual([b.text for b in popup.buttons], ["Redraw", "Cancel"])
                popup.confirm()
                self.app.pop.assert_not_called()
                popup.handle(pygame.event.Event(pygame.KEYDOWN, key=key))
                pad.clear.assert_called_once()
                pad.bs.cast.assert_not_called()
                self.app.pop.reset_mock()

    def test_invalid_model_scores_are_not_playable(self):
        for score in (float("nan"), float("inf"), -0.01, 1.01):
            v = self.verdict(self.sword, similarity=score)
            self.assertEqual(v.status, "fail")
            self.assertIsNone(v.card_id)
        with patch("game.scenes.drawing_pad.get_recognizer") as rec:
            rec.return_value.predict.return_value = RecognitionResult(
                [("sword", 0.9), ("wheel", float("nan"))], {"sword": 0.9})
            self.assertEqual(judge(self.scene, self.drawing, None).status, "fail")

    def test_cast_cannot_substitute_a_different_card_or_a_missing_copy(self):
        before = (self.battle.ap, self.battle.hand.copy(), self.battle.enemies[0].hp)
        for chosen in (self.shield, CardInst(99, "sword")):
            self.assertFalse(self.scene.cast("sword", Quality.neutral(), chosen))
        self.assertEqual((self.battle.ap, self.battle.hand, self.battle.enemies[0].hp), before)
        self.assertEqual(self.app.run.stats["drawings"], 0)

    def test_matching_card_requires_threshold_and_uses_selected_copy(self):
        chosen = self.battle.hand[1]
        self.assertEqual(self.verdict(chosen, similarity=0.2399).status, "fail")
        v = self.verdict(chosen, similarity=0.24)
        self.assertEqual(v.status, "ok")
        self.assertTrue(self.scene.cast(v.card_id, v.quality, v.chosen))
        self.assertEqual(self.battle.hand, [self.sword, self.shield])

    def test_shield_prompts_use_shield_but_load_wheel_reference(self):
        pad = DrawingPad(self.app, self.scene, self.shield)
        self.assertEqual(pad.title(), "Draw: shield")
        self.assertEqual(pad.category, "wheel")
        with patch("game.drawing.reference.get_reference") as get_reference:
            steps = dict(LoadingScene(self.app).steps)
            steps["Picking reference doodle · shield"]()
            get_reference.assert_called_once_with("wheel")

    def test_shield_matches_wheel_and_free_draw_can_still_play_sword(self):
        v = self.verdict(self.shield, "wheel")
        self.assertEqual(v.status, "ok")
        self.assertTrue(self.scene.cast(v.card_id, v.quality, v.chosen))
        self.assertNotIn(self.shield, self.battle.hand)
        free = self.verdict(None)
        self.assertEqual((free.status, free.card_id), ("ok", "sword"))
        self.assertTrue(self.scene.cast(free.card_id, free.quality, free.chosen))
        self.assertNotIn(self.sword, self.battle.hand)
