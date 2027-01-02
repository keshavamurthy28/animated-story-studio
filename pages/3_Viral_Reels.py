import copy

import streamlit as st

from studio_core import GENRE_PRESETS, VIRAL_REEL_TEMPLATES
from studio_ui import init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">VIRAL REELS & SHORTS</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🔥 Viral Reels Templates</span></div>
        <span style="font-size:12px;">One-click Reels/Shorts presets: fast hooks, word-by-word captions, 2.8–3.5s pacing</span>
    </div>
    """,
    unsafe_allow_html=True,
)

for idx, (tpl_name, tpl) in enumerate(VIRAL_REEL_TEMPLATES.items()):
    with st.container(border=True):
        c1, c2 = st.columns([2.5, 1])
        with c1:
            st.markdown(f"#### {tpl_name}")
            st.caption(
                f"Hook: **{tpl['hook']}** • Captions: `{tpl['caption_style']}` • "
                f"Pacing: `{tpl['clip_duration']}s/clip` • Genre: `{tpl['genre']}`"
            )
        with c2:
            if st.button("⚡ Load into InShot Studio", key=f"vr_load_{idx}", type="primary", use_container_width=True):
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
                scenes_copy = [dict(s, duration=tpl["clip_duration"], trim_start=0.0, trim_end=0.0) for s in copy.deepcopy(g_data["scenes"])]
                st.session_state.scenes = scenes_copy
                st.session_state.images = []
                st.session_state.scene_videos = []
                st.session_state.audio_files = []
                st.session_state.active_scene_idx = 0
                st.success("Loaded! Open **2. Visual & AI Video Studio** in the sidebar to generate & export.")
