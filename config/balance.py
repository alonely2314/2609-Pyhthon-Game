"""Balance sheet: every gameplay number lives in this one file.

Cards / characters / enemies / statuses / reactions / relics / drawing grades / gold & shop / events.
Non-numeric things (names, drawing tips, colors) stay in game/data/.
Numbers in card text, character blurbs and status descriptions are generated from the values here,
so you never need to edit the text after changing a number. Run the tests afterwards:  python -m unittest
"""

# ================================================================ turn
AP_PER_TURN = 3              # action points per turn
HAND_SIZE = 5                # cards drawn per turn
MIN_DECK_SIZE = 5            # a card can't be removed if the deck would drop below this size

# ================================================================ characters
CHARACTERS = {
    "hunter": dict(
        max_hp=60,
        starting_deck=("sword", "sword", "sword", "rifle", "boomerang", "cannon",
                       "wheel", "wheel", "wheel", "wheel"),
    ),
    "mage": dict(
        max_hp=45,
        starting_deck=("fire", "fire", "lightning", "lightning", "water", "water",
                       "ice", "ice", "cloud", "snowman"),
    ),
}

# ================================================================ cards
# cost         AP cost
# hits         damage of each hit dealt right away; (7, 7, 7, 7) = 4 hits
# delayed      damage dealt at the start of next turn
# block        Block gained; block_carry = fraction kept next turn (0.5 = half)
# summon_hp    HP of the summon
# chances      chance to apply a status (1.0 = always): burn / stun / paralyze / wet
# gain_ap/draw skill cards: gain AP / draw cards
# heal         skill cards: restore HP
# price        fixed shop price for shop-only cards (rule of thumb: 12~22 gold x 3 fights ~ 50; elite 28~40 x 1.5 ~ 50)
# Card text uses these numbers automatically; give every hit of a multi-hit card the same value (text shows the first)
CARDS = {
    # ---------------- Hunter
    "sword":       dict(cost=1, hits=(20,)),
    "rifle":       dict(cost=1, hits=(7, 7, 7, 7)),
    "boomerang":   dict(cost=1, hits=(8,), delayed=(12,), chances={"stun": 0.20}),
    "cannon":      dict(cost=1, hits=(15,), chances={"burn": 0.30}),
    "wheel":       dict(cost=1, block=12, block_carry=0.5),
    "axe":         dict(cost=2, hits=(12,), price=60),
    # ---------------- Mage
    "fire":        dict(cost=1, hits=(14,), chances={"burn": 1.0}),
    "lightning":   dict(cost=1, hits=(14,), chances={"paralyze": 0.5}),
    "water":       dict(cost=1, hits=(6,), chances={"wet": 1.0}),
    "ice":         dict(cost=1, hits=(12,)),
    "cloud":       dict(cost=1, block=8),
    "snowman":     dict(cost=2, summon_hp=15),
    "inspiration": dict(cost=0, gain_ap=1, draw=2, price=55),
    # ---------------- shared (sold in both characters' shops)
    "coffee":      dict(cost=1, gain_ap=1, price=40),          # exhausts when played and removes your debuffs
    "syringe":     dict(cost=1, heal=6, price=45),
}

# ================================================================ statuses (applied to enemies)
WET_TURNS = 2                # turns Wet lasts
CHILL_TURNS = 2              # turns Chill lasts
CHILL_DAMAGE_MULT = 0.5      # enemy attack damage multiplier while Chilled
BURN_DAMAGE = 4              # Burn damage per stack per turn
BURN_TURNS = 3               # turns each Burn stack lasts
BURN_MAX = 3                 # max Burn stacks
PARALYZE_FAIL = 0.5          # Paralyze: chance the next action fails
STUN_IMMUNE = 1              # turns of Stun immunity after a Stun
FREEZE_IMMUNE = 2            # turns of Freeze immunity after a Freeze

# ================================================================ elemental reactions (Mage)
ELECTRO_MULT = 1.5           # Wet + Lightning: damage multiplier
MELT_BONUS = 10              # Chill + Fire: bonus damage

# ================================================================ enemies
# Write each action pattern with these helpers:
#   attack(damage, hits=N)      attack
#   block(amount)               gain Block
#   buff(strength)              Strength +N (every later hit deals +N)
#   attack_block(damage, block) attack and gain Block
# mode: "cycle" = in order / "random" = random (never the same twice in a row)


def attack(value, hits=1, name=""):
    return ("attack", value, hits, 0, name)


def block(value, name=""):
    return ("block", value, 1, 0, name)


def buff(value, name=""):
    return ("buff", value, 1, 0, name)


def attack_block(value, extra, name=""):
    return ("attack_block", value, 1, extra, name)


