"""Gameplay values shared by the combat engine and in-game descriptions.

Card and status text in game/data uses these values when the modules load.
"""

AP_PER_TURN = 3
HAND_SIZE = 5
MIN_DECK_SIZE = 5  # Applies to card removal at shops and events.

CHARACTERS = {
    "hunter": dict(
        max_hp=30,
        starting_deck=("sword", "sword", "sword", "rifle", "boomerang", "cannon",
                       "wheel", "wheel", "wheel", "wheel"),
    ),
    "mage": dict(
        max_hp=24,
        starting_deck=("fire", "fire", "lightning", "lightning", "water", "water",
                       "ice", "ice", "cloud", "snowman"),
    ),
}

# Card text shows the first hit as the damage per hit. Keep all hits equal.
# Delayed hits land next turn. A fixed price marks a shop listing.
CARDS = {
    # Hunter
    "sword":       dict(cost=1, hits=(10,)),
    "rifle":       dict(cost=1, hits=(3, 3, 3, 3)),
    "boomerang":   dict(cost=1, hits=(4,), delayed=(6,), chances={"stun": 0.20}),
    "cannon":      dict(cost=1, hits=(8,), chances={"burn": 0.30}),
    "wheel":       dict(cost=1, block=6, block_carry=0.5),
    "axe":         dict(cost=2, hits=(10,), price=60),
    # Mage
    "fire":        dict(cost=1, hits=(7,), chances={"burn": 1.0}),
    "lightning":   dict(cost=1, hits=(7,), chances={"paralyze": 0.5}),
    "water":       dict(cost=1, hits=(3,), chances={"wet": 1.0}),
    "ice":         dict(cost=1, hits=(6,)),
    "cloud":       dict(cost=1, block=4),
    "snowman":     dict(cost=2, summon_hp=8),
    "inspiration": dict(cost=0, gain_ap=1, draw=2, price=55),
    # Shared shop cards
    "coffee":      dict(cost=1, gain_ap=1, price=40),
    "syringe":     dict(cost=1, heal=3, price=45),
}

# Enemy status durations count full rounds.
WET_TURNS = 2
CHILL_TURNS = 2
CHILL_DAMAGE_MULT = 0.5      # enemy attack damage multiplier while Chilled
BURN_DAMAGE = 2              # Burn damage per stack per turn
BURN_TURNS = 3               # turns each Burn stack lasts
BURN_MAX = 3
PARALYZE_FAIL = 0.5          # Paralyze: chance the next action fails
STUN_IMMUNE = 1              # turns of Stun immunity after a Stun
FREEZE_IMMUNE = 2            # turns of Freeze immunity after a Freeze

# Elemental reactions (Mage)
ELECTRO_MULT = 1.5           # Wet + Lightning: damage multiplier
MELT_BONUS = 5               # Chill + Fire: bonus damage

# Enemy actions follow the field order of game.data.enemies.Intent.
# Cycles repeat in order. Random patterns skip the previous action.


def attack(value, hits=1, name=""):
    return ("attack", value, hits, 0, name)


def block(value, name=""):
    return ("block", value, 1, 0, name)


def buff(value, name=""):
    return ("buff", value, 1, 0, name)


def attack_block(value, extra, name=""):
    return ("attack_block", value, 1, extra, name)


ENEMIES = {
    "spider": dict(hp=32, armor=0, mode="random", pattern=(
        attack(5, name="Bite"), attack(3, hits=2, name="Twin Fangs"), block(4, "Weave Web"))),
    "bat": dict(hp=20, armor=0, mode="random", pattern=(
        attack(2, hits=2, name="Dive"), attack(4, name="Screech"))),
    "crab": dict(hp=36, armor=2, mode="cycle", pattern=(
        attack(6, name="Pinch"), block(5, "Shell Up"), attack(4, name="Sweep"))),
    "snail": dict(hp=42, armor=1, mode="cycle", pattern=(
        attack(4, name="Slime"), block(7, "Hide in Shell"), attack(6, name="Ram"))),
    "skull": dict(hp=28, armor=1, mode="cycle", pattern=(
        buff(1, "Grudge"), attack(4, name="Gnaw"), attack(5, name="Bone Spike"))),
    # Elites
    "scorpion": dict(hp=75, armor=1, mode="cycle", pattern=(
        attack(7, name="Stinger"), attack(2, hits=3, name="Claw Flurry"), buff(2, "Brew Venom"),
        attack_block(5, 4, "Carapace Counter"))),
    "octopus": dict(hp=82, armor=1, mode="cycle", pattern=(
        attack(2, hits=4, name="Tentacle Frenzy"), block(8, "Ink Cloak"), attack(8, name="Crush"))),
    # Boss
    "dragon": dict(hp=140, armor=2, mode="cycle", pattern=(
        attack(8, name="Dragon Claw"), attack(3, hits=3, name="Tail Sweep"), attack_block(4, 9, "Scale Guard"),
        buff(1, "Roar"), attack(13, name="Dragon Breath"))),
}

