import os
import time
from io import BytesIO

import streamlit as st
from PIL import Image

from studio_core import (
    VIDEO_FX_CHOICES,
    apply_pil_effects,
    build_25d_parallax_clip,
    ensure_exact_size,
    render_cinema_captions_and_hook,
)
from studio_ui import (
    button_selector,
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
    render_live_preview_panel,
    render_sidebar,
    render_studio_css,
    render_visual_generation_and_timeline,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "gal_photo_fx" not in st.session_state:
    st.session_state.gal_photo_fx = "Cinematic Vignette"
if "gal_sel_idx" not in st.session_state:
    st.session_state.gal_sel_idx = 0
if "gal_motion_modes" not in st.session_state:
    st.session_state.gal_motion_modes = {}
if "character_bible" not in st.session_state:
    st.session_state.character_bible = ""
if "place_bible" not in st.session_state:
    st.session_state.place_bible = ""

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">PERSONAL PHOTO & VIDEO STUDIO</div>
        <h2 style="margin:0;">🖼️ My Gallery Photo & Video Studio</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Upload phone or PC gallery photos & videos → enhance, pick per-photo motion, animate, mix audio & download MP4/PNG.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

main_col, preview_col = st.columns([1.65, 1.05])

with main_col:
    st.markdown("### Step 1: Upload Photos & Videos from Phone or System Gallery")
    uploaded_files = st.file_uploader(
        "Select Photos (PNG/JPG/WEBP) or Videos (MP4/MOV)",
        type=["png", "jpg", "jpeg", "webp", "mp4", "mov"],
        accept_multiple_files=True,
        key="gallery_studio_uploader",
    )

    if uploaded_files:
        os.makedirs("uploaded_studio_media", exist_ok=True)
        saved_imgs, saved_vids = [], []
        batch_ts = int(time.time())
        for idx, uf in enumerate(uploaded_files):
            ext = os.path.splitext(uf.name)[1].lower()
            if ext in (".mp4", ".mov"):
                vp = os.path.join("uploaded_studio_media", f"gal_v_{batch_ts}_{idx}.mp4")
                with open(vp, "wb") as f:
                    f.write(uf.getbuffer())
                saved_vids.append(vp)
            else:
                ip = os.path.join("uploaded_studio_media", f"gal_p_{batch_ts}_{idx}.png")
                with Image.open(uf) as im:
                    im.convert("RGB").save(ip)
                saved_imgs.append(ip)
        if saved_imgs:
            st.session_state.gallery_images = saved_imgs
            st.session_state.gal_sel_idx = 0
        if saved_vids:
            for vp in saved_vids:
                if vp not in st.session_state.scene_videos:
                    st.session_state.scene_videos.append(vp)
        st.success(f"Loaded {len(saved_imgs)} photo(s) and {len(saved_vids)} video(s)!")

    gallery_imgs = st.session_state.get("gallery_images") or []
    if gallery_imgs:
        st.markdown("### Step 2A: Live Photo Enhancer & Personal PNG Export")
        p_opts = [f"Photo {i + 1}" for i in range(len(gallery_imgs))]
        sel_idx = min(st.session_state.gal_sel_idx, len(p_opts) - 1)
        chosen_p = button_selector("Select Gallery Photo", p_opts, p_opts[sel_idx], "gal_p_btn", cols=4)
        sel_idx = p_opts.index(chosen_p)
        if sel_idx != st.session_state.gal_sel_idx:
            st.session_state.gal_sel_idx = sel_idx
            st.session_state.preview_scene_idx = sel_idx
            st.rerun()

        p_path = gallery_imgs[sel_idx]
        pc1, pc2 = st.columns(2)
        with pc1:
            p_bright = st.slider("Photo Brightness", 0.6, 1.5, 1.05, 0.02, key="gal_pb")
            p_cont = st.slider("Photo Contrast", 0.6, 1.6, 1.10, 0.02, key="gal_pc")
        with pc2:
            p_sat = st.slider("Photo Color Pop", 0.5, 1.8, 1.12, 0.02, key="gal_ps")
            p_caption = st.text_input("Optional Caption on Photo", value="", key="gal_pcap")

        new_pfx = button_selector("Photo Filter", VIDEO_FX_CHOICES, st.session_state.gal_photo_fx, "gal_pfx_btn", cols=4)
        if new_pfx != st.session_state.gal_photo_fx:
            st.session_state.gal_photo_fx = new_pfx
            st.rerun()

        motion_opts = ["Auto Alternate", "Zoom In", "Zoom Out", "Pan Right", "Pan Left", "Ken Burns Orbit"]
        cur_motion = st.session_state.gal_motion_modes.get(sel_idx, "Auto Alternate")
        chosen_motion = st.selectbox("Motion Style for Selected Photo", motion_opts, index=motion_opts.index(cur_motion), key=f"gal_m_{sel_idx}")
        st.session_state.gal_motion_modes[sel_idx] = chosen_motion

        with Image.open(p_path) as im:
            enhanced = ensure_exact_size(im, width, height, bg_mode=st.session_state.bg_fit_mode)
            enhanced = apply_pil_effects(
                enhanced,
                brightness=p_bright,
                contrast=p_cont,
                saturation=p_sat,
                video_fx=st.session_state.gal_photo_fx,
            )
            if p_caption.strip():
                enhanced = render_cinema_captions_and_hook(enhanced, p_caption, width, height, lang="English", position="Bottom")
        buf = BytesIO()
        enhanced.save(buf, format="PNG")
        st.download_button(
            "⬇️ Download Enhanced Photo (PNG)",
            data=buf.getvalue(),
            file_name=f"Enhanced_Photo_{sel_idx + 1}.png",
            mime="image/png",
            use_container_width=True,
        )

        st.markdown("### Step 2B: Animate Gallery Photos into Motion Video Clips")
        gc1, gc2 = st.columns(2)
        with gc1:
            gal_dur = st.slider("Seconds per Photo Clip", 2.0, 6.0, 3.5, 0.5, key="gal_clip_dur")
        with gc2:
            replace_tl = st.checkbox("Replace current timeline with gallery clips", value=True, key="gal_rep_tl")

        if st.button("🎬 Animate All Gallery Photos into Motion Video Clips", type="primary", use_container_width=True):
            record_undo_step("Animate Gallery Photos")
            os.makedirs("generated_videos", exist_ok=True)
            new_clips = []
            prog = st.progress(0.0)
            batch_ts = int(time.time())
            for idx, gp in enumerate(gallery_imgs):
                vp = os.path.join("generated_videos", f"gal_motion_{idx}_{batch_ts}.mp4")
                m_mode = st.session_state.gal_motion_modes.get(idx, "Auto Alternate")
                build_25d_parallax_clip(
                    img_path=gp,
                    out_path=vp,
                    target_w=width,
                    target_h=height,
                    duration=gal_dur,
                    motion_mode=m_mode,
                    scene_idx=idx,
                    brightness=st.session_state.editor_brightness,
                    contrast=st.session_state.editor_contrast,
                    saturation=st.session_state.editor_saturation,
                    blur_radius=st.session_state.editor_blur,
                    video_fx=st.session_state.editor_video_fx,
                    bg_mode=st.session_state.bg_fit_mode,
                    motion_strength=st.session_state.motion_strength_mode,
                )
                new_clips.append(vp)
                prog.progress((idx + 1) / len(gallery_imgs))
            if replace_tl:
                st.session_state.scene_videos = new_clips
            else:
                st.session_state.scene_videos.extend(new_clips)
            st.success(f"Animated {len(new_clips)} gallery photo(s)!")
            st.rerun()

    st.divider()
    st.markdown("### Step 3: Color Grade, Trim & Reorder Clips")
    render_visual_generation_and_timeline("gallery", width, height, keys)

    st.divider()
    st.markdown("### Step 4: Add Music, Voiceover, SFX & Transitions")
    render_audio_mixer_and_captions("gallery")

    st.divider()
    st.markdown("### Step 5: Export Your Personal Video MP4")
    render_final_export_panel("gallery", width, height, out_prefix="My_Gallery_Video")

with preview_col:
    render_live_preview_panel("gallery", width, height)
