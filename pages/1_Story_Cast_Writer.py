import copy
import os
import time

import streamlit as st
from PIL import Image

from studio_core import (
    ART_STYLES,
    GENRE_PRESETS,
    TTS_VOICES,
    generate_story_and_cast,
)
from studio_ui import init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">STEP 1 • STORY & CAST</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">📝 Story & Cast Writer</span></div>
        <span style="font-size:12px;">Enter a one-liner or pick a genre → Lock Cast Consistency → Go to Step 2</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 1. PROJECT & GENRE PRESETS ---
c1, c2, c3 = st.columns([1.6, 1.4, 1.2])
with c1:
    st.session_state.project_name = st.text_input("Project Title", value=st.session_state.project_name)
with c2:
    genre_keys = list(GENRE_PRESETS.keys())
    g_idx = genre_keys.index(st.session_state.genre_name) if st.session_state.genre_name in genre_keys else 0
    chosen_genre = st.selectbox("Genre Preset", genre_keys, index=g_idx)
    if chosen_genre != st.session_state.genre_name:
        st.session_state.genre_name = chosen_genre
with c3:
    style_keys = list(ART_STYLES.keys())
    s_idx = style_keys.index(st.session_state.art_style_name) if st.session_state.art_style_name in style_keys else 0
    st.session_state.art_style_name = st.selectbox("Art Style", style_keys, index=s_idx)

one_liner = st.text_area(
    "One-Liner Story Concept",
    value=GENRE_PRESETS[st.session_state.genre_name]["one_liner"],
    height=70,
    placeholder="e.g., A humble bakery girl spills coffee on a billionaire CEO...",
)
num_scenes = st.slider("Number of Scenes", 2, 8, len(st.session_state.scenes))

b1, b2 = st.columns(2)
with b1:
    if st.button("✨ Generate Script & Character Sheet", type="primary", use_container_width=True):
        with st.spinner("Building Character Consistency Sheet & Scenes..."):
            cast_out, scenes_out, src = generate_story_and_cast(
                gemini_keys=g_pool,
                one_liner=one_liner,
                genre_name=st.session_state.genre_name,
                art_style_name=st.session_state.art_style_name,
                num_scenes=int(num_scenes),
            )
            st.session_state.cast = cast_out
            st.session_state.scenes = scenes_out
            st.session_state.images = []
            st.session_state.scene_videos = []
            st.session_state.audio_files = []
            st.session_state.active_scene_idx = 0
            st.session_state.bgm_mood = GENRE_PRESETS[st.session_state.genre_name]["bgm"]
            st.success(f"Generated {len(scenes_out)} scenes & {len(cast_out)} locked character(s) via {src}!")
with b2:
    if st.button("⚡ Load Genre Preset Instantly", use_container_width=True):
        pr = GENRE_PRESETS[st.session_state.genre_name]
        st.session_state.cast = copy.deepcopy(pr["cast"])
        st.session_state.scenes = [dict(s, trim_start=0.0, trim_end=0.0) for s in copy.deepcopy(pr["scenes"])]
        st.session_state.art_style_name = pr["style"]
        st.session_state.bgm_mood = pr["bgm"]
        st.session_state.images = []
        st.session_state.scene_videos = []
        st.session_state.audio_files = []
        st.session_state.active_scene_idx = 0
        st.success("Preset loaded! Open Page 2 (Visual & AI Video Studio) next.")

st.divider()

# --- 2. CHARACTER CONSISTENCY SHEET (CAST LOCK) ---
st.markdown("### 🎭 Character Consistency Sheet (Cast Lock)")
st.caption("These exact character details & reference photos are injected into every scene prompt so faces and outfits stay consistent.")

if st.button("➕ Add Character"):
    st.session_state.cast.append({
        "name": f"Character {len(st.session_state.cast) + 1}",
        "age": "28",
        "outfit": "Modern cinematic outfit",
        "face": "Expressive eyes, detailed features",
        "voice": list(TTS_VOICES.keys())[0],
        "style_seed": 100 + len(st.session_state.cast) * 37,
        "ref_photo": "",
    })
    st.rerun()

for c_i, member in enumerate(st.session_state.cast):
    with st.expander(f"Character {c_i + 1}: {member['name']} (Seed: {member.get('style_seed', 101)})", expanded=(c_i == 0)):
        cc1, cc2, cc3 = st.columns([1.2, 1.8, 1.0])
        with cc1:
            member["name"] = st.text_input("Name", value=member["name"], key=f"c_name_{c_i}")
            member["age"] = st.text_input("Age", value=str(member.get("age", "28")), key=f"c_age_{c_i}")
            member["style_seed"] = st.number_input("Style Seed", 1, 99999, int(member.get("style_seed", 101)), key=f"c_seed_{c_i}")
        with cc2:
            member["face"] = st.text_input("Face & Hair Description", value=member.get("face", ""), key=f"c_face_{c_i}")
            member["outfit"] = st.text_input("Locked Outfit", value=member.get("outfit", ""), key=f"c_out_{c_i}")
            v_keys = list(TTS_VOICES.keys())
            v_idx = v_keys.index(member.get("voice")) if member.get("voice") in v_keys else 0
            member["voice"] = st.selectbox("Character Voice", v_keys, index=v_idx, key=f"c_v_{c_i}")
        with cc3:
            ref_up = st.file_uploader("Reference Face Photo", type=["png", "jpg", "jpeg", "webp"], key=f"c_ref_{c_i}")
            if ref_up is not None:
                os.makedirs("uploaded_studio_media", exist_ok=True)
                rp = os.path.join("uploaded_studio_media", f"cast_{c_i}_{int(time.time())}.png")
                Image.open(ref_up).convert("RGB").save(rp)
                member["ref_photo"] = rp
            if member.get("ref_photo") and os.path.exists(member["ref_photo"]):
                st.image(member["ref_photo"], width=110)

st.divider()

# --- 3. SCENE SCRIPT PREVIEW ---
st.markdown(f"### 📜 Scene Breakdown ({len(st.session_state.scenes)} Scenes)")
for i, sc in enumerate(st.session_state.scenes):
    with st.container(border=True):
        st.markdown(f"**Scene {i + 1}** • 🗣️ `{sc.get('speaker', '')}` • 🎭 `{sc.get('emotion', 'Dramatic')}` • 🎥 `{sc.get('motion', 'Slow Push-In')}` • 🔊 `{sc.get('sfx', 'None')}`")
        st.write(sc.get("narration", ""))
        st.caption(f"Visual: {sc.get('visual', '')}")

st.info("👉 Next Step: Open **2. Visual & AI Video Studio** in the sidebar to generate AI images, animate clips, add captions, and export your MP4!")
