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
from studio_ui import button_selector, init_studio_state, render_inshot_studio, render_sidebar, render_studio_css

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

st.markdown(
    """
    <div class="inshot-topbar">
        <div>
            <span class="inshot-pill">BOOK • NOVEL • MOVIE SCREENPLAY WRITER</span>
            <span style="font-weight:700;font-size:17px;margin-left:8px;">📖 Story, Novel & Movie Writer</span>
        </div>
        <span style="color:#9da7b3;font-size:12px;">Auto-saves by Genre in <code>saved_stories/&lt;genre&gt;/</code> • One-Click Movie Studio</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- SAVED STORIES LIBRARY BY GENRE ---
with st.expander("📂 My Saved Stories Library (Browse by Genre & Open Saved Drafts)", expanded=False):
    st.caption(f"Saved location: `{os.path.abspath(STORIES_ROOT_DIR)}` (organized by genre subfolder).")
    filter_opts = ["All"] + list(STORY_GENRES.keys())
    new_filter = button_selector("Filter by Genre", filter_opts, st.session_state.library_genre_filter, "lib_flt", cols=3)
    if new_filter != st.session_state.library_genre_filter:
        st.session_state.library_genre_filter = new_filter
        st.rerun()

    saved_list = list_saved_stories_by_genre(st.session_state.library_genre_filter)
    if not saved_list:
        st.info("No saved stories in this genre folder yet. Write below and click **💾 Save Story**!")
    else:
        for s_i, item in enumerate(saved_list):
            with st.container(border=True):
                lc1, lc2, lc3 = st.columns([2.2, 0.9, 0.9])
                with lc1:
                    st.markdown(f"**{item['title']}** • `{item['genre']}`")
                    st.caption(f"{item['chapter_count']} chapter(s) • {item['word_count']} words • `{item['path']}`")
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

# --- WRITING WORKSPACE ---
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

chap_opts = [f"Ch {i + 1}: {c['title'][:18]}" for i, c in enumerate(st.session_state.novel_chapters)]
cur_chap_lbl = chap_opts[min(st.session_state.novel_active_idx, len(chap_opts) - 1)]
chosen_chap = button_selector("Select Chapter / Scene", chap_opts, cur_chap_lbl, "nv_ch_btn", cols=3)
sel_idx = chap_opts.index(chosen_chap)
if sel_idx != st.session_state.novel_active_idx:
    st.session_state.novel_active_idx = sel_idx
    st.rerun()

active_ch = st.session_state.novel_chapters[sel_idx]
active_ch["title"] = st.text_input("Chapter / Scene Heading", value=active_ch["title"], key=f"ch_title_{sel_idx}")

new_genre = button_selector("Story Genre", list(STORY_GENRES.keys()), active_ch["genre"], f"nv_gen_{sel_idx}", cols=4)
if new_genre != active_ch["genre"]:
    active_ch["genre"] = new_genre
    st.rerun()

new_mode = button_selector("Writing Format", WRITING_MODES, active_ch["mode"], f"nv_mode_{sel_idx}", cols=3)
if new_mode != active_ch["mode"]:
    active_ch["mode"] = new_mode
    st.rerun()

active_ch["content"] = st.text_area(
    "✍️ Keep Writing Your Story Here",
    value=active_ch["content"],
    height=260,
    placeholder="Write your thoughts, dialogue, or scene description here...",
    key=f"ch_content_{sel_idx}",
)
words = len((active_ch["content"] or "").split())
st.caption(f"Chapter words: **{words}** • Genre Tone: **{STORY_GENRES[active_ch['genre']]['tone']}**")

dir_hint = st.text_input("Direction for what happens next (Optional)", placeholder="e.g., Suddenly a stranger enters with a secret...", key=f"ch_hint_{sel_idx}")
cw1, cw2, cw3 = st.columns(3)
with cw1:
    if st.button("✨ Continue Story", type="primary", use_container_width=True):
        with st.spinner(f"Writing next {active_ch['genre']} beat..."):
            cont_text, note = generate_story_continuation(
                gemini_key=keys["gemini_key"],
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
                st.rerun()
with cw2:
    if st.button("💡 Suggest Plot Twists", use_container_width=True):
        with st.spinner("Brainstorming genre twists..."):
            sugs, _ = generate_story_suggestions(
                gemini_key=keys["gemini_key"],
                title=st.session_state.novel_title,
                genre=active_ch["genre"],
                mode=active_ch["mode"],
                draft_text=active_ch["content"],
            )
            st.session_state.novel_suggestions = sugs
with cw3:
    if st.button("🎬 Convert Chapter to Movie", use_container_width=True):
        if active_ch["content"].strip():
            with st.spinner("Converting chapter into animated scenes..."):
                scenes_out, _ = generate_ai_script(
                    gemini_key=keys["gemini_key"],
                    story_cmd=f"Adapt this {active_ch['genre']} chapter into a dramatic visual video",
                    num_scenes=4,
                    cast_list=st.session_state.cast,
                    style_name=st.session_state.animation_style_name,
                    source_inspiration=active_ch["content"],
                    niche=active_ch["genre"],
                )
                if scenes_out:
                    st.session_state.scenes = scenes_out
                    st.session_state.gen_batch_id += 1
                    st.session_state.preview_scene_idx = 0
                    st.session_state.top_hook_text = active_ch["title"].upper()[:56]
                    st.success("Converted! Edit & render in the InShot Studio below.")
                    st.rerun()

if st.session_state.novel_suggestions:
    sug_cols = st.columns(2)
    for s_i, sug in enumerate(st.session_state.novel_suggestions):
        with sug_cols[s_i % 2]:
            with st.container(border=True):
                st.markdown(f"**{sug.get('type', 'Idea')}**")
                st.write(sug.get("idea", ""))
                if st.button("➕ Insert into Draft", key=f"ins_sug_{sel_idx}_{s_i}", use_container_width=True):
                    sep = "\n\n" if active_ch["content"].strip() else ""
                    active_ch["content"] = active_ch["content"].rstrip() + sep + sug.get("idea", "")
                    save_story_to_genre_library(st.session_state.novel_title, st.session_state.novel_chapters)
                    st.rerun()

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

st.divider()
render_inshot_studio("novel", width, height, keys, out_prefix="Novel_Movie")
