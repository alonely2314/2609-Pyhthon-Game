import itertools
import unittest

from config import settings
from game.data.cards import CARDS, cards_of
from game.drawing.quality import evaluate
from game.recognition import Drawing, get_recognizer
from game.recognition.template_knn import iter_samples


def as_drawing(qd, scale=1.5, t_step=15):
    t = 0
    strokes = []
    for xs, ys in qd:
        s = []
        for x, y in zip(xs, ys):
            s.append((x * scale + 30, y * scale + 30, t)); t += t_step
        strokes.append(s)
    return Drawing(strokes, (440, 440))


class RecognitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = get_recognizer()

    def test_held_out_accuracy_per_character(self):
        for owner in ("hunter", "mage"):
            cats = [c.category for c in cards_of(owner)]
            ok = n = 0
            for c in cats:
                for d in itertools.islice(iter_samples(settings.QD_STROKES / f"{c}.ndjson"), 1000, 1040):
                    r = self.rec.predict(as_drawing(d["drawing"]), cats)
                    ok += r.top == c; n += 1
            self.assertGreater(ok / n, 0.75, owner)

    def test_bitmap_format(self):
        d = next(iter_samples(settings.QD_STROKES / "sword.ndjson"))
        bm = as_drawing(d["drawing"]).to_bitmap()
        self.assertEqual(bm.shape, (28, 28))
        self.assertEqual(str(bm.dtype), "uint8")

    def test_quality_three_dims(self):
        d = next(iter_samples(settings.QD_STROKES / "wheel.ndjson"))
        q = evaluate(as_drawing(d["drawing"]), 0.9, CARDS["wheel"], 4)
        self.assertEqual([x.name for x in q.dims], ["Likeness", "Fluency", "Composition"])
        self.assertEqual(q.multiplier, 1.3)
        q2 = evaluate(as_drawing(d["drawing"]), 0.9, CARDS["boomerang"], 2)
        self.assertIn("Proc chance", q2.dims[1].bonus)


if __name__ == "__main__":
    unittest.main()
