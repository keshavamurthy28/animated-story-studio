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
    analyze_project_and_coach,
    build_25d_parallax_clip,
    compile_scene_prompt,
    download_media_or_youtube,
    extract_preview_source_image,
    generate_ai_keyframe,
    generate_true_ai_video_clip,
    render_final_video_pipeline,
    render_live_preview_frame,
    resolve_bgm_path,
    resolve_sfx_path,
    run_async,
)


def init_studio_state():
    defaults = {
        "cast": copy.deepcopy(DEFAULT_CAST),
        "scenes": copy.deepcopy(DEFAULT_SCENES),
        "images": [],
        "scene_videos": [],
        "clip_engines": [],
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
        "editor_sharpness": 1.05,
        "editor_blur": 0.0,
        "editor_video_fx": "None",
        "top_hook_enabled": True,
        "top_hook_text": "NEVER SPEAK FIRST IN AN ARGUMENT",
        "top_hook_highlights": "NEVER, FIRST",
        "subtitle_lang": "English",
        "subtitle_position": "Bottom",
        "subtitle_scale": 0.90,
        "voice_style_label": list(TTS_VOICES.keys())[0],
        "voice_volume": 1.0,
        "bgm_volume": 0.24,
        "bgm_duck_enabled": True,
        "bgm_duck_volume": 0.08,
        "sfx_volume": 0.55,
        "img_engine_choice": "Pollinations (Free No-Key)",
        "vid_engine_choice": "Smooth 2.5D Cinema Motion (Instant Free)",
        "lock_character_enabled": True,
        "use_same_face_all_scenes": False,
        "shared_face_cast_name": DEFAULT_CAST[0]["name"],
        "character_bible": "Calm protagonist in dark tailored attire, consistent face & hair across scenes.",
        "place_bible": "Moody cinematic interior with dramatic rim lighting and depth of field.",
        "visual_style_lock": "Expressive animated cinema, fluid motion, no text, no watermarks.",
        "preview_scene_idx": 0,
        "live_motion_preview_mp4": "",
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


def button_selector(label: str, options: list, current_val: str, key_prefix: str, cols: int = 3, short_labels: dict = None) -> str:
    if label:
        st.markdown(f"**{label}**")
    selected = current_val if current_val in options else options[0]
    for row_start in range(0, len(options), cols):
        row_opts = options[row_start : row_start + cols]
        col_objs = st.columns(len(row_opts))
        for idx_c, opt in enumerate(row_opts):
            disp = short_labels.get(opt, opt) if short_labels else opt
            is_active = opt == selected
            btn_type = "primary" if is_active else "secondary"
            prefix = "✓ " if is_active else ""
            if col_objs[idx_c].button(f"{prefix}{disp}", key=f"{key_prefix}_btn_{row_start + idx_c}", type=btn_type, use_container_width=True):
                return opt
    return selected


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
        .preview-card {
            background: #111827;
            border: 1px solid #2b3548;
            border-radius: 14px;
            padding: 12px;
        }
        .stButton > button {
            border-radius: 10px;
            padding: 0.45rem 0.75rem;
            font-weight: 600;
            min-height: 42px;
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
        st.header("🎬 Studio Format & Keys")
        fmt_short = {
            "9:16 Reels / Shorts / Vertical Drama": "📱 9:16 Reels",
            "16:9 Movie / YouTube": "📺 16:9 YouTube",
            "1:1 Square Post": "🟦 1:1 Square",
            "4:5 Portrait Feed": "🖼️ 4:5 Feed",
        }
        new_fmt = button_selector("Output Aspect Ratio", list(FORMAT_PRESETS.keys()), st.session_state.format_preset, "sb_fmt", cols=2, short_labels=fmt_short)
        if new_fmt != st.session_state.format_preset:
            st.session_state.format_preset = new_fmt
            st.rerun()

        width, height, ratio_str = FORMAT_PRESETS[st.session_state.format_preset]
        st.caption(f"Resolution: **{width} × {height}** (`{ratio_str}`)")

        new_fit = button_selector("Fit Mode", ["Crop Fill", "Blur Canvas"], st.session_state.bg_fit_mode, "sb_fit", cols=2)
        if new_fit != st.session_state.bg_fit_mode:
            st.session_state.bg_fit_mode = new_fit
            st.rerun()

        style_short = {k: k.split("(")[0].strip() for k in ANIMATION_STYLES.keys()}
        new_style = button_selector("Visual / Animation Style", list(ANIMATION_STYLES.keys()), st.session_state.animation_style_name, "sb_style", cols=1, short_labels=style_short)
        if new_style != st.session_state.animation_style_name:
            st.session_state.animation_style_name = new_style
            st.rerun()

        with st.expander("🔑 Optional Free AI Keys ($0)", expanded=False):
            st.caption("Works 100% free without keys. Add free keys for Gemini / Veo / Hugging Face.")
            gemini_key = st.text_input("Gemini API Key (Free Tier)", value=_get_secret("GEMINI_API_KEY"), type="password", key="sb_gemini_key")
            hf_token = st.text_input("Hugging Face Token (Free)", value=_get_secret("HF_TOKEN"), type="password", key="sb_hf_token")
            cf_account_id = st.text_input("Cloudflare Account ID", value=_get_secret("CF_ACCOUNT_ID"), type="password", key="sb_cf_acc")
            cf_api_token = st.text_input("Cloudflare API Token", value=_get_secret("CF_API_TOKEN"), type="password", key="sb_cf_tok")
            fal_key = st.text_input("fal.ai Key (Optional)", value=_get_secret("FAL_KEY"), type="password", key="sb_fal_key")

    return width, height, {
        "gemini_key": gemini_key,
        "hf_token": hf_token,
        "cf_account_id": cf_account_id,
        "cf_api_token": cf_api_token,
        "fal_key": fal_key,
    }


def render_live_preview_panel(key_prefix: str, width: int, height: int):
    with st.container(border=True):
        st.markdown("### 📺 Live Real-Time Preview Screen")
        scenes = st.session_state.scenes or DEFAULT_SCENES
        num_sc = len(scenes)
        cur_idx = min(st.session_state.preview_scene_idx, max(0, num_sc - 1))

        sc_opts = [f"Scene {i + 1}" for i in range(num_sc)]
        chosen_sc_label = button_selector("Preview Scene", sc_opts, f"Scene {cur_idx + 1}", f"{key_prefix}_pv_sc", cols=min(4, max(1, num_sc)))
        chosen_idx = sc_opts.index(chosen_sc_label)
        if chosen_idx != cur_idx:
            st.session_state.preview_scene_idx = chosen_idx
            st.rerun()

        sc_obj = scenes[cur_idx]
        sub_txt = sc_obj.get("kannada_narration", "") if st.session_state.subtitle_lang == "Kannada" else sc_obj.get("narration", "")
        scene_fx = sc_obj.get("suggested_fx", "None")
        active_fx = scene_fx if (scene_fx and scene_fx != "None") else st.session_state.editor_video_fx

        src_img = extract_preview_source_image(
            scene_idx=cur_idx,
            images=st.session_state.images,
            scene_videos=st.session_state.scene_videos,
            gallery_images=st.session_state.gallery_images,
            scenes=scenes,
            target_w=width,
            target_h=height,
        )
        live_frame = render_live_preview_frame(
            base_pil=src_img,
            target_w=width,
            target_h=height,
            bg_fit_mode=st.session_state.bg_fit_mode,
            brightness=st.session_state.editor_brightness,
            contrast=st.session_state.editor_contrast,
            saturation=st.session_state.editor_saturation,
            sharpness=st.session_state.editor_sharpness,
            blur_radius=st.session_state.editor_blur,
            video_fx=active_fx,
            subtitle_text=sub_txt,
            subtitle_lang=st.session_state.subtitle_lang,
            subtitle_position=st.session_state.subtitle_position,
            subtitle_scale=st.session_state.subtitle_scale,
            hook_enabled=st.session_state.top_hook_enabled,
            hook_text=st.session_state.top_hook_text,
            hook_highlights=st.session_state.top_hook_highlights,
        )

        st.image(live_frame, caption=f"Live Preview • Scene {cur_idx + 1} • FX: {active_fx} • Motion: {sc_obj.get('motion', 'Zoom In')}", use_container_width=True)

        if st.button("⚡ Render 2s Live Motion Preview", key=f"{key_prefix}_2s_mot", use_container_width=True):
            os.makedirs("generated_videos", exist_ok=True)
            tmp_img = os.path.join("generated_videos", f"pv_src_{cur_idx}.png")
            tmp_mp4 = os.path.join("generated_videos", f"pv_2s_{cur_idx}_{int(time.time())}.mp4")
            src_img.save(tmp_img)
            with st.spinner("Rendering 2s motion test..."):
                build_25d_parallax_clip(
                    img_path=tmp_img,
                    out_path=tmp_mp4,
                    target_w=max(360, width // 2),
                    target_h=max(360, height // 2),
                    duration=2.0,
                    motion_mode=sc_obj.get("motion", "Zoom In"),
                    scene_idx=cur_idx,
                    brightness=st.session_state.editor_brightness,
                    contrast=st.session_state.editor_contrast,
                    saturation=st.session_state.editor_saturation,
                    blur_radius=st.session_state.editor_blur,
                    video_fx=active_fx,
                    bg_mode=st.session_state.bg_fit_mode,
                    motion_strength=st.session_state.motion_strength_mode,
                )
                st.session_state.live_motion_preview_mp4 = tmp_mp4

        if st.session_state.live_motion_preview_mp4 and os.path.exists(st.session_state.live_motion_preview_mp4):
            st.video(st.session_state.live_motion_preview_mp4)

        score, tips = analyze_project_and_coach(
            scenes=scenes,
            scene_videos=st.session_state.scene_videos,
            audio_files=st.session_state.audio_files,
            bgm_preset_name=st.session_state.bgm_preset_name,
            bgm_custom_path=st.session_state.bgm_audio_path,
            bgm_duck_enabled=st.session_state.bgm_duck_enabled,
            transition_name=st.session_state.transition_name,
            hook_enabled=st.session_state.top_hook_enabled,
            hook_text=st.session_state.top_hook_text,
            subtitle_lang=st.session_state.subtitle_lang,
        )
        st.markdown(f"#### 🎯 Creator Coach Score: **{score}/100**")
        for t_i, tip in enumerate(tips[:3]):
            if tip["level"] == "success":
                st.success(tip["msg"])
            elif tip["level"] == "warning":
                st.warning(tip["msg"])
            else:
                st.info(tip["msg"])
            if tip.get("action") and st.button(tip["action_label"], key=f"{key_prefix}_coach_{t_i}", use_container_width=True):
                if tip["action"] == "enable_hook":
                    st.session_state.top_hook_enabled = True
                elif tip["action"] == "enable_bgm":
                    st.session_state.bgm_preset_name = "🎬 Dark Cinema Tension (Free Built-in)"
                elif tip["action"] == "enable_duck":
                    st.session_state.bgm_duck_enabled = True
                elif tip["action"] == "enable_trans":
                    st.session_state.transition_name = "Crossfade (Smooth Dissolve)"
                st.rerun()


def render_scene_script_editor(key_prefix: str):
    cast_names = [c["name"] for c in st.session_state.cast] or [DEFAULT_CAST[0]["name"]]
    batch = st.session_state.gen_batch_id

    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.caption(f"Editing **{len(st.session_state.scenes)}** scenes. Every edit updates the Live Preview immediately.")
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
        with st.expander(f"Scene {i + 1} — 🗣️ {sc.get('speaker', cast_names[0])}", expanded=(i == st.session_state.preview_scene_idx)):
            sc["narration"] = st.text_area("English Narration / Caption", value=sc.get("narration", ""), key=f"{key_prefix}_nar_{batch}_{i}", height=70)
            sc["kannada_narration"] = st.text_area("Kannada Caption (Optional)", value=sc.get("kannada_narration", ""), key=f"{key_prefix}_kn_{batch}_{i}", height=60)
            sc["visual"] = st.text_area("AI Visual / Graphics Prompt", value=sc.get("visual", ""), key=f"{key_prefix}_vis_{batch}_{i}", height=70)
            sc["action_motion"] = st.text_input("Character / Camera Action", value=sc.get("action_motion", "Smooth cinematic motion"), key=f"{key_prefix}_act_{batch}_{i}")

            new_mot = button_selector("Camera Motion", MOTION_CHOICES, sc.get("motion", "Zoom In"), f"{key_prefix}_mot_{batch}_{i}", cols=3)
            if new_mot != sc.get("motion"):
                sc["motion"] = new_mot
                st.rerun()

            new_fx = button_selector("Scene Filter / FX", VIDEO_FX_CHOICES, sc.get("suggested_fx", "None"), f"{key_prefix}_fx_{batch}_{i}", cols=4)
            if new_fx != sc.get("suggested_fx"):
                sc["suggested_fx"] = new_fx
                st.rerun()

            sfx_keys = list(FREE_SFX_LIBRARY.keys())
            new_sfx = button_selector("Scene Sound Effect (SFX)", sfx_keys, sc.get("suggested_sfx", "None"), f"{key_prefix}_sfx_{batch}_{i}", cols=3)
            if new_sfx != sc.get("suggested_sfx"):
                sc["suggested_sfx"] = new_sfx
                st.rerun()

            if new_sfx != "None":
                try:
                    sp = resolve_sfx_path(new_sfx, idx=i)
                    if sp and os.path.exists(sp):
                        st.audio(sp)
                except Exception:
                    pass


def render_visual_generation_and_timeline(key_prefix: str, width: int, height: int, keys: dict):
    st.markdown("#### 🎨 Pro Color Grading & Hook Banner (Updates Live Preview)")
    cg1, cg2, cg3 = st.columns(3)
    with cg1:
        st.session_state.editor_brightness = st.slider("Brightness", 0.6, 1.5, st.session_state.editor_brightness, 0.02, key=f"{key_prefix}_br")
        st.session_state.editor_contrast = st.slider("Contrast", 0.6, 1.6, st.session_state.editor_contrast, 0.02, key=f"{key_prefix}_ct")
    with cg2:
        st.session_state.editor_saturation = st.slider("Saturation", 0.5, 1.8, st.session_state.editor_saturation, 0.02, key=f"{key_prefix}_sat")
        st.session_state.editor_sharpness = st.slider("Sharpness", 0.5, 2.0, st.session_state.editor_sharpness, 0.05, key=f"{key_prefix}_sh")
    with cg3:
        st.session_state.editor_blur = st.slider("Soft Blur", 0.0, 4.0, st.session_state.editor_blur, 0.2, key=f"{key_prefix}_bl")
        st.session_state.top_hook_enabled = st.checkbox("Show Top Hook Banner", value=st.session_state.top_hook_enabled, key=f"{key_prefix}_hk_on")

    if st.session_state.top_hook_enabled:
        hk1, hk2 = st.columns([2, 1])
        with hk1:
            st.session_state.top_hook_text = st.text_input("Top Hook Banner Text", value=st.session_state.top_hook_text, key=f"{key_prefix}_hk_txt")
        with hk2:
            st.session_state.top_hook_highlights = st.text_input("Yellow Highlight Words", value=st.session_state.top_hook_highlights, key=f"{key_prefix}_hk_hi")

    new_gfx = button_selector("Global Color Filter / FX", VIDEO_FX_CHOICES, st.session_state.editor_video_fx, f"{key_prefix}_gfx", cols=4)
    if new_gfx != st.session_state.editor_video_fx:
        st.session_state.editor_video_fx = new_gfx
        st.rerun()

    st.divider()
    img_engines = [
        "Pollinations (Free No-Key)",
        "Gemini Image (Best Consistency)",
        "Hugging Face (FLUX.1-schnell)",
        "Cloudflare Workers AI (FLUX)",
    ]
    new_ie = button_selector("AI Image Generator Engine", img_engines, st.session_state.img_engine_choice, f"{key_prefix}_ie", cols=2)
    if new_ie != st.session_state.img_engine_choice:
        st.session_state.img_engine_choice = new_ie
        st.rerun()

    vid_engines = [
        "Smooth 2.5D Cinema Motion (Instant Free)",
        "Auto (Google Veo 2 -> HF Wan 2.1 -> 2.5D Motion)",
        "Google Veo 2.0",
        "Hugging Face Video (Wan 2.1 I2V)",
    ]
    new_ve = button_selector("AI Motion Video Engine", vid_engines, st.session_state.vid_engine_choice, f"{key_prefix}_ve", cols=2)
    if new_ve != st.session_state.vid_engine_choice:
        st.session_state.vid_engine_choice = new_ve
        st.rerun()

    new_ms = button_selector("Camera Motion Strength", MOTION_INTENSITY_CHOICES, st.session_state.motion_strength_mode, f"{key_prefix}_ms", cols=3)
    if new_ms != st.session_state.motion_strength_mode:
        st.session_state.motion_strength_mode = new_ms
        st.rerun()

    clip_sec = st.slider("Default Clip Duration (sec)", 2.5, 6.0, 4.0, 0.5, key=f"{key_prefix}_clip_sec")

    if st.button("🚀 Generate AI Visuals & Motion Clips for All Scenes", type="primary", key=f"{key_prefix}_gen_vids", use_container_width=True):
        record_undo_step("Generate Scene Clips")
        os.makedirs("generated_keyframes", exist_ok=True)
        os.makedirs("generated_videos", exist_ok=True)
        style_desc = ANIMATION_STYLES[st.session_state.animation_style_name]
        cast_lookup = {c["name"]: c for c in st.session_state.cast}

        new_images, new_videos, engine_badges = [], [], []
        warnings = []
        prog = st.progress(0.0)
        status = st.empty()
        ts = int(time.time())

        for idx, sc in enumerate(st.session_state.scenes):
            speaker_name = sc.get("speaker", "")
            char_obj = cast_lookup.get(speaker_name, st.session_state.cast[0])
            char_ref = char_obj.get("ref_photo", "")
            status.info(f"Scene {idx + 1}/{len(st.session_state.scenes)}: Generating graphics & motion video...")

            full_prompt = compile_scene_prompt(
                scene=sc,
                style_desc=style_desc,
                character_bible=st.session_state.get("character_bible", ""),
                place_bible=st.session_state.get("place_bible", ""),
                style_lock=st.session_state.get("visual_style_lock", ""),
            )

            kf_path = os.path.join("generated_keyframes", f"kf_{idx}_{ts}.png")
            pil_kf, img_src, img_errs = generate_ai_keyframe(
                engine_choice=st.session_state.img_engine_choice,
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
            if "Offline Fallback" in img_src:
                warnings.append(f"Scene {idx + 1} image fell back to offline card ({img_errs[-1] if img_errs else 'network/key'}).")

            vid_out = os.path.join("generated_videos", f"scene_{idx}_{ts}.mp4")
            gen_mp4, vid_src, vid_errs = None, None, []
            if "Smooth 2.5D" not in st.session_state.vid_engine_choice:
                gen_mp4, vid_src, vid_errs = generate_true_ai_video_clip(
                    video_engine=st.session_state.vid_engine_choice,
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
                engine_badges.append(f"{vid_src} + {img_src}")
            else:
                if vid_errs:
                    warnings.append(f"Scene {idx + 1} AI video fell back to 2.5D: {vid_errs[-1]}")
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
                    blur_radius=st.session_state.editor_blur,
                    video_fx=sc.get("suggested_fx", st.session_state.editor_video_fx),
                    bg_mode=st.session_state.bg_fit_mode,
                    motion_strength=st.session_state.motion_strength_mode,
                    bake_effects=True,
                )
                new_videos.append(vid_out)
                engine_badges.append(f"2.5D Motion + {img_src}")

            prog.progress((idx + 1) / max(1, len(st.session_state.scenes)))

        st.session_state.images = new_images
        st.session_state.scene_videos = new_videos
        st.session_state.clip_engines = engine_badges
        status.success(f"Ready! Generated {len(new_videos)} motion clips.")
        for w_msg in warnings[:3]:
            st.toast(w_msg)
        st.rerun()

    with st.expander("➕ Insert Social Video / Gallery Media into Timeline", expanded=False):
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

    if st.session_state.scene_videos:
        st.markdown("#### 🎞️ Clip Timeline Editor (Preview, Trim, Duplicate & Reorder)")
        badges = st.session_state.get("clip_engines") or []
        for idx, vp in enumerate(list(st.session_state.scene_videos)):
            if not os.path.exists(vp):
                continue
            badge = f" • `{badges[idx]}`" if idx < len(badges) else ""
            with st.expander(f"Clip {idx + 1} — `{os.path.basename(vp)}`{badge}", expanded=(idx == 0)):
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
                    b1, b2, b3, b4 = st.columns(4)
                    with b1:
                        if st.button("⬆️ Up", key=f"{key_prefix}_up_{idx}", disabled=(idx == 0), use_container_width=True):
                            st.session_state.scene_videos[idx - 1], st.session_state.scene_videos[idx] = st.session_state.scene_videos[idx], st.session_state.scene_videos[idx - 1]
                            st.rerun()
                    with b2:
                        if st.button("⬇️ Down", key=f"{key_prefix}_dn_{idx}", disabled=(idx == len(st.session_state.scene_videos) - 1), use_container_width=True):
                            st.session_state.scene_videos[idx + 1], st.session_state.scene_videos[idx] = st.session_state.scene_videos[idx], st.session_state.scene_videos[idx + 1]
                            st.rerun()
                    with b3:
                        if st.button("📄 Copy", key=f"{key_prefix}_dup_{idx}", use_container_width=True):
                            st.session_state.scene_videos.insert(idx + 1, vp)
                            st.rerun()
                    with b4:
                        if st.button("🗑️ Del", key=f"{key_prefix}_del_{idx}", use_container_width=True):
                            st.session_state.scene_videos.pop(idx)
                            st.rerun()


def render_audio_mixer_and_captions(key_prefix: str):
    new_lang = button_selector("Voice & Subtitle Language", ["English", "Kannada", "None"], st.session_state.subtitle_lang, f"{key_prefix}_lang", cols=3)
    if new_lang != st.session_state.subtitle_lang:
        st.session_state.subtitle_lang = new_lang
        st.rerun()

    new_pos = button_selector("Subtitle Position", SUBTITLE_POSITIONS, st.session_state.subtitle_position, f"{key_prefix}_spos", cols=3)
    if new_pos != st.session_state.subtitle_position:
        st.session_state.subtitle_position = new_pos
        st.rerun()

    st.session_state.subtitle_scale = st.slider("Subtitle Text Size", 0.6, 1.3, st.session_state.subtitle_scale, 0.05, key=f"{key_prefix}_sub_sc")

    voice_short = {k: k.replace("English ", "EN ").replace("Kannada ", "KN ").replace("Hindi ", "HI ") for k in TTS_VOICES.keys()}
    new_vo = button_selector("Faceless AI Voice Style", list(TTS_VOICES.keys()), st.session_state.voice_style_label, f"{key_prefix}_vo_btn", cols=2, short_labels=voice_short)
    if new_vo != st.session_state.voice_style_label:
        st.session_state.voice_style_label = new_vo
        st.rerun()

    if st.button("🎙️ Generate Free AI Voiceover (Edge-TTS)", type="primary", key=f"{key_prefix}_gen_vo", use_container_width=True):
        os.makedirs("generated_audio", exist_ok=True)
        aud_paths = []
        v_code = TTS_VOICES.get(st.session_state.voice_style_label, "en-US-ChristopherNeural")
        if st.session_state.subtitle_lang == "Kannada":
            v_code = "kn-IN-SapnaNeural" if "Female" in st.session_state.voice_style_label else "kn-IN-GaganNeural"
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
    bgm_keys = list(FREE_BGM_PRESETS.keys())
    new_bgm = button_selector("Free Background Music (Click to Select & Preview)", bgm_keys, st.session_state.bgm_preset_name, f"{key_prefix}_bgm_btn", cols=2)
    if new_bgm != st.session_state.bgm_preset_name:
        st.session_state.bgm_preset_name = new_bgm
        st.rerun()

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

    m1, m2 = st.columns(2)
    with m1:
        st.session_state.voice_volume = st.slider("Voiceover Volume", 0.2, 1.5, st.session_state.voice_volume, 0.05, key=f"{key_prefix}_vo_vol")
        st.session_state.bgm_volume = st.slider("BGM Base Volume", 0.0, 0.6, st.session_state.bgm_volume, 0.02, key=f"{key_prefix}_bgm_vol")
    with m2:
        st.session_state.bgm_duck_enabled = st.checkbox("Auto-Lower BGM During Speech (Ducking)", value=st.session_state.bgm_duck_enabled, key=f"{key_prefix}_duck")
        st.session_state.bgm_duck_volume = st.slider("Ducked BGM Volume", 0.0, 0.25, st.session_state.bgm_duck_volume, 0.01, key=f"{key_prefix}_duck_vol")
        st.session_state.sfx_volume = st.slider("Sound Effects (SFX) Volume", 0.0, 1.0, st.session_state.sfx_volume, 0.05, key=f"{key_prefix}_sfx_vol")

    new_trans = button_selector("Scene Transition Effect", TRANSITION_CHOICES, st.session_state.transition_name, f"{key_prefix}_tr_btn", cols=3)
    if new_trans != st.session_state.transition_name:
        st.session_state.transition_name = new_trans
        st.rerun()
    st.session_state.transition_dur = st.slider("Transition Duration (sec)", 0.2, 0.8, st.session_state.transition_dur, 0.05, key=f"{key_prefix}_trans_d")


def render_final_export_panel(key_prefix: str, width: int, height: int, out_prefix: str):
    vids = [p for p in st.session_state.scene_videos if os.path.exists(p)]
    st.caption(f"Ready to composite **{len(vids)}** video clip(s), transitions, captions, voiceover, SFX, and BGM.")
    baked = "Smooth 2.5D" in st.session_state.get("vid_engine_choice", "")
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
                    effects_already_baked=baked,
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
