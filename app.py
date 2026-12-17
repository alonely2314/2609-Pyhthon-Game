"""Standalone Streamlit prototype for timed drawing battles."""

import streamlit as st
from streamlit_drawable_canvas import st_canvas
from PIL import Image
import time
import random

st.set_page_config(page_title="AI Sketch Game", layout="wide")

LEVELS = {
    1: {"name": "Slime King", "hp": 100, "time": 60, "image": "images/slime.png"},
    2: {"name": "Shadow Knight", "hp": 150, "time": 70, "image": "images/kinght.png"},
    3: {"name": "Ancient Dragon", "hp": 250, "time": 90, "image": "images/dragon.png"},
}


def calculate_damage(img, boss_name):
    # The prototype uses random damage in place of a drawing score.
    return random.randint(20, 50)


def init_state():
    if "screen" not in st.session_state:
        st.session_state.screen = "home"
    if "level" not in st.session_state:
        st.session_state.level = 1
    if "boss_hp" not in st.session_state:
        st.session_state.boss_hp = {lvl: data["hp"] for lvl, data in LEVELS.items()}
    if "draw_count" not in st.session_state:
        st.session_state.draw_count = 0
    if "Start_time" not in st.session_state:
        st.session_state.Start_time = time.time()
    if "time_up" not in st.session_state:
        st.session_state.time_up = False


def start_level(lvl):
    st.session_state.level = lvl
    st.session_state.boss_hp[lvl] = LEVELS[lvl]["hp"]
    st.session_state.draw_count = 0
    st.session_state.Start_time = time.time()
    st.session_state.time_up = False
    st.session_state.screen = "playing"
    st.rerun()


def show_home():
    st.title("AI Sketch Game")

    _, play, _ = st.columns([1, 2, 1])
    with play:
        if st.button("Play", type="primary", use_container_width=True):
            st.session_state.screen = "level_select"
            st.rerun()


def show_level_select():
    st.title("Select a Level")

    cols = st.columns(len(LEVELS))
    for i, lvl in enumerate(LEVELS):
        with cols[i]:
            with st.container(border=True):
                st.subheader(f"Level {lvl}")
                # Each Start button needs a distinct Streamlit key.
                if st.button("Start", key=f"lvl_{lvl}", use_container_width=True):
                    start_level(lvl)

    st.divider()
    if st.button("← Back"):
        st.session_state.screen = "home"
        st.rerun()


@st.dialog("Time's Up!")
def show_time_up_popup(boss_name):
    st.write(f"**{boss_name}** escaped! Better luck next time.")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Try Again", type="primary", use_container_width=True):
            start_level(st.session_state.level)
    with col2:
        if st.button("Levels", use_container_width=True):
            st.session_state.time_up = False
            st.session_state.screen = "level_select"
            st.rerun()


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


# Refresh the countdown without rerunning the canvas.


@st.fragment(run_every=1)
def show_timer(limit_seconds, current_hp):
    if current_hp <= 0:
        return

    elapsed = int(time.time() - st.session_state.Start_time)
    remaining =  limit_seconds - elapsed

    if remaining > 0:
        st.metric("Time Left", f"{remaining}s")
    else:
        st.error("Time's Up! Boss escaped!")
        if not st.session_state.time_up:
            st.session_state.time_up = True
            st.rerun(scope="app")


def show_playing():
    lvl = st.session_state.level
    boss = LEVELS[lvl]

    col_back, col_title = st.columns([1, 3])
    with col_back:
        if st.button("← Levels"):
            st.session_state.screen = "level_select"
            st.rerun()
    with col_title:
        st.subheader(f"Level {lvl}")

    st.divider()
    left_col, right_col = st.columns(2)

    with left_col:
        stroke_width = st.slider("Brush size:", min_value=5, max_value=30, value=8)

        canvas_result = st_canvas(
            stroke_width=stroke_width,
            stroke_color="#FFFFFF",
            background_color="#000000",
            height=280,
            width=280,
            drawing_mode="freedraw",
            return_image_data=True,
            # A new key clears the canvas after an attack or a retry.
            key=f"canvas_{st.session_state.Start_time}_{st.session_state.draw_count}",
        )

        if st.button("Attack!", type="primary", disabled=st.session_state.time_up or st.session_state.boss_hp[lvl] == 0) and canvas_result.image_data is not None:
            img = Image.fromarray(canvas_result.image_data.astype("uint8"), "RGBA")
            st.session_state.draw_count += 1
            damage = calculate_damage(img, boss["name"])
            st.session_state.boss_hp[lvl] = max(0, st.session_state.boss_hp[lvl] - damage)
            st.toast(f"Dealt {damage} damage!")
            st.rerun()

    with right_col:
        with st.container(border=True):
            st.subheader(f"Boss: {boss['name']}")
            st.image(boss["image"], width=280)

            current_hp = st.session_state.boss_hp[lvl]
            hp_ratio = current_hp / boss["hp"]
            st.progress(hp_ratio, text=f"HP: {current_hp} / {boss['hp']}")
            st.write(f"Drawings used: **{st.session_state.draw_count}**")
            show_timer(boss["time"], current_hp)
    if current_hp == 0:
        show_victory_popup(boss["name"], st.session_state.draw_count, lvl)
    elif st.session_state.time_up:
        show_time_up_popup(boss["name"])


def main():
    init_state()

    if st.session_state.screen == "home":
        show_home()
    elif st.session_state.screen == "level_select":
        show_level_select()
    elif st.session_state.screen == "playing":
        show_playing()


main()
