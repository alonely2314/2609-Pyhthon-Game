"""Status descriptions (display only; logic in game/combat/status.py, numbers in config/balance.py)."""
from config import balance as B

_CHILL_PCT = round((1 - B.CHILL_DAMAGE_MULT) * 100)
_ELECTRO_DMG = round(B.CARDS["lightning"]["hits"][0] * B.ELECTRO_MULT)

STATUS_INFO = {
    "wet":      ("Wet", (60, 130, 210), f"Lasts {B.WET_TURNS} turns. No damage by itself; used to trigger reactions."),
    "chill":    ("Chill", (110, 200, 230), f"Attack damage -{_CHILL_PCT}% for {B.CHILL_TURNS} turns."),
    "burn":     ("Burn", (226, 104, 40), f"{B.BURN_DAMAGE} damage per stack each turn. Each stack lasts {B.BURN_TURNS} turns, "
                                         f"max {B.BURN_MAX} stacks."),
    "paralyze": ("Paralyze", (150, 110, 230), f"Next action has a {round(B.PARALYZE_FAIL * 100)}% chance to fail."),
    "stun":     ("Stun", (232, 176, 58), f"Skips its next action, then immune to Stun for {B.STUN_IMMUNE} turn(s)."),
    "freeze":   ("Freeze", (150, 220, 250), f"Skips its next action, then immune to Freeze for {B.FREEZE_IMMUNE} turn(s)."),
    "stun_immune":   ("Stun Immune", (150, 146, 150), "Can't be stunned right now."),
    "freeze_immune": ("Freeze Immune", (150, 146, 150), "Can't be frozen right now."),
    "strength": ("Strength", (190, 56, 48), "Each attack hit deals +N damage."),
}

REACTIONS = [
    ("Wet", "Ice", "Chill", f"enemy attacks -{_CHILL_PCT}% for {B.CHILL_TURNS} turns"),
    ("Wet", "Lightning", "Electro", f"Lightning damage x{B.ELECTRO_MULT:g} ({_ELECTRO_DMG}), Paralyze guaranteed"),
    ("Wet", "Fire", "Vaporize", "removes Wet, no Burn (a misplay)"),
    ("Chill", "Ice", "Freeze", "enemy skips its next action"),
    ("Chill", "Fire", "Melt", f"+{B.MELT_BONUS} damage, removes Chill"),
]
