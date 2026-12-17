"""Run the exported CNN on a player's drawing.

The softmax ranks the candidate labels, including scribble. Likeness uses
the calibrated cosine similarity to each class centroid.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from game.recognition.base import Drawing, RecognitionResult, Recognizer
from game.recognition.preprocess import strokes_to_bitmap

WEIGHTS = Path(__file__).parent / "weights" / "doodle_cnn.npz"


class MyModelRecognizer(Recognizer):
    name = "my-model"

    @classmethod
    def is_available(cls) -> bool:
        return WEIGHTS.exists()

    def __init__(self, categories: Sequence[str]):
        sys.path.insert(0, str(Path(__file__).parent))
        from numpy_cnn import NumpyCNN
        self.net = NumpyCNN(WEIGHTS)
        super().__init__(self.net.categories)  # Keep the label order used by the output layer.
        missing = sorted(set(categories) - set(self.net.categories))
        if missing:
            print(f"[my_model] Missing labels in {WEIGHTS.name}: {missing}\n"
                  "           Retrain with tools/train_model.py to include these labels.")

    def predict(self, drawing: Drawing, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        qd = drawing.to_quickdraw()
        early = self.check_strokes(qd)
        if early is not None:
            return early
        x = strokes_to_bitmap(qd).astype(np.float32)[None] / 255.0
        logits, emb = self.net.forward(x)
        sims = self.net.similarity(emb)[0]
        idx = self.candidate_indices(candidates)
        if not idx:
            return RecognitionResult([], {})
        z = logits[0, idx]
        p = np.exp(z - z.max())
        p /= p.sum()
        ranking = sorted(((self.categories[i], float(pi)) for i, pi in zip(idx, p)), key=lambda kv: -kv[1])
        return RecognitionResult(ranking, {self.categories[i]: float(sims[i]) for i in idx})
