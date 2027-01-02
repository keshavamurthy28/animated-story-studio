import os
import time

import streamlit as st
from PIL import Image

from studio_core import (
    ATMOSPHERE_OVERLAYS,
    BGM_MOODS,
    CAMERA_MOTIONS,
    EMOTION_CHOICES,
    FILTER_PRESETS,
    FORMAT_PRESETS,
    SFX_LIBRARY,
    TRANSITION_PRESETS,
    TTS_VOICES,
    VIDEO_MODES,
    animate_scene_clip,
    apply_ai_lipsync,
    apply_atmosphere_overlay,
    apply_filters_and_grade,
    build_locked_image_prompt,
    ensure_exact_size,
    generate_bgm_mood,
    generate_scene_keyframe,
    generate_scene_voiceover,
    generate_sfx_file,
    render_captions_and_hook,
    render_final_movie,
)
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">STEP 2 & 3 • INSHOT STUDIO</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🎬 Visual & AI Video Studio</span></div>
        <span style="font-size:12px;">Zero Dropdowns • Monitor + Inspector + Timeline Strip + InShot Tool Dock</span>
    </div>
    """,
    unsafe_allow_html=True,
)

scenes = st.session_state.scenes
num_sc = len(scenes)
cur_idx = min(st.session_state.active_scene_idx, max(0, num_sc - 1))
st.session_state.active_scene_idx = cur_idx
sc = scenes[cur_idx]

# ==============================================================================
# TOP WORKSPACE: MONITOR (LEFT) + SCENE INSPECTOR (RIGHT)
# ==============================================================================
mon_col, insp_col = st.columns([1.05, 1.35])

with mon_col:
    with st.container(border=True):
        fmt_keys = list(FORMAT_PRESETS.keys())
        fmt_short = {"9:16 Reels / Shorts": "📱 9:16", "16:9 YouTube / Movie": "📺 16:9", "1:1 Square Post": "🟦 1:1", "4:5 Portrait Feed": "🖼️ 4:5"}
        new_fmt = button_selector("", fmt_keys, st.session_state.format_preset, "p2_fmt", cols=4, short_labels=fmt_short)
        if new_fmt != st.session_state.format_preset:
            st.session_state.format_preset = new_fmt
            st.rerun()
        w, h, ratio_str = FORMAT_PRESETS[st.session_state.format_preset]

        if cur_idx < len(st.session_state.images) and os.path.exists(st.session_state.images[cur_idx]):
            with Image.open(st.session_state.images[cur_idx]) as im:
                base_pil = im.convert("RGB")
        else:
            base_pil = Image.new("RGB", (w, h), (18, 24, 42))

        cap_scale = min(1.0, 720.0 / max(1, min(w, h)))
        pw, ph = max(480, int(w * cap_scale)), max(480, int(h * cap_scale))
        pv = ensure_exact_size(base_pil, pw, ph, bg_mode=st.session_state.bg_fit_mode)
        pv = apply_filters_and_grade(pv, st.session_state.brightness, st.session_state.contrast, st.session_state.saturation, st.session_state.sharpness, st.session_state.filter_name)
        pv = apply_atmosphere_overlay(pv, sc.get("atmosphere", "None"), t_sec=1.2, seed=42 + cur_idx)
        pv = render_captions_and_hook(
            pv, sc.get("narration", ""), pw, ph,
            caption_mode=st.session_state.caption_mode,
            position=st.session_state.caption_pos,
            scale=st.session_state.caption_scale,
            t_rel=1.2,
            clip_dur=float(sc.get("duration", 4.0)),
            hook_enabled=st.session_state.hook_enabled,
            hook_text=st.session_state.hook_text,
            hook_highlights=st.session_state.hook_highlights,
        )
        st.image(pv, caption=f"Monitor ({ratio_str}) • Scene {cur_idx + 1}/{num_sc}", use_container_width=True)

        t1, t2, t3 = st.columns(3)
        with t1:
            if st.button("◀ Prev", disabled=(cur_idx == 0)):
                st.session_state.active_scene_idx = max(0, cur_idx - 1)
                st.rerun()
        with t2:
            if st.button("▶ Play Clip"):
                if cur_idx < len(st.session_state.scene_videos) and os.path.exists(st.session_state.scene_videos[cur_idx]):
                    st.session_state.preview_motion_mp4 = st.session_state.scene_videos[cur_idx]
                else:
                    st.info("Animate this scene first in '🎬 Animate Clip' below.")
        with t3:
            if st.button("Next ▶", disabled=(cur_idx >= num_sc - 1)):
                st.session_state.active_scene_idx = min(num_sc - 1, cur_idx + 1)
                st.rerun()

        if st.session_state.preview_motion_mp4 and os.path.exists(st.session_state.preview_motion_mp4):
            st.video(st.session_state.preview_motion_mp4)

with insp_col:
    with st.container(border=True):
        st.markdown(f"#### 🎛️ Scene {cur_idx + 1} Inspector")
        cast_names = [c["name"] for c in st.session_state.cast] or ["Narrator"]
        new_sp = button_selector("Speaking Character", cast_names, sc.get("speaker", cast_names[0]), f"in_sp_{cur_idx}", cols=3)
        if new_sp != sc.get("speaker"):
            sc["speaker"] = new_sp
            st.rerun()

        sc["narration"] = st.text_area("Dialogue / Narration", value=sc.get("narration", ""), height=66, key=f"in_nar_{cur_idx}")
        sc["place"] = st.text_input("Place / Location & Lighting (Optional)", value=sc.get("place", ""), placeholder="e.g., Rainy neon street at night, ancient palace hall...", key=f"in_pl_{cur_idx}")
        sc["visual"] = st.text_area("Visual Scene Prompt", value=sc.get("visual", ""), height=66, key=f"in_vis_{cur_idx}")

        new_emo = button_selector("Character Emotion / Expression", EMOTION_CHOICES, sc.get("emotion", "Dramatic"), f"in_emo_{cur_idx}", cols=4)
        if new_emo != sc.get("emotion"):
            sc["emotion"] = new_emo
            st.rerun()

        new_mot = button_selector("Camera Motion", CAMERA_MOTIONS, sc.get("motion", "Slow Push-In"), f"in_mot_{cur_idx}", cols=3)
        if new_mot != sc.get("motion"):
            sc["motion"] = new_mot
            st.rerun()

        new_atm = button_selector("Atmosphere Overlay", ATMOSPHERE_OVERLAYS, sc.get("atmosphere", "None"), f"in_atm_{cur_idx}", cols=3)
        if new_atm != sc.get("atmosphere"):
            sc["atmosphere"] = new_atm
            st.rerun()

        sc["duration"] = st.number_input("Scene Duration (sec)", 1.5, 15.0, float(sc.get("duration", 4.0)), 0.5, key=f"in_dur_{cur_idx}")

        st.divider()
        ready_vids = [p for p in st.session_state.scene_videos if os.path.exists(p)]
        if st.button(f"🎬 Export Final Movie MP4 ({len(ready_vids)}/{num_sc} clips)", type="primary"):
            if not ready_vids:
                st.error("Generate & animate clips in the toolbar below first!")
            else:
                prog = st.progress(0.1)
                log = st.empty()
                log.info("Compositing transitions, captions, voiceover, SFX & BGM into H.264 MP4...")
                try:
                    out_mp4 = render_final_movie(
                        vids=ready_vids,
                        scenes=st.session_state.scenes,
                        audio_files=st.session_state.audio_files,
                        width=w,
                        height=h,
                        bg_fit_mode=st.session_state.bg_fit_mode,
                        brightness=st.session_state.brightness,
                        contrast=st.session_state.contrast,
                        saturation=st.session_state.saturation,
                        sharpness=st.session_state.sharpness,
                        filter_name=st.session_state.filter_name,
                        caption_mode=st.session_state.caption_mode,
                        caption_pos=st.session_state.caption_pos,
                        caption_scale=st.session_state.caption_scale,
                        hook_enabled=st.session_state.hook_enabled,
                        hook_text=st.session_state.hook_text,
                        hook_highlights=st.session_state.hook_highlights,
                        transition_name=st.session_state.transition_name,
                        transition_dur=st.session_state.transition_dur,
                        voice_vol=st.session_state.voice_vol,
                        sfx_vol=st.session_state.sfx_vol,
                        bgm_mood=st.session_state.bgm_mood,
                        bgm_custom_path=st.session_state.bgm_custom_path,
                        bgm_vol=st.session_state.bgm_vol,
                        bgm_duck=st.session_state.bgm_duck,
                        bgm_duck_vol=st.session_state.bgm_duck_vol,
                        out_prefix=st.session_state.project_name.replace(" ", "_"),
                    )
                    prog.progress(1.0)
                    log.success("Export complete!")
                    st.session_state.final_mp4_path = out_mp4
                except Exception as exc:
                    st.error(f"Export failed: {exc}")

        if st.session_state.final_mp4_path and os.path.exists(st.session_state.final_mp4_path):
            st.video(st.session_state.final_mp4_path)
            with open(st.session_state.final_mp4_path, "rb") as f:
                st.download_button("⬇️ Download Final MP4", data=f.read(), file_name=os.path.basename(st.session_state.final_mp4_path), mime="video/mp4")

# ==============================================================================
# VISUAL HORIZONTAL TIMELINE STRIP
# ==============================================================================
st.markdown("#### 🎞️ Timeline Strip")
tl_cols = st.columns(min(8, max(1, num_sc)))
for i in range(num_sc):
    with tl_cols[i % len(tl_cols)]:
        has_img = i < len(st.session_state.images) and os.path.exists(st.session_state.images[i])
        has_vid = i < len(st.session_state.scene_videos) and os.path.exists(st.session_state.scene_videos[i])
        has_vo = i < len(st.session_state.audio_files) and os.path.exists(st.session_state.audio_files[i])
        icon = "🎬" if has_vid else ("🖼️" if has_img else "⬜")
        vo_tag = "🎙️" if has_vo else ""
        if st.button(f"{'▶ ' if i == cur_idx else ''}{icon} S{i + 1} {vo_tag}", key=f"tl_s_{i}", type=("primary" if i == cur_idx else "secondary")):
            st.session_state.active_scene_idx = i
            st.rerun()

act1, act2, act3, act4, act5 = st.columns(5)
with act1:
    if st.button("➕ Add Scene"):
        scenes.append({"speaker": st.session_state.cast[0]["name"], "narration": "New scene line.", "emotion": "Dramatic", "place": "", "visual": "Cinematic portrait", "motion": "Slow Push-In", "atmosphere": "None", "sfx": "None", "duration": 3.5, "trim_start": 0.0, "trim_end": 0.0})
        st.session_state.active_scene_idx = len(scenes) - 1
        st.rerun()
with act2:
    if st.button("📄 Duplicate"):
        scenes.insert(cur_idx + 1, dict(sc))
        st.rerun()
with act3:
    if st.button("◀ Move Left", disabled=(cur_idx == 0)):
        scenes[cur_idx - 1], scenes[cur_idx] = scenes[cur_idx], scenes[cur_idx - 1]
        st.session_state.active_scene_idx = cur_idx - 1
        st.rerun()
with act4:
    if st.button("Move Right ▶", disabled=(cur_idx >= num_sc - 1)):
        scenes[cur_idx + 1], scenes[cur_idx] = scenes[cur_idx], scenes[cur_idx + 1]
        st.session_state.active_scene_idx = cur_idx + 1
        st.rerun()
with act5:
    if st.button("🗑️ Delete", disabled=(num_sc <= 1)):
        scenes.pop(cur_idx)
        st.session_state.active_scene_idx = max(0, cur_idx - 1)
        st.rerun()

# ==============================================================================
# INSHOT-STYLE BOTTOM TOOLBAR (7 CLEAN ICON TABS)
# ==============================================================================
tab_img, tab_anim, tab_vo, tab_cap, tab_aud, tab_flt, tab_tr = st.tabs([
    "✨ Generate AI Image",
    "🎬 Animate Clip",
    "🎙️ Voiceover",
    "🔤 Auto Captions",
    "🎵 Music & SFX",
    "🎨 Filters & Grade",
    "🔀 Transitions",
])

with tab_img:
    ic1, ic2 = st.columns(2)
    with ic1:
        if st.button(f"🖼️ Generate Image (Scene {cur_idx + 1})"):
            os.makedirs("generated_keyframes", exist_ok=True)
            full_p, seed, ref_p = build_locked_image_prompt(
                sc.get("visual", ""), st.session_state.art_style_name, st.session_state.cast,
                sc.get("speaker", ""), emotion=sc.get("emotion", ""), place=sc.get("place", ""),
            )
            with st.spinner("Generating locked character keyframe..."):
                pil_im, src, errs = generate_scene_keyframe(full_p, w, h, gemini_keys=g_pool, hf_tokens=h_pool, ref_photo_path=ref_p, seed=seed + cur_idx)
                kf_p = os.path.join("generated_keyframes", f"kf_{cur_idx}_{int(time.time())}.png")
                pil_im.save(kf_p)
                while len(st.session_state.images) <= cur_idx:
                    st.session_state.images.append("")
                st.session_state.images[cur_idx] = kf_p
                if "Fallback" in src:
                    st.warning(f"Used {src}. Errors: {'; '.join(errs[:2])}")
                else:
                    st.success(f"Generated via {src}!")
                st.rerun()
    with ic2:
        if st.button("🚀 Batch Generate ALL Scene Images", type="primary"):
            os.makedirs("generated_keyframes", exist_ok=True)
            prog = st.progress(0.0)
            log = st.empty()
            new_imgs = []
            for i, s_item in enumerate(scenes):
                log.info(f"Scene {i + 1}/{num_sc}: Generating AI keyframe...")
                full_p, seed, ref_p = build_locked_image_prompt(
                    s_item.get("visual", ""), st.session_state.art_style_name, st.session_state.cast,
                    s_item.get("speaker", ""), emotion=s_item.get("emotion", ""), place=s_item.get("place", ""),
                )
                pil_im, src, errs = generate_scene_keyframe(full_p, w, h, gemini_keys=g_pool, hf_tokens=h_pool, ref_photo_path=ref_p, seed=seed + i)
                kf_p = os.path.join("generated_keyframes", f"kf_{i}_{int(time.time())}.png")
                pil_im.save(kf_p)
                new_imgs.append(kf_p)
                if "Fallback" in src and errs:
                    st.warning(f"Scene {i + 1} fallback ({errs[0]})")
                prog.progress((i + 1) / num_sc)
            st.session_state.images = new_imgs
            log.success(f"Generated {len(new_imgs)} keyframes!")
            st.rerun()

with tab_anim:
    new_vm = button_selector("Creation Mode", VIDEO_MODES, st.session_state.video_mode, "p2_vmode", cols=4)
    if new_vm != st.session_state.video_mode:
        st.session_state.video_mode = new_vm
        st.rerun()

    st.session_state.use_ai_video = st.checkbox(
        "Try Free AI Video (Local Wan2GP -> Google Veo 2.0 -> HF Wan 2.1 / LTX-Video -> ZeroGPU) before 30fps 2.5D Parallax",
        value=st.session_state.use_ai_video,
    )
    an1, an2 = st.columns(2)
    with an1:
        if st.button("🎬 Animate ALL Scenes", type="primary"):
            if len(st.session_state.images) < num_sc or any(not os.path.exists(p) for p in st.session_state.images[:num_sc]):
                st.error("Generate all scene images in '✨ Generate AI Image' first!")
            else:
                os.makedirs("generated_videos", exist_ok=True)
                prog = st.progress(0.0)
                log = st.empty()
                new_vids = []
                for i, s_item in enumerate(scenes):
                    log.info(f"Scene {i + 1}/{num_sc}: Animating ({s_item.get('motion', 'Slow Push-In')} + {s_item.get('atmosphere', 'None')})...")
                    out_v = os.path.join("generated_videos", f"clip_{i}_{int(time.time())}.mp4")
                    mp4_p, eng, _ = animate_scene_clip(
                        img_path=st.session_state.images[i],
                        out_mp4_path=out_v,
                        prompt_text=f"{s_item.get('visual', '')}. Emotion: {s_item.get('emotion', '')}. Place: {s_item.get('place', '')}",
                        target_w=w,
                        target_h=h,
                        duration=float(s_item.get("duration", 4.0)),
                        motion_preset=s_item.get("motion", "Slow Push-In"),
                        atmosphere=s_item.get("atmosphere", "None"),
                        use_ai_video=st.session_state.use_ai_video,
                        gemini_keys=g_pool,
                        hf_tokens=h_pool,
                        local_wan2gp_url=st.session_state.local_wan2gp_url,
                        scene_idx=i,
                        bg_fit_mode=st.session_state.bg_fit_mode,
                    )
                    new_vids.append(mp4_p)
                    prog.progress((i + 1) / num_sc)
                st.session_state.scene_videos = new_vids
                log.success(f"Animated {len(new_vids)} clips! Click '🎬 Export Final Movie MP4' above.")
                st.rerun()
    with an2:
        if st.button(f"🗣️ AI Lip-Sync (Scene {cur_idx + 1})"):
            face_p = st.session_state.images[cur_idx] if cur_idx < len(st.session_state.images) else ""
            aud_p = st.session_state.audio_files[cur_idx] if cur_idx < len(st.session_state.audio_files) else ""
            if not face_p or not aud_p:
                st.warning("Generate Scene Image and Voiceover first!")
            else:
                os.makedirs("generated_videos", exist_ok=True)
                ls_out = os.path.join("generated_videos", f"lipsync_{cur_idx}_{int(time.time())}.mp4")
                with st.spinner("Running SadTalker Lip-Sync..."):
                    mp4_ls, eng, errs = apply_ai_lipsync(face_p, aud_p, ls_out, hf_tokens=h_pool)
                    if mp4_ls and os.path.exists(mp4_ls):
                        while len(st.session_state.scene_videos) <= cur_idx:
                            st.session_state.scene_videos.append(mp4_ls)
                        st.session_state.scene_videos[cur_idx] = mp4_ls
                        st.success(f"Lip-Sync applied via {eng}!")
                    else:
                        st.error(f"Lip-Sync Space busy/unavailable: {'; '.join(errs[:2])}")

with tab_vo:
    st.caption("Free Microsoft Edge Neural TTS (Hindi, Urdu, English, Kannada) — auto-syncs scene duration to voiceover + 0.3s.")
    v_keys = list(TTS_VOICES.keys())
    v_short = {k: k.replace("English ", "EN ").replace("Kannada ", "KN ").replace("Hindi ", "HI ").replace("Urdu ", "UR ") for k in v_keys}
    if "p2_def_vo" not in st.session_state:
        st.session_state.p2_def_vo = v_keys[0]
    new_vo = button_selector("Default Narrator Voice", v_keys, st.session_state.p2_def_vo, "p2_vo_btn", cols=3, short_labels=v_short)
    if new_vo != st.session_state.p2_def_vo:
        st.session_state.p2_def_vo = new_vo
        st.rerun()

    if st.button("🎙️ Generate All Voiceovers & Sync Durations", type="primary"):
        os.makedirs("generated_audio", exist_ok=True)
        cast_map = {c["name"]: c.get("voice", st.session_state.p2_def_vo) for c in st.session_state.cast}
        prog = st.progress(0.0)
        log = st.empty()
        auds = []
        for i, s_item in enumerate(scenes):
            log.info(f"Scene {i + 1}/{num_sc}: Synthesizing voiceover...")
            v_lbl = cast_map.get(s_item.get("speaker", ""), st.session_state.p2_def_vo)
            mp3_p = os.path.join("generated_audio", f"vo_{i}_{int(time.time())}.mp3")
            _, dur = generate_scene_voiceover(s_item.get("narration", ""), v_lbl, mp3_p)
            s_item["duration"] = round(max(2.5, dur + 0.3), 1)
            auds.append(mp3_p)
            prog.progress((i + 1) / num_sc)
        st.session_state.audio_files = auds
        log.success("Voiceovers generated & durations synced!")
        st.rerun()

    if cur_idx < len(st.session_state.audio_files) and os.path.exists(st.session_state.audio_files[cur_idx]):
        st.audio(st.session_state.audio_files[cur_idx])

with tab_cap:
    new_cm = button_selector("Caption Style", ["Word-by-Word", "Phrase", "Off"], st.session_state.caption_mode, "p2_cm", cols=3)
    if new_cm != st.session_state.caption_mode:
        st.session_state.caption_mode = new_cm
        st.rerun()

    new_cp = button_selector("Caption Position", ["Bottom", "Center", "Top"], st.session_state.caption_pos, "p2_cp", cols=3)
    if new_cp != st.session_state.caption_pos:
        st.session_state.caption_pos = new_cp
        st.rerun()

    st.session_state.caption_scale = st.slider("Caption Size", 0.6, 1.4, st.session_state.caption_scale, 0.05)
    st.session_state.hook_enabled = st.checkbox("Enable Top Hook Banner", value=st.session_state.hook_enabled)
    if st.session_state.hook_enabled:
        hk1, hk2 = st.columns([2, 1])
        with hk1:
            st.session_state.hook_text = st.text_input("Top Hook Text", value=st.session_state.hook_text)
        with hk2:
            st.session_state.hook_highlights = st.text_input("Yellow Highlight Words", value=st.session_state.hook_highlights)

with tab_aud:
    mood_keys = list(BGM_MOODS.keys())
    new_mood = button_selector("Background Music Mood", mood_keys, st.session_state.bgm_mood, "p2_bgm", cols=3)
    if new_mood != st.session_state.bgm_mood:
        st.session_state.bgm_mood = new_mood
        st.rerun()
    if st.session_state.bgm_mood != "None":
        bp = generate_bgm_mood(st.session_state.bgm_mood, duration=8.0)
        if bp and os.path.exists(bp):
            st.audio(bp)

    sfx_keys = list(SFX_LIBRARY.keys())
    new_sfx = button_selector(f"Scene {cur_idx + 1} SFX Cue", sfx_keys, sc.get("sfx", "None"), f"p2_sfx_{cur_idx}", cols=4)
    if new_sfx != sc.get("sfx"):
        sc["sfx"] = new_sfx
        st.rerun()
    if sc.get("sfx", "None") != "None":
        sp = generate_sfx_file(sc["sfx"])
        if sp and os.path.exists(sp):
            st.audio(sp)

    a1, a2 = st.columns(2)
    with a1:
        st.session_state.voice_vol = st.slider("Voiceover Volume", 0.2, 1.5, st.session_state.voice_vol, 0.05)
        st.session_state.bgm_vol = st.slider("BGM Volume", 0.0, 0.6, st.session_state.bgm_vol, 0.02)
    with a2:
        st.session_state.bgm_duck = st.checkbox("Auto-Lower BGM During Speech", value=st.session_state.bgm_duck)
        st.session_state.sfx_vol = st.slider("SFX Volume", 0.0, 1.0, st.session_state.sfx_vol, 0.05)

with tab_flt:
    new_flt = button_selector("Color Filter Preset", FILTER_PRESETS, st.session_state.filter_name, "p2_flt", cols=4)
    if new_flt != st.session_state.filter_name:
        st.session_state.filter_name = new_flt
        st.rerun()
    f1, f2 = st.columns(2)
    with f1:
        st.session_state.brightness = st.slider("Brightness", 0.6, 1.5, st.session_state.brightness, 0.02)
        st.session_state.contrast = st.slider("Contrast", 0.6, 1.6, st.session_state.contrast, 0.02)
    with f2:
        st.session_state.saturation = st.slider("Saturation", 0.5, 1.8, st.session_state.saturation, 0.02)
        st.session_state.sharpness = st.slider("Sharpness", 0.5, 2.0, st.session_state.sharpness, 0.05)

with tab_tr:
    new_tr = button_selector("Scene Transition", TRANSITION_PRESETS, st.session_state.transition_name, "p2_tr", cols=3)
    if new_tr != st.session_state.transition_name:
        st.session_state.transition_name = new_tr
        st.rerun()
    st.session_state.transition_dur = st.slider("Transition Duration (sec)", 0.2, 0.8, st.session_state.transition_dur, 0.05)
