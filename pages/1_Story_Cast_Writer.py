import copy
import os
import time

import streamlit as st
from PIL import Image

from studio_core import (
    ART_STYLES,
    GENRE_PRESETS,
    STORIES_ROOT_DIR,
    STORY_GENRES,
    TTS_VOICES,
    WRITING_MODES,
    delete_project_json,
    download_social_media,
    extract_frames_from_video,
    generate_story_and_cast,
    generate_story_continuation,
    generate_story_suggestions,
    list_saved_stories_by_genre,
    load_project_json,
    save_story_to_genre_library,
)
from studio_ui import init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">STEP 1 • STORY, CAST & BOOK WRITER</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">📝 Story & Cast Writer</span></div>
        <span style="font-size:12px;">One-Liner • URL Character Extractor • Cast Lock • Book & Movie Novel Library</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_quick, tab_novel = st.tabs(["⚡ Quick Story, URL Extractor & Cast Lock", "📖 Book, Novel & Movie Writer (Genre Library)"])

with tab_quick:
    c1, c2, c3 = st.columns([1.6, 1.4, 1.2])
    with c1:
        st.session_state.project_name = st.text_input("Project Title", value=st.session_state.project_name)
    with c2:
        genre_keys = list(GENRE_PRESETS.keys())
        g_idx = genre_keys.index(st.session_state.genre_name) if st.session_state.genre_name in genre_keys else 0
        st.session_state.genre_name = st.selectbox("Genre Preset", genre_keys, index=g_idx)
    with c3:
        style_keys = list(ART_STYLES.keys())
        s_idx = style_keys.index(st.session_state.art_style_name) if st.session_state.art_style_name in style_keys else 0
        st.session_state.art_style_name = st.selectbox("Art Style", style_keys, index=s_idx)

    one_liner = st.text_area(
        "One-Liner Story Concept",
        value=GENRE_PRESETS[st.session_state.genre_name]["one_liner"],
        height=68,
        placeholder="e.g., A humble bakery girl spills coffee on a billionaire CEO...",
    )
    num_scenes = st.slider("Number of Scenes", 2, 8, len(st.session_state.scenes))

    b1, b2 = st.columns(2)
    with b1:
        if st.button("✨ Generate Script & Character Sheet", type="primary", use_container_width=True):
            with st.spinner("Building Character Consistency Sheet & Scenes..."):
                cast_out, scenes_out, src = generate_story_and_cast(
                    gemini_keys=g_pool,
                    one_liner=one_liner,
                    genre_name=st.session_state.genre_name,
                    art_style_name=st.session_state.art_style_name,
                    num_scenes=int(num_scenes),
                )
                st.session_state.cast = cast_out
                st.session_state.scenes = scenes_out
                st.session_state.images = []
                st.session_state.scene_videos = []
                st.session_state.audio_files = []
                st.session_state.active_scene_idx = 0
                st.session_state.bgm_mood = GENRE_PRESETS[st.session_state.genre_name]["bgm"]
                st.success(f"Generated {len(scenes_out)} scenes & {len(cast_out)} locked character(s) via {src}!")
    with b2:
        if st.button("⚡ Load Genre Preset Instantly", use_container_width=True):
            pr = GENRE_PRESETS[st.session_state.genre_name]
            st.session_state.cast = copy.deepcopy(pr["cast"])
            st.session_state.scenes = [dict(s, trim_start=0.0, trim_end=0.0) for s in copy.deepcopy(pr["scenes"])]
            st.session_state.art_style_name = pr["style"]
            st.session_state.bgm_mood = pr["bgm"]
            st.session_state.images = []
            st.session_state.scene_videos = []
            st.session_state.audio_files = []
            st.session_state.active_scene_idx = 0
            st.success("Preset loaded! Open Page 2 (Visual & AI Video Studio) next.")

    # --- URL CHARACTER & SCENE FRAME EXTRACTOR ---
    with st.expander("🌐 Extract Character Photos & Scene Images from YouTube / Social URL", expanded=False):
        st.caption("Paste any YouTube / Shorts / social video URL to extract crisp character & scene frames directly into your Cast Lock or Scene Keyframes.")
        url_in = st.text_input("Video URL", placeholder="https://www.youtube.com/watch?v=...", key="url_ext_in")
        if st.button("🎞️ Download & Extract 4 Character/Scene Frames", use_container_width=True) and url_in.strip():
            with st.spinner("Downloading video & extracting frames..."):
                try:
                    vp = download_social_media(url_in.strip(), media_kind="video", prefix="char_src")
                    frames = extract_frames_from_video(vp, num_frames=4)
                    st.session_state["extracted_url_frames"] = frames
                    st.success(f"Extracted {len(frames)} crisp frames!")
                except Exception as exc:
                    st.error(f"Could not extract frames: {exc}")

        ext_frames = st.session_state.get("extracted_url_frames", [])
        if ext_frames:
            f_cols = st.columns(len(ext_frames))
            for fi, fp in enumerate(ext_frames):
                if os.path.exists(fp):
                    with f_cols[fi]:
                        st.image(fp, caption=f"Frame {fi + 1}", use_container_width=True)
                        if st.button("Set as Char Ref", key=f"set_cref_{fi}", use_container_width=True):
                            st.session_state.cast[0]["ref_photo"] = fp
                            st.success("Set as Character #1 Reference!")
                        if st.button("Use in Scene", key=f"use_sc_{fi}", use_container_width=True):
                            while len(st.session_state.images) <= fi:
                                st.session_state.images.append("")
                            st.session_state.images[fi] = fp
                            st.success(f"Added to Scene {fi + 1}!")

    st.divider()
    st.markdown("### 🎭 Character Consistency Sheet (Cast Lock)")
    if st.button("➕ Add Character"):
        st.session_state.cast.append({
            "name": f"Character {len(st.session_state.cast) + 1}",
            "age": "28",
            "outfit": "Modern cinematic outfit",
            "face": "Expressive eyes, detailed features",
            "voice": list(TTS_VOICES.keys())[0],
            "style_seed": 100 + len(st.session_state.cast) * 37,
            "ref_photo": "",
        })
        st.rerun()

    for c_i, member in enumerate(st.session_state.cast):
        with st.expander(f"Character {c_i + 1}: {member['name']} (Seed: {member.get('style_seed', 101)})", expanded=(c_i == 0)):
            cc1, cc2, cc3 = st.columns([1.2, 1.8, 1.0])
            with cc1:
                member["name"] = st.text_input("Name", value=member["name"], key=f"c_name_{c_i}")
                member["age"] = st.text_input("Age", value=str(member.get("age", "28")), key=f"c_age_{c_i}")
                member["style_seed"] = st.number_input("Style Seed", 1, 99999, int(member.get("style_seed", 101)), key=f"c_seed_{c_i}")
            with cc2:
                member["face"] = st.text_input("Face & Hair Description", value=member.get("face", ""), key=f"c_face_{c_i}")
                member["outfit"] = st.text_input("Locked Outfit", value=member.get("outfit", ""), key=f"c_out_{c_i}")
                v_keys = list(TTS_VOICES.keys())
                v_idx = v_keys.index(member.get("voice")) if member.get("voice") in v_keys else 0
                member["voice"] = st.selectbox("Character Voice", v_keys, index=v_idx, key=f"c_v_{c_i}")
            with cc3:
                ref_up = st.file_uploader("Reference Face Photo", type=["png", "jpg", "jpeg", "webp"], key=f"c_ref_{c_i}")
                if ref_up is not None:
                    os.makedirs("uploaded_studio_media", exist_ok=True)
                    rp = os.path.join("uploaded_studio_media", f"cast_{c_i}_{int(time.time())}.png")
                    Image.open(ref_up).convert("RGB").save(rp)
                    member["ref_photo"] = rp
                if member.get("ref_photo") and os.path.exists(member["ref_photo"]):
                    st.image(member["ref_photo"], width=110)

    st.divider()
    st.markdown(f"### 📜 Scene Breakdown ({len(st.session_state.scenes)} Scenes)")
    for i, sc in enumerate(st.session_state.scenes):
        with st.container(border=True):
            st.markdown(f"**Scene {i + 1}** • 🗣️ `{sc.get('speaker', '')}` • 🎭 `{sc.get('emotion', 'Dramatic')}` • 🎥 `{sc.get('motion', 'Slow Push-In')}` • 🔊 `{sc.get('sfx', 'None')}`")
            st.write(sc.get("narration", ""))
            st.caption(f"Visual: {sc.get('visual', '')}")

