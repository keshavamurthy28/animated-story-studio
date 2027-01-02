import copy

import streamlit as st

from studio_core import (
    ART_STYLES,
    GENRE_PRESETS,
    VIRAL_REEL_TEMPLATES,
    build_project_from_url_and_instruction,
)
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">VIRAL REELS & SHORTS CREATOR</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🔥 Viral Reels Studio</span></div>
        <span style="font-size:12px;">Paste Any URL or Topic + Tell Studio What To Do → Custom Viral Reel</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 1. CUSTOM URL / TOPIC + INSTRUCTION BUILDER (UNLIMITED) ---
st.markdown("### 🔗 Paste Any URL or Topic & Tell the Studio What To Do")
url_or_topic = st.text_input(
    "Video / Reel URL (YouTube / Shorts / IG / TikTok) OR Any Viral Topic",
    placeholder="https://www.youtube.com/watch?v=... OR 'Why 5 AM habits change your brain'",
    key="vr_url_topic",
)
user_instruction = st.text_area(
    "Tell the Studio What To Do",
    placeholder="e.g., Take the characters and dark moody style from this video and create a 4-scene Kannada motivational reel with fast 3s cuts and bold yellow captions.",
    height=75,
    key="vr_user_inst",
)

new_st = button_selector("Visual Style", list(ART_STYLES.keys()), st.session_state.art_style_name, "vr_style", cols=3)
if new_st != st.session_state.art_style_name:
    st.session_state.art_style_name = new_st
    st.rerun()

new_cm = button_selector("Viral Caption Style", ["Word-by-Word", "Phrase", "Off"], st.session_state.caption_mode, "vr_cm", cols=3)
if new_cm != st.session_state.caption_mode:
    st.session_state.caption_mode = new_cm
    st.rerun()

c1, c2, c3 = st.columns(3)
with c1:
    clip_pacing = st.slider("Clip Pacing (sec/scene)", 2.0, 5.0, 3.0, 0.2, key="vr_pace")
with c2:
    num_sc = st.slider("Number of Scenes", 2, 8, 4, key="vr_nsc")
with c3:
    custom_hook = st.text_input("Top Hook Banner", value=st.session_state.hook_text, key="vr_hook")

if st.button("🚀 Build Custom Viral Reel from URL / Instruction", type="primary"):
    if not url_or_topic.strip() and not user_instruction.strip():
        st.warning("Enter a URL, topic, or instruction first!")
    else:
        with st.spinner("Analyzing URL/instruction & building custom Viral Reel..."):
            cast_out, scenes_out, frames, src = build_project_from_url_and_instruction(
                url_or_topic=url_or_topic,
                instruction=user_instruction,
                art_style_name=st.session_state.art_style_name,
                gemini_keys=g_pool,
                num_scenes=int(num_sc),
            )
            for s in scenes_out:
                s["duration"] = float(clip_pacing)
            st.session_state.cast = cast_out
            st.session_state.scenes = scenes_out
            st.session_state.images = frames if frames else []
            st.session_state.scene_videos = []
            st.session_state.audio_files = []
            st.session_state.format_preset = "9:16 Reels / Shorts"
            st.session_state.hook_enabled = True
            st.session_state.hook_text = custom_hook
            st.session_state.active_scene_idx = 0
            st.success(f"Built {len(scenes_out)} viral scenes ({src})! Open **2. Visual & AI Video Studio** to generate & export.")

st.divider()

# --- 2. OPTIONAL QUICK-STARTER TEMPLATES ---
with st.expander("⚡ Optional Quick-Starter Viral Templates (Click any to load as starting point)", expanded=False):
    for idx, (tpl_name, tpl) in enumerate(VIRAL_REEL_TEMPLATES.items()):
        with st.container(border=True):
            st.markdown(f"**{tpl_name}** — Hook: `{tpl['hook']}` • `{tpl['clip_duration']}s/clip`")
            if st.button("⚡ Load Starter", key=f"vr_load_{idx}"):
                g_data = GENRE_PRESETS[tpl["genre"]]
                st.session_state.project_name = tpl_name.split("(")[0].strip()
                st.session_state.genre_name = tpl["genre"]
                st.session_state.art_style_name = g_data["style"]
                st.session_state.bgm_mood = g_data["bgm"]
                st.session_state.format_preset = "9:16 Reels / Shorts"
                st.session_state.caption_mode = tpl["caption_style"]
                st.session_state.hook_enabled = True
                st.session_state.hook_text = tpl["hook"]
                st.session_state.hook_highlights = tpl["highlights"]
                st.session_state.cast = copy.deepcopy(g_data["cast"])
                st.session_state.scenes = [dict(s, duration=tpl["clip_duration"], trim_start=0.0, trim_end=0.0) for s in copy.deepcopy(g_data["scenes"])]
                st.session_state.images = []
                st.session_state.scene_videos = []
                st.session_state.audio_files = []
                st.session_state.active_scene_idx = 0
                st.success("Starter loaded! Open **2. Visual & AI Video Studio** next.")
