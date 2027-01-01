import copy

import streamlit as st

from studio_core import VIRAL_REEL_TEMPLATES, download_media_or_youtube, generate_ai_script
from studio_ui import (
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
    render_scene_script_editor,
    render_sidebar,
    render_studio_css,
    render_visual_generation_and_timeline,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">VIRAL REELS & SHORTS REMIXER</div>
        <h2 style="margin:0;">🔥 Viral Reels Picker & Editor</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Pick a proven viral reel template or paste any social reel link/script → edit visuals, audio & transitions → download MP4.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("### Step 1: Pick a Viral Reel Template or Remix a Social Reel")
pick_tab, remix_tab = st.tabs(["🔥 Pick Viral Reel Template", "🌐 Import / Remix Social Reel"])

with pick_tab:
    tpl_names = list(VIRAL_REEL_TEMPLATES.keys())
    selected_tpl = st.selectbox("Choose a Trending Viral Reel Concept", tpl_names, key="viral_tpl_sel")
    tpl_data = VIRAL_REEL_TEMPLATES[selected_tpl]
    st.caption(f"Niche: **{tpl_data['niche']}** • Hook: **{tpl_data['hook']}** • Scenes: **{len(tpl_data['scenes'])}**")
    if st.button("⚡ Load This Viral Reel into Editor", type="primary", use_container_width=True):
        record_undo_step("Load Viral Template")
        st.session_state.scenes = copy.deepcopy(tpl_data["scenes"])
        st.session_state.top_hook_enabled = True
        st.session_state.top_hook_text = tpl_data["hook"]
        st.session_state.top_hook_highlights = tpl_data["highlights"]
        if tpl_data["style"] in st.session_state.animation_style_name or True:
            st.session_state.animation_style_name = tpl_data["style"]
        st.session_state.bgm_preset_name = tpl_data["bgm"]
        st.session_state.transition_name = tpl_data["transition"]
        st.session_state.gen_batch_id += 1
        st.success("Viral Reel template loaded! Customize scenes below or generate clips directly.")
        st.rerun()

with remix_tab:
    rc1, rc2 = st.columns(2)
    with rc1:
        social_url = st.text_input("Paste Viral Reel URL (YouTube Shorts / IG / TikTok / FB)", key="viral_url_in", placeholder="https://youtube.com/shorts/...")
        if st.button("📥 Download Social Reel Video to Timeline", use_container_width=True) and social_url.strip():
            with st.spinner("Fetching social reel..."):
                try:
                    vp = download_media_or_youtube(social_url, media_kind="video", prefix="viral_reel")
                    st.session_state.scene_videos.append(vp)
                    st.success("Social reel added to your Video Timeline below!")
                except Exception as exc:
                    st.error(f"Could not download URL: {exc}")
    with rc2:
        pasted_script = st.text_area("Or Paste Viral Reel Script / Caption to Rewrite", height=95, key="viral_paste_txt", placeholder="Paste caption or transcript to rewrite into an original monetizable reel...")
        if st.button("♻️ Rewrite into Original Viral Script", use_container_width=True) and pasted_script.strip():
            record_undo_step("Rewrite Viral Script")
            scenes_out, note = generate_ai_script(
                gemini_key=keys["gemini_key"],
                story_cmd="Rewrite this viral reel into an original high-retention script",
                num_scenes=max(3, len(st.session_state.scenes)),
                cast_list=st.session_state.cast,
                style_name=st.session_state.animation_style_name,
                source_inspiration=pasted_script,
                rewrite_original=True,
            )
            if scenes_out:
                st.session_state.scenes = scenes_out
                st.session_state.gen_batch_id += 1
                st.success(f"Rewrote into {len(scenes_out)} original scenes! ({note or 'Gemini AI'})")
                st.rerun()

st.divider()
st.markdown("### Step 2: Customize Scenes, Visuals & Video Clips")
render_scene_script_editor("viral")
render_visual_generation_and_timeline("viral", width, height, keys)

st.divider()
st.markdown("### Step 3: Voiceover, Music Mix, SFX & Transitions")
render_audio_mixer_and_captions("viral")

st.divider()
st.markdown("### Step 4: Render & Download Final Viral Reel")
render_final_export_panel("viral", width, height, out_prefix="Viral_Reel")
