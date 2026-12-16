"""Doodle recognition. get_recognizer() picks the recognizer from config.settings.RECOGNIZER."""
from __future__ import annotations

import importlib.util
from typing import Optional

from config import settings
from game.data.cards import CARD_CATEGORIES
from game.data.relics import RELIC_CATEGORIES
from game.recognition.base import SCRIBBLE, Drawing, RecognitionResult, Recognizer

_instance: Optional[Recognizer] = None
# Append the rejection class so existing card/relic indices and random splits stay stable.
QUICKDRAW_CATEGORIES = sorted(set(CARD_CATEGORIES) | set(RELIC_CATEGORIES))
ALL_CATEGORIES = [*QUICKDRAW_CATEGORIES, SCRIBBLE]


def _load_user_model() -> Optional[Recognizer]:
    """Load MyModelRecognizer from models/my_model.py; returns None if it is not implemented / has no weights."""
    path = settings.MODELS / "my_model.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("user_model", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cls = getattr(mod, "MyModelRecognizer", None)
    if cls is None or not cls.is_available():
        return None
    return cls(ALL_CATEGORIES)


def get_recognizer() -> Recognizer:
    global _instance
    if _instance is None:
        mode = settings.RECOGNIZER
        rec = _load_user_model() if mode in ("auto", "model") else None
        if rec is None and mode == "model":
            raise RuntimeError("RECOGNIZER='model' but models/my_model.py is not available yet (see models/README.md)")
        if rec is None:
            from game.recognition.template_knn import TemplateRecognizer
            rec = TemplateRecognizer(ALL_CATEGORIES, settings.QD_STROKES, settings.CACHE)
        _instance = rec
    return _instance


__all__ = ["ALL_CATEGORIES", "QUICKDRAW_CATEGORIES", "SCRIBBLE", "Drawing", "RecognitionResult",
           "Recognizer", "get_recognizer"]
