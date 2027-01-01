import copy

import streamlit as st

from studio_core import VIRAL_REEL_TEMPLATES, download_media_or_youtube, generate_ai_script
from studio_ui import (
    button_selector,
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
    render_live_preview_panel,
    render_scene_script_editor,
    render_sidebar,
    render_studio_css,
    render_visual_generation_and_timeline,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "viral_tpl_sel" not in st.session_state:
    st.session_state.viral_tpl_sel = list(VIRAL_REEL_TEMPLATES.keys())[0]
if "character_bible" not in st.session_state:
    st.session_state.character_bible = (
        "Confident creator in dark streetwear, expressive hand gestures, consistent face & hair."
    )
if "place_bible" not in st.session_state:
    st.session_state.place_bible = (
        "Neon-lit rooftop balcony overlooking city traffic at night, rain reflections."
    )
if "visual_style_lock" not in st.session_state:
    st.session_state.visual_style_lock = (
        "High-retention animated reel, dynamic camera movement, crisp lighting, no watermarks."
    )

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">VIRAL REELS & SHORTS REMIXER</div>
        <h2 style="margin:0;">🔥 Viral Reels Picker & Live Studio</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Pick a viral reel template or import a social reel → lock character/place → edit & download MP4.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

main_col, preview_col = st.columns([1.65, 1.05])

with main_col:
    st.markdown("### Step 1: Pick a Viral Reel Template, Lock Cast/Place, or Remix")

    with st.expander("🎭 Character & Place Bible (Kept Across Template Loads & Rewrites)", expanded=False):
        rc_a, rc_b = st.columns(2)
        with rc_a:
            st.session_state.character_bible = st.text_area(
                "Character Description",
                value=st.session_state.character_bible,
                height=80,
                key="p2_char_bible",
            )
        with rc_b:
            st.session_state.place_bible = st.text_area(
                "Place / Background Description",
                value=st.session_state.place_bible,
                height=80,
                key="p2_place_bible",
            )
        st.session_state.visual_style_lock = st.text_input(
            "Style & Motion Lock",
            value=st.session_state.visual_style_lock,
            key="p2_style_lock",
        )

    pick_tab, remix_tab = st.tabs(["🔥 Pick Viral Reel Template", "🌐 Import / Remix Social Reel"])

    with pick_tab:
        tpl_names = list(VIRAL_REEL_TEMPLATES.keys())
        chosen_tpl = button_selector("Choose Trending Viral Reel", tpl_names, st.session_state.viral_tpl_sel, "vr_tpl", cols=2)
        if chosen_tpl != st.session_state.viral_tpl_sel:
            st.session_state.viral_tpl_sel = chosen_tpl
            st.rerun()

        tpl_data = VIRAL_REEL_TEMPLATES[st.session_state.viral_tpl_sel]
        st.caption(f"Niche: **{tpl_data['niche']}** • Hook: **{tpl_data['hook']}** • Scenes: **{len(tpl_data['scenes'])}**")
        keep_style = st.checkbox("Keep my sidebar Animation Style & Bible overrides", value=True, key="p2_keep_style")
        if st.button("⚡ Load This Viral Reel into Studio", type="primary", use_container_width=True):
            record_undo_step("Load Viral Template")
            loaded_scenes = copy.deepcopy(tpl_data["scenes"])
            for idx, sc in enumerate(loaded_scenes):
                if isinstance(sc, dict):
                    base_p = (sc.get("visual_prompt") or sc.get("prompt") or "").strip()
                    sc["character_desc"] = st.session_state.character_bible.strip()
                    sc["place_desc"] = st.session_state.place_bible.strip()
                    sc["compiled_prompt"] = (
                        f"{st.session_state.character_bible.strip()}. "
                        f"{st.session_state.place_bible.strip()}. "
                        f"Beat {idx + 1}: {base_p}. {st.session_state.visual_style_lock.strip()}"
                    ).strip()
            st.session_state.scenes = loaded_scenes
            st.session_state.top_hook_enabled = True
            st.session_state.top_hook_text = tpl_data["hook"]
            st.session_state.top_hook_highlights = tpl_data["highlights"]
            if not keep_style:
                st.session_state.animation_style_name = tpl_data["style"]
            st.session_state.bgm_preset_name = tpl_data["bgm"]
            st.session_state.transition_name = tpl_data["transition"]
            st.session_state.gen_batch_id = st.session_state.get("gen_batch_id", 0) + 1
            st.success("Viral Reel loaded! Preview updated on the right.")
            st.rerun()

    with remix_tab:
        rc1, rc2 = st.columns(2)
        with rc1:
            social_url = st.text_input(
                "Paste Viral Reel URL (YouTube Shorts / IG / TikTok / FB)",
                key="viral_url_in",
                placeholder="https://youtube.com/shorts/...",
            )
            if st.button("📥 Download Social Reel Video", use_container_width=True) and social_url.strip():
                with st.spinner("Fetching social reel..."):
                    try:
                        vp = download_media_or_youtube(social_url.strip(), media_kind="video", prefix="viral_reel")
                        st.session_state.scene_videos.append(vp)
                        st.success("Social reel added to your Video Timeline!")
                    except Exception as exc:
                        st.error(f"Could not download URL: {exc}")
        with rc2:
            pasted_script = st.text_area(
                "Or Paste Viral Reel Script / Caption to Rewrite",
                height=95,
                key="viral_paste_txt",
                placeholder="Paste caption or transcript to rewrite...",
            )
            if st.button("♻️ Rewrite into Original Viral Script", use_container_width=True) and pasted_script.strip():
                record_undo_step("Rewrite Viral Script")
                enriched = (
                    f"CHARACTER: {st.session_state.character_bible.strip()}\n"
                    f"PLACE: {st.session_state.place_bible.strip()}\n"
                    f"SOURCE: {pasted_script.strip()}"
                )
                cast_payload = st.session_state.get("cast") or [st.session_state.character_bible.strip()]
                scenes_out, note = generate_ai_script(
                    gemini_key=keys.get("gemini_key", ""),
                    story_cmd="Rewrite this viral reel into an original high-retention script",
                    num_scenes=max(3, len(st.session_state.get("scenes") or [])),
                    cast_list=cast_payload,
                    style_name=st.session_state.animation_style_name,
                    source_inspiration=enriched,
                    rewrite_original=True,
                )
                if scenes_out:
                    for idx, sc in enumerate(scenes_out):
                        if isinstance(sc, dict):
                            base_p = (sc.get("visual_prompt") or sc.get("prompt") or "").strip()
                            sc["compiled_prompt"] = (
                                f"{st.session_state.animation_style_name}. "
                                f"{st.session_state.character_bible.strip()}. "
                                f"{st.session_state.place_bible.strip()}. "
                                f"Scene {idx + 1}: {base_p}"
                            ).strip()
                    st.session_state.scenes = scenes_out
                    st.session_state.gen_batch_id = st.session_state.get("gen_batch_id", 0) + 1
                    st.success(f"Rewrote into {len(scenes_out)} original scenes! ({note or 'Gemini AI'})")
                    st.rerun()

    st.divider()
    st.markdown("### Step 2: Customize Scenes, Color Grade & Edit Video Clips")
    render_scene_script_editor("viral")
    render_visual_generation_and_timeline("viral", width, height, keys)

    st.divider()
    st.markdown("### Step 3: Voiceover, Music Mix, SFX & Transitions")
    render_audio_mixer_and_captions("viral")

    st.divider()
    st.markdown("### Step 4: Render & Download Final Viral Reel")
    render_final_export_panel("viral", width, height, out_prefix="Viral_Reel")

with preview_col:
    render_live_preview_panel("viral", width, height)
