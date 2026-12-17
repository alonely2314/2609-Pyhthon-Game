"""Project paths, display settings, map length and drawing recognition."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
DATA = ROOT / "data"
QUICKDRAW = DATA / "quickdraw"
QD_STROKES = QUICKDRAW / "simplified"        # Art and kNN templates
QD_BITMAPS = QUICKDRAW / "numpy_bitmap"      # Training images only
CACHE = DATA / "cache"                       # Rebuilt on demand
MODELS = ROOT / "models"

TITLE = "Doodle Quest"
WIDTH, HEIGHT = 1280, 720
FPS = 60
TOPBAR_H = 58

FONT_BODY = FONTS / "PatrickHand-Regular.ttf"
FONT_TITLE = FONTS / "ZCOOLKuaiLe-Regular.ttf"
FONT_FALLBACKS = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]

INK = (46, 38, 44)
INK_SOFT = (92, 80, 86)
PAPER = (231, 222, 203)
PAPER_MAP = (206, 198, 212)
FRAME = (30, 42, 48)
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

MAP_LAYERS_CHOICES = (4, 5, 6)       # Excludes the start and boss nodes.
DEFAULT_MAP_LAYERS = 5

# Auto loads the CNN when weights are available and falls back to kNN.
# Set "model" to require the CNN or "template" to force kNN.
RECOGNIZER = "auto"
FAIL_SIMILARITY = 0.24               # A rejected card drawing costs no AP.
