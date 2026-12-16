"""Placeholder recognizer: Quick, Draw! template matching (k nearest neighbours, zero training).

Lets the whole "draw -> recognize -> play card" loop run before your model is trained.
    1. For each category, a few hundred doodles that Google recognized serve as templates (data/quickdraw/simplified/)
    2. Cosine similarity between the player's drawing and every template; mean of the k best per category = category score
    3. softmax(category scores) = probabilities; held-out samples calibrate a 0~1 "similarity"
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from game.recognition.base import SCRIBBLE, Drawing, RecognitionResult, Recognizer
from game.recognition.preprocess import feature_vector, strokes_to_bitmap
from game.recognition.scribbles import scribble_bitmaps

CACHE_VERSION = 4


def iter_samples(path: Path, recognized_only: bool = True):
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if recognized_only and not d.get("recognized", True):
                continue
            yield d


def sample_feature(qd) -> np.ndarray:
    return feature_vector(strokes_to_bitmap(qd, 28, center=True))


class TemplateRecognizer(Recognizer):
    name = "template-knn"

    def __init__(self, categories: Sequence[str], data_dir: Path, cache_dir: Optional[Path] = None,
                 per_class: int = 700, calib: int = 120, k: int = 8, temperature: float = 0.018):
        super().__init__(sorted(categories))
        self.k, self.temperature = k, temperature
        self.data_dir = data_dir
        key = {"v": CACHE_VERSION, "cats": self.categories, "n": per_class, "c": calib, "k": k}
        cache = (cache_dir / "template_knn.npz") if cache_dir else None
        if not self._load_cache(cache, key):
            self._build(per_class, calib)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(cache, X=self.X, y=self.y, lo=self.lo, hi=self.hi, key=json.dumps(key))

    # ---------------------------------------------------------- build / cache
    def _load_cache(self, cache: Optional[Path], key) -> bool:
        if not cache or not cache.exists():
            return False
        try:
            z = np.load(cache, allow_pickle=False)
            if json.loads(str(z["key"])) != key:
                return False
            self.X, self.y, self.lo, self.hi = z["X"], z["y"], z["lo"], z["hi"]
            return True
        except (OSError, ValueError, KeyError):
            return False

    def _features(self, cat: str, count: int):
        if cat == SCRIBBLE:
            for bitmap in scribble_bitmaps(count, self.data_dir / "squiggle.ndjson"):
                yield feature_vector(bitmap)
            return
        path = self.data_dir / f"{cat}.ndjson"
        if not path.exists():
            raise FileNotFoundError(f"Missing data {path}: run python tools/download_quickdraw.py first")
        for d in iter_samples(path):
            yield sample_feature(d["drawing"])

    def _build(self, per_class: int, calib: int):
        feats, ys, held, held_y = [], [], [], []
        for ci, cat in enumerate(self.categories):
            for n, v in enumerate(self._features(cat, per_class + calib)):
                if n < per_class:
                    feats.append(v); ys.append(ci)
                else:
                    held.append(v); held_y.append(ci)
                if n + 1 >= per_class + calib:
                    break
        self.X = np.stack(feats).astype(np.float32)
        self.y = np.asarray(ys, dtype=np.int32)
        # calibration: lo = median score of other categories' drawings on this category (~ scribbles), hi = 85th percentile of real drawings of this category (~ drawn very well)
        S = np.stack([self._class_scores(v) for v in held])          # (n_held, C)
        hy = np.asarray(held_y)
        C = len(self.categories)
        self.lo = np.array([np.median(S[hy != c, c]) for c in range(C)], dtype=np.float32)
        self.hi = np.array([np.percentile(S[hy == c, c], 85) for c in range(C)], dtype=np.float32)

    # ---------------------------------------------------------- inference
    def _class_scores(self, f: np.ndarray) -> np.ndarray:
        with np.errstate(all="ignore"):
            sims = self.X @ f
        out = np.empty(len(self.categories), dtype=np.float32)
        for ci in range(len(self.categories)):
            s = sims[self.y == ci]
            kk = min(self.k, len(s))
            out[ci] = np.partition(s, -kk)[-kk:].mean()
        return out

    def predict_qd(self, qd, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        early = self.check_strokes(qd)
        if early is not None:
            return early
        scores = self._class_scores(sample_feature(qd))
        idx = self.candidate_indices(candidates)
        if not idx:
            return RecognitionResult([], {})
        s = scores[idx]
        p = np.exp((s - s.max()) / self.temperature)
        p /= p.sum()
        ranking = sorted(((self.categories[i], float(pi)) for i, pi in zip(idx, p)), key=lambda kv: -kv[1])
        sim = {self.categories[i]: float(np.clip((scores[i] - self.lo[i]) / max(self.hi[i] - self.lo[i], 1e-6), 0, 1))
               for i in idx}
        return RecognitionResult(ranking, sim)

    def predict(self, drawing: Drawing, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        return self.predict_qd(drawing.to_quickdraw(), candidates)
