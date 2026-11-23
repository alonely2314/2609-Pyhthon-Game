import streamlit as st
from streamlit_drawable_canvas import st_canvas
from PIL import Image

st.set_page_config(page_title="AI Sketch Game", layout="wide")

LEVELS = {
    1: {"name": "Slime King", "hp": 100, "image": "images/slime.png"},
    2: {"name": "Shadow Knight", "hp": 150, "image": "images/kinght.png"},
    3: {"name": "Ancient Dragon", "hp": 250, "image": "images/dragon.png"},
}


# ==========================================
# STATE INITIALIZATION
# ==========================================
def init_state():
    if "screen" not in st.session_state:
        st.session_state.screen = "home"
    if "level" not in st.session_state:
        st.session_state.level = 1
    if "boss_hp" not in st.session_state:
        st.session_state.boss_hp = {lvl: data["hp"] for lvl, data in LEVELS.items()}
    if "draw_count" not in st.session_state:
        st.session_state.draw_count = 0


# ==========================================
# SCREEN 1: HOME
# ==========================================
def show_home():
    st.title("AI Sketch Game")

    _, play, _ = st.columns([1, 2, 1])  # [1,2,1] means that 2 coulumn is twice size of other
    with play:
        if st.button("Play", type="primary", use_container_width=True):
            st.session_state.screen = "level_select"
            st.rerun()


# ==========================================
# SCREEN 2: LEVEL SELECT
# ==========================================
def show_level_select():
    st.title("Select a Level")

    cols = st.columns(len(LEVELS))
    for i, lvl in enumerate(LEVELS):
        with cols[i]:
            with st.container(border=True):  # creates a box for the level
                st.subheader(f"Level {lvl}")
                if st.button("Start", key=f"lvl_{lvl}", use_container_width=True):  # Without key, Streamlit gets confused because it sees three identical "Start" buttons and throws a Duplicate Element ID error
                    st.session_state.level = lvl
                    st.session_state.boss_hp[lvl] = LEVELS[lvl]["hp"]
                    st.session_state.draw_count = 0
                    st.session_state.screen = "playing"
                    st.rerun()

    st.divider()
    if st.button("← Back"):
        st.session_state.screen = "home"
        st.rerun()


# ==========================================
# SCREEN 3: PLAYING
# ==========================================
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

    # Canvas Region
    with left_col:
        stroke_width = st.slider("Brush size:", min_value=5, max_value=30, value=8)

        canvas_result = st_canvas(
            stroke_width=stroke_width,
            stroke_color="#FFFFFF",
            background_color="#000000",
            height=280,
            width=280,
            drawing_mode="freedraw",
            return_image_data=True,  # tells the canvas to send the actual pixels of your drawing back to Python (stored inside canvas_result.image_data).
            key="canvas",
        )

        if st.button("Attack!", type="primary") and canvas_result.image_data is not None:
            img = Image.fromarray(canvas_result.image_data.astype("uint8"), "RGBA")
            st.session_state.draw_count += 1

    # The Boss
    with right_col:
        with st.container(border=True):
            st.subheader(f"Boss: {boss['name']}")
            st.image(boss["image"], width=280)

            current_hp = st.session_state.boss_hp[lvl]
            hp_ratio = current_hp / boss["hp"]
            st.progress(hp_ratio, text=f"HP: {current_hp} / {boss['hp']}")
            st.write(f"Drawings used: **{st.session_state.draw_count}**")

    if current_hp == 0:
        st.success(f"You defeated {boss['name']} in {st.session_state.draw_count} drawings!")


# ==========================================
# MAIN APP ROUTER
# ==========================================
def main():
    init_state()

    if st.session_state.screen == "home":
        show_home()
    elif st.session_state.screen == "level_select":
        show_level_select()
    elif st.session_state.screen == "playing":
        show_playing()


main()
