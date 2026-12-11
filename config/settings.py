"""Global settings: window, paths, colors, fonts, map options, recognizer choice.

All balance numbers (cards / characters / enemies / gold ...) live in config/balance.py; only "global" things go here.
"""
from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
DATA = ROOT / "data"
QUICKDRAW = DATA / "quickdraw"
QD_STROKES = QUICKDRAW / "simplified"        # stroke subset used by the game (card art / enemies / template recognizer)
QD_BITMAPS = QUICKDRAW / "numpy_bitmap"      # full 28x28 bitmaps (for training your own model)
CACHE = DATA / "cache"                       # auto-generated cache (safe to delete any time)
MODELS = ROOT / "models"                     # put your trained model here

# ---------------------------------------------------------------- window
TITLE = "Doodle Quest"
WIDTH, HEIGHT = 1280, 720
FPS = 60
TOPBAR_H = 58

# ---------------------------------------------------------------- fonts
FONT_BODY = FONTS / "PatrickHand-Regular.ttf"   # Patrick Hand: handwritten body text
FONT_TITLE = FONTS / "ZCOOLKuaiLe-Regular.ttf"  # ZCOOL KuaiLe: titles / numbers (hand-drawn look for Latin letters too)
FONT_FALLBACKS = [                              # tried in order if a font is missing
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]

# ---------------------------------------------------------------- colors (ink + paper + cave teal)
INK = (46, 38, 44)
INK_SOFT = (92, 80, 86)
PAPER = (231, 222, 203)
PAPER_MAP = (206, 198, 212)          # map paper: purple-grey
FRAME = (30, 42, 48)                 # frame / dark teal background
FRAME_LIGHT = (52, 70, 76)
TOPBAR = (40, 56, 62)
RED = (190, 56, 48)
RED_DARK = (128, 34, 30)
GOLD = (232, 176, 58)
GOLD_DARK = (160, 108, 30)
TEAL_DARK = (36, 92, 96)
SKY = (172, 206, 220)
VIOLET = (120, 96, 182)

ELEMENT_COLORS = {
    "fire": (226, 104, 40),
    "lightning": (150, 110, 230),
    "water": (60, 130, 210),
    "ice": (110, 200, 230),
    "cloud": (150, 170, 196),
    "snow": (200, 224, 240),
    "steel": (150, 150, 160),
    "gun": (120, 96, 70),
    "wood": (170, 120, 60),
    "blast": (210, 80, 50),
    "shield": (90, 150, 140),
    "idea": (214, 164, 48),
    "coffee": (140, 96, 62),
    "medic": (76, 156, 112),
}

# ---------------------------------------------------------------- gameplay
MAP_LAYERS_CHOICES = (4, 5, 6)       # number of map floors (excluding start and boss)
DEFAULT_MAP_LAYERS = 5

# ---------------------------------------------------------------- recognizer
# "auto"     : use your model if one is in models/, otherwise fall back to template matching
# "template" : always use Quick, Draw! template matching (zero-training baseline)
# "model"    : always use your model (MyModelRecognizer in models/my_model.py)
RECOGNIZER = "auto"
FAIL_SIMILARITY = 0.12               # below this similarity the drawing is "unrecognized" and costs no AP
