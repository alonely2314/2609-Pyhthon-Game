"""The non-playable scribble label follows the drawing through training and gameplay."""
import contextlib
import io
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from config import settings
from game.data.cards import CARD_CATEGORIES
from game.data.relics import RELICS, RELIC_CATEGORIES
from game.recognition import ALL_CATEGORIES, SCRIBBLE, Drawing, RecognitionResult
from game.recognition.scribbles import make_scribbles, random_strokes
from game.recognition.template_knn import TemplateRecognizer
from game.scenes.drawing_pad import judge, judge_relic
from models.my_model import MyModelRecognizer
from tests.test_recognition import as_drawing
from tools.train_model import load_data, role_accuracy
from tools.train_windows import BitmapData, arguments, training_config, validate_resume


class ScribbleDataTests(unittest.TestCase):
    def test_extra_label_is_not_playable(self):
        self.assertEqual(ALL_CATEGORIES, sorted(set(CARD_CATEGORIES + RELIC_CATEGORIES)) + [SCRIBBLE])

    def test_unique_reproducible_nonblank_images(self):
        rows = make_scribbles(128)
        self.assertEqual((rows.dtype, rows.shape), (np.uint8, (128, 784)))
        self.assertTrue(rows.any(1).all())
        self.assertEqual(len(set(map(bytes, rows))), len(rows))
        np.testing.assert_array_equal(rows, make_scribbles(len(rows)))

    def test_both_training_paths_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            path = Path(tmp)
            with patch.object(settings, "QD_BITMAPS", path):
                legacy = load_data([SCRIBBLE], 36, 8, 6, seed=42)
            data = BitmapData(path, [SCRIBBLE], 36, 8, 6, 42)
            for key, count in (("train", 36), ("val", 8), ("test", 6)):
                self.assertEqual(len(data.splits[key]), count)
                self.assertEqual(legacy[key][0].shape, (count, 28, 28))
            self.assertEqual(len(np.unique(np.concatenate(list(data.splits.values()))[:, 1])), 50)
            config = training_config(arguments([]), data)
            data.arrays[0][0, 0] ^= 1
            with self.assertRaisesRegex(ValueError, "scribble_sha256"):
                validate_resume(config, training_config(arguments([]), data))

    def test_role_report_counts_false_rejections_without_counting_scribbles_as_cards(self):
        logits = np.array([[3, 0], [0, 3], [0, 3]])
        self.assertEqual(role_accuracy(["cloud", SCRIBBLE], logits, np.array([0, 0, 1])), {"mage": 0.5})


class ScribbleRecognitionTests(unittest.TestCase):
    def setUp(self):
        self.drawing = as_drawing(random_strokes(random.Random(31)))

    def test_cnn_and_template_keep_rejection_for_a_single_candidate(self):
        labels = ["cloud", "wheel", SCRIBBLE]
        scores = np.array([1., 0., 2.])
        with patch("numpy_cnn.NumpyCNN") as cnn:
            cnn.return_value.categories = labels
            cnn.return_value.forward.return_value = (scores[None], None)
            cnn.return_value.similarity.return_value = scores[None] / 2
            model = MyModelRecognizer(labels)
        template = TemplateRecognizer(labels, settings.QD_STROKES, per_class=4, calib=2)
        template._class_scores = Mock(return_value=np.array([scores[labels.index(c)] for c in template.categories]))
        for rec in (model, template):
            result = rec.predict(self.drawing, ["cloud"])
            self.assertEqual(result.top, SCRIBBLE)
            self.assertEqual(set(dict(result.ranking)), {"cloud", SCRIBBLE})
            self.assertAlmostEqual(sum(p for _, p in result.ranking), 1, places=6)
            self.assertIsNone(rec.predict(Drawing()).top)

    def test_single_segment_is_rejected_but_a_zigzag_reaches_the_classifier(self):
        rec = TemplateRecognizer(["lightning", SCRIBBLE], settings.QD_STROKES, per_class=4, calib=2)
        rec._class_scores = Mock(return_value=np.array([1., 0.]))
        for line in ([[0, 1], [0, 1]], [[0, 50, 150], [12, 12, 12]], [[55, 55], [0, 200]]):
            self.assertEqual(rec.predict(as_drawing([line])).top, SCRIBBLE)
        rec._class_scores.assert_not_called()
        zigzag = [[[200, 60, 140, 30], [0, 110, 110, 255]]]
        self.assertEqual(rec.predict(as_drawing(zigzag)).top, "lightning")
        rec._class_scores.assert_called_once()

    @patch("game.scenes.drawing_pad.get_recognizer")
    def test_reject_before_card_lookup_and_keep_relic_one_try(self, get_rec):
        get_rec.return_value.predict.return_value = RecognitionResult([(SCRIBBLE, 1.0)], {"star": 1.0})
        scene = Mock()
        verdict = judge(scene, self.drawing, None)
        self.assertEqual(verdict.status, "fail")
        self.assertIsNone(verdict.card_id)
        self.assertIsNone(verdict.quality)
        scene.card_for_category.assert_not_called()
        scene.battle.find_in_hand.assert_not_called()
        with patch("game.scenes.drawing_pad.get_reference", return_value={"median_strokes": 1}):
            relic = judge_relic(SimpleNamespace(relics=[]), self.drawing, RELICS["star"])
        self.assertEqual((relic.status, relic.similarity, relic.quality.grade), ("relic_fail", 0.0, "C"))
        self.assertEqual(judge(scene, Drawing(), None).status, "empty")
        self.assertEqual(get_rec.return_value.predict.call_count, 2)
