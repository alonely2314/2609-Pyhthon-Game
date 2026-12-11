"""Export every card, character and enemy as PNG (assets/export/), for viewing or for a report.

    python tools/export_cards.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image                                       # noqa: E402

from config import settings                                 # noqa: E402
from game.data.cards import CARDS, cards_of                 # noqa: E402
from game.data.enemies import ENEMIES                       # noqa: E402
from game.drawing.reference import get_reference            # noqa: E402
from game.render import card_view, characters, doodle       # noqa: E402

OUT = settings.ASSETS / "export"


def main():
    (OUT / "cards").mkdir(parents=True, exist_ok=True)
    (OUT / "monsters").mkdir(parents=True, exist_ok=True)
    for cid in CARDS:
        card_view.card_image(cid, 300).save(OUT / "cards" / f"{CARDS[cid].owner}_{cid}.png")
    for owner in ("hunter", "mage"):
        cs = cards_of(owner)
        sheet = Image.new("RGBA", (len(cs) * 320 + 20, 470), (30, 42, 48, 255))
        for i, c in enumerate(cs):
            sheet.alpha_composite(card_view.card_image(c.id, 300), (20 + i * 320, 20))
        sheet.save(OUT / f"cards_{owner}.png")
        characters.DRAW[owner](0).resize((400, 580), Image.LANCZOS).save(OUT / f"character_{owner}.png")
    for e in ENEMIES.values():
        doodle.monster_image(get_reference(e.category, "monster")["drawing"], 360, 320, e.color).save(
            OUT / "monsters" / f"{e.id}.png")
    print(f"Exported to {OUT}")


if __name__ == "__main__":
    main()
