import streamlit as st

from studio_core import (
    STORY_GENRES,
    WRITING_MODES,
    generate_ai_script,
    generate_story_continuation,
    generate_story_suggestions,
)
from studio_ui import init_studio_state, render_sidebar, render_studio_css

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

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">BOOK • NOVEL • MOVIE SCREENPLAY CO-WRITER</div>
        <h2 style="margin:0;">📖 Story, Novel & Movie Script Writer</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Write your thoughts into a book, novel, or movie script. Pick your genre to get live plot twists, continuations, and one-click video conversion.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- PROJECT & CHAPTER SELECTOR ---
top_c1, top_c2, top_c3 = st.columns([2, 1.3, 1.2])
with top_c1:
    st.session_state.novel_title = st.text_input("📚 Book / Movie Title", value=st.session_state.novel_title)
with top_c2:
    chap_labels = [f"{i + 1}. {c['title']} ({c['genre'].split('/')[0].strip()})" for i, c in enumerate(st.session_state.novel_chapters)]
    sel_idx = st.selectbox(
        "Active Chapter / Scene",
        range(len(st.session_state.novel_chapters)),
        index=min(st.session_state.novel_active_idx, len(st.session_state.novel_chapters) - 1),
        format_func=lambda i: chap_labels[i],
    )
    st.session_state.novel_active_idx = sel_idx
with top_c3:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if st.button("➕ New Chapter / Scene", use_container_width=True):
        st.session_state.novel_chapters.append({
            "title": f"Chapter {len(st.session_state.novel_chapters) + 1}",
            "genre": st.session_state.novel_chapters[sel_idx]["genre"],
            "mode": st.session_state.novel_chapters[sel_idx]["mode"],
            "content": "",
        })
        st.session_state.novel_active_idx = len(st.session_state.novel_chapters) - 1
        st.rerun()

active_ch = st.session_state.novel_chapters[st.session_state.novel_active_idx]

# --- GENRE & WRITING MODE ---
g_c1, g_c2, g_c3 = st.columns([1.4, 1.2, 1.2])
with g_c1:
    active_ch["title"] = st.text_input("Chapter / Scene Heading", value=active_ch["title"], key=f"ch_title_{sel_idx}")
with g_c2:
    genre_keys = list(STORY_GENRES.keys())
    g_idx = genre_keys.index(active_ch["genre"]) if active_ch["genre"] in genre_keys else 0
    active_ch["genre"] = st.selectbox("Story Genre (Tailors Suggestions)", genre_keys, index=g_idx, key=f"ch_genre_{sel_idx}")
with g_c3:
    m_idx = WRITING_MODES.index(active_ch["mode"]) if active_ch["mode"] in WRITING_MODES else 0
    active_ch["mode"] = st.selectbox("Writing Format", WRITING_MODES, index=m_idx, key=f"ch_mode_{sel_idx}")

st.caption(f"Genre Style: **{STORY_GENRES[active_ch['genre']]['tone']}**")

# --- MAIN WRITING WORKSPACE + CO-WRITER PANEL ---
edit_col, ai_col = st.columns([1.7, 1.1])

with edit_col:
    active_ch["content"] = st.text_area(
        "✍️ Keep Writing Your Story Here",
        value=active_ch["content"],
        height=380,
        placeholder="Write your thoughts, dialogue, or scene description here...",
        key=f"ch_content_{sel_idx}",
    )
    words = len((active_ch["content"] or "").split())
    total_words = sum(len((c.get("content") or "").split()) for c in st.session_state.novel_chapters)
    st.caption(f"Chapter words: **{words}** • Total manuscript words: **{total_words}** (~{max(1, words // 180)} min read)")

with ai_col:
    st.markdown("#### 🧠 Genre Co-Writer & Plot Builder")
    dir_hint = st.text_input(
        "Direction for what happens next (Optional)",
        placeholder="e.g., Suddenly a stranger enters with a secret...",
        key=f"ch_hint_{sel_idx}",
    )
    if st.button("✨ Continue & Build Next Paragraph", type="primary", use_container_width=True):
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
                if note:
                    st.toast(note)
                st.rerun()

    if st.button("💡 Suggest Plot Twists & Next Ideas", use_container_width=True):
        with st.spinner("Brainstorming genre twists..."):
            sugs, _ = generate_story_suggestions(
                gemini_key=keys["gemini_key"],
                title=st.session_state.novel_title,
                genre=active_ch["genre"],
                mode=active_ch["mode"],
                draft_text=active_ch["content"],
            )
            st.session_state.novel_suggestions = sugs

    if st.session_state.novel_suggestions:
        st.markdown("##### Genre Suggestions:")
        for s_i, sug in enumerate(st.session_state.novel_suggestions):
            with st.container(border=True):
                st.markdown(f"**{sug.get('type', 'Idea')}**")
                st.write(sug.get("idea", ""))
                if st.button("➕ Insert into Draft", key=f"ins_sug_{sel_idx}_{s_i}", use_container_width=True):
                    sep = "\n\n" if active_ch["content"].strip() else ""
                    active_ch["content"] = active_ch["content"].rstrip() + sep + sug.get("idea", "")
                    st.rerun()

st.divider()

# --- EXPORT & TURN INTO VIDEO ---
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
    if st.button("🎬 Turn This Chapter into Animated Video Scenes", use_container_width=True):
        if not active_ch["content"].strip():
            st.warning("Write at least a few lines in this chapter first.")
        else:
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
                    st.session_state.top_hook_text = active_ch["title"].upper()[:56]
                    st.success("Converted! Open **✨ 1. One-Liner Concept Studio** in the sidebar to generate the video & audio.")