# Each tuple is one possible group of enemies.
ENCOUNTERS = {
    "weak": [("spider",), ("bat", "bat"), ("snail",), ("crab",)],
    "normal": [("spider", "bat"), ("crab", "bat"), ("skull", "skull"), ("snail", "spider"), ("skull", "bat", "bat")],
    "elite": [("scorpion",), ("octopus",)],
    "boss": [("dragon",)],
}
WEAK_MAX_FLOOR = 2           # floors 1..N only use "weak" encounters, later floors use "normal"

# Non-boss stats scale by 1 + step * (floor - 1).
HP_SCALE_PER_FLOOR = 0.07
DMG_SCALE_PER_FLOOR = 0.05
BOSS_HP_SCALE_PER_EXTRA_LAYER = 0.05   # Only boss HP scales above four floors.

# Relics
RELIC_CHANCE = 0.70          # chance a relic appears after a won battle
RELIC_GRADES = ("S", "A")    # drawing grades that claim the relic
BANDAGE_HEAL = 3             # Bandage: heal after every won battle
HOURGLASS_SECONDS = 7.0      # Hourglass: Fluency time limit in seconds (normally FLUENCY_TIME_LIMIT)
CANDLE_BURN = 3              # Candle (Hunter): Burn damage per stack
STAR_REACTION_BONUS = 2      # Star (Mage): bonus damage on every elemental reaction

# The first matching threshold sets the label and bonus.
LIKENESS_TIERS = [(0.85, "Spot On", 1.20), (0.60, "True to Form", 1.10),        # Likeness -> value multiplier
                  (0.35, "Recognizable", 1.00), (0.0, "Barely There", 0.85)]
FLUENCY_TIERS = [(0.80, "Effortless", 0.20, 2), (0.50, "Smooth", 0.10, 1),      # Chance bonus or flat bonus
                 (0.0, "Hesitant", 0.0, 0)]
COMPOSITION_TIERS = [(0.80, "Masterful", 2), (0.50, "Well Placed", 1), (0.0, "Cramped", 0)]  # Composition -> extra Block
GRADES = [(0.85, "S"), (0.68, "A"), (0.45, "B"), (0.0, "C")]                     # overall score -> grade
GRADE_WEIGHTS = (0.6, 0.2, 0.2)     # weights of Likeness / Fluency / Composition in the overall score
FLUENCY_TIME_LIMIT = 4.0            # Fluency: finishing within this many seconds counts as fast

# Rewards, rest sites and shops
STARTING_GOLD = 99
REWARD_GOLD = (12, 22)              # gold for a normal win (random in range)
ELITE_REWARD_GOLD = (28, 40)        # gold for an elite win
ELITE_HEAL = 4                      # heal after an elite win
REWARD_CARD_CHOICES = 3             # card choices after a win
TREASURE_GOLD = (40, 75)            # treasure chest gold

REST_HEAL_PCT = 0.30                # Rest: heal this fraction of max HP
REST_MAX_HP = 2                     # Meditate: max HP +N

SHOP_CARD_COUNT = 2                 # number of regular cards in the shop
SHOP_CARD_PRICE = (42, 58)          # regular card price range (shop-only cards use "price" in CARDS above)
SHOP_DISCOUNT = 0.5                 # one random card per floor is discounted (0.5 = half price)
SHOP_REMOVE_PRICE = 50              # remove a card
SHOP_POTION_PRICE = 30              # potion price
SHOP_POTION_HEAL = 8                # potion heal

# Random events
EVENT_SPRING_HEAL = 8               # Ink Spring: heal from a sip
EVENT_SPRING_MAX_HP = 2             # Ink Spring: max HP +N from bottling it
EVENT_PAINTER_REMOVE_PRICE = 30     # Lost Painter: pay to remove a card
EVENT_CHEST_GOLD_CHANCE = 0.6       # Suspicious Chest: chance of gold (otherwise a fight)
EVENT_CHEST_GOLD = 50               # Suspicious Chest: gold
EVENT_SKETCHBOOK_GOLD = 35          # Sketchbook: take the coins
EVENT_SKETCHBOOK_HP_COST = 3        # Sketchbook: HP cost of practicing (gives a random card)
