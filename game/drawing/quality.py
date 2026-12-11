"""Three quality ratings after each drawing + their bonuses.

    Likeness     similarity from the model            -> value multiplier (damage / Block / Snowman HP)
    Fluency      economical strokes + drawing speed   -> proc chance bonus; cards without a chance effect get +N per hit
    Composition  good size and centered               -> extra Block
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from config.balance import (COMPOSITION_TIERS, FLUENCY_TIERS, FLUENCY_TIME_LIMIT, GRADE_WEIGHTS,  # noqa: F401
                            GRADES, HOURGLASS_SECONDS, LIKENESS_TIERS)
from game.data.cards import CardDef
from game.recognition.base import Drawing

# the tiers (threshold, label, bonus) are set in config/balance.py


@dataclass
class QualityDim:
    key: str
    name: str
    score: float            # 0~1
    word: str               # label
    bonus: str              # bonus description
    tier: int               # 0 = best


@dataclass
class Quality:
    dims: List[QualityDim] = field(default_factory=list)
    multiplier: float = 1.0      # Likeness: main value multiplier
    chance_bonus: float = 0.0    # Fluency: proc chance bonus
    flat_bonus: int = 0          # Fluency: +N per hit for cards without a chance effect
    extra_block: int = 0         # Composition: extra Block
    grade: str = "B"
    overall: float = 0.5

    @staticmethod
    def neutral() -> "Quality":
        return Quality()


def _tier(score, tiers):
    for i, t in enumerate(tiers):
        if score >= t[0]:
            return i, t
    return len(tiers) - 1, tiers[-1]


def _clip(x):
    return max(0.0, min(1.0, x))


def fluency_score(drawing: Drawing, ref_strokes: float, time_limit: float = FLUENCY_TIME_LIMIT) -> float:
    n = max(drawing.num_strokes, 1)
    ratio = n / max(ref_strokes, 1.0)
    economy = 1.0 if ratio <= 1.3 else _clip(1 - (ratio - 1.3) * 0.45)
    secs = drawing.duration_ms / 1000.0
    speed = 1.0 if secs <= time_limit else _clip(1 - (secs - time_limit) / 9.0)
    return 0.5 * economy + 0.5 * speed


def composition_score(drawing: Drawing) -> float:
    bb = drawing.bbox()
    if not bb:
        return 0.0
    W, H = drawing.canvas_size
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    cover = max(w / W, h / H)
    if cover < 0.4:
        size = _clip((cover - 0.12) / 0.28)
    elif cover > 0.95:
        size = 0.75
    else:
        size = 1.0
    cx, cy = (bb[0] + bb[2]) / 2 / W, (bb[1] + bb[3]) / 2 / H
    off = ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5
    center = _clip(1 - max(off - 0.06, 0) / 0.3)
    return 0.6 * size + 0.4 * center


def evaluate(drawing: Drawing, similarity: float, card: Optional[CardDef], ref_strokes: float,
             relics: Sequence[str] = ()) -> Quality:
    """card=None: not a card (a relic), only grade it with no card bonus. relics: relics that affect grading (Feather / Hourglass)."""
    q = Quality()
    has_chance = card is not None and any(p < 1.0 for p in card.chances.values())

    s1 = _clip(similarity)
    i1, t1 = _tier(s1, LIKENESS_TIERS)
    q.multiplier = t1[2]
    scales = card is not None and (card.kind != "skill" or card.heal > 0)   # Inspiration / Coffee have no value to scale
    q.dims.append(QualityDim("likeness", "Likeness", s1, t1[1], f"Values x{t1[2]:.2f}" if scales else "", i1))

    s2 = fluency_score(drawing, ref_strokes, HOURGLASS_SECONDS if "hourglass" in relics else FLUENCY_TIME_LIMIT)
    i2, t2 = _tier(s2, FLUENCY_TIERS)
    if "feather" in relics and i2 > 0:                    # relic: Feather, Fluency one tier higher
        i2 -= 1
        t2 = FLUENCY_TIERS[i2]
        s2 = max(s2, t2[0])
    if not scales:
        b2 = ""
    elif has_chance:
        q.chance_bonus = t2[2]
        b2 = f"Proc chance +{int(t2[2] * 100)}%"
    else:
        q.flat_bonus = t2[3]
        b2 = ("Damage per hit" if card.kind == "attack" else "Heal" if card.heal else "Block") + f" +{t2[3]}"
        if card is not None and card.kind == "summon":
            b2 = f"Snowman HP +{t2[3]}"
    q.dims.append(QualityDim("fluency", "Fluency", s2, t2[1], b2, i2))

    s3 = composition_score(drawing)
    i3, t3 = _tier(s3, COMPOSITION_TIERS)
    q.extra_block = t3[2]
    q.dims.append(QualityDim("composition", "Composition", s3, t3[1], f"Extra Block +{t3[2]}" if card else "", i3))

    w1, w2, w3 = GRADE_WEIGHTS
    q.overall = w1 * s1 + w2 * s2 + w3 * s3
    q.grade = _tier(q.overall, GRADES)[1][1]
    return q
