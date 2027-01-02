import os

import streamlit as st

from studio_core import (
    BGM_MOODS,
    SFX_LIBRARY,
    download_social_media,
    generate_bgm_mood,
    generate_sfx_file,
    search_youtube_ytdlp,
)
from studio_ui import init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">100% FREE AUDIO, MUSIC & SFX</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">🎵 Free Audio, Music & SFX Hub</span></div>
        <span style="font-size:12px;">Built-in Mood BGM • Procedural SFX Triggers • YouTube / Social Clip & Audio Search</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_bgm, tab_sfx, tab_social = st.tabs(["🎵 Background Music Moods", "💥 Free SFX Triggers", "🔎 Search / Import Social Audio & Video"])

with tab_bgm:
    moods = [m for m in BGM_MOODS.keys() if m != "None"]
    sel_mood = st.selectbox("Choose Royalty-Free Mood", moods, index=0)
    bp = generate_bgm_mood(sel_mood, duration=10.0)
    if bp and os.path.exists(bp):
        st.audio(bp)
    if st.button("✅ Set as Active Project BGM", type="primary", use_container_width=True):
        st.session_state.bgm_mood = sel_mood
        st.session_state.bgm_custom_path = ""
        st.success(f"Active project BGM set to `{sel_mood}`!")

with tab_sfx:
    sfxs = [s for s in SFX_LIBRARY.keys() if s != "None"]
    sel_sfx = st.selectbox("Choose Sound Effect", sfxs, index=0)
    sp = generate_sfx_file(sel_sfx)
    if sp and os.path.exists(sp):
        st.audio(sp)
    if st.session_state.scenes:
        target_sc = st.number_input("Assign to Scene #", 1, len(st.session_state.scenes), 1)
        if st.button("✅ Assign SFX to Scene", type="primary", use_container_width=True):
            st.session_state.scenes[int(target_sc) - 1]["sfx"] = sel_sfx
            st.success(f"Assigned `{sel_sfx}` to Scene {int(target_sc)}!")

with tab_social:
    q = st.text_input("Search YouTube / Shorts by Keyword", placeholder="e.g., cinematic rain ambience, epic orchestral no copyright")
    if st.button("🔎 Search", type="primary", use_container_width=True) and q.strip():
        with st.spinner("Searching..."):
            try:
                st.session_state["yt_results"] = search_youtube_ytdlp(q.strip(), max_results=6)
            except Exception as exc:
                st.error(f"Search failed: {exc}")

    for idx, item in enumerate(st.session_state.get("yt_results", [])):
        with st.container(border=True):
            c1, c2 = st.columns([1, 2.2])
            with c1:
                if item.get("thumbnail"):
                    st.image(item["thumbnail"], use_container_width=True)
            with c2:
                st.markdown(f"**{item['title']}**")
                st.caption(f"{item.get('uploader', 'Creator')} • {int(item.get('duration') or 0)}s")
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("🎬 Add Video to Project", key=f"yt_v_{idx}", use_container_width=True):
                        try:
                            vp = download_social_media(item["url"], media_kind="video", prefix=f"yt_{idx}")
                            st.session_state.scene_videos.append(vp)
                            st.success("Video added to project!")
                        except Exception as exc:
                            st.error(str(exc))
                with b2:
                    if st.button("🎵 Use Audio as BGM", key=f"yt_a_{idx}", use_container_width=True):
                        try:
                            ap = download_social_media(item["url"], media_kind="audio", prefix=f"yt_a_{idx}")
                            st.session_state.bgm_custom_path = ap
                            st.success("Set as active project BGM!")
                        except Exception as exc:
                            st.error(str(exc))

    st.divider()
    direct_url = st.text_input("Or Paste Direct Social / YouTube URL", placeholder="https://www.youtube.com/watch?v=...")
    u1, u2 = st.columns(2)
    with u1:
        if st.button("🎬 Download Video Clip", use_container_width=True) and direct_url.strip():
            try:
                vp = download_social_media(direct_url, media_kind="video", prefix="url_v")
                st.session_state.scene_videos.append(vp)
                st.success("Added video clip to project!")
            except Exception as exc:
                st.error(str(exc))
    with u2:
        if st.button("🎵 Extract Audio as BGM", use_container_width=True) and direct_url.strip():
            try:
                ap = download_social_media(direct_url, media_kind="audio", prefix="url_a")
                st.session_state.bgm_custom_path = ap
                st.success("Audio extracted and set as active BGM!")
            except Exception as exc:
                st.error(str(exc))
