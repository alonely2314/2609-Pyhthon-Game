"""Select reference drawings for the cards, enemies and drawing pad.

Rank Quick, Draw! samples by similarity to the category mean. The boomerang
uses a fixed outline so the animation and drawing guide share a single stroke.
"""
from __future__ import annotations

import json
from typing import Dict, Optional

import numpy as np

from config import settings
from game.recognition.preprocess import feature_vector, strokes_to_bitmap
from game.recognition.template_knn import iter_samples

CACHE_FILE = settings.CACHE / "reference.json"
CACHE_VERSION = 8
# Keep cards simple enough to copy. Monster art can use more detail.
STROKE_RANGE = {"card": (1, 6), "monster": (4, 12)}
# Zero-based ranks override the top match when another outline is clearer.
MONSTER_PICK = {"scorpion": 3, "dragon": 6, "bat": 5, "octopus": 1, "spider": 1, "crab": 2}
# Card ranks include the stroke-count penalty.
CARD_PICK = {"campfire": 9, "snowflake": 9, "cannon": 7, "rain": 4, "sword": 2,
             "key": 1, "bandage": 4, "feather": 4, "candle": 2,          # relics
             "axe": 5, "light bulb": 2, "coffee cup": 2, "syringe": 4}  # shop cards

# A single closed outline, starting at the left tip. Use the same stroke on
# the card, in the drawing demo and for both legs of the returning projectile.
BOOMERANG = [
    [[21, 7, 0, 2, 12, 28, 49, 73, 88, 101, 115, 155, 218, 247, 254, 255, 249,
      240, 228, 189, 142, 118, 103, 93, 81, 61, 41, 32, 21],
     [187, 182, 167, 148, 114, 76, 42, 12, 2, 0, 2, 22, 67, 93, 103, 115, 124,
      130, 129, 104, 74, 64, 63, 71, 89, 134, 176, 184, 187]]
]

_cache: Optional[Dict] = None


def _pick(category: str, style: str, scan: int = 800) -> Dict:
    lo, hi = STROKE_RANGE[style]
    manual = style == "monster" and category in MONSTER_PICK
    if manual:
        lo, hi = 5, 14
    samples, feats, counts = [], [], []
    for d in iter_samples(settings.QD_STROKES / f"{category}.ndjson"):
        counts.append(len(d["drawing"]))
        if lo <= len(d["drawing"]) <= hi:
            samples.append(d["drawing"])
            feats.append(feature_vector(strokes_to_bitmap(d["drawing"], 28)))
        if len(counts) >= scan:
            break
    if not samples:
        raise RuntimeError(f"No suitable reference drawing for {category}")
    F = np.stack(feats)
    mean = F.mean(0)
    mean /= np.linalg.norm(mean)
    with np.errstate(all="ignore"):
        score = F @ mean
    # Hand-picked monsters use the raw similarity ranking.
    if manual:
        best = int(np.argsort(-score)[MONSTER_PICK[category]])
        return {"drawing": samples[best], "median_strokes": float(np.median(counts)), "style": style}
    target = max(1.0, float(np.median(counts))) if style == "card" else max(5.0, float(np.median(counts)))
    n = np.array([len(s) for s in samples], dtype=np.float32)
    score = score - 0.015 * np.abs(n - target)
    best = int(np.argsort(-score)[CARD_PICK.get(category, 0)]) if style == "card" else int(np.argmax(score))
    return {"drawing": samples[best], "median_strokes": float(np.median(counts)), "style": style}


def _load() -> Dict:
    global _cache
    if _cache is None:
        _cache = {}
        if CACHE_FILE.exists():
            try:
                data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
                if data.get("v") == CACHE_VERSION:
                    _cache = data["items"]
            except (OSError, ValueError, KeyError):
                pass
    return _cache


def get_reference(category: str, style: str = "card") -> Dict:
    """Return the reference strokes, style and median stroke count used for grading."""
    if category == "boomerang" and style == "card":
        return {"drawing": BOOMERANG, "median_strokes": 1.0, "style": style}
    items = _load()
    key = f"{style}:{category}"
    if key not in items:
        items[key] = _pick(category, style)
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps({"v": CACHE_VERSION, "items": items}), encoding="utf-8")
    return items[key]
