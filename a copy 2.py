import base64
import os
import random
import time

from PIL import Image
import streamlit as st
import streamlit.components.v1 as components
from streamlit_drawable_canvas import st_canvas

# Must be the first Streamlit command; uses wide layout for side-by-side battle cards
st.set_page_config(page_title="AI Sketch Game", layout="wide")

# Custom HTML/JS component that returns True while the button is held down and False on release
_hold_button = components.declare_component(
    "hold_button",
    path=os.path.join(os.path.dirname(__file__), "hold_button"),
)

# --- Game Constants ---
PLAYER_MAX_HP = 100
MAX_HEALS = 3
MAX_HEAL_AMOUNT = 35
BOSS_ATTACK_DELAY = 3  # Seconds between each boss strike

LEVELS = {
    1: {"name": "Slime King", "hp": 100, "attack": 20, "time": 60, "image": "images/slime.png"},
    2: {"name": "Shadow Knight", "hp": 150, "attack": 30, "time": 70, "image": "images/kinght.png"},
    3: {"name": "Ancient Dragon", "hp": 250, "attack": 40, "time": 90, "image": "images/dragon.png"},
}

# Maps each loadout label to its st.session_state key
LOADOUT_SLOTS = [
    ("Weapon", "weapon_img"),
    ("Shield", "shield_img"),
    ("Potion", "potion_img"),
]


# --- Placeholder AI Scoring Functions (replace with trained model later) ---

def calculate_damage(img, boss_name):
    return random.randint(20, 50)


def calculate_shield_accuracy(img):
    return random.uniform(0.3, 0.95)


def calculate_heal_accuracy(img):
    return random.uniform(0.3, 0.95)


def get_boss_attack(boss, current_boss_hp):
    """Scale boss attack power up as its HP drops (enrage phases)."""
    hp_ratio = current_boss_hp / boss["hp"]
    if hp_ratio <= 0.25:
        return int(boss["attack"] * 2.0)  # 2x damage at <= 25% HP
    if hp_ratio <= 0.50:
        return int(boss["attack"] * 1.5)  # 1.5x damage at <= 50% HP
    return boss["attack"]


# --- Session State Management ---

