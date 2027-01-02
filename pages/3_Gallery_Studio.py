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
    render_inshot_studio,
    render_sidebar,
    render_studio_css,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "gal_photo_fx" not in st.session_state:
    st.session_state.gal_photo_fx = "Cinematic Vignette"
if "gal_sel_idx" not in st.session_state:
    st.session_state.gal_sel_idx = 0

st.markdown(
    """
    <div class="inshot-topbar">
        <div>
            <span class="inshot-pill">GALLERY PHOTO & VIDEO STUDIO</span>
            <span style="font-weight:700;font-size:17px;margin-left:8px;">🖼️ My Gallery Studio</span>
        </div>
        <span style="color:#9da7b3;font-size:12px;">Upload Mobile/PC Photos & Videos → Animate + Lip-Sync + Grade → Download MP4 or PNG</span>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("📥 Step 1: Upload Photos & Videos from Phone / PC Gallery", expanded=True):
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
        st.success(f"Loaded {len(saved_imgs)} photo(s) and {len(saved_vids)} video(s)!")

    if st.session_state.gallery_images:
        gc1, gc2 = st.columns([2, 1])
        with gc1:
            gal_dur = st.slider("Seconds per Photo Clip", 2.0, 6.0, 3.5, 0.5, key="gal_clip_dur")
        with gc2:
            st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
            if st.button("🎬 Animate Gallery Photos", type="primary", use_container_width=True):
                record_undo_step("Animate Gallery Photos")
                os.makedirs("generated_videos", exist_ok=True)
                new_clips = []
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
                        blur_radius=st.session_state.editor_blur,
                        video_fx=st.session_state.editor_video_fx,
                        bg_mode=st.session_state.bg_fit_mode,
                        motion_strength=st.session_state.motion_strength_mode,
                    )
                    new_clips.append(vp)
                st.session_state.scene_videos = new_clips
                st.success(f"Animated {len(new_clips)} gallery photos!")
                st.rerun()

        with st.expander("✨ Quick Photo Enhancer & PNG Export", expanded=False):
            p_opts = [f"Photo {i + 1}" for i in range(len(st.session_state.gallery_images))]
            cur_p_label = f"Photo {min(st.session_state.gal_sel_idx, len(p_opts) - 1) + 1}"
            chosen_p = button_selector("Select Photo", p_opts, cur_p_label, "gal_p_btn", cols=4)
            sel_idx = p_opts.index(chosen_p)
            if sel_idx != st.session_state.gal_sel_idx:
                st.session_state.gal_sel_idx = sel_idx
                st.rerun()
            p_path = st.session_state.gallery_images[sel_idx]
            new_pfx = button_selector("Photo Filter", VIDEO_FX_CHOICES, st.session_state.gal_photo_fx, "gal_pfx_btn", cols=4)
            if new_pfx != st.session_state.gal_photo_fx:
                st.session_state.gal_photo_fx = new_pfx
                st.rerun()
            p_caption = st.text_input("Optional Photo Caption", value="", key="gal_pcap")
            with Image.open(p_path) as im:
                enhanced = ensure_exact_size(im, width, height, bg_mode=st.session_state.bg_fit_mode)
                enhanced = apply_pil_effects(enhanced, brightness=st.session_state.editor_brightness, contrast=st.session_state.editor_contrast, saturation=st.session_state.editor_saturation, video_fx=st.session_state.gal_photo_fx)
                if p_caption.strip():
                    enhanced = render_cinema_captions_and_hook(enhanced, p_caption, width, height, lang="English", position="Bottom")
            st.image(enhanced, width=260)
            buf = BytesIO()
            enhanced.save(buf, format="PNG")
            st.download_button("⬇️ Download Enhanced Photo (PNG)", data=buf.getvalue(), file_name=f"Enhanced_Photo_{sel_idx + 1}.png", mime="image/png", use_container_width=True)

render_inshot_studio("gallery", width, height, keys, out_prefix="My_Gallery_Video")
