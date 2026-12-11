"""Random events for "?" map nodes. Each option = (button text, effect key, argument). Effects are resolved in game/run_state.py.

Numbers are set in the "random events" section of config/balance.py.
"""
from config import balance as B

_chest_pct = round(B.EVENT_CHEST_GOLD_CHANCE * 100)

EVENTS = [
    {
        "id": "ink_spring", "title": "The Ink Spring",
        "text": "Deep in the cave lies a pool of black water, glittering ink swirling on its surface.\n"
                "They say one sip brings your drawings to life.",
        "options": [(f"Take a sip (heal {B.EVENT_SPRING_HEAL} HP)", "heal", B.EVENT_SPRING_HEAL),
                    (f"Bottle some up (+{B.EVENT_SPRING_MAX_HP} Max HP)", "max_hp", B.EVENT_SPRING_MAX_HP),
                    ("Leave", "none", 0)],
    },
    {
        "id": "lost_painter", "title": "The Lost Painter",
        "text": "A painter crouches in a corner, sighing over a pile of crumpled sketches.\n"
                "\"Spare me some coin and I'll erase a card you don't need.\"",
        "options": [(f"Pay {B.EVENT_PAINTER_REMOVE_PRICE} gold: remove a card", "remove_card", B.EVENT_PAINTER_REMOVE_PRICE),
                    ("Give him a doodle (+1 random card)", "add_card", 0),
                    ("Leave", "none", 0)],
    },
    {
        "id": "odd_chest", "title": "A Suspicious Chest",
        "text": "A chest sits in the middle of the path.\nSomething inside the keyhole seems to be... blinking.",
        "options": [(f"Open it ({_chest_pct}%: {B.EVENT_CHEST_GOLD} gold / {100 - _chest_pct}%: fight)", "gamble", 0),
                    ("Walk around it", "none", 0)],
    },
    {
        "id": "sketchbook", "title": "A Lost Sketchbook",
        "text": "A trampled sketchbook. The last page shows a little figure that looks a lot like you.\n"
                "A few coins are tucked between the pages.",
        "options": [(f"Take the coins (+{B.EVENT_SKETCHBOOK_GOLD} gold)", "gold", B.EVENT_SKETCHBOOK_GOLD),
                    (f"Practice drawing in it (lose {B.EVENT_SKETCHBOOK_HP_COST} HP, +1 random card)", "practice",
                     B.EVENT_SKETCHBOOK_HP_COST)],
    },
    {
        "id": "ambush", "title": "Ambush!",
        "text": "Eyes light up in the darkness. There's no way back.",
        "options": [("Fight", "fight", 0)],
    },
]
