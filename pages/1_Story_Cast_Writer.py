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
    analyze_frame_to_character_and_place,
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
from studio_ui import button_selector, init_studio_state, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
w, h, g_pool, h_pool = render_sidebar()

st.markdown(
    """
    <div class="inshot-header">
        <div><span class="inshot-badge">STEP 1 • STORY, CAST & BOOK WRITER</span> <span style="font-weight:700;font-size:17px;margin-left:8px;">📝 Story & Cast Writer</span></div>
        <span style="font-size:12px;">Open-Ended Director • URL Character/Place Analyzer • Cast Lock • Book & Movie Writer</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_quick, tab_novel = st.tabs(["⚡ Story, URL Extractor & Cast Lock", "📖 Book, Novel & Movie Writer (Genre Library)"])

with tab_quick:
    st.session_state.project_name = st.text_input("Project Title", value=st.session_state.project_name)

    genre_keys = list(GENRE_PRESETS.keys())
    g_short = {k: k.split(":")[0].strip() for k in genre_keys}
    new_g = button_selector("Optional Quick-Starter Genre (Or write any custom idea below)", genre_keys, st.session_state.genre_name, "p1_genre", cols=3, short_labels=g_short)
    if new_g != st.session_state.genre_name:
        st.session_state.genre_name = new_g
        st.rerun()

    style_keys = list(ART_STYLES.keys())
    new_st = button_selector("Art Style", style_keys, st.session_state.art_style_name, "p1_style", cols=3)
    if new_st != st.session_state.art_style_name:
        st.session_state.art_style_name = new_st
        st.rerun()

    one_liner = st.text_area(
        "Your Custom Story Idea / Place / Scenario (No Limits — describe any world, characters & twists)",
        value=GENRE_PRESETS[st.session_state.genre_name]["one_liner"],
        height=72,
        placeholder="e.g., Scene 1: Rainy Bangalore street at night, Arjun meets Maya. Scene 2: Ancient temple...",
    )
    num_scenes = st.slider("Number of Scenes", 2, 10, len(st.session_state.scenes))

    b1, b2 = st.columns(2)
    with b1:
        if st.button("✨ Generate Script & Character Sheet", type="primary"):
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
        if st.button("⚡ Load Genre Preset Instantly"):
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

    # --- URL / VIDEO CHARACTER & BACKGROUND EXTRACTOR ---
    with st.expander("🌐 Extract Characters & Backgrounds from Video / URL (Auto-Analyze with Gemini Vision)", expanded=False):
        url_in = st.text_input("YouTube / Social Video URL", placeholder="https://www.youtube.com/watch?v=...", key="url_ext_in")
        if st.button("🎞️ Download & Extract 4 Frames") and url_in.strip():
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
                        if st.button("Set Char Ref", key=f"set_cref_{fi}"):
                            st.session_state.cast[0]["ref_photo"] = fp
                            st.success("Set as Character #1 Reference!")
                        if st.button("Use in Scene", key=f"use_sc_{fi}"):
                            while len(st.session_state.images) <= fi:
                                st.session_state.images.append("")
                            st.session_state.images[fi] = fp
                            st.success(f"Added to Scene {fi + 1}!")
                        if st.button("✨ Auto-Describe", key=f"ana_{fi}"):
                            info = analyze_frame_to_character_and_place(fp, g_pool)
                            if info:
                                st.session_state.cast[0]["name"] = info.get("character_name", st.session_state.cast[0]["name"])
                                st.session_state.cast[0]["face"] = info.get("face", st.session_state.cast[0]["face"])
                                st.session_state.cast[0]["outfit"] = info.get("outfit", st.session_state.cast[0]["outfit"])
                                st.session_state.cast[0]["ref_photo"] = fp
                                if st.session_state.scenes:
                                    st.session_state.scenes[0]["place"] = info.get("place", "")
                                    st.session_state.scenes[0]["emotion"] = info.get("emotion", "Dramatic")
                                st.success("Extracted Character & Background into Cast Sheet!")
                                st.rerun()
                            else:
                                st.warning("Add a free Gemini key in Settings to auto-analyze frames.")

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

    v_keys = list(TTS_VOICES.keys())
    v_short = {k: k.replace("English ", "EN ").replace("Kannada ", "KN ").replace("Hindi ", "HI ").replace("Urdu ", "UR ") for k in v_keys}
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
            with cc3:
                ref_up = st.file_uploader("Reference Face Photo", type=["png", "jpg", "jpeg", "webp"], key=f"c_ref_{c_i}")
                if ref_up is not None:
                    os.makedirs("uploaded_studio_media", exist_ok=True)
                    rp = os.path.join("uploaded_studio_media", f"cast_{c_i}_{int(time.time())}.png")
                    Image.open(ref_up).convert("RGB").save(rp)
                    member["ref_photo"] = rp
                if member.get("ref_photo") and os.path.exists(member["ref_photo"]):
                    st.image(member["ref_photo"], width=100)

            new_v = button_selector("Character Voice", v_keys, member.get("voice", v_keys[0]), f"c_vbtn_{c_i}", cols=3, short_labels=v_short)
            if new_v != member.get("voice"):
                member["voice"] = new_v
                st.rerun()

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
    if "nv_flt" not in st.session_state:
        st.session_state.nv_flt = "All"

    with st.expander("📂 Saved Stories Library (Organized by Genre)", expanded=False):
        st.caption(f"Saved in `{os.path.abspath(STORIES_ROOT_DIR)}` organized by genre.")
        new_flt = button_selector("Filter by Genre", ["All"] + list(STORY_GENRES.keys()), st.session_state.nv_flt, "nv_flt_btn", cols=3)
        if new_flt != st.session_state.nv_flt:
            st.session_state.nv_flt = new_flt
            st.rerun()
        for s_i, it in enumerate(list_saved_stories_by_genre(st.session_state.nv_flt)):
            c_a, c_b, c_c = st.columns([2.4, 0.8, 0.8])
            with c_a:
                st.markdown(f"**{it['title']}** • `{it['genre']}` ({it['chapters']} ch, {it['words']} words)")
            with c_b:
                if st.button("📂 Open", key=f"nv_op_{s_i}"):
                    d = load_project_json(it["path"])
                    st.session_state.novel_title = d.get("title", "Untitled")
                    st.session_state.novel_chapters = d.get("chapters", st.session_state.novel_chapters)
                    st.session_state.novel_active_idx = 0
                    st.rerun()
            with c_c:
                if st.button("🗑️ Delete", key=f"nv_dl_{s_i}"):
                    delete_project_json(it["path"])
                    st.rerun()

    nc1, nc2, nc3 = st.columns([2, 1, 1])
    with nc1:
        st.session_state.novel_title = st.text_input("Book / Movie Title", value=st.session_state.novel_title, key="nv_t")
    with nc2:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("💾 Save Story", type="primary"):
            p = save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.success(f"Saved to `{p}`")
    with nc3:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("➕ New Chapter"):
            cur = st.session_state.novel_chapters[st.session_state.novel_active_idx]
            st.session_state.novel_chapters.append({"title": f"Chapter {len(st.session_state.novel_chapters) + 1}", "genre": cur["genre"], "mode": cur["mode"], "content": ""})
            st.session_state.novel_active_idx = len(st.session_state.novel_chapters) - 1
            st.rerun()

    ch_labels = [f"Ch {i + 1}: {c['title'][:18]}" for i, c in enumerate(st.session_state.novel_chapters)]
    cur_ch_lbl = ch_labels[min(st.session_state.novel_active_idx, len(ch_labels) - 1)]
    chosen_ch_lbl = button_selector("Active Chapter", ch_labels, cur_ch_lbl, "nv_ch_btn", cols=4)
    ch_idx = ch_labels.index(chosen_ch_lbl)
    if ch_idx != st.session_state.novel_active_idx:
        st.session_state.novel_active_idx = ch_idx
        st.rerun()

    ch = st.session_state.novel_chapters[ch_idx]
    ch["title"] = st.text_input("Chapter Heading", value=ch["title"], key=f"nv_cht_{ch_idx}")

    new_chg = button_selector("Genre", list(STORY_GENRES.keys()), ch["genre"], f"nv_chg_{ch_idx}", cols=4)
    if new_chg != ch["genre"]:
        ch["genre"] = new_chg
        st.rerun()

    new_chm = button_selector("Writing Format", WRITING_MODES, ch["mode"], f"nv_chm_{ch_idx}", cols=3)
    if new_chm != ch["mode"]:
        ch["mode"] = new_chm
        st.rerun()

    ch["content"] = st.text_area("✍️ Keep Writing Your Story / Script", value=ch["content"], height=260, key=f"nv_chc_{ch_idx}")
    hint = st.text_input("Direction for what happens next (Optional)", key=f"nv_h_{ch_idx}")

    b_a, b_b, b_c = st.columns(3)
    with b_a:
        if st.button("✨ Continue Story", type="primary"):
            nxt = generate_story_continuation(g_pool, st.session_state.novel_title, ch["genre"], ch["mode"], ch["content"], hint)
            ch["content"] = (ch["content"].rstrip() + "\n\n" + nxt).strip()
            save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.rerun()
    with b_b:
        if st.button("💡 Suggest Plot Twists"):
            st.session_state["nv_sugs"] = generate_story_suggestions(g_pool, st.session_state.novel_title, ch["genre"], ch["mode"], ch["content"])
    with b_c:
        if st.button("🎬 Convert Chapter to Video Scenes") and ch["content"].strip():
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
