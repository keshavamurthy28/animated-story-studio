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
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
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
        <div class="studio-badge">PERSONAL PHOTO & VIDEO STUDIO</div>
        <h2 style="margin:0;">🖼️ My Gallery Photo & Video Studio</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Upload photos & videos from your phone or PC gallery → enhance images, animate photos into motion clips, add music/voice & download!</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("### Step 1: Upload Photos & Videos from Your Phone or System Gallery")
uploaded_files = st.file_uploader(
    "Select Photos (PNG/JPG/WEBP) or Videos (MP4/MOV)",
    type=["png", "jpg", "jpeg", "webp", "mp4", "mov"],
    accept_multiple_files=True,
    key="gallery_studio_uploader",
)

if uploaded_files:
    os.makedirs("uploaded_studio_media", exist_ok=True)
    saved_imgs, saved_vids = [], []
    for idx, uf in enumerate(uploaded_files):
        ext = os.path.splitext(uf.name)[1].lower()
        if ext in (".mp4", ".mov"):
            vp = os.path.join("uploaded_studio_media", f"gal_v_{int(time.time())}_{idx}.mp4")
            with open(vp, "wb") as f:
                f.write(uf.getbuffer())
            saved_vids.append(vp)
        else:
            ip = os.path.join("uploaded_studio_media", f"gal_p_{int(time.time())}_{idx}.png")
            Image.open(uf).convert("RGB").save(ip)
            saved_imgs.append(ip)
    if saved_imgs:
        st.session_state.gallery_images = saved_imgs
    if saved_vids:
        for vp in saved_vids:
            if vp not in st.session_state.scene_videos:
                st.session_state.scene_videos.append(vp)
    st.success(f"Loaded {len(saved_imgs)} photo(s) and {len(saved_vids)} video(s) from gallery!")

# --- PHOTO ENHANCER & DOWNLOADER ---
if st.session_state.gallery_images:
    st.markdown("### Step 2A: Photo Enhancer & Personal Image Export (Optional)")
    with st.expander("✨ Enhance & Filter Any Gallery Photo (Save Best Image or Animate)", expanded=True):
        sel_idx = st.selectbox(
            "Choose Gallery Photo to Enhance",
            range(len(st.session_state.gallery_images)),
            format_func=lambda i: f"Photo #{i + 1} — {os.path.basename(st.session_state.gallery_images[i])}",
            key="gal_enhance_sel",
        )
        p_path = st.session_state.gallery_images[sel_idx]
        ec1, ec2 = st.columns([1.2, 1.3])
        with ec2:
            p_bright = st.slider("Photo Brightness", 0.6, 1.5, 1.05, 0.02, key="gal_pb")
            p_cont = st.slider("Photo Contrast", 0.6, 1.6, 1.10, 0.02, key="gal_pc")
            p_sat = st.slider("Photo Color Pop", 0.5, 1.8, 1.12, 0.02, key="gal_ps")
            p_fx = st.selectbox("Photo Filter", VIDEO_FX_CHOICES, index=1, key="gal_pfx")
            p_caption = st.text_input("Optional Caption on Photo", value="", key="gal_pcap")
        with Image.open(p_path) as im:
            enhanced = ensure_exact_size(im, width, height, bg_mode=st.session_state.bg_fit_mode)
            enhanced = apply_pil_effects(enhanced, brightness=p_bright, contrast=p_cont, saturation=p_sat, video_fx=p_fx)
            if p_caption.strip():
                enhanced = render_cinema_captions_and_hook(enhanced, p_caption, width, height, lang="English", position="Bottom")
        with ec1:
            st.image(enhanced, caption="Enhanced Preview", use_container_width=True)
            buf = BytesIO()
            enhanced.save(buf, format="PNG")
            st.download_button(
                "⬇️ Download Enhanced Photo (PNG)",
                data=buf.getvalue(),
                file_name=f"Enhanced_Photo_{sel_idx + 1}.png",
                mime="image/png",
                use_container_width=True,
            )

    st.markdown("### Step 2B: Turn Gallery Photos into Smooth Motion Video Clips")
    gc1, gc2 = st.columns(2)
    with gc1:
        gal_dur = st.slider("Seconds per Photo Clip", 2.0, 6.0, 3.5, 0.5, key="gal_clip_dur")
    with gc2:
        replace_tl = st.checkbox("Replace current timeline with these gallery clips", value=True, key="gal_rep_tl")

    if st.button("🎬 Animate All Gallery Photos into Motion Video Clips", type="primary", use_container_width=True):
        record_undo_step("Animate Gallery Photos")
        os.makedirs("generated_videos", exist_ok=True)
        new_clips = []
        prog = st.progress(0.0)
        for idx, gp in enumerate(st.session_state.gallery_images):
            vp = os.path.join("generated_videos", f"gal_motion_{idx}_{int(time.time())}.mp4")
            build_25d_parallax_clip(
                img_path=gp,
                out_path=vp,
                target_w=width,
                target_h=height,
                duration=gal_dur,
                motion_mode="Auto Alternate",
                scene_idx=idx,
                brightness=st.session_state.editor_brightness,
                contrast=st.session_state.editor_contrast,
                saturation=st.session_state.editor_saturation,
                video_fx=st.session_state.editor_video_fx,
                bg_mode=st.session_state.bg_fit_mode,
                motion_strength=st.session_state.motion_strength_mode,
            )
            new_clips.append(vp)
            prog.progress((idx + 1) / len(st.session_state.gallery_images))
        if replace_tl:
            st.session_state.scene_videos = new_clips
        else:
            st.session_state.scene_videos.extend(new_clips)
        st.success(f"Animated {len(new_clips)} gallery photo(s) into smooth motion clips!")

st.divider()
st.markdown("### Step 3: Edit Timeline, Trim & Reorder Clips")
render_visual_generation_and_timeline("gallery", width, height, keys)

st.divider()
st.markdown("### Step 4: Add Music, Voiceover, SFX & Transitions")
render_audio_mixer_and_captions("gallery")

st.divider()
st.markdown("### Step 5: Export Your Personal Video MP4")
render_final_export_panel("gallery", width, height, out_prefix="My_Gallery_Video")
