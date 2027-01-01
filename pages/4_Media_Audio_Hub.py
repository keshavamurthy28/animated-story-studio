import os

import streamlit as st

from studio_core import (
    FREE_BGM_PRESETS,
    FREE_SFX_LIBRARY,
    download_media_or_youtube,
    resolve_bgm_path,
    resolve_sfx_path,
    search_social_media_ytdlp,
)
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "hub_sfx_sel" not in st.session_state:
    st.session_state.hub_sfx_sel = [k for k in FREE_SFX_LIBRARY.keys() if k != "None"][0]
if "hub_bgm_sel" not in st.session_state:
    st.session_state.hub_bgm_sel = [k for k in FREE_BGM_PRESETS.keys() if k != "None"][0]

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">100% FREE SOCIAL SEARCH • SFX • MUSIC</div>
        <h2 style="margin:0;">🔍 Free Social Media, SFX & Music Hub</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Search YouTube/Shorts & social links for videos or audio, preview free sound effects & background music with one-click buttons.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_search, tab_url, tab_sfx, tab_bgm = st.tabs([
    "🔎 Search Social Videos & Audio",
    "🌐 Paste Any Social Media URL",
    "💥 Free Sound Effects (SFX)",
    "🎵 Free Background Music",
])

with tab_search:
    st.markdown("#### Search YouTube / Shorts by Keyword (Free, No API Key)")
    sc1, sc2 = st.columns([3, 1])
    with sc1:
        q = st.text_input("Search topic, sound clip, or aesthetic video", placeholder="e.g., dark luxury aesthetic no copyright, thunder rain sfx, motivational speech", key="hub_search_q")
    with sc2:
        n_res = st.number_input("Results", 3, 12, 6, key="hub_search_n")

    if st.button("🔎 Search Now", type="primary", use_container_width=True) and q.strip():
        with st.spinner("Searching social media..."):
            try:
                st.session_state["hub_results"] = search_social_media_ytdlp(q.strip(), max_results=int(n_res))
            except Exception as exc:
                st.error(f"Search failed: {exc}")

    for idx, item in enumerate(st.session_state.get("hub_results", [])):
        with st.container(border=True):
            c1, c2 = st.columns([1.1, 2.2])
            with c1:
                if item.get("thumbnail"):
                    st.image(item["thumbnail"], use_container_width=True)
            with c2:
                st.markdown(f"**{item['title']}**")
                dur = item.get("duration") or 0
                st.caption(f"Channel: {item.get('uploader', 'Creator')} • Duration: {int(dur)}s")
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("🎬 Insert Video into Studio", key=f"hub_vid_{idx}", use_container_width=True):
                        with st.spinner("Downloading video clip..."):
                            try:
                                vp = download_media_or_youtube(item["url"], media_kind="video", prefix=f"hub_v_{idx}")
                                st.session_state.scene_videos.append(vp)
                                st.success("Added video to your Studio timeline!")
                            except Exception as exc:
                                st.error(f"Download failed: {exc}")
                with b2:
                    if st.button("🎵 Use Audio as BGM", key=f"hub_aud_{idx}", use_container_width=True):
                        with st.spinner("Extracting audio..."):
                            try:
                                ap = download_media_or_youtube(item["url"], media_kind="audio", prefix=f"hub_a_{idx}")
                                st.session_state.bgm_audio_path = ap
                                st.success("Set as active Background Music in your Studio!")
                            except Exception as exc:
                                st.error(f"Audio extraction failed: {exc}")

with tab_url:
    st.markdown("#### Paste Direct Link from YouTube, Shorts, Instagram, TikTok, Facebook, Reddit, or X")
    direct_url = st.text_input("Social Media Video / Audio URL", key="hub_direct_url", placeholder="https://www.instagram.com/reel/... or https://youtube.com/shorts/...")
    u1, u2 = st.columns(2)
    with u1:
        if st.button("🎬 Download & Add Video Clip", type="primary", use_container_width=True) and direct_url.strip():
            with st.spinner("Downloading video..."):
                try:
                    vp = download_media_or_youtube(direct_url, media_kind="video", prefix="social_url")
                    st.session_state.scene_videos.append(vp)
                    st.success(f"Added `{os.path.basename(vp)}` to Studio timeline!")
                except Exception as exc:
                    st.error(f"Failed: {exc}")
    with u2:
        if st.button("🎵 Extract & Set as Background Music", use_container_width=True) and direct_url.strip():
            with st.spinner("Extracting audio..."):
                try:
                    ap = download_media_or_youtube(direct_url, media_kind="audio", prefix="social_aud")
                    st.session_state.bgm_audio_path = ap
                    st.success("Audio extracted and set as your active BGM!")
                except Exception as exc:
                    st.error(f"Failed: {exc}")

with tab_sfx:
    st.markdown("#### Free Sound Effects Library (Click Any Sound Button to Preview)")
    sfx_choices = [k for k in FREE_SFX_LIBRARY.keys() if k != "None"]
    chosen_sfx = button_selector("Select Sound Effect", sfx_choices, st.session_state.hub_sfx_sel, "hub_sfx_btn", cols=3)
    if chosen_sfx != st.session_state.hub_sfx_sel:
        st.session_state.hub_sfx_sel = chosen_sfx
        st.rerun()

    try:
        sp = resolve_sfx_path(st.session_state.hub_sfx_sel, idx=99)
        if sp and os.path.exists(sp):
            st.audio(sp)
    except Exception as exc:
        st.error(f"Preview error: {exc}")

    if st.session_state.scenes:
        sc_labels = [f"Scene {i + 1}" for i in range(len(st.session_state.scenes))]
        if "hub_sfx_sc_lbl" not in st.session_state or st.session_state.hub_sfx_sc_lbl not in sc_labels:
            st.session_state.hub_sfx_sc_lbl = sc_labels[0]
        chosen_sc = button_selector("Assign to Scene", sc_labels, st.session_state.hub_sfx_sc_lbl, "hub_sfx_sc_btn", cols=4)
        if chosen_sc != st.session_state.hub_sfx_sc_lbl:
            st.session_state.hub_sfx_sc_lbl = chosen_sc
            st.rerun()
        if st.button("✅ Apply SFX to Selected Scene", type="primary", use_container_width=True):
            sc_idx = sc_labels.index(st.session_state.hub_sfx_sc_lbl)
            st.session_state.scenes[sc_idx]["suggested_sfx"] = st.session_state.hub_sfx_sel
            st.success(f"Assigned `{st.session_state.hub_sfx_sel}` to {st.session_state.hub_sfx_sc_lbl}!")

with tab_bgm:
    st.markdown("#### Free Built-in Copyright-Free Background Music (Click to Preview)")
    bgm_choices = [k for k in FREE_BGM_PRESETS.keys() if k != "None"]
    chosen_bgm = button_selector("Select Background Music", bgm_choices, st.session_state.hub_bgm_sel, "hub_bgm_btn", cols=2)
    if chosen_bgm != st.session_state.hub_bgm_sel:
        st.session_state.hub_bgm_sel = chosen_bgm
        st.rerun()

    bp = resolve_bgm_path(st.session_state.hub_bgm_sel, total_dur=10.0)
    if bp and os.path.exists(bp):
        st.audio(bp)
    if st.button("✅ Set as Active Studio Background Music", type="primary", use_container_width=True):
        st.session_state.bgm_preset_name = st.session_state.hub_bgm_sel
        st.session_state.bgm_audio_path = ""
        st.success(f"Active BGM set to `{st.session_state.hub_bgm_sel}`!")
