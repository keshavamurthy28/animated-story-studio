import os

import streamlit as st

from studio_core import (
    STORIES_ROOT_DIR,
    STORY_GENRES,
    WRITING_MODES,
    delete_story_from_library,
    generate_ai_script,
    generate_story_continuation,
    generate_story_suggestions,
    list_saved_stories_by_genre,
    load_story_from_library,
    save_story_to_genre_library,
)
from studio_ui import button_selector, init_studio_state, render_live_preview_panel, render_sidebar, render_studio_css

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "novel_title" not in st.session_state:
    st.session_state.novel_title = "The Silent Empire"
if "novel_chapters" not in st.session_state:
    st.session_state.novel_chapters = [
        {
            "title": "Chapter 1: The Midnight Call",
            "genre": "Thriller / Suspense",
            "mode": "Book / Novel Chapter",
            "content": "The rain had not stopped since midnight. On the desk, a single unmarked envelope waited beside the cold coffee cup.",
        }
    ]
if "novel_active_idx" not in st.session_state:
    st.session_state.novel_active_idx = 0
if "novel_suggestions" not in st.session_state:
    st.session_state.novel_suggestions = []
if "library_genre_filter" not in st.session_state:
    st.session_state.library_genre_filter = "All"
if "character_bible" not in st.session_state:
    st.session_state.character_bible = (
        "Detective in dark trench coat, sharp eyes, subtle rain-soaked hair, same face across scenes."
    )
if "place_bible" not in st.session_state:
    st.session_state.place_bible = (
        "Rain-slicked study room at midnight, warm desk lamp, venetian blind shadows."
    )

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">BOOK • NOVEL • MOVIE SCREENPLAY CO-WRITER</div>
        <h2 style="margin:0;">📖 Story, Novel & Movie Script Writer</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Write your book, novel, or movie script with locked character & place notes. Auto-saves by genre in <code>saved_stories/&lt;genre&gt;/</code>.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("📂 My Saved Stories Library (Browse by Genre & Open Saved Drafts)", expanded=False):
    st.caption(f"All stories are saved in `{os.path.abspath(STORIES_ROOT_DIR)}` organized into subfolders by genre.")
    filter_opts = ["All"] + list(STORY_GENRES.keys())
    new_filter = button_selector("Filter Saved Stories by Genre", filter_opts, st.session_state.library_genre_filter, "lib_flt", cols=3)
    if new_filter != st.session_state.library_genre_filter:
        st.session_state.library_genre_filter = new_filter
        st.rerun()

    saved_list = list_saved_stories_by_genre(st.session_state.library_genre_filter)
    if not saved_list:
        st.info("No saved stories in this genre folder yet. Write below and click **💾 Save Story to Genre Folder**!")
    else:
        for s_i, item in enumerate(saved_list):
            with st.container(border=True):
                lc1, lc2, lc3 = st.columns([2.2, 0.9, 0.9])
                with lc1:
                    st.markdown(f"**{item['title']}** • `{item['genre']}`")
                    st.caption(f"{item['chapter_count']} chapter(s) • {item['word_count']} words • Saved: {item['updated_at']} • `{item['path']}`")
                with lc2:
                    if st.button("📂 Open", key=f"open_st_{s_i}", type="primary", use_container_width=True):
                        loaded = load_story_from_library(item["path"])
                        st.session_state.novel_title = loaded.get("title", "Untitled")
                        st.session_state.novel_chapters = loaded.get("chapters", st.session_state.novel_chapters)
                        st.session_state.novel_active_idx = 0
                        st.success(f"Opened `{st.session_state.novel_title}`!")
                        st.rerun()
                with lc3:
                    if st.button("🗑️ Delete", key=f"del_st_{s_i}", use_container_width=True):
                        delete_story_from_library(item["path"])
                        st.rerun()

main_col, preview_col = st.columns([1.65, 1.05])

