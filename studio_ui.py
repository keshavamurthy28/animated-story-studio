import copy
import os
import time

import edge_tts
import streamlit as st
from PIL import Image

from studio_core import (
    ANIMATION_STYLES,
    DEFAULT_CAST,
    DEFAULT_SCENES,
    FORMAT_PRESETS,
    FREE_BGM_PRESETS,
    FREE_SFX_LIBRARY,
    MAX_HISTORY_STEPS,
    MOTION_CHOICES,
    MOTION_INTENSITY_CHOICES,
    SUBTITLE_POSITIONS,
    TRANSITION_CHOICES,
    TTS_VOICES,
    VIDEO_FX_CHOICES,
    _get_secret,
    build_25d_parallax_clip,
    download_media_or_youtube,
    generate_ai_keyframe,
    generate_true_ai_video_clip,
    render_final_video_pipeline,
    resolve_bgm_path,
    run_async,
)


def init_studio_state():
    defaults = {
        "cast": copy.deepcopy(DEFAULT_CAST),
        "scenes": copy.deepcopy(DEFAULT_SCENES),
        "images": [],
        "scene_videos": [],
        "audio_files": [],
        "gallery_images": [],
        "bgm_audio_path": "",
        "bgm_preset_name": "🎬 Dark Cinema Tension (Free Built-in)",
        "format_preset": "9:16 Reels / Shorts / Vertical Drama",
        "animation_style_name": list(ANIMATION_STYLES.keys())[0],
        "bg_fit_mode": "Crop Fill",
        "motion_strength_mode": MOTION_INTENSITY_CHOICES[0],
        "transition_name": TRANSITION_CHOICES[0],
        "transition_dur": 0.45,
        "editor_brightness": 1.0,
        "editor_contrast": 1.06,
        "editor_saturation": 1.08,
        "editor_video_fx": "None",
        "top_hook_enabled": True,
        "top_hook_text": "NEVER SPEAK FIRST IN AN ARGUMENT",
        "top_hook_highlights": "NEVER, FIRST",
        "subtitle_lang": "English",
        "subtitle_position": "Bottom",
        "subtitle_scale": 0.90,
        "voice_volume": 1.0,
        "bgm_volume": 0.24,
        "bgm_duck_enabled": True,
        "bgm_duck_volume": 0.08,
        "sfx_volume": 0.55,
        "lock_character_enabled": True,
        "use_same_face_all_scenes": False,
        "shared_face_cast_name": DEFAULT_CAST[0]["name"],
        "gen_batch_id": 0,
        "undo_stack": [],
        "redo_stack": [],
        "last_history_label": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def record_undo_step(label: str = "Edit"):
    snap = {
        "cast": copy.deepcopy(st.session_state.cast),
        "scenes": copy.deepcopy(st.session_state.scenes),
        "scene_videos": list(st.session_state.scene_videos),
    }
    st.session_state.undo_stack.append((label, snap))
    if len(st.session_state.undo_stack) > MAX_HISTORY_STEPS:
        st.session_state.undo_stack.pop(0)
    st.session_state.redo_stack.clear()
    st.session_state.last_history_label = label


def render_studio_css():
    st.markdown(
        """
        <style>
        html, body, [class*="css"] { font-size: 15px; }
        .stApp { background-color: #0b0f17; color: #f0f6fc; }
        .studio-banner {
            background: linear-gradient(120deg, #131b2e 0%, #1d263b 60%, #2a1b3d 100%);
            border: 1px solid #30363d;
            border-radius: 14px;
            padding: 14px 18px;
            margin-bottom: 14px;
        }
        .studio-badge {
            display: inline-block;
            background: linear-gradient(90deg, #ff2e63, #ff6b35);
            color: #ffffff;
            font-weight: 700;
            font-size: 11px;
            padding: 3px 10px;
            border-radius: 999px;
            margin-bottom: 6px;
        }
        .stButton > button {
            border-radius: 10px;
            padding: 0.55rem 0.95rem;
            font-weight: 600;
            min-height: 44px;
        }
        @media (max-width: 768px) {
            .studio-banner { padding: 12px 14px; }
            .stButton > button { width: 100%; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar():
    with st.sidebar:
        st.header("🎬 Studio Settings")
        st.session_state.format_preset = st.selectbox(
            "Output Video Format",
            list(FORMAT_PRESETS.keys()),
            index=list(FORMAT_PRESETS.keys()).index(st.session_state.format_preset),
        )
        width, height, ratio_str = FORMAT_PRESETS[st.session_state.format_preset]
        st.caption(f"Resolution: **{width} × {height}** (`{ratio_str}`)")

        st.session_state.animation_style_name = st.selectbox(
            "Visual / Animation Style",
            list(ANIMATION_STYLES.keys()),
            index=list(ANIMATION_STYLES.keys()).index(st.session_state.animation_style_name),
        )
        st.session_state.bg_fit_mode = st.selectbox(
            "Photo/Video Fit Mode",
            ["Crop Fill", "Blur Canvas"],
            index=["Crop Fill", "Blur Canvas"].index(st.session_state.bg_fit_mode),
        )

        with st.expander("🎨 Color Grading & Hook Banner", expanded=False):
            st.session_state.editor_brightness = st.slider("Brightness", 0.6, 1.5, st.session_state.editor_brightness, 0.02)
            st.session_state.editor_contrast = st.slider("Contrast", 0.6, 1.6, st.session_state.editor_contrast, 0.02)
            st.session_state.editor_saturation = st.slider("Saturation", 0.5, 1.8, st.session_state.editor_saturation, 0.02)
            st.session_state.editor_video_fx = st.selectbox(
                "Global Filter / FX",
                VIDEO_FX_CHOICES,
                index=VIDEO_FX_CHOICES.index(st.session_state.editor_video_fx)
                if st.session_state.editor_video_fx in VIDEO_FX_CHOICES
                else 0,
            )
            st.session_state.top_hook_enabled = st.checkbox("Top Hook Banner", value=st.session_state.top_hook_enabled)
            if st.session_state.top_hook_enabled:
                st.session_state.top_hook_text = st.text_input("Hook Banner Text", value=st.session_state.top_hook_text)
                st.session_state.top_hook_highlights = st.text_input("Yellow Highlight Words", value=st.session_state.top_hook_highlights)

        with st.expander("🔑 Optional Free AI Keys ($0)", expanded=False):
            st.caption("Works 100% free without keys using Pollinations + 2.5D Motion + Edge-TTS. Add free keys for Gemini/Veo/HF.")
            gemini_key = st.text_input("Gemini API Key (Free Tier)", value=_get_secret("GEMINI_API_KEY"), type="password")
            hf_token = st.text_input("Hugging Face Token (Free)", value=_get_secret("HF_TOKEN"), type="password")
            cf_account_id = st.text_input("Cloudflare Account ID", value=_get_secret("CF_ACCOUNT_ID"), type="password")
            cf_api_token = st.text_input("Cloudflare API Token", value=_get_secret("CF_API_TOKEN"), type="password")
            fal_key = st.text_input("fal.ai Key (Optional)", value=_get_secret("FAL_KEY"), type="password")

    return width, height, {
        "gemini_key": gemini_key,
        "hf_token": hf_token,
        "cf_account_id": cf_account_id,
        "cf_api_token": cf_api_token,
        "fal_key": fal_key,
    }


def render_scene_script_editor(key_prefix: str):
    cast_names = [c["name"] for c in st.session_state.cast] or [DEFAULT_CAST[0]["name"]]
    batch = st.session_state.gen_batch_id

    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.caption(f"Editing **{len(st.session_state.scenes)}** scenes. Modify dialogue, visuals, motion, or SFX.")
    with col_b:
        if st.button("➕ Add Scene", key=f"{key_prefix}_add_sc", use_container_width=True):
            record_undo_step("Add Scene")
            st.session_state.scenes.append({
                "speaker": cast_names[0],
                "narration": "New dramatic line for this scene.",
                "kannada_narration": "ಹೊಸ ದೃಶ್ಯದ ಸಂಭಾಷಣೆ.",
                "emotion": "Dramatic",
                "motion": "Zoom In",
                "action_motion": "Smooth cinematic push-in",
                "suggested_fx": "None",
                "suggested_sfx": "None",
                "visual": "Dramatic cinematic scene with rich lighting, 8k",
                "trim_start": 0.0,
                "trim_end": 0.0,
            })
            st.rerun()

    for i, sc in enumerate(st.session_state.scenes):
        with st.expander(f"Scene {i + 1} — 🗣️ {sc.get('speaker', cast_names[0])}", expanded=(i == 0)):
            c1, c2 = st.columns(2)
            with c1:
                cur_sp = sc.get("speaker", cast_names[0])
                sp_idx = cast_names.index(cur_sp) if cur_sp in cast_names else 0
                sc["speaker"] = st.selectbox("Voice / Speaker", cast_names, index=sp_idx, key=f"{key_prefix}_spk_{batch}_{i}")
                sc["narration"] = st.text_area("English Narration / Caption", value=sc.get("narration", ""), key=f"{key_prefix}_nar_{batch}_{i}", height=75)
                sc["kannada_narration"] = st.text_area("Kannada Caption (Optional)", value=sc.get("kannada_narration", ""), key=f"{key_prefix}_kn_{batch}_{i}", height=68)
            with c2:
                sc["visual"] = st.text_area("AI Image / Scene Visual Prompt", value=sc.get("visual", ""), key=f"{key_prefix}_vis_{batch}_{i}", height=75)
                m1, m2, m3 = st.columns(3)
                with m1:
                    cur_m = sc.get("motion", "Zoom In")
                    sc["motion"] = st.selectbox("Motion", MOTION_CHOICES, index=MOTION_CHOICES.index(cur_m) if cur_m in MOTION_CHOICES else 0, key=f"{key_prefix}_mot_{batch}_{i}")
                with m2:
                    cur_fx = sc.get("suggested_fx", "None")
                    sc["suggested_fx"] = st.selectbox("Filter/FX", VIDEO_FX_CHOICES, index=VIDEO_FX_CHOICES.index(cur_fx) if cur_fx in VIDEO_FX_CHOICES else 0, key=f"{key_prefix}_fx_{batch}_{i}")
                with m3:
                    sfx_keys = list(FREE_SFX_LIBRARY.keys())
                    cur_sfx = sc.get("suggested_sfx", "None")
                    sc["suggested_sfx"] = st.selectbox("Scene SFX", sfx_keys, index=sfx_keys.index(cur_sfx) if cur_sfx in sfx_keys else 0, key=f"{key_prefix}_sfx_{batch}_{i}")


def render_visual_generation_and_timeline(key_prefix: str, width: int, height: int, keys: dict):
    eng1, eng2, eng3 = st.columns(3)
    with eng1:
        img_engine = st.selectbox(
            "Image Generator (Free)",
            [
                "Pollinations (Free No-Key)",
                "Gemini Image (Best Consistency)",
                "Hugging Face (FLUX.1-schnell)",
                "Cloudflare Workers AI (FLUX)",
            ],
            key=f"{key_prefix}_img_eng",
        )
    with eng2:
        vid_engine = st.selectbox(
            "Motion Video Engine",
            [
                "Smooth 2.5D Cinema Motion (Instant Free)",
                "Auto (Google Veo 2 -> HF Wan 2.1 -> 2.5D Motion)",
                "Google Veo 2.0",
                "Hugging Face Video (Wan 2.1 I2V)",
            ],
            key=f"{key_prefix}_vid_eng",
        )
    with eng3:
        clip_sec = st.slider("Scene Duration (sec)", 2.5, 6.0, 4.0, 0.5, key=f"{key_prefix}_clip_sec")

    st.session_state.motion_strength_mode = st.selectbox(
        "Camera Motion Strength",
        MOTION_INTENSITY_CHOICES,
        index=MOTION_INTENSITY_CHOICES.index(st.session_state.motion_strength_mode),
        key=f"{key_prefix}_mot_str",
    )

    if st.button("🚀 Generate AI Visuals & Motion Clips for All Scenes", type="primary", key=f"{key_prefix}_gen_vids", use_container_width=True):
        record_undo_step("Generate Scene Clips")
        os.makedirs("generated_keyframes", exist_ok=True)
        os.makedirs("generated_videos", exist_ok=True)
        style_desc = ANIMATION_STYLES[st.session_state.animation_style_name]
        cast_lookup = {c["name"]: c for c in st.session_state.cast}

        new_images, new_videos = [], []
        prog = st.progress(0.0)
        status = st.empty()

        for idx, sc in enumerate(st.session_state.scenes):
            speaker_name = sc.get("speaker", "")
            char_obj = cast_lookup.get(speaker_name, st.session_state.cast[0])
            char_ref = char_obj.get("ref_photo", "")
            status.info(f"Scene {idx + 1}/{len(st.session_state.scenes)}: Creating graphics & motion video...")
            full_prompt = f"{style_desc}. {sc.get('visual', '')}"

            kf_path = os.path.join("generated_keyframes", f"kf_{idx}_{int(time.time())}.png")
            pil_kf, img_src, _ = generate_ai_keyframe(
                engine_choice=img_engine,
                cf_account_id=keys["cf_account_id"],
                cf_api_token=keys["cf_api_token"],
                hf_token=keys["hf_token"],
                gemini_key=keys["gemini_key"],
                prompt_text=full_prompt,
                target_w=width,
                target_h=height,
                ref_photo_path=char_ref,
                seed=800 + idx * 31,
            )
            pil_kf.save(kf_path)
            new_images.append(kf_path)

            vid_out = os.path.join("generated_videos", f"scene_{idx}_{int(time.time())}.mp4")
            gen_mp4 = None
            if "Smooth 2.5D" not in vid_engine:
                gen_mp4, _, _ = generate_true_ai_video_clip(
                    video_engine=vid_engine,
                    hf_token=keys["hf_token"],
                    gemini_key=keys["gemini_key"],
                    fal_key=keys["fal_key"],
                    prompt_text=full_prompt,
                    action_motion=sc.get("action_motion", "Smooth cinematic motion"),
                    keyframe_path=kf_path,
                    out_mp4_path=vid_out,
                    target_w=width,
                    target_h=height,
                )

            if gen_mp4 and os.path.exists(gen_mp4):
                new_videos.append(gen_mp4)
            else:
                build_25d_parallax_clip(
                    img_path=kf_path,
                    out_path=vid_out,
                    target_w=width,
                    target_h=height,
                    duration=clip_sec,
                    motion_mode=sc.get("motion", "Zoom In"),
                    scene_idx=idx,
                    brightness=st.session_state.editor_brightness,
                    contrast=st.session_state.editor_contrast,
                    saturation=st.session_state.editor_saturation,
                    video_fx=sc.get("suggested_fx", st.session_state.editor_video_fx),
                    bg_mode=st.session_state.bg_fit_mode,
                    motion_strength=st.session_state.motion_strength_mode,
                )
                new_videos.append(vid_out)

            prog.progress((idx + 1) / max(1, len(st.session_state.scenes)))

        st.session_state.images = new_images
        st.session_state.scene_videos = new_videos
        status.success(f"Ready! Generated {len(new_videos)} motion clips.")

    # Quick import from URL or Gallery
    with st.expander("➕ Insert Extra Video Clip (YouTube / Social URL / Gallery Upload)", expanded=False):
        ic1, ic2 = st.columns(2)
        with ic1:
            extra_url = st.text_input("Social / YouTube / MP4 URL", key=f"{key_prefix}_extra_url", placeholder="https://youtube.com/shorts/...")
            if st.button("🌐 Download & Append Clip", key=f"{key_prefix}_dl_clip", use_container_width=True) and extra_url.strip():
                with st.spinner("Downloading..."):
                    try:
                        vp = download_media_or_youtube(extra_url, media_kind="video", prefix="social_clip")
                        st.session_state.scene_videos.append(vp)
                        st.success(f"Added `{os.path.basename(vp)}`")
                    except Exception as exc:
                        st.error(f"Could not download: {exc}")
        with ic2:
            up_extra = st.file_uploader("Upload MP4 / Photo", type=["mp4", "mov", "png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key=f"{key_prefix}_up_extra")
            if st.button("📥 Add Uploaded Media", key=f"{key_prefix}_add_up", use_container_width=True) and up_extra:
                os.makedirs("uploaded_studio_media", exist_ok=True)
                os.makedirs("generated_videos", exist_ok=True)
                for u_i, uf in enumerate(up_extra):
                    ext = os.path.splitext(uf.name)[1].lower()
                    if ext in (".mp4", ".mov"):
                        vp = os.path.join("uploaded_studio_media", f"up_vid_{int(time.time())}_{u_i}.mp4")
                        with open(vp, "wb") as f:
                            f.write(uf.getbuffer())
                        st.session_state.scene_videos.append(vp)
                    else:
                        ip = os.path.join("uploaded_studio_media", f"up_img_{int(time.time())}_{u_i}.png")
                        vp = os.path.join("generated_videos", f"up_anim_{int(time.time())}_{u_i}.mp4")
                        Image.open(uf).convert("RGB").save(ip)
                        build_25d_parallax_clip(ip, vp, width, height, duration=clip_sec, scene_idx=u_i, bg_mode=st.session_state.bg_fit_mode, motion_strength=st.session_state.motion_strength_mode)
                        st.session_state.scene_videos.append(vp)
                st.success("Added media to timeline!")

    # Timeline preview, trim, reorder
    if st.session_state.scene_videos:
        st.markdown("#### 🎞️ Video Timeline (Preview, Trim & Reorder)")
        for idx, vp in enumerate(list(st.session_state.scene_videos)):
            if not os.path.exists(vp):
                continue
            with st.expander(f"Clip {idx + 1} — `{os.path.basename(vp)}`", expanded=(idx == 0)):
                tc1, tc2 = st.columns([1.1, 1.9])
                with tc1:
                    st.video(vp)
                with tc2:
                    sc_ref = st.session_state.scenes[idx] if idx < len(st.session_state.scenes) else None
                    cur_s = float(sc_ref.get("trim_start", 0.0)) if sc_ref else 0.0
                    cur_e = float(sc_ref.get("trim_end", 0.0)) if sc_ref else 0.0
                    t_s = st.number_input("Trim Start (sec)", 0.0, 120.0, cur_s, 0.5, key=f"{key_prefix}_ts_{idx}")
                    t_e = st.number_input("Trim End (sec, 0=Full)", 0.0, 120.0, cur_e, 0.5, key=f"{key_prefix}_te_{idx}")
                    if sc_ref is not None:
                        sc_ref["trim_start"] = t_s
                        sc_ref["trim_end"] = t_e
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        if st.button("⬆️ Up", key=f"{key_prefix}_up_{idx}", disabled=(idx == 0), use_container_width=True):
                            st.session_state.scene_videos[idx - 1], st.session_state.scene_videos[idx] = st.session_state.scene_videos[idx], st.session_state.scene_videos[idx - 1]
                            st.rerun()
                    with b2:
                        if st.button("⬇️ Down", key=f"{key_prefix}_dn_{idx}", disabled=(idx == len(st.session_state.scene_videos) - 1), use_container_width=True):
                            st.session_state.scene_videos[idx + 1], st.session_state.scene_videos[idx] = st.session_state.scene_videos[idx], st.session_state.scene_videos[idx + 1]
                            st.rerun()
                    with b3:
                        if st.button("🗑️ Delete", key=f"{key_prefix}_del_{idx}", use_container_width=True):
                            st.session_state.scene_videos.pop(idx)
                            st.rerun()


def render_audio_mixer_and_captions(key_prefix: str):
    c1, c2, c3 = st.columns(3)
    with c1:
        st.session_state.subtitle_lang = st.selectbox("Voice & Subtitle Language", ["English", "Kannada", "None"], index=["English", "Kannada", "None"].index(st.session_state.subtitle_lang), key=f"{key_prefix}_lang")
    with c2:
        st.session_state.subtitle_position = st.selectbox("Subtitle Position", SUBTITLE_POSITIONS, index=SUBTITLE_POSITIONS.index(st.session_state.subtitle_position), key=f"{key_prefix}_sub_pos")
    with c3:
        st.session_state.subtitle_scale = st.slider("Subtitle Size", 0.6, 1.3, st.session_state.subtitle_scale, 0.05, key=f"{key_prefix}_sub_sc")

    voice_override = st.selectbox(
        "Faceless Voiceover Style",
        list(TTS_VOICES.keys()),
        index=0,
        key=f"{key_prefix}_vo_style",
    )

    if st.button("🎙️ Generate Free AI Voiceover (Edge-TTS)", type="primary", key=f"{key_prefix}_gen_vo", use_container_width=True):
        os.makedirs("generated_audio", exist_ok=True)
        aud_paths = []
        v_code = TTS_VOICES.get(voice_override, "en-US-ChristopherNeural")
        if st.session_state.subtitle_lang == "Kannada":
            v_code = "kn-IN-SapnaNeural" if "Female" in voice_override else "kn-IN-GaganNeural"
        with st.spinner("Generating neural voiceover..."):
            for idx, sc in enumerate(st.session_state.scenes):
                spoken = sc.get("kannada_narration") if (st.session_state.subtitle_lang == "Kannada" and sc.get("kannada_narration")) else sc.get("narration", f"Scene {idx + 1}")
                out_mp3 = os.path.join("generated_audio", f"vo_{key_prefix}_{idx}_{int(time.time())}.mp3")
                run_async(edge_tts.Communicate(spoken, v_code).save(out_mp3))
                aud_paths.append(out_mp3)
        st.session_state.audio_files = aud_paths
        st.success(f"Generated {len(aud_paths)} voiceover tracks!")

    if st.session_state.audio_files:
        with st.expander("🔊 Preview Generated Voiceovers", expanded=False):
            for idx, ap in enumerate(st.session_state.audio_files):
                if os.path.exists(ap):
                    st.caption(f"Scene {idx + 1} Voiceover")
                    st.audio(ap)

    st.divider()
    m1, m2 = st.columns(2)
    with m1:
        bgm_keys = list(FREE_BGM_PRESETS.keys())
        cur_bgm = st.session_state.bgm_preset_name if st.session_state.bgm_preset_name in bgm_keys else bgm_keys[0]
        st.session_state.bgm_preset_name = st.selectbox("Free Built-In Background Music", bgm_keys, index=bgm_keys.index(cur_bgm), key=f"{key_prefix}_bgm_pre")
        if st.session_state.bgm_preset_name != "None":
            preview_p = resolve_bgm_path(st.session_state.bgm_preset_name, total_dur=8.0)
            if preview_p and os.path.exists(preview_p):
                st.audio(preview_p)
        up_bgm = st.file_uploader("Or Upload Custom Music / Audio (MP3 / WAV / M4A)", type=["mp3", "wav", "m4a"], key=f"{key_prefix}_up_bgm")
        if up_bgm:
            os.makedirs("uploaded_studio_media", exist_ok=True)
            bp = os.path.join("uploaded_studio_media", f"bgm_{int(time.time())}.mp3")
            with open(bp, "wb") as f:
                f.write(up_bgm.getbuffer())
            st.session_state.bgm_audio_path = bp
            st.success("Custom BGM loaded!")
    with m2:
        st.session_state.voice_volume = st.slider("Voiceover Volume", 0.2, 1.5, st.session_state.voice_volume, 0.05, key=f"{key_prefix}_vo_vol")
        st.session_state.bgm_volume = st.slider("BGM Base Volume", 0.0, 0.6, st.session_state.bgm_volume, 0.02, key=f"{key_prefix}_bgm_vol")
        st.session_state.bgm_duck_enabled = st.checkbox("Auto-Lower BGM During Speech (Ducking)", value=st.session_state.bgm_duck_enabled, key=f"{key_prefix}_duck")
        st.session_state.bgm_duck_volume = st.slider("Ducked BGM Volume", 0.0, 0.25, st.session_state.bgm_duck_volume, 0.01, key=f"{key_prefix}_duck_vol")
        st.session_state.sfx_volume = st.slider("Sound Effects (SFX) Volume", 0.0, 1.0, st.session_state.sfx_volume, 0.05, key=f"{key_prefix}_sfx_vol")

    t1, t2 = st.columns(2)
    with t1:
        st.session_state.transition_name = st.selectbox(
            "Scene Transition Effect",
            TRANSITION_CHOICES,
            index=TRANSITION_CHOICES.index(st.session_state.transition_name) if st.session_state.transition_name in TRANSITION_CHOICES else 0,
            key=f"{key_prefix}_trans",
        )
    with t2:
        st.session_state.transition_dur = st.slider("Transition Duration (sec)", 0.2, 0.8, st.session_state.transition_dur, 0.05, key=f"{key_prefix}_trans_d")


def render_final_export_panel(key_prefix: str, width: int, height: int, out_prefix: str):
    vids = [p for p in st.session_state.scene_videos if os.path.exists(p)]
    st.caption(f"Ready to composite **{len(vids)}** video clip(s), transitions, captions, voiceover, SFX, and BGM.")
    if st.button("🎬 Render Final Video MP4 for Social Media", type="primary", key=f"{key_prefix}_render", use_container_width=True):
        if not vids:
            st.error("Please generate or add at least 1 video clip first.")
            return
        with st.spinner("Rendering final HD video with transitions, captions, and audio mix..."):
            try:
                final_mp4 = render_final_video_pipeline(
                    vids=vids,
                    scenes=st.session_state.scenes,
                    audio_files=st.session_state.audio_files,
                    width=width,
                    height=height,
                    bg_fit_mode=st.session_state.bg_fit_mode,
                    brightness=st.session_state.editor_brightness,
                    contrast=st.session_state.editor_contrast,
                    saturation=st.session_state.editor_saturation,
                    video_fx=st.session_state.editor_video_fx,
                    subtitle_lang=st.session_state.subtitle_lang,
                    subtitle_position=st.session_state.subtitle_position,
                    subtitle_scale=st.session_state.subtitle_scale,
                    hook_enabled=st.session_state.top_hook_enabled,
                    hook_text=st.session_state.top_hook_text,
                    hook_highlights=st.session_state.top_hook_highlights,
                    transition_name=st.session_state.transition_name,
                    transition_dur=st.session_state.transition_dur,
                    voice_volume=st.session_state.voice_volume,
                    sfx_volume=st.session_state.sfx_volume,
                    bgm_preset_name=st.session_state.bgm_preset_name,
                    bgm_custom_path=st.session_state.bgm_audio_path,
                    bgm_volume=st.session_state.bgm_volume,
                    bgm_duck_enabled=st.session_state.bgm_duck_enabled,
                    bgm_duck_volume=st.session_state.bgm_duck_volume,
                    out_prefix=out_prefix,
                )
                st.success("Your video is ready to post!")
                st.video(final_mp4)
                with open(final_mp4, "rb") as f:
                    st.download_button(
                        "⬇️ Download Final Video MP4",
                        data=f.read(),
                        file_name=os.path.basename(final_mp4),
                        mime="video/mp4",
                        key=f"{key_prefix}_dl_btn",
                        use_container_width=True,
                    )
            except Exception as exc:
                st.error(f"Render failed: {exc}")
