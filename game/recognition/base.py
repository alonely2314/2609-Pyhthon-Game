"""Recognition interface (reserved for your model).

The game only deals with these three things:
    Drawing            the player's strokes on the pad (with timestamps); converts to Quick, Draw! format / 28x28 bitmap
    RecognitionResult  model output: category ranking + similarity (0~1) for each category
    Recognizer         recognizer base class: predict(drawing, candidates) -> RecognitionResult

To plug in your own model: write a Recognizer subclass following models/my_model.py; nothing else in the game needs to change.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Point = Tuple[float, float, float]       # (x, y, t in ms)
SCRIBBLE = "scribble"


@dataclass
class Drawing:
    strokes: List[List[Point]] = field(default_factory=list)
    canvas_size: Tuple[int, int] = (440, 440)

    # ---------------------------------------------------------- basic info
    @property
    def is_empty(self) -> bool:
        return not any(len(s) > 1 for s in self.strokes)

    @property
    def num_strokes(self) -> int:
        return sum(1 for s in self.strokes if len(s) > 1)

    @property
    def duration_ms(self) -> float:
        ts = [p[2] for s in self.strokes for p in s]
        return (max(ts) - min(ts)) if ts else 0.0

    def bbox(self) -> Optional[Tuple[float, float, float, float]]:
        pts = [(p[0], p[1]) for s in self.strokes for p in s]
        if not pts:
            return None
        xs, ys = zip(*pts)
        return min(xs), min(ys), max(xs), max(ys)

    def xy_strokes(self) -> List[List[Tuple[float, float]]]:
        return [[(p[0], p[1]) for p in s] for s in self.strokes if len(s) > 1]

    # ---------------------------------------------------------- formats for the model
    def to_quickdraw(self) -> List[List[List[int]]]:
        """Quick, Draw! simplified format: [[[x...], [y...]], ...] (aligned to the top-left, scaled to 0-255, RDP-simplified)."""
        from game.recognition.preprocess import to_quickdraw_format
        return to_quickdraw_format(self.xy_strokes())

    def to_bitmap(self, size: int = 28, center: bool = True) -> np.ndarray:
        """size x size uint8 grayscale image, white lines on black, same format as one row of numpy_bitmap/*.npy reshaped to (28, 28)."""
        from game.recognition.preprocess import strokes_to_bitmap
        return strokes_to_bitmap(self.to_quickdraw(), size=size, center=center)


@dataclass
class RecognitionResult:
    ranking: List[Tuple[str, float]]                         # [(category, probability)], highest first
    similarity: Dict[str, float] = field(default_factory=dict)  # category -> similarity to that category, 0~1

    @property
    def top(self) -> Optional[str]:
        return self.ranking[0][0] if self.ranking else None

    def prob_of(self, category: str) -> float:
        return dict(self.ranking).get(category, 0.0)

    def similarity_of(self, category: str) -> float:
        """For models without a separate similarity, use the probability as the similarity."""
        return self.similarity.get(category, self.prob_of(category))


class Recognizer(ABC):
    name = "base"

    def __init__(self, categories: Sequence[str]):
        self.categories = list(categories)

    @abstractmethod
    def predict(self, drawing: Drawing, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        """Choose among candidates plus the rejection class, or all labels if candidates is None."""

    def candidate_indices(self, candidates: Optional[Sequence[str]]) -> List[int]:
        return [i for i, c in enumerate(self.categories)
                if candidates is None or c == SCRIBBLE or c in candidates]

    def check_strokes(self, qd) -> Optional[RecognitionResult]:
        """A single click or straight segment has no distinguishing shape after simplification."""
        if not qd:
            return RecognitionResult([])
        if SCRIBBLE in self.categories and len(qd) == 1 and len(qd[0][0]) == 2:
            return RecognitionResult([(SCRIBBLE, 1.0)])
        return None

    @staticmethod
    def softmax_ranking(scores: Dict[str, float]) -> List[Tuple[str, float]]:
        """Helper: normalize {category: score} into a probability ranking."""
        total = sum(max(v, 0.0) for v in scores.values()) or 1.0
        return sorted(((k, max(v, 0.0) / total) for k, v in scores.items()), key=lambda kv: -kv[1])
