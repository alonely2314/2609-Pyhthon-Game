"""[Reserved interface] Plug your trained model into the game.

Steps:
  1. Put the weights in models/weights/ (e.g. models/weights/doodle_cnn.pt)
  2. Implement the 3 TODOs below
  3. Once is_available() returns True, the game (settings.RECOGNIZER = "auto") switches to your model automatically

Input (pick one, all provided by Drawing):
  drawing.to_bitmap(28)     -> np.ndarray (28, 28) uint8, white lines on black, same as numpy_bitmap/*.npy
  drawing.to_quickdraw()    -> [[[x...], [y...]], ...] same as the "drawing" field in simplified/*.ndjson
  drawing.strokes           -> raw strokes [(x, y, t ms), ...] (for RNN / stroke-order models)

Output:
  RecognitionResult(ranking=[(category, probability), ... highest first], similarity={category: 0~1})
  similarity is optional (probability is used instead). Similarity drives the "Likeness" bonus, see game/drawing/quality.py.

Category names = Quick, Draw! categories (self.categories); the full list is ALL_CATEGORIES in game/recognition/__init__.py:
  card categories (game/data/cards.py) + relic categories (game/data/relics.py)
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from game.recognition.base import Drawing, RecognitionResult, Recognizer

WEIGHTS = Path(__file__).parent / "weights" / "doodle_cnn.pt"     # TODO 1: change to your weights file


class MyModelRecognizer(Recognizer):
    name = "my-model"

    @classmethod
    def is_available(cls) -> bool:
        return False   # TODO 2: change to `return WEIGHTS.exists()` once implemented

    def __init__(self, categories: Sequence[str]):
        super().__init__(categories)
        # TODO 3a: load the model, e.g.
        #   import torch
        #   self.net = torch.jit.load(str(WEIGHTS)).eval()
        # category names in the model's output order
        self.net = None

    def predict(self, drawing: Drawing, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        x = drawing.to_bitmap(28).astype(np.float32) / 255.0          # (28, 28), 0~1
        # TODO 3b: probs = self.net(x[None, None]) -> probability per category
        probs = {c: 1.0 / len(self.categories) for c in self.categories}
        if candidates:
            probs = {c: probs.get(c, 0.0) for c in candidates}
        return RecognitionResult(self.softmax_ranking(probs))
