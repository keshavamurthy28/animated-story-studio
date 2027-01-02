import os
import time
from io import BytesIO

import streamlit as st
from PIL import Image

from studio_core import (
    COLLAGE_LAYOUTS,
    FILTER_PRESETS,
    animate_scene_clip,
    apply_filters_and_grade,
    build_photo_collage,
    delete_project_json,
    ensure_exact_size,
    list_saved_projects,
    load_project_json,
    save_project_json,
)
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">GALLERY • COLLAGE • PROJECTS</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🖼️ My Gallery, Collage & Projects</span></div>
        <span style="font-size:12px;">Drag & Drop Photos/Videos • Photo Collage Maker • Photo Enhancer • Save/Reload Projects</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 1. DRAG & DROP MEDIA UPLOADER ---
st.markdown("### 📥 Drag & Drop Your Photos or Video Clips")
ups = st.file_uploader("Drag & Drop Photos (PNG/JPG/WEBP) or Videos (MP4/MOV) from Mobile or PC", type=["png", "jpg", "jpeg", "webp", "mp4", "mov"], accept_multiple_files=True)
if ups:
    os.makedirs("uploaded_studio_media", exist_ok=True)
    for i, uf in enumerate(ups):
        ext = os.path.splitext(uf.name)[1].lower()
        if ext in (".mp4", ".mov"):
            vp = os.path.join("uploaded_studio_media", f"gal_{int(time.time())}_{i}.mp4")
            with open(vp, "wb") as f:
                f.write(uf.getbuffer())
            st.session_state.scene_videos.append(vp)
        else:
            ip = os.path.join("uploaded_studio_media", f"gal_{int(time.time())}_{i}.png")
            Image.open(uf).convert("RGB").save(ip)
            st.session_state.images.append(ip)
    st.success(f"Added {len(ups)} file(s) to your studio!")

valid_imgs = [p for p in st.session_state.images if os.path.exists(p)]

if valid_imgs:
    tab_col, tab_enh, tab_proj = st.tabs(["🧩 Photo Collage Maker", "✨ Photo Enhancer & Animate", "💾 Save / Reload Projects"])

    with tab_col:
        if "col_layout" not in st.session_state:
            st.session_state.col_layout = COLLAGE_LAYOUTS[0]
        new_lay = button_selector("Collage Layout", COLLAGE_LAYOUTS, st.session_state.col_layout, "col_lay_btn", cols=5)
        if new_lay != st.session_state.col_layout:
            st.session_state.col_layout = new_lay
            st.rerun()

        col_gap = st.slider("Border Gap (px)", 0, 36, 12, 2, key="col_gap")

        # Reorder photos easily
        st.caption("Reorder Photos (Click ◀ / ▶):")
        r_cols = st.columns(min(4, len(valid_imgs)))
        for idx_p, ip in enumerate(valid_imgs[:8]):
            with r_cols[idx_p % len(r_cols)]:
                st.image(ip, caption=f"#{idx_p + 1}", use_container_width=True)
                rc1, rc2 = st.columns(2)
                with rc1:
                    if st.button("◀", key=f"col_l_{idx_p}", disabled=(idx_p == 0)):
                        st.session_state.images[idx_p - 1], st.session_state.images[idx_p] = st.session_state.images[idx_p], st.session_state.images[idx_p - 1]
                        st.rerun()
                with rc2:
                    if st.button("▶", key=f"col_r_{idx_p}", disabled=(idx_p >= len(valid_imgs) - 1)):
                        st.session_state.images[idx_p + 1], st.session_state.images[idx_p] = st.session_state.images[idx_p], st.session_state.images[idx_p + 1]
                        st.rerun()

        collage_img = build_photo_collage(valid_imgs, st.session_state.col_layout, target_w=w, target_h=h, gap=col_gap)
        st.image(collage_img, caption=f"Collage Preview ({st.session_state.col_layout})", width=360)

        cb1, cb2 = st.columns(2)
        with cb1:
            cbuf = BytesIO()
            collage_img.save(cbuf, format="PNG")
            st.download_button("⬇️ Download Collage (PNG)", data=cbuf.getvalue(), file_name=f"Collage_{int(time.time())}.png", mime="image/png")
        with cb2:
            if st.button("🎬 Animate Collage into Video Clip", type="primary"):
                os.makedirs("uploaded_studio_media", exist_ok=True)
                os.makedirs("generated_videos", exist_ok=True)
                cp = os.path.join("uploaded_studio_media", f"collage_{int(time.time())}.png")
                collage_img.save(cp)
                vp = os.path.join("generated_videos", f"collage_vid_{int(time.time())}.mp4")
                animate_scene_clip(cp, vp, "Smooth collage motion", w, h, duration=4.0, motion_preset="Slow Push-In", use_ai_video=False, bg_fit_mode=st.session_state.bg_fit_mode)
                st.session_state.scene_videos.append(vp)
                st.success("Animated collage added to Page 2 (Visual & AI Video Studio)!")

    with tab_enh:
        if "gal_sel_i" not in st.session_state:
            st.session_state.gal_sel_i = 0
        if "gal_flt" not in st.session_state:
            st.session_state.gal_flt = FILTER_PRESETS[0]
        p_labels = [f"Photo #{i + 1}" for i in range(len(valid_imgs))]
        cur_p_lbl = p_labels[min(st.session_state.gal_sel_i, len(p_labels) - 1)]
        chosen_p = button_selector("Select Photo", p_labels, cur_p_lbl, "gal_pbtn", cols=6)
        sel_i = p_labels.index(chosen_p)
        if sel_i != st.session_state.gal_sel_i:
            st.session_state.gal_sel_i = sel_i
            st.rerun()

        ec1, ec2 = st.columns([1, 1.4])
        with ec2:
            p_br = st.slider("Brightness", 0.6, 1.5, 1.05, 0.02, key="gal_br")
            p_ct = st.slider("Contrast", 0.6, 1.6, 1.10, 0.02, key="gal_ct")
            p_sat = st.slider("Saturation", 0.5, 1.8, 1.12, 0.02, key="gal_sat")
            new_gflt = button_selector("Filter", FILTER_PRESETS, st.session_state.gal_flt, "gal_flt_btn", cols=4)
            if new_gflt != st.session_state.gal_flt:
                st.session_state.gal_flt = new_gflt
                st.rerun()
        with Image.open(valid_imgs[sel_i]) as im:
            enh = ensure_exact_size(im, w, h, st.session_state.bg_fit_mode)
            enh = apply_filters_and_grade(enh, p_br, p_ct, p_sat, 1.15, st.session_state.gal_flt)
        with ec1:
            st.image(enh, caption="Enhanced Preview", use_container_width=True)
            buf = BytesIO()
            enh.save(buf, format="PNG")
            st.download_button("⬇️ Download Enhanced PNG", data=buf.getvalue(), file_name=f"Enhanced_{sel_i + 1}.png", mime="image/png")

        if st.button("🎬 Animate All Photos into 30fps Motion Clips", type="primary"):
            os.makedirs("generated_videos", exist_ok=True)
            new_v = []
            for idx_p, ip in enumerate(valid_imgs):
                out_v = os.path.join("generated_videos", f"gal_anim_{idx_p}_{int(time.time())}.mp4")
                mp4_p, _, _ = animate_scene_clip(ip, out_v, "Smooth gallery motion", w, h, duration=3.5, motion_preset="Slow Push-In", use_ai_video=False, scene_idx=idx_p, bg_fit_mode=st.session_state.bg_fit_mode)
                new_v.append(mp4_p)
            st.session_state.scene_videos = new_v
            st.success(f"Animated {len(new_v)} photo(s)! Go to Page 2 (Visual & AI Video Studio) to export MP4.")

    with tab_proj:
        pass