ENEMIES = {
    "spider": dict(hp=64, armor=0, mode="random", pattern=(
        attack(9, name="Bite"), attack(5, hits=2, name="Twin Fangs"), block(8, "Weave Web"))),
    "bat": dict(hp=40, armor=0, mode="random", pattern=(
        attack(4, hits=2, name="Dive"), attack(7, name="Screech"))),
    "crab": dict(hp=72, armor=3, mode="cycle", pattern=(
        attack(11, name="Pinch"), block(10, "Shell Up"), attack(8, name="Sweep"))),
    "snail": dict(hp=84, armor=2, mode="cycle", pattern=(
        attack(7, name="Slime"), block(14, "Hide in Shell"), attack(13, name="Ram"))),
    "skull": dict(hp=56, armor=1, mode="cycle", pattern=(
        buff(3, "Grudge"), attack(8, name="Gnaw"), attack(10, name="Bone Spike"))),
    # ---------------- elites
    "scorpion": dict(hp=150, armor=2, mode="cycle", pattern=(
        attack(14, name="Stinger"), attack(5, hits=3, name="Claw Flurry"), buff(3, "Brew Venom"),
        attack_block(10, 8, "Carapace Counter"))),
    "octopus": dict(hp=168, armor=1, mode="cycle", pattern=(
        attack(4, hits=4, name="Tentacle Frenzy"), block(16, "Ink Cloak"), attack(17, name="Crush"))),
    # ---------------- Boss
    "dragon": dict(hp=300, armor=3, mode="cycle", pattern=(
        attack(16, name="Dragon Claw"), attack(6, hits=3, name="Tail Sweep"), attack_block(8, 18, "Scale Guard"),
        buff(3, "Roar"), attack(26, name="Dragon Breath"))),
}

# encounter pools: each fight picks one group at random from its pool
ENCOUNTERS = {
    "weak": [("spider",), ("bat", "bat"), ("snail",), ("crab",)],
    "normal": [("spider", "bat"), ("crab", "bat"), ("skull", "skull"), ("snail", "spider"), ("skull", "bat", "bat")],
    "elite": [("scorpion",), ("octopus",)],
    "boss": [("dragon",)],
}
WEAK_MAX_FLOOR = 2           # floors 1..N only use "weak" encounters, later floors use "normal"

# enemies get stronger higher up: multiplier = 1 + per-floor step x (floor - 1)
HP_SCALE_PER_FLOOR = 0.07
DMG_SCALE_PER_FLOOR = 0.05
BOSS_HP_SCALE_PER_EXTRA_LAYER = 0.05   # per map floor above 4, Boss HP +5% (Boss damage is not scaled)

# ================================================================ relics
RELIC_CHANCE = 0.70          # chance a relic appears after a won battle
RELIC_GRADES = ("S", "A")    # drawing grades that claim the relic
BANDAGE_HEAL = 6             # Bandage: heal after every won battle
HOURGLASS_SECONDS = 7.0      # Hourglass: Fluency time limit in seconds (normally FLUENCY_TIME_LIMIT)
CANDLE_BURN = 6              # Candle (Hunter): Burn damage per stack
STAR_REACTION_BONUS = 4      # Star (Mage): bonus damage on every elemental reaction

# ================================================================ drawing grades -> bonuses
# each tier: (score threshold, label, bonus)
LIKENESS_TIERS = [(0.85, "Spot On", 1.30), (0.60, "True to Form", 1.15),        # Likeness -> value multiplier
                  (0.35, "Recognizable", 1.00), (0.0, "Barely There", 0.85)]
FLUENCY_TIERS = [(0.80, "Effortless", 0.20, 3), (0.50, "Smooth", 0.10, 1),      # Fluency -> (proc chance bonus, +N per hit for cards without a chance effect)
                 (0.0, "Hesitant", 0.0, 0)]
COMPOSITION_TIERS = [(0.80, "Masterful", 5), (0.50, "Well Placed", 2), (0.0, "Cramped", 0)]  # Composition -> extra Block
GRADES = [(0.85, "S"), (0.68, "A"), (0.45, "B"), (0.0, "C")]                     # overall score -> grade
GRADE_WEIGHTS = (0.6, 0.2, 0.2)     # weights of Likeness / Fluency / Composition in the overall score
FLUENCY_TIME_LIMIT = 4.0            # Fluency: finishing within this many seconds counts as fast

# ================================================================ gold / rewards / shop / rest
STARTING_GOLD = 99
REWARD_GOLD = (12, 22)              # gold for a normal win (random in range)
ELITE_REWARD_GOLD = (28, 40)        # gold for an elite win
ELITE_HEAL = 8                      # heal after an elite win
REWARD_CARD_CHOICES = 3             # card choices after a win
TREASURE_GOLD = (40, 75)            # treasure chest gold

REST_HEAL_PCT = 0.30                # Rest: heal this fraction of max HP
REST_MAX_HP = 5                     # Meditate: max HP +N

SHOP_CARD_COUNT = 2                 # number of regular cards in the shop
SHOP_CARD_PRICE = (42, 58)          # regular card price range (shop-only cards use "price" in CARDS above)
SHOP_DISCOUNT = 0.5                 # one random card per floor is discounted (0.5 = half price)
SHOP_REMOVE_PRICE = 50              # remove a card
SHOP_POTION_PRICE = 30              # potion price
SHOP_POTION_HEAL = 15               # potion heal

# ================================================================ random events
EVENT_SPRING_HEAL = 15              # Ink Spring: heal from a sip
EVENT_SPRING_MAX_HP = 5             # Ink Spring: max HP +N from bottling it
EVENT_PAINTER_REMOVE_PRICE = 30     # Lost Painter: pay to remove a card
EVENT_CHEST_GOLD_CHANCE = 0.6       # Suspicious Chest: chance of gold (otherwise a fight)
EVENT_CHEST_GOLD = 50               # Suspicious Chest: gold
EVENT_SKETCHBOOK_GOLD = 35          # Sketchbook: take the coins
EVENT_SKETCHBOOK_HP_COST = 6        # Sketchbook: HP cost of practicing (gives a random card)
