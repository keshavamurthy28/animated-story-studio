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
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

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
    if "hub_mood" not in st.session_state:
        st.session_state.hub_mood = moods[0]
    sel_mood = button_selector("Choose Royalty-Free Mood", moods, st.session_state.hub_mood, "hub_mbtn", cols=3)
    if sel_mood != st.session_state.hub_mood:
        st.session_state.hub_mood = sel_mood
        st.rerun()
    bp = generate_bgm_mood(sel_mood, duration=10.0)
    if bp and os.path.exists(bp):
        st.audio(bp)
    if st.button("✅ Set as Active Project BGM", type="primary"):
        st.session_state.bgm_mood = sel_mood
        st.session_state.bgm_custom_path = ""
        st.success(f"Active project BGM set to `{sel_mood}`!")

with tab_sfx:
    sfxs = [s for s in SFX_LIBRARY.keys() if s != "None"]
    if "hub_sfx" not in st.session_state:
        st.session_state.hub_sfx = sfxs[0]
    sel_sfx = button_selector("Choose Sound Effect", sfxs, st.session_state.hub_sfx, "hub_sbtn", cols=3)
    if sel_sfx != st.session_state.hub_sfx:
        st.session_state.hub_sfx = sel_sfx
        st.rerun()
    sp = generate_sfx_file(sel_sfx)
    if sp and os.path.exists(sp):
        st.audio(sp)
    if st.session_state.scenes:
        sc_lbls = [f"Scene {i + 1}" for i in range(len(st.session_state.scenes))]
        if "hub_sc" not in st.session_state or st.session_state.hub_sc not in sc_lbls:
            st.session_state.hub_sc = sc_lbls[0]
        chosen_sc = button_selector("Assign to Scene", sc_lbls, st.session_state.hub_sc, "hub_scbtn", cols=4)
        if chosen_sc != st.session_state.hub_sc:
            st.session_state.hub_sc = chosen_sc
            st.rerun()
        if st.button("✅ Assign SFX to Scene", type="primary"):
            st.session_state.scenes[sc_lbls.index(st.session_state.hub_sc)]["sfx"] = sel_sfx
            st.success(f"Assigned `{sel_sfx}` to {st.session_state.hub_sc}!")

with tab_social:
    q = st.text_input("Search YouTube / Shorts by Keyword", placeholder="e.g., cinematic rain ambience, epic orchestral no copyright")
    if st.button("🔎 Search", type="primary") and q.strip():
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
                    st.image(item["thumbnail"])
            with c2:
                st.markdown(f"**{item['title']}**")
                st.caption(f"{item.get('uploader', 'Creator')} • {int(item.get('duration') or 0)}s")
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("🎬 Add Video to Project", key=f"yt_v_{idx}"):
                        try:
                            vp = download_social_media(item["url"], media_kind="video", prefix=f"yt_{idx}")
                            st.session_state.scene_videos.append(vp)
                            st.success("Video added to project!")
                        except Exception as exc:
                            st.error(str(exc))
                with b2:
                    if st.button("🎵 Use Audio as BGM", key=f"yt_a_{idx}"):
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
        if st.button("🎬 Download Video Clip") and direct_url.strip():
            try:
                vp = download_social_media(direct_url, media_kind="video", prefix="url_v")
                st.session_state.scene_videos.append(vp)
                st.success("Added video clip to project!")
            except Exception as exc:
                st.error(str(exc))
    with u2:
        if st.button("🎵 Extract Audio as BGM") and direct_url.strip():
            try:
                ap = download_social_media(direct_url, media_kind="audio", prefix="url_a")
                st.session_state.bgm_custom_path = ap
                st.success("Audio extracted and set as active BGM!")
            except Exception as exc:
                st.error(str(exc))