with main_col:
    tc1, tc2, tc3 = st.columns([2.0, 1.1, 1.1])
    with tc1:
        st.session_state.novel_title = st.text_input("📚 Book / Movie Title", value=st.session_state.novel_title)
    with tc2:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("💾 Save Story to Genre Folder", type="primary", use_container_width=True):
            saved_path = save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.success(f"Saved to `{saved_path}`!")
    with tc3:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("➕ New Chapter / Scene", use_container_width=True):
            cur_ch = st.session_state.novel_chapters[st.session_state.novel_active_idx]
            st.session_state.novel_chapters.append({
                "title": f"Chapter {len(st.session_state.novel_chapters) + 1}",
                "genre": cur_ch["genre"],
                "mode": cur_ch["mode"],
                "content": "",
            })
            st.session_state.novel_active_idx = len(st.session_state.novel_chapters) - 1
            save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
            st.rerun()

    with st.expander("🎭 Character & Place Bible (Sent When Turning Chapter into Video)", expanded=False):
        nc1, nc2 = st.columns(2)
        with nc1:
            st.session_state.character_bible = st.text_area(
                "Main Characters (Appearance & Outfit)",
                value=st.session_state.character_bible,
                height=80,
                key="p5_char_bible",
            )
        with nc2:
            st.session_state.place_bible = st.text_area(
                "Key Locations & Lighting",
                value=st.session_state.place_bible,
                height=80,
                key="p5_place_bible",
            )

    chap_opts = [f"Ch {i + 1}: {c['title'][:18]}" for i, c in enumerate(st.session_state.novel_chapters)]
    sel_idx = min(st.session_state.novel_active_idx, len(chap_opts) - 1)
    chosen_chap = button_selector("Select Chapter / Scene", chap_opts, chap_opts[sel_idx], "nv_ch_btn", cols=3)
    sel_idx = chap_opts.index(chosen_chap)
    if sel_idx != st.session_state.novel_active_idx:
        st.session_state.novel_active_idx = sel_idx
        st.rerun()

    active_ch = st.session_state.novel_chapters[sel_idx]
    active_ch["title"] = st.text_input("Chapter / Scene Heading", value=active_ch["title"], key=f"ch_title_{sel_idx}")

    new_genre = button_selector("Story Genre (Saves to Genre Folder & Tailors Ideas)", list(STORY_GENRES.keys()), active_ch["genre"], f"nv_gen_{sel_idx}", cols=3)
    if new_genre != active_ch["genre"]:
        active_ch["genre"] = new_genre
        st.rerun()

    new_mode = button_selector("Writing Format", WRITING_MODES, active_ch["mode"], f"nv_mode_{sel_idx}", cols=3)
    if new_mode != active_ch["mode"]:
        active_ch["mode"] = new_mode
        st.rerun()

    st.caption(f"Genre Tone: **{STORY_GENRES[active_ch['genre']]['tone']}**")

    active_ch["content"] = st.text_area(
        "✍️ Keep Writing Your Story Here",
        value=active_ch["content"],
        height=320,
        placeholder="Write your thoughts, dialogue, or scene description here...",
        key=f"ch_content_{sel_idx}",
    )
    words = len((active_ch["content"] or "").split())
    total_words = sum(len((c.get("content") or "").split()) for c in st.session_state.novel_chapters)
    st.caption(f"Chapter words: **{words}** • Total manuscript words: **{total_words}** (~{max(1, words // 180)} min read)")

    st.markdown("#### 🧠 Genre Co-Writer & Plot Builder")
    dir_hint = st.text_input(
        "Direction for what happens next (Optional)",
        placeholder="e.g., Suddenly a stranger enters with a secret...",
        key=f"ch_hint_{sel_idx}",
    )
    cw1, cw2 = st.columns(2)
    with cw1:
        if st.button("✨ Continue & Build Next Paragraph", type="primary", use_container_width=True):
            with st.spinner(f"Writing next {active_ch['genre']} beat..."):
                cont_text, note = generate_story_continuation(
                    gemini_key=keys.get("gemini_key", ""),
                    title=st.session_state.novel_title,
                    genre=active_ch["genre"],
                    mode=active_ch["mode"],
                    draft_text=active_ch["content"],
                    direction_hint=dir_hint,
                )
                if cont_text:
                    sep = "\n\n" if active_ch["content"].strip() else ""
                    active_ch["content"] = active_ch["content"].rstrip() + sep + cont_text
                    save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
                    if note:
                        st.toast(note)
                    st.rerun()
    with cw2:
        if st.button("💡 Suggest Plot Twists & Next Ideas", use_container_width=True):
            with st.spinner("Brainstorming genre twists..."):
                sugs, _ = generate_story_suggestions(
                    gemini_key=keys.get("gemini_key", ""),
                    title=st.session_state.novel_title,
                    genre=active_ch["genre"],
                    mode=active_ch["mode"],
                    draft_text=active_ch["content"],
                )
                st.session_state.novel_suggestions = sugs

    if st.session_state.novel_suggestions:
        for s_i, sug in enumerate(st.session_state.novel_suggestions):
            with st.container(border=True):
                st.markdown(f"**{sug.get('type', 'Idea')}**")
                st.write(sug.get("idea", ""))
                if st.button("➕ Insert into Draft", key=f"ins_sug_{sel_idx}_{s_i}", use_container_width=True):
                    sep = "\n\n" if active_ch["content"].strip() else ""
                    active_ch["content"] = active_ch["content"].rstrip() + sep + sug.get("idea", "")
                    save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
                    st.rerun()

    st.divider()
    ex_c1, ex_c2 = st.columns(2)
    with ex_c1:
        full_manuscript = f"# {st.session_state.novel_title}\n\n"
        for ch in st.session_state.novel_chapters:
            full_manuscript += f"## {ch['title']} [{ch['genre']} | {ch['mode']}]\n\n{ch['content']}\n\n---\n\n"
        st.download_button(
            "⬇️ Download Full Book / Movie Script (.md)",
            data=full_manuscript.encode("utf-8"),
            file_name=f"{st.session_state.novel_title.replace(' ', '_')}_Manuscript.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with ex_c2:
        if st.button("🎬 Turn Chapter into Video Scenes", use_container_width=True):
            if not active_ch["content"].strip():
                st.warning("Write at least a few lines in this chapter first.")
            else:
                enriched = (
                    f"CHARACTERS: {st.session_state.character_bible.strip()}\n"
                    f"PLACES: {st.session_state.place_bible.strip()}\n"
                    f"CHAPTER: {active_ch['content'].strip()}"
                )
                cast_payload = st.session_state.get("cast") or [st.session_state.character_bible.strip()]
                with st.spinner("Converting chapter into animated scenes..."):
                    scenes_out, _ = generate_ai_script(
                        gemini_key=keys.get("gemini_key", ""),
                        story_cmd=f"Adapt this {active_ch['genre']} chapter into a dramatic visual video",
                        num_scenes=4,
                        cast_list=cast_payload,
                        style_name=st.session_state.animation_style_name,
                        source_inspiration=enriched,
                        niche=active_ch["genre"],
                    )
                    if scenes_out:
                        for idx, sc in enumerate(scenes_out):
                            if isinstance(sc, dict):
                                base_p = (sc.get("visual_prompt") or sc.get("prompt") or "").strip()
                                sc["compiled_prompt"] = (
                                    f"{st.session_state.animation_style_name}. "
                                    f"{st.session_state.character_bible.strip()}. "
                                    f"{st.session_state.place_bible.strip()}. "
                                    f"Scene {idx + 1}: {base_p}"
                                ).strip()
                        st.session_state.scenes = scenes_out
                        st.session_state.gen_batch_id = st.session_state.get("gen_batch_id", 0) + 1
                        st.session_state.top_hook_text = active_ch["title"].upper()[:56]
                        st.success("Converted! Live preview updated on the right, or open Page 1 to render MP4.")
                        st.rerun()

with preview_col:
    render_live_preview_panel("novel", width, height)
