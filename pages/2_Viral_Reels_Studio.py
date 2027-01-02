import copy

import streamlit as st

from studio_core import VIRAL_REEL_TEMPLATES, download_media_or_youtube, generate_ai_script
from studio_ui import (
    button_selector,
    init_studio_state,
    record_undo_step,
    render_inshot_studio,
    render_sidebar,
    render_studio_css,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "viral_tpl_sel" not in st.session_state:
    st.session_state.viral_tpl_sel = list(VIRAL_REEL_TEMPLATES.keys())[0]

st.markdown(
    """
    <div class="inshot-topbar">
        <div>
            <span class="inshot-pill">VIRAL REELS & SHORTS REMIXER</span>
            <span style="font-weight:700;font-size:17px;margin-left:8px;">🔥 Viral Reels Studio</span>
        </div>
        <span style="color:#9da7b3;font-size:12px;">Pick Viral Template or Import URL → Edit in InShot Workspace → Download MP4</span>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("🔥 Step 1: Pick a Viral Reel Template or Remix a Social Reel", expanded=True):
    pick_tab, remix_tab = st.tabs(["🔥 Viral Templates", "🌐 Import / Remix Social Reel"])
    with pick_tab:
        tpl_names = list(VIRAL_REEL_TEMPLATES.keys())
        chosen_tpl = button_selector("Choose Trending Viral Reel", tpl_names, st.session_state.viral_tpl_sel, "vr_tpl", cols=2)
        if chosen_tpl != st.session_state.viral_tpl_sel:
            st.session_state.viral_tpl_sel = chosen_tpl
            st.rerun()

        tpl_data = VIRAL_REEL_TEMPLATES[st.session_state.viral_tpl_sel]
        st.caption(f"Niche: **{tpl_data['niche']}** • Hook: **{tpl_data['hook']}** • Scenes: **{len(tpl_data['scenes'])}**")
        if st.button("⚡ Load This Viral Reel into Studio", type="primary", use_container_width=True):
            record_undo_step("Load Viral Template")
            st.session_state.scenes = copy.deepcopy(tpl_data["scenes"])
            st.session_state.top_hook_enabled = True
            st.session_state.top_hook_text = tpl_data["hook"]
            st.session_state.top_hook_highlights = tpl_data["highlights"]
            st.session_state.animation_style_name = tpl_data["style"]
            st.session_state.bgm_preset_name = tpl_data["bgm"]
            st.session_state.transition_name = tpl_data["transition"]
            st.session_state.preview_scene_idx = 0
            st.session_state.gen_batch_id += 1
            st.success("Viral Reel loaded into InShot Studio!")
            st.rerun()

    with remix_tab:
        rc1, rc2 = st.columns(2)
        with rc1:
            social_url = st.text_input("Paste Viral Reel URL (YouTube Shorts / IG / TikTok / FB)", key="viral_url_in", placeholder="https://youtube.com/shorts/...")
            if st.button("📥 Download Social Reel Video", use_container_width=True) and social_url.strip():
                with st.spinner("Fetching social reel..."):
                    try:
                        vp = download_media_or_youtube(social_url, media_kind="video", prefix="viral_reel")
                        st.session_state.scene_videos.append(vp)
                        st.success("Social reel added to timeline!")
                    except Exception as exc:
                        st.error(f"Could not download URL: {exc}")
        with rc2:
            pasted_script = st.text_area("Or Paste Viral Script / Caption to Rewrite", height=90, key="viral_paste_txt", placeholder="Paste caption or transcript to rewrite...")
            if st.button("♻️ Rewrite into Original Script", use_container_width=True) and pasted_script.strip():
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
                    st.session_state.preview_scene_idx = 0
                    st.session_state.gen_batch_id += 1
                    st.success(f"Rewrote into {len(scenes_out)} original scenes!")
                    st.rerun()

render_inshot_studio("viral", width, height, keys, out_prefix="Viral_Reel")
