import os
import time

import streamlit as st
from PIL import Image

from studio_core import (
    delete_project_json,
    list_saved_projects,
    load_project_json,
    save_project_json,
)
from studio_ui import init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">SAVED PROJECTS & GALLERY</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🖼️ My Gallery & Projects</span></div>
        <span style="font-size:12px;">Save/Reload projects (JSON), upload local photos/videos, and download generated assets</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 1. SAVE & RELOAD PROJECTS ---
st.markdown("### 💾 Save or Reload Project")
sc1, sc2 = st.columns([2, 1])
with sc1:
    st.session_state.project_name = st.text_input("Project Name", value=st.session_state.project_name, key="gal_proj_name")
with sc2:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    if st.button("💾 Save Current Project", type="primary", use_container_width=True):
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
                if st.button("📂 Load", key=f"ld_pr_{idx}", use_container_width=True):
                    data = load_project_json(p_item["path"])
                    for k in ("genre_name", "art_style_name", "format_preset", "cast", "scenes", "images", "scene_videos", "audio_files", "bgm_mood", "hook_text", "final_mp4_path"):
                        if k in data:
                            st.session_state[k] = data[k]
                    st.session_state.project_name = data.get("project_name", st.session_state.project_name)
                    st.success("Project loaded!")
                    st.rerun()
            with c3:
                if st.button("🗑️ Delete", key=f"dl_pr_{idx}", use_container_width=True):
                    delete_project_json(p_item["path"])
                    st.rerun()

st.divider()

# --- 2. UPLOAD LOCAL GALLERY MEDIA ---
st.markdown("### 📥 Upload Local Photos or Video Clips into Active Project")
ups = st.file_uploader("Select Photos or MP4 Clips", type=["png", "jpg", "jpeg", "webp", "mp4", "mov"], accept_multiple_files=True)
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
    st.success(f"Added {len(ups)} file(s) to your active project!")

st.divider()

# --- 3. DOWNLOAD GENERATED ASSETS ---
st.markdown("### 📦 Project Assets & Final Exports")
if st.session_state.final_mp4_path and os.path.exists(st.session_state.final_mp4_path):
    st.video(st.session_state.final_mp4_path)
    with open(st.session_state.final_mp4_path, "rb") as f:
        st.download_button("⬇️ Download Final Movie MP4", data=f.read(), file_name=os.path.basename(st.session_state.final_mp4_path), mime="video/mp4", use_container_width=True)

valid_imgs = [p for p in st.session_state.images if os.path.exists(p)]
if valid_imgs:
    st.markdown("#### Generated Scene Images")
    cols = st.columns(min(4, len(valid_imgs)))
    for i, ip in enumerate(valid_imgs):
        with cols[i % len(cols)]:
            st.image(ip, caption=f"Scene {i + 1}", use_container_width=True)
            with open(ip, "rb") as f:
                st.download_button("⬇️ PNG", data=f.read(), file_name=os.path.basename(ip), mime="image/png", key=f"dl_img_{i}", use_container_width=True)