with tab_novel:
    if "novel_title" not in st.session_state:
        st.session_state.novel_title = "The Silent Empire"
    if "novel_chapters" not in st.session_state:
        st.session_state.novel_chapters = [{"title": "Chapter 1", "genre": "Thriller / Suspense", "mode": "Book / Novel Chapter", "content": "The rain had not stopped since midnight."}]
    if "novel_active_idx" not in st.session_state:
        st.session_state.novel_active_idx = 0

    with st.expander("📂 Saved Stories Library (Organized by Genre)", expanded=False):
        st.caption(f"Saved in `{os.path.abspath(STORIES_ROOT_DIR)}` organized by genre.")
        flt = st.selectbox("Filter by Genre", ["All"] + list(STORY_GENRES.keys()), key="nv_flt")
        for s_i, it in enumerate(list_saved_stories_by_genre(flt)):
            c_a, c_b, c_c = st.columns([2.4, 0.8, 0.8])
            with c_a:
                st.markdown(f"**{it['title']}** • `{it['genre']}` ({it['chapters']} ch, {it['words']} words)")
            with c_b:
                if st.button("📂 Open", key=f"nv_op_{s_i}", use_container_width=True):
                    d = load_project_json(it["path"])
                    st.session_state.novel_title = d.get("title", "Untitled")
                    st.session_state.novel_chapters = d.get("chapters", st.session_state.novel_chapters)
                    st.session_state.novel_active_idx = 0
                    st.rerun()
            with c_c:
                if st.button("🗑️ Delete", key=f"nv_dl_{s_i}", use_container_width=True):
                    delete_project_json(it["path"])
                    st.rerun()

    nc1, nc2, nc3 = st.columns([2, 1, 1])
    with nc1:
        st.session_state.novel_title = st.text_input("Book / Movie Title", value=st.session_state.novel_title, key="nv_t")
    with nc2:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("💾 Save Story", type="primary", use_container_width=True):
            p = save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.success(f"Saved to `{p}`")
    with nc3:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("➕ New Chapter", use_container_width=True):
            cur = st.session_state.novel_chapters[st.session_state.novel_active_idx]
            st.session_state.novel_chapters.append({"title": f"Chapter {len(st.session_state.novel_chapters) + 1}", "genre": cur["genre"], "mode": cur["mode"], "content": ""})
            st.session_state.novel_active_idx = len(st.session_state.novel_chapters) - 1
            st.rerun()

    ch_idx = st.selectbox("Active Chapter", range(len(st.session_state.novel_chapters)), index=min(st.session_state.novel_active_idx, len(st.session_state.novel_chapters) - 1), format_func=lambda i: st.session_state.novel_chapters[i]["title"])
    st.session_state.novel_active_idx = ch_idx
    ch = st.session_state.novel_chapters[ch_idx]

    g1, g2, g3 = st.columns(3)
    with g1:
        ch["title"] = st.text_input("Chapter Heading", value=ch["title"], key=f"nv_cht_{ch_idx}")
    with g2:
        gk_list = list(STORY_GENRES.keys())
        ch["genre"] = st.selectbox("Genre", gk_list, index=gk_list.index(ch["genre"]) if ch["genre"] in gk_list else 0, key=f"nv_chg_{ch_idx}")
    with g3:
        ch["mode"] = st.selectbox("Format", WRITING_MODES, index=WRITING_MODES.index(ch["mode"]) if ch["mode"] in WRITING_MODES else 0, key=f"nv_chm_{ch_idx}")

    ch["content"] = st.text_area("✍️ Keep Writing Your Story / Script", value=ch["content"], height=260, key=f"nv_chc_{ch_idx}")
    hint = st.text_input("Direction for what happens next (Optional)", key=f"nv_h_{ch_idx}")

    b_a, b_b, b_c = st.columns(3)
    with b_a:
        if st.button("✨ Continue Story", type="primary", use_container_width=True):
            nxt = generate_story_continuation(g_pool, st.session_state.novel_title, ch["genre"], ch["mode"], ch["content"], hint)
            ch["content"] = (ch["content"].rstrip() + "\n\n" + nxt).strip()
            save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.rerun()
    with b_b:
        if st.button("💡 Suggest Plot Twists", use_container_width=True):
            st.session_state["nv_sugs"] = generate_story_suggestions(g_pool, st.session_state.novel_title, ch["genre"], ch["mode"], ch["content"])
    with b_c:
        if st.button("🎬 Convert Chapter to Video Scenes", use_container_width=True) and ch["content"].strip():
            cast_out, scenes_out, _ = generate_story_and_cast(g_pool, ch["content"][:400], st.session_state.genre_name, st.session_state.art_style_name, num_scenes=4)
            st.session_state.cast = cast_out
            st.session_state.scenes = scenes_out
            st.session_state.active_scene_idx = 0
            st.success("Converted! Open Page 2 (Visual & AI Video Studio) to generate & render.")

    for si, sg in enumerate(st.session_state.get("nv_sugs", [])):
        with st.container(border=True):
            st.markdown(f"**{sg.get('type', 'Idea')}**: {sg.get('idea', '')}")
            if st.button("➕ Insert", key=f"nv_ins_{si}"):
                ch["content"] = (ch["content"].rstrip() + "\n\n" + sg.get("idea", "")).strip()
                st.rerun()