def init_state():
    #Initialize all session state keys once without overwriting existing values on reruns
    defaults = {
        "screen": "home",
        "level": 1,
        "boss_hp": LEVELS[1]["hp"],
        "player_hp": PLAYER_MAX_HP,
        "heals_left": MAX_HEALS,
        "boss_turn_start": None,  # Timestamp of when the boss started charging its current attack
        "draw_count": 0,          # Total sketches saved in the current level
        "Start_time": None,       # None until player clicks "Done" in the initial canvas popup
        "time_up": False,
        "weapon_img": None,
        "shield_img": None,
        "potion_img": None,
        "shield_active": False,   # True while the player is holding down "Hold to Defend"
        "open_canvas": False,     # Auto-opens the drawing popup on entering a level
        "canvas_reset": 0,        # Incremented to change canvas key and clear the drawing surface
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def start_level(lvl):
    """Reset combat state for the selected level and jump to the playing screen."""
    st.session_state.update(
        {
            "level": lvl,
            "boss_hp": LEVELS[lvl]["hp"],
            "player_hp": PLAYER_MAX_HP,
            "heals_left": MAX_HEALS,
            "boss_turn_start": None,
            "draw_count": 0,
            "Start_time": None,
            "time_up": False,
            "screen": "playing",
            "weapon_img": None,
            "shield_img": None,
            "potion_img": None,
            "shield_active": False,
            "open_canvas": True,
            "canvas_reset": 0,
        }
    )
    st.rerun()


# --- Background & Styling Helpers ---

def set_background(image_path):
    """Inject full-page background image and translucent dark card styling via CSS."""
    with open(image_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode()

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: linear-gradient(rgba(0, 0, 0, 0.45), rgba(0, 0, 0, 0.45)),
                              url("data:image/png;base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            background-attachment: fixed;
        }}
        [data-testid="stHeader"] {{
            background: rgba(0, 0, 0, 0);
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: rgba(15, 18, 28, 0.78);
            border-radius: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# --- Screen 1: Home ---

def show_home():
    set_background("images/home_bg.png")
    st.title("AI Sketch Game")

    # Center the Play button using a [1, 2, 1] column ratio
    _, play, _ = st.columns([1, 2, 1])
    with play:
        if st.button("Play", type="primary", use_container_width=True):
            st.session_state.screen = "level_select"
            st.rerun()


# --- Screen 2: Level Select ---

def show_level_select():
    set_background("images/level_select_bg.png")
    st.title("Select a Level")

    cols = st.columns(len(LEVELS))
    for i, lvl in enumerate(LEVELS):
        with cols[i]:
            with st.container(border=True):
                st.subheader(f"Level {lvl}")
                # Unique key prevents Streamlit DuplicateElementId error across identical button labels
                if st.button("Start", type="primary", key=f"lvl_{lvl}", use_container_width=True):
                    start_level(lvl)

    st.divider()
    if st.button("← Back"):
        st.session_state.screen = "home"
        st.rerun()


# --- Popup Dialogs ---

def _game_over_buttons():
    """Shared Try Again / Levels buttons for Defeat and Time's Up popups."""
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Try Again", type="primary", use_container_width=True):
            start_level(st.session_state.level)
    with col2:
        if st.button("Levels", use_container_width=True):
            st.session_state.time_up = False
            st.session_state.screen = "level_select"
            st.rerun()


@st.dialog("Time's Up!")
def show_time_up_popup(boss_name):
    st.write(f"**{boss_name}** escaped! Better luck next time.")
    _game_over_buttons()


@st.dialog("Defeat!")
def show_defeat_popup(boss_name):
    st.error(f"**{boss_name}** defeated you!")
    _game_over_buttons()


@st.dialog("Victory!")
def show_victory_popup(boss_name, draw_count, lvl):
    st.success(f"You defeated **{boss_name}** in **{draw_count}** drawings!", icon="⚔️")

    next_lvl = lvl + 1
    col1, col2 = st.columns(2)
    with col1:
        if next_lvl in LEVELS:
            if st.button("Next Level →", type="primary", use_container_width=True):
                start_level(next_lvl)
        else:
            st.info("All levels cleared!", icon="🏆")
    with col2:
        if st.button("Levels", use_container_width=True):
            st.session_state.screen = "level_select"
            st.rerun()


@st.dialog("Draw Your Weapons & Shield")
def show_draw_popup():
    """Modal canvas where the player draws and saves Weapon, Shield, and Potion sketches."""
    st.caption("Draw a sketch, save it to a slot, then click Done to fight!")
    stroke_width = st.slider("Brush size:", min_value=5, max_value=30, value=8)

    # Changing the key via canvas_reset clears the drawing canvas after each save
    canvas_result = st_canvas(
        stroke_width=stroke_width,
        stroke_color="#FFFFFF",
        background_color="#000000",
        height=260,
        width=260,
        drawing_mode="freedraw",
        return_image_data=True,
        key=f"canvas_{st.session_state.Start_time}_{st.session_state.canvas_reset}",
    )

    # Save buttons rerun only this dialog fragment so the canvas clears without closing the popup
    cols = st.columns(len(LOADOUT_SLOTS))
    for i, (label, state_key) in enumerate(LOADOUT_SLOTS):
        with cols[i]:
            if st.button(f"Save {label}", use_container_width=True) and canvas_result.image_data is not None:
                st.session_state[state_key] = Image.fromarray(canvas_result.image_data.astype("uint8"), "RGBA")
                st.session_state.draw_count += 1
                st.session_state.canvas_reset += 1
                st.toast(f"{label} saved!")
                st.rerun(scope="fragment")

    saved = [f"{label} ✓" for label, key in LOADOUT_SLOTS if st.session_state[key] is not None]
    if saved:
        st.success("Saved: " + " | ".join(saved))

    # Require all three slots to be drawn before starting the fight
    all_drawn = len(saved) == len(LOADOUT_SLOTS)
    if not all_drawn:
        st.warning("Save a Weapon, Shield, and Potion before starting!")

    if st.button("Done — Ready to Fight!", type="primary", disabled=not all_drawn, use_container_width=True):
        # Start the level countdown only on the first Done click (reopening canvas won't reset it)
        if st.session_state.Start_time is None:
            st.session_state.Start_time = time.time()
        st.rerun()


# --- Live Countdown Fragments ---

@st.fragment(run_every=1)
def show_timer(limit_seconds, boss_hp, player_hp):
    """Independent 1-second level countdown that avoids rerunning the whole page each tick."""
    if boss_hp <= 0 or player_hp <= 0:
        return

    # Keep showing full time while the player is still drawing their initial loadout
    if st.session_state.Start_time is None:
        st.metric("Time Left", f"{limit_seconds}s")
        return

    remaining = limit_seconds - int(time.time() - st.session_state.Start_time)
    if remaining > 0:
        st.metric("Time Left", f"{remaining}s")
    else:
        st.error("Time's Up! Boss escaped!")
        if not st.session_state.time_up:
            st.session_state.time_up = True
            st.rerun(scope="app")  # Full app rerun needed to trigger the Time's Up dialog


@st.fragment(run_every=0.5)
def show_boss_attack_countdown(boss_name, current_boss_attack, game_over):
    """Live 0.5-second boss attack timer; applies shield reduction if Hold to Defend is active."""
    if game_over:
        st.info("Battle finished!")
        return

    if st.session_state.boss_turn_start is None:
        st.info("Ready! Attack, Heal, or hold Defend anytime.")
        return

    remaining = BOSS_ATTACK_DELAY - (time.time() - st.session_state.boss_turn_start)
    if remaining > 0:
        shield_note = " | 🛡️ Shielding!" if st.session_state.shield_active else ""
        st.warning(f"{boss_name} attacking in **{remaining:.1f}s** ({current_boss_attack} DMG)!{shield_note}")
    else:
        if st.session_state.shield_active and st.session_state.shield_img is not None:
            accuracy = calculate_shield_accuracy(st.session_state.shield_img)
            blocked = int(current_boss_attack * accuracy)
            damage_taken = max(0, current_boss_attack - blocked)
            st.toast(f"Shield ({accuracy * 100:.0f}%) blocked {blocked}! Took {damage_taken} DMG.")
        else:
            damage_taken = current_boss_attack
            st.toast(f"{boss_name} hit you for {damage_taken} DMG!")

        st.session_state.player_hp = max(0, st.session_state.player_hp - damage_taken)
        st.session_state.boss_turn_start = time.time()  # Start next boss attack cycle
        st.rerun(scope="app")


# ### Fighting Screen (Level) ###

def show_playing():
    lvl = st.session_state.level
    set_background(f"images/level{lvl}_bg.png")

    boss = LEVELS[lvl]
    current_boss_hp = st.session_state.boss_hp
    current_player_hp = st.session_state.player_hp
    current_boss_attack = get_boss_attack(boss, current_boss_hp)
    game_over = st.session_state.time_up or current_boss_hp == 0 or current_player_hp == 0

    col_back, col_title = st.columns([1, 3])
    with col_back:
        if st.button("← Levels"):
            st.session_state.screen = "level_select"
            st.rerun()
    with col_title:
        st.subheader(f"Level {lvl}")

    st.divider()
    left_col, right_col = st.columns(2)

    # Left column: Player sprite, HP bar, and stored-sketch action slots
    with left_col:
        show_boss_attack_countdown(boss["name"], current_boss_attack, game_over)

        with st.container():
            st.subheader("Player")
            st.image("images/player.png", width=260)
            st.progress(current_player_hp / PLAYER_MAX_HP, text=f"HP: {current_player_hp} / {PLAYER_MAX_HP}")

            weapon, shield, potion = st.columns(3)

            #  Attack slot
            with weapon:
                with st.container(border=True):
                    if st.session_state.weapon_img:
                        st.image(st.session_state.weapon_img, use_container_width=True)
                    else:
                        st.caption("No weapon")
                    atk_disabled = game_over or st.session_state.weapon_img is None
                    if st.button("Attack!", type="primary", disabled=atk_disabled, use_container_width=True):
                        damage = calculate_damage(st.session_state.weapon_img, boss["name"])
                        st.session_state.boss_hp = max(0, current_boss_hp - damage)
                        st.toast(f"Dealt {damage} damage!")
                        # Start boss attack loop on first action without resetting an active countdown
                        if st.session_state.boss_hp > 0 and st.session_state.boss_turn_start is None:
                            st.session_state.boss_turn_start = time.time()
                        st.rerun()

            #  Hold-to-Defend slot
            with shield:
                with st.container(border=True):
                    if st.session_state.shield_img:
                        st.image(st.session_state.shield_img, use_container_width=True)
                    else:
                        st.caption("No shield")
                    def_disabled = game_over or st.session_state.shield_img is None
                    is_holding = _hold_button(
                        label="Hold to Defend",
                        disabled=def_disabled,
                        key="hold_defend",
                        default=False,
                    )
                    st.session_state.shield_active = bool(is_holding) and not def_disabled

            # Potion / Heal slot (capped at MAX_HEALS uses per level)
            with potion:
                with st.container(border=True):
                    if st.session_state.potion_img:
                        st.image(st.session_state.potion_img, use_container_width=True)
                    else:
                        st.caption("No potion")
                    heal_disabled = (
                        game_over
                        or st.session_state.potion_img is None
                        or st.session_state.heals_left == 0
                        or current_player_hp == PLAYER_MAX_HP
                    )
                    if st.button(f"Heal ({st.session_state.heals_left}/{MAX_HEALS})", disabled=heal_disabled, use_container_width=True):
                        accuracy = calculate_heal_accuracy(st.session_state.potion_img)
                        healed = int(MAX_HEAL_AMOUNT * accuracy)
                        st.session_state.player_hp = min(PLAYER_MAX_HP, current_player_hp + healed)
                        st.session_state.heals_left -= 1
                        st.toast(f"Potion {accuracy * 100:.0f}%! Restored +{healed} HP.")
                        if st.session_state.boss_turn_start is None:
                            st.session_state.boss_turn_start = time.time()
                        st.rerun()

            if st.button("Open Canvas", disabled=game_over, use_container_width=True):
                show_draw_popup()

        # Auto-open drawing canvas once when entering a fresh level
        if st.session_state.open_canvas:
            st.session_state.open_canvas = False
            show_draw_popup()

    #  Boss sprite, HP bar, stats, and level timer
    with right_col:
        with st.container():
            st.subheader(f"Boss: {boss['name']}")
            st.image(boss["image"], width=260)
            st.progress(current_boss_hp / boss["hp"], text=f"HP: {current_boss_hp} / {boss['hp']}")
            st.write(f"Attack Power: **{current_boss_attack}** | Drawings used: **{st.session_state.draw_count}**")
            show_timer(boss["time"], current_boss_hp, current_player_hp)

    # End-of-battle popups
    if current_boss_hp == 0:
        show_victory_popup(boss["name"], st.session_state.draw_count, lvl)
    elif current_player_hp == 0:
        show_defeat_popup(boss["name"])
    elif st.session_state.time_up:
        show_time_up_popup(boss["name"])


# --- Main  ---

def main():
    init_state()

    if st.session_state.screen == "home":
        show_home()
    elif st.session_state.screen == "level_select":
        show_level_select()
    elif st.session_state.screen == "playing":
        show_playing()


main()
