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
    _parse_key_pool,
    analyze_project_and_coach,
    apply_ai_lipsync,
    build_25d_parallax_clip,
    download_media_or_youtube,
    extract_preview_source_image,
    generate_ai_keyframe_pooled,
    generate_true_ai_video_pooled,
    load_studio_keys,
    render_final_video_pipeline,
    render_live_preview_frame,
    resolve_bgm_path,
    resolve_sfx_path,
    run_async,
    save_studio_keys,
)


def init_studio_state():
    saved_keys = load_studio_keys()
    g1 = saved_keys.get("gemini_key_1") or _get_secret("GEMINI_API_KEY")
    g2 = saved_keys.get("gemini_key_2") or _get_secret("GEMINI_API_KEY_2")
    h1 = saved_keys.get("hf_token_1") or _get_secret("HF_TOKEN")
    h2 = saved_keys.get("hf_token_2") or _get_secret("HF_TOKEN_2")
    default_img_eng = "Gemini Image (Best Consistency)" if (g1 or g2) else "Pollinations (Free No-Key)"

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
        "editor_sharpness": 1.12,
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
        "img_engine_choice": default_img_eng,
        "vid_engine_choice": "Auto (Google Veo 2 -> HF Wan 2.1 -> Free Space -> 2.5D Motion)",
        "lock_character_enabled": True,
        "use_same_face_all_scenes": False,
        "shared_face_cast_name": DEFAULT_CAST[0]["name"],
        "preview_scene_idx": 0,
        "live_motion_preview_mp4": "",
        "gmail_1": saved_keys.get("gmail_1", ""),
        "gmail_2": saved_keys.get("gmail_2", ""),
        "gemini_key_1": g1,
        "gemini_key_2": g2,
        "hf_token_1": h1,
        "hf_token_2": h2,
        "cf_account_id": saved_keys.get("cf_account_id") or _get_secret("CF_ACCOUNT_ID"),
        "cf_api_token": saved_keys.get("cf_api_token") or _get_secret("CF_API_TOKEN"),
        "fal_key": saved_keys.get("fal_key") or _get_secret("FAL_KEY"),
        "gen_batch_id": 0,
        "undo_stack": [],
        "redo_stack": [],
        "last_history_label": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def get_api_keys_bundle() -> dict:
    g_pool = _parse_key_pool(st.session_state.gemini_key_1, st.session_state.gemini_key_2)
    h_pool = _parse_key_pool(st.session_state.hf_token_1, st.session_state.hf_token_2)
    return {
        "gemini_key": g_pool[0] if g_pool else "",
        "gemini_keys": g_pool,
        "hf_token": h_pool[0] if h_pool else "",
        "hf_tokens": h_pool,
        "cf_account_id": st.session_state.cf_account_id,
        "cf_api_token": st.session_state.cf_api_token,
        "fal_key": st.session_state.fal_key,
    }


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
        html, body, [class*="css"] { font-size: 14px; }
        .inshot-topbar {
            display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
            gap: 10px; background: linear-gradient(90deg, #121622 0%, #1b1f33 100%);
            color: #ffffff !important;
            border: 1px solid #2b3245; border-radius: 12px; padding: 8px 14px; margin-bottom: 8px;
        }
        .inshot-topbar span { color: #ffffff !important; }
        .inshot-pill {
            background: linear-gradient(90deg, #ff2e63, #ff7a3d); color: #ffffff !important;
            font-weight: 800; font-size: 11px; padding: 3px 10px; border-radius: 999px; letter-spacing: 0.4px;
        }
        .stButton > button {
            border-radius: 8px; padding: 0.25rem 0.5rem; font-weight: 600; min-height: 31px; font-size: 12.5px;
        }
        button[data-testid="stBaseButton-secondary"], button[kind="secondary"] {
            background-color: #1e293b !important;
            color: #ffffff !important;
            border: 1px solid #475569 !important;
        }
        button[data-testid="stBaseButton-secondary"]:hover, button[kind="secondary"]:hover {
            background-color: #334155 !important;
            color: #ffffff !important;
            border-color: #94a3b8 !important;
        }
        button[data-testid="stBaseButton-primary"], button[kind="primary"] {
            background-color: #e11d48 !important;
            color: #ffffff !important;
            border: 1px solid #fb7185 !important;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 4px; background: #1e293b; padding: 4px; border-radius: 10px; border: 1px solid #334155;
            overflow-x: auto;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 7px; padding: 4px 10px; font-weight: 600; font-size: 12.5px; color: #f8fafc !important;
        }
        @media (max-width: 768px) {
            .inshot-topbar { padding: 8px 10px; }
            .stButton > button { width: 100%; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar():
    with st.sidebar:
        st.markdown("### 🎬 Format & Style")
        fmt_short = {
            "9:16 Reels / Shorts / Vertical Drama": "📱 9:16 Reels",
            "16:9 Movie / YouTube": "📺 16:9 YouTube",
            "1:1 Square Post": "🟦 1:1 Square",
            "4:5 Portrait Feed": "🖼️ 4:5 Feed",
        }
        new_fmt = button_selector("", list(FORMAT_PRESETS.keys()), st.session_state.format_preset, "sb_fmt", cols=2, short_labels=fmt_short)
        if new_fmt != st.session_state.format_preset:
            st.session_state.format_preset = new_fmt
            st.rerun()

        width, height, ratio_str = FORMAT_PRESETS[st.session_state.format_preset]
        st.caption(f"Canvas: **{width} × {height}** (`{ratio_str}`)")

        with st.expander("🔑 Connected Gmail & AI Keys", expanded=False):
            st.caption("Connect 2 Gmail Gemini keys for 2x free AI image + Veo video quota.")
            st.session_state.gemini_key_1 = st.text_input("Gemini Key #1 (Gmail 1)", value=st.session_state.gemini_key_1, type="password")
            st.session_state.gemini_key_2 = st.text_input("Gemini Key #2 (Gmail 2)", value=st.session_state.gemini_key_2, type="password")
            st.session_state.hf_token_1 = st.text_input("Hugging Face Token #1", value=st.session_state.hf_token_1, type="password")
            st.session_state.hf_token_2 = st.text_input("Hugging Face Token #2", value=st.session_state.hf_token_2, type="password")
            st.session_state.fal_key = st.text_input("fal.ai Key (Optional Lip-Sync/Video)", value=st.session_state.fal_key, type="password")
            st.session_state.cf_account_id = st.text_input("Cloudflare Account ID", value=st.session_state.cf_account_id, type="password")
            st.session_state.cf_api_token = st.text_input("Cloudflare API Token", value=st.session_state.cf_api_token, type="password")

    return width, height, get_api_keys_bundle()


def render_inshot_studio(key_prefix: str, width: int, height: int, keys: dict, out_prefix: str = "Studio_Movie"):
    """Unified InShot-style Pro Studio: Monitor + Active Scene Inspector + Timeline + Instant Tool Dock."""
    scenes = st.session_state.scenes or DEFAULT_SCENES
    num_sc = len(scenes)
    cur_idx = min(st.session_state.preview_scene_idx, max(0, num_sc - 1))
    st.session_state.preview_scene_idx = cur_idx
    sc_obj = scenes[cur_idx]

    # --- UPPER STAGE: MONITOR (LEFT) + ACTIVE SCENE INSPECTOR (RIGHT) ---
    mon_col, insp_col = st.columns([1.05, 1.45])

    with mon_col:
        with st.container(border=True):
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
            st.image(live_frame, caption=f"Monitor • Scene {cur_idx + 1}/{num_sc} • {active_fx}", use_container_width=True)

            # Transport Bar
            tr1, tr2, tr3 = st.columns(3)
            with tr1:
                if st.button("◀ Prev", key=f"{key_prefix}_tr_prev", disabled=(cur_idx == 0), use_container_width=True):
                    st.session_state.preview_scene_idx = max(0, cur_idx - 1)
                    st.rerun()
            with tr2:
                if st.button("▶ 2s Motion", key=f"{key_prefix}_tr_2s", use_container_width=True):
                    os.makedirs("generated_videos", exist_ok=True)
                    tmp_img = os.path.join("generated_videos", f"pv_src_{cur_idx}.png")
                    tmp_mp4 = os.path.join("generated_videos", f"pv_2s_{cur_idx}_{int(time.time())}.mp4")
                    src_img.save(tmp_img)
                    with st.spinner("Rendering 2s motion..."):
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
            with tr3:
                if st.button("Next ▶", key=f"{key_prefix}_tr_next", disabled=(cur_idx >= num_sc - 1), use_container_width=True):
                    st.session_state.preview_scene_idx = min(num_sc - 1, cur_idx + 1)
                    st.rerun()

            if st.session_state.live_motion_preview_mp4 and os.path.exists(st.session_state.live_motion_preview_mp4):
                st.video(st.session_state.live_motion_preview_mp4)

    with insp_col:
        with st.container(border=True):
            ic_top1, ic_top2 = st.columns([2, 1])
            with ic_top1:
                st.markdown(f"#### 🎬 Scene {cur_idx + 1} Inspector")
            with ic_top2:
                if st.button("➕ Add Scene", key=f"{key_prefix}_insp_add", use_container_width=True):
                    record_undo_step("Add Scene")
                    st.session_state.scenes.append({
                        "speaker": st.session_state.cast[0]["name"],
                        "narration": "New dramatic line for this scene.",
                        "kannada_narration": "ಹೊಸ ದೃಶ್ಯದ ಸಂಭಾಷಣೆ.",
                        "emotion": "Dramatic",
                        "motion": "Zoom In",
                        "action_motion": "Smooth cinematic push-in with expressive acting",
                        "suggested_fx": "None",
                        "suggested_sfx": "None",
                        "visual": "High-contrast 3D cinema character portrait, moody lighting, 8k",
                        "trim_start": 0.0,
                        "trim_end": 0.0,
                    })
                    st.session_state.preview_scene_idx = len(st.session_state.scenes) - 1
                    st.rerun()

            batch = st.session_state.gen_batch_id
            sc_obj["narration"] = st.text_area("Dialogue / Caption", value=sc_obj.get("narration", ""), key=f"{key_prefix}_nar_{batch}_{cur_idx}", height=68)
            sc_obj["visual"] = st.text_area("AI Visual & Background Prompt", value=sc_obj.get("visual", ""), key=f"{key_prefix}_vis_{batch}_{cur_idx}", height=68)
            sc_obj["action_motion"] = st.text_input("AI Action & Character Motion", value=sc_obj.get("action_motion", ""), key=f"{key_prefix}_act_{batch}_{cur_idx}")

            # Quick Export MP4 Button right in the studio inspector
            vids = [p for p in st.session_state.scene_videos if os.path.exists(p)]
            if st.button(f"🎬 Export Final HD Movie ({len(vids)} clips)", type="primary", key=f"{key_prefix}_top_exp", use_container_width=True):
                if not vids:
                    st.error("Generate AI clips in the '✨ AI Animate' dock tab below first!")
                else:
                    with st.spinner("Rendering final HD movie with transitions, captions, voice & BGM..."):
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
                            st.session_state["last_exported_mp4"] = final_mp4
                            st.success("Movie ready to download!")
                        except Exception as exc:
                            st.error(f"Export failed: {exc}")

            if st.session_state.get("last_exported_mp4") and os.path.exists(st.session_state["last_exported_mp4"]):
                exp_p = st.session_state["last_exported_mp4"]
                st.video(exp_p)
                with open(exp_p, "rb") as f:
                    st.download_button("⬇️ Download Final MP4", data=f.read(), file_name=os.path.basename(exp_p), mime="video/mp4", key=f"{key_prefix}_dl_top", use_container_width=True)

            # Live Creator Coach Compact Bar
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
            st.caption(f"🎯 **Creator Score: {score}/100** — {tips[0]['msg']}")

    # --- VISUAL STORYBOARD TIMELINE STRIP ---
    st.markdown("#### 🎞️ Timeline Strip (Click a Scene to Edit)")
    strip_cols = st.columns(min(6, max(1, num_sc)))
    for i in range(num_sc):
        with strip_cols[i % len(strip_cols)]:
            is_cur = i == cur_idx
            has_vid = i < len(st.session_state.scene_videos) and os.path.exists(st.session_state.scene_videos[i])
            has_vo = i < len(st.session_state.audio_files) and os.path.exists(st.session_state.audio_files[i])
            badge = "🎬" if has_vid else "🖼️"
            vo_badge = "🎙️" if has_vo else ""
            if st.button(f"{'▶ ' if is_cur else ''}{badge} S{i + 1} {vo_badge}", key=f"{key_prefix}_strip_{i}", type=("primary" if is_cur else "secondary"), use_container_width=True):
                st.session_state.preview_scene_idx = i
                st.rerun()

    # --- INSHOT-STYLE CLIENT-SIDE TOOL DOCK (ZERO-LAG TAB SWITCHING) ---
    t_ai, t_lip, t_fx, t_trim, t_aud, t_txt, t_tr, t_keys = st.tabs([
        "✨ AI Animate",
        "🗣️ Lip-Sync & Cast",
        "🎨 Filter & Grade",
        "✂️ Motion & Trim",
        "🎵 Music & SFX",
        "🔤 Hook & Captions",
        "🔀 Transitions",
        "🔑 2-Gmail APIs",
    ])

    with t_ai:
        up_char_col1, up_char_col2 = st.columns([2, 1])
        with up_char_col1:
            ai_ref_up = st.file_uploader(
                "📸 Upload Your Photo as Main Character (Optional — builds character & scenes from your photo)",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"{key_prefix}_ai_ref_up",
            )
            if ai_ref_up is not None:
                os.makedirs("uploaded_studio_media", exist_ok=True)
                rp = os.path.join("uploaded_studio_media", f"main_char_{int(time.time())}.png")
                Image.open(ai_ref_up).convert("RGB").save(rp)
                st.session_state.cast[0]["ref_photo"] = rp
                st.session_state.use_same_face_all_scenes = True
        with up_char_col2:
            if st.session_state.cast[0].get("ref_photo") and os.path.exists(st.session_state.cast[0]["ref_photo"]):
                st.image(st.session_state.cast[0]["ref_photo"], caption="Active Character Photo", width=90)

        style_short = {k: k.split("(")[0].strip() for k in ANIMATION_STYLES.keys()}
        new_style = button_selector("Cinema / Animation Style", list(ANIMATION_STYLES.keys()), st.session_state.animation_style_name, f"{key_prefix}_dk_style", cols=3, short_labels=style_short)
        if new_style != st.session_state.animation_style_name:
            st.session_state.animation_style_name = new_style
            st.rerun()

        img_engines = [
            "Pollinations (Free No-Key)",
            "Gemini Image (Best Consistency)",
            "Hugging Face (FLUX.1-schnell)",
            "Cloudflare Workers AI (FLUX)",
        ]
        new_ie = button_selector("AI Keyframe Generator", img_engines, st.session_state.img_engine_choice, f"{key_prefix}_dk_ie", cols=2)
        if new_ie != st.session_state.img_engine_choice:
            st.session_state.img_engine_choice = new_ie
            st.rerun()

        vid_engines = [
            "Auto (Google Veo 2 -> HF Wan 2.1 -> Free Space -> 2.5D Motion)",
            "Google Veo 2.0",
            "Hugging Face Video (Wan 2.1 I2V)",
            "Smooth 2.5D Cinema Motion (Instant Free)",
        ]
        new_ve = button_selector("AI Video Animation Engine", vid_engines, st.session_state.vid_engine_choice, f"{key_prefix}_dk_ve", cols=2)
        if new_ve != st.session_state.vid_engine_choice:
            st.session_state.vid_engine_choice = new_ve
            st.rerun()

        clip_sec = st.slider("Default Clip Duration (sec)", 2.5, 6.0, 4.0, 0.5, key=f"{key_prefix}_dk_dur")

        if st.button("🚀 Generate All AI Scenes & Animations", type="primary", key=f"{key_prefix}_dk_gen_all", use_container_width=True):
            record_undo_step("Generate AI Clips")
            os.makedirs("generated_keyframes", exist_ok=True)
            os.makedirs("generated_videos", exist_ok=True)
            style_desc = ANIMATION_STYLES[st.session_state.animation_style_name]
            cast_lookup = {c["name"]: c for c in st.session_state.cast}
            shared_ref = st.session_state.cast[0].get("ref_photo", "") if st.session_state.use_same_face_all_scenes else ""
            new_images, new_videos = [], []
            prog = st.progress(0.0)
            status = st.empty()

            for idx, sc in enumerate(st.session_state.scenes):
                char_obj = cast_lookup.get(sc.get("speaker", ""), st.session_state.cast[0])
                char_ref = shared_ref or char_obj.get("ref_photo", "")
                status.info(f"Scene {idx + 1}/{len(st.session_state.scenes)}: Rendering AI keyframe & animation...")
                full_prompt = f"{style_desc}. {sc.get('visual', '')}"

                kf_path = os.path.join("generated_keyframes", f"kf_{idx}_{int(time.time())}.png")
                pil_kf, img_src, img_errs = generate_ai_keyframe_pooled(
                    engine_choice=st.session_state.img_engine_choice,
                    cf_account_id=keys["cf_account_id"],
                    cf_api_token=keys["cf_api_token"],
                    hf_tokens=keys["hf_tokens"],
                    gemini_keys=keys["gemini_keys"],
                    prompt_text=full_prompt,
                    target_w=width,
                    target_h=height,
                    ref_photo_path=char_ref,
                    seed=800 + idx * 31,
                )
                if "Procedural" in (img_src or "") and img_errs:
                    st.warning(f"Scene {idx + 1} AI image fallback ({'; '.join(img_errs[-2:])}). Add a Gemini or HF key in '🔑 2-Gmail APIs' for full character accuracy!")
                else:
                    st.toast(f"Scene {idx + 1} image: {img_src}")
                pil_kf.save(kf_path)
                new_images.append(kf_path)

                vid_out = os.path.join("generated_videos", f"scene_{idx}_{int(time.time())}.mp4")
                gen_mp4 = None
                if "Smooth 2.5D" not in st.session_state.vid_engine_choice:
                    gen_mp4, vid_src, _ = generate_true_ai_video_pooled(
                        video_engine=st.session_state.vid_engine_choice,
                        hf_tokens=keys["hf_tokens"],
                        gemini_keys=keys["gemini_keys"],
                        fal_key=keys["fal_key"],
                        prompt_text=full_prompt,
                        action_motion=sc.get("action_motion", "Smooth cinematic motion"),
                        keyframe_path=kf_path,
                        out_mp4_path=vid_out,
                        target_w=width,
                        target_h=height,
                    )
                    if gen_mp4:
                        st.toast(f"Scene {idx + 1}: Animated via {vid_src}")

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
                        blur_radius=st.session_state.editor_blur,
                        video_fx=sc.get("suggested_fx", st.session_state.editor_video_fx),
                        bg_mode=st.session_state.bg_fit_mode,
                        motion_strength=st.session_state.motion_strength_mode,
                    )
                    new_videos.append(vid_out)

                prog.progress((idx + 1) / max(1, len(st.session_state.scenes)))

            st.session_state.images = new_images
            st.session_state.scene_videos = new_videos
            status.success(f"Generated {len(new_videos)} animated clips!")
            st.rerun()

    with t_lip:
        st.markdown("#### 🗣️ Character Face Reference, Voiceover & AI Lip-Sync")
        ref_up = st.file_uploader("Upload Character Face Photo (Consistent Face + Lip-Sync)", type=["png", "jpg", "jpeg", "webp"], key=f"{key_prefix}_ref_up")
        if ref_up is not None:
            os.makedirs("uploaded_studio_media", exist_ok=True)
            rp = os.path.join("uploaded_studio_media", f"cast_ref_{int(time.time())}.png")
            Image.open(ref_up).convert("RGB").save(rp)
            st.session_state.cast[0]["ref_photo"] = rp
            st.success("Reference face saved!")

        voice_short = {k: k.replace("English ", "EN ").replace("Kannada ", "KN ").replace("Hindi ", "HI ") for k in TTS_VOICES.keys()}
        new_vo = button_selector("Select AI Voice", list(TTS_VOICES.keys()), st.session_state.voice_style_label, f"{key_prefix}_dk_vo", cols=2, short_labels=voice_short)
        if new_vo != st.session_state.voice_style_label:
            st.session_state.voice_style_label = new_vo
            st.rerun()

        lv1, lv2 = st.columns(2)
        with lv1:
            if st.button("🎙️ 1. Generate All Voiceovers (Free Edge-TTS)", type="primary", key=f"{key_prefix}_dk_genvo", use_container_width=True):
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
                st.success(f"Generated {len(aud_paths)} voiceovers!")
        with lv2:
            if st.button(f"🗣️ 2. Apply AI Lip-Sync to Scene {cur_idx + 1}", key=f"{key_prefix}_dk_lipsync", use_container_width=True):
                face_src = (
                    st.session_state.images[cur_idx]
                    if cur_idx < len(st.session_state.images) and os.path.exists(st.session_state.images[cur_idx])
                    else st.session_state.cast[0].get("ref_photo", "")
                )
                aud_src = st.session_state.audio_files[cur_idx] if cur_idx < len(st.session_state.audio_files) else ""
                if not face_src or not aud_src:
                    st.warning("Generate Keyframes (AI Animate) and Voiceovers first!")
                else:
                    os.makedirs("generated_videos", exist_ok=True)
                    ls_out = os.path.join("generated_videos", f"lipsync_{cur_idx}_{int(time.time())}.mp4")
                    with st.spinner("Running AI Lip-Sync (SadTalker)..."):
                        mp4_ls, ls_eng, ls_errs = apply_ai_lipsync(face_src, aud_src, ls_out, fal_key=keys["fal_key"], hf_token=keys["hf_token"])
                        if mp4_ls and os.path.exists(mp4_ls):
                            while len(st.session_state.scene_videos) <= cur_idx:
                                st.session_state.scene_videos.append(mp4_ls)
                            st.session_state.scene_videos[cur_idx] = mp4_ls
                            st.success(f"Lip-Sync applied via {ls_eng}!")
                        else:
                            st.error(f"Lip-Sync busy/unavailable ({'; '.join(ls_errs[:2])}). Add a free HF token or fal.ai key in 2-Gmail APIs.")

    with t_fx:
        cg1, cg2, cg3 = st.columns(3)
        with cg1:
            st.session_state.editor_brightness = st.slider("Brightness", 0.6, 1.5, st.session_state.editor_brightness, 0.02, key=f"{key_prefix}_dk_br")
            st.session_state.editor_contrast = st.slider("Contrast", 0.6, 1.6, st.session_state.editor_contrast, 0.02, key=f"{key_prefix}_dk_ct")
        with cg2:
            st.session_state.editor_saturation = st.slider("Saturation", 0.5, 1.8, st.session_state.editor_saturation, 0.02, key=f"{key_prefix}_dk_sat")
            st.session_state.editor_sharpness = st.slider("Sharpness", 0.5, 2.0, st.session_state.editor_sharpness, 0.05, key=f"{key_prefix}_dk_sh")
        with cg3:
            st.session_state.editor_blur = st.slider("Soft Blur", 0.0, 4.0, st.session_state.editor_blur, 0.2, key=f"{key_prefix}_dk_bl")

        new_gfx = button_selector("Filter / FX (Updates Live Preview)", VIDEO_FX_CHOICES, st.session_state.editor_video_fx, f"{key_prefix}_dk_gfx", cols=4)
        if new_gfx != st.session_state.editor_video_fx:
            st.session_state.editor_video_fx = new_gfx
            st.rerun()

    with t_trim:
        new_mot = button_selector(f"Scene {cur_idx + 1} Camera Motion", MOTION_CHOICES, sc_obj.get("motion", "Zoom In"), f"{key_prefix}_dk_mot", cols=3)
        if new_mot != sc_obj.get("motion"):
            sc_obj["motion"] = new_mot
            st.rerun()

        new_ms = button_selector("Motion Strength", MOTION_INTENSITY_CHOICES, st.session_state.motion_strength_mode, f"{key_prefix}_dk_ms", cols=3)
        if new_ms != st.session_state.motion_strength_mode:
            st.session_state.motion_strength_mode = new_ms
            st.rerun()

        if cur_idx < len(st.session_state.scene_videos) and os.path.exists(st.session_state.scene_videos[cur_idx]):
            tr_c1, tr_c2 = st.columns(2)
            with tr_c1:
                sc_obj["trim_start"] = st.number_input("Trim Start (sec)", 0.0, 120.0, float(sc_obj.get("trim_start", 0.0)), 0.5, key=f"{key_prefix}_dk_ts_{cur_idx}")
            with tr_c2:
                sc_obj["trim_end"] = st.number_input("Trim End (sec, 0=Full)", 0.0, 120.0, float(sc_obj.get("trim_end", 0.0)), 0.5, key=f"{key_prefix}_dk_te_{cur_idx}")

            mv1, mv2, mv3, mv4 = st.columns(4)
            with mv1:
                if st.button("⬆️ Move Up", key=f"{key_prefix}_dk_up", disabled=(cur_idx == 0), use_container_width=True):
                    st.session_state.scene_videos[cur_idx - 1], st.session_state.scene_videos[cur_idx] = st.session_state.scene_videos[cur_idx], st.session_state.scene_videos[cur_idx - 1]
                    st.session_state.preview_scene_idx = cur_idx - 1
                    st.rerun()
            with mv2:
                if st.button("⬇️ Move Down", key=f"{key_prefix}_dk_dn", disabled=(cur_idx >= len(st.session_state.scene_videos) - 1), use_container_width=True):
                    st.session_state.scene_videos[cur_idx + 1], st.session_state.scene_videos[cur_idx] = st.session_state.scene_videos[cur_idx], st.session_state.scene_videos[cur_idx + 1]
                    st.session_state.preview_scene_idx = cur_idx + 1
                    st.rerun()
            with mv3:
                if st.button("📄 Duplicate", key=f"{key_prefix}_dk_dup", use_container_width=True):
                    st.session_state.scene_videos.insert(cur_idx + 1, st.session_state.scene_videos[cur_idx])
                    st.rerun()
            with mv4:
                if st.button("🗑️ Delete Clip", key=f"{key_prefix}_dk_del", use_container_width=True):
                    st.session_state.scene_videos.pop(cur_idx)
                    st.rerun()

    with t_aud:
        sfx_keys = list(FREE_SFX_LIBRARY.keys())
        new_sfx = button_selector(f"Scene {cur_idx + 1} Sound Effect (SFX)", sfx_keys, sc_obj.get("suggested_sfx", "None"), f"{key_prefix}_dk_sfx", cols=3)
        if new_sfx != sc_obj.get("suggested_sfx"):
            sc_obj["suggested_sfx"] = new_sfx
            st.rerun()
        if new_sfx != "None":
            try:
                sp = resolve_sfx_path(new_sfx, idx=cur_idx)
                if sp and os.path.exists(sp):
                    st.audio(sp)
            except Exception:
                pass

        bgm_keys = list(FREE_BGM_PRESETS.keys())
        new_bgm = button_selector("Background Music (BGM)", bgm_keys, st.session_state.bgm_preset_name, f"{key_prefix}_dk_bgm", cols=2)
        if new_bgm != st.session_state.bgm_preset_name:
            st.session_state.bgm_preset_name = new_bgm
            st.rerun()
        if st.session_state.bgm_preset_name != "None":
            bp = resolve_bgm_path(st.session_state.bgm_preset_name, total_dur=8.0)
            if bp and os.path.exists(bp):
                st.audio(bp)

        up_bgm = st.file_uploader("Upload Custom Music (MP3/WAV)", type=["mp3", "wav", "m4a"], key=f"{key_prefix}_dk_upbgm")
        if up_bgm:
            os.makedirs("uploaded_studio_media", exist_ok=True)
            bp = os.path.join("uploaded_studio_media", f"bgm_{int(time.time())}.mp3")
            with open(bp, "wb") as f:
                f.write(up_bgm.getbuffer())
            st.session_state.bgm_audio_path = bp
            st.success("Custom music loaded!")

        am1, am2 = st.columns(2)
        with am1:
            st.session_state.voice_volume = st.slider("Voice Volume", 0.2, 1.5, st.session_state.voice_volume, 0.05, key=f"{key_prefix}_dk_vvol")
            st.session_state.bgm_volume = st.slider("BGM Volume", 0.0, 0.6, st.session_state.bgm_volume, 0.02, key=f"{key_prefix}_dk_bvol")
        with am2:
            st.session_state.bgm_duck_enabled = st.checkbox("Auto-Duck BGM During Speech", value=st.session_state.bgm_duck_enabled, key=f"{key_prefix}_dk_duck")
            st.session_state.sfx_volume = st.slider("SFX Volume", 0.0, 1.0, st.session_state.sfx_volume, 0.05, key=f"{key_prefix}_dk_svol")

    with t_txt:
        st.session_state.top_hook_enabled = st.checkbox("Show Top Hook Banner", value=st.session_state.top_hook_enabled, key=f"{key_prefix}_dk_hkon")
        if st.session_state.top_hook_enabled:
            ht1, ht2 = st.columns([2, 1])
            with ht1:
                st.session_state.top_hook_text = st.text_input("Hook Banner Text", value=st.session_state.top_hook_text, key=f"{key_prefix}_dk_hktxt")
            with ht2:
                st.session_state.top_hook_highlights = st.text_input("Yellow Highlight Words", value=st.session_state.top_hook_highlights, key=f"{key_prefix}_dk_hkhi")

        new_lang = button_selector("Subtitle & Voice Language", ["English", "Kannada", "None"], st.session_state.subtitle_lang, f"{key_prefix}_dk_lang", cols=3)
        if new_lang != st.session_state.subtitle_lang:
            st.session_state.subtitle_lang = new_lang
            st.rerun()

        new_pos = button_selector("Subtitle Position", SUBTITLE_POSITIONS, st.session_state.subtitle_position, f"{key_prefix}_dk_spos", cols=3)
        if new_pos != st.session_state.subtitle_position:
            st.session_state.subtitle_position = new_pos
            st.rerun()

        st.session_state.subtitle_scale = st.slider("Subtitle Size", 0.6, 1.3, st.session_state.subtitle_scale, 0.05, key=f"{key_prefix}_dk_subsc")

    with t_tr:
        new_tr = button_selector("Scene Transition Effect", TRANSITION_CHOICES, st.session_state.transition_name, f"{key_prefix}_dk_tr", cols=3)
        if new_tr != st.session_state.transition_name:
            st.session_state.transition_name = new_tr
            st.rerun()
        st.session_state.transition_dur = st.slider("Transition Speed (sec)", 0.2, 0.8, st.session_state.transition_dur, 0.05, key=f"{key_prefix}_dk_trd")

    with t_keys:
        st.markdown("#### 🔑 Connect Your 2 Gmail IDs (Saved Permanently Once Entered)")
        st.caption(
            "Google requires creating your free API key once at `aistudio.google.com/apikey` (it cannot be minted automatically by email). "
            "Paste each key once below and click **💾 Save Keys Permanently**—you will never need to re-enter them."
        )
        k1, k2 = st.columns(2)
        with k1:
            st.session_state.gmail_1 = st.text_input("Gmail #1", value=st.session_state.gmail_1, placeholder="yourname1@gmail.com", key=f"{key_prefix}_dk_gm1")
            st.session_state.gemini_key_1 = st.text_input("Gemini Key #1 (Gmail 1)", value=st.session_state.gemini_key_1, type="password", key=f"{key_prefix}_dk_gk1")
            st.session_state.hf_token_1 = st.text_input("HF Token #1", value=st.session_state.hf_token_1, type="password", key=f"{key_prefix}_dk_hf1")
        with k2:
            st.session_state.gmail_2 = st.text_input("Gmail #2", value=st.session_state.gmail_2, placeholder="yourname2@gmail.com", key=f"{key_prefix}_dk_gm2")
            st.session_state.gemini_key_2 = st.text_input("Gemini Key #2 (Gmail 2)", value=st.session_state.gemini_key_2, type="password", key=f"{key_prefix}_dk_gk2")
            st.session_state.hf_token_2 = st.text_input("HF Token #2", value=st.session_state.hf_token_2, type="password", key=f"{key_prefix}_dk_hf2")
        st.session_state.fal_key = st.text_input("fal.ai Key (Optional for SadTalker / Wan)", value=st.session_state.fal_key, type="password", key=f"{key_prefix}_dk_fal")
        if st.button("💾 Save Keys Permanently (Auto-Load Next Time)", type="primary", key=f"{key_prefix}_dk_save_keys", use_container_width=True):
            save_studio_keys({
                "gmail_1": st.session_state.gmail_1,
                "gmail_2": st.session_state.gmail_2,
                "gemini_key_1": st.session_state.gemini_key_1,
                "gemini_key_2": st.session_state.gemini_key_2,
                "hf_token_1": st.session_state.hf_token_1,
                "hf_token_2": st.session_state.hf_token_2,
                "cf_account_id": st.session_state.cf_account_id,
                "cf_api_token": st.session_state.cf_api_token,
                "fal_key": st.session_state.fal_key,
            })
            st.success("Saved! Your keys will now auto-load on every page and restart.")