st.divider()
st.markdown("### 💾 Save or Reload Project")
sc1, sc2 = st.columns([2, 1])
with sc1:
    st.session_state.project_name = st.text_input("Project Name", value=st.session_state.project_name, key="gal_proj_name")
with sc2:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    if st.button("💾 Save Current Project", type="primary"):
        path = save_project_json(st.session_state.project_name, {
            "genre_name": st.session_state.genre_name,
            "art_style_name": st.session_state.art_style_name,
            "format_preset": st.session_state.format_preset,
            "cast": st.session_state.cast,
            "scenes": st.session_state.scenes,
            "images": st.session_state.images,
            "scene_videos": st.session_state.scene_videos,
            "audio_files": st.session_state.audio_files,
            "bgm_mood": st.session_state.bgm_mood,
            "hook_text": st.session_state.hook_text,
            "final_mp4_path": st.session_state.final_mp4_path,
        })
        st.success(f"Saved to `{path}`!")

saved = list_saved_projects()
if saved:
    for idx, p_item in enumerate(saved):
        with st.container(border=True):
            c1, c2, c3 = st.columns([2.4, 0.8, 0.8])
            with c1:
                st.markdown(f"**{p_item['name']}** • {p_item['scenes']} scenes • Saved `{p_item['saved_at']}`")
            with c2:
                if st.button("📂 Load", key=f"ld_pr_{idx}"):
                    data = load_project_json(p_item["path"])
                    for k in ("genre_name", "art_style_name", "format_preset", "cast", "scenes", "images", "scene_videos", "audio_files", "bgm_mood", "hook_text", "final_mp4_path"):
                        if k in data:
                            st.session_state[k] = data[k]
                    st.session_state.project_name = data.get("project_name", st.session_state.project_name)
                    st.success("Project loaded!")
                    st.rerun()
            with c3:
                if st.button("🗑️ Delete", key=f"dl_pr_{idx}"):
                    delete_project_json(p_item["path"])
                    st.rerun()

if st.session_state.final_mp4_path and os.path.exists(st.session_state.final_mp4_path):
    st.markdown("### 📦 Final Exported Movie")
    st.video(st.session_state.final_mp4_path)
    with open(st.session_state.final_mp4_path, "rb") as f:
        st.download_button("⬇️ Download Final Movie MP4", data=f.read(), file_name=os.path.basename(st.session_state.final_mp4_path), mime="video/mp4")
