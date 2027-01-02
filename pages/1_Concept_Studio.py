import streamlit as st

from studio_core import FACELESS_NICHES, generate_ai_script
from studio_ui import (
    button_selector,
    init_studio_state,
    record_undo_step,
    render_inshot_studio,
    render_sidebar,
    render_studio_css,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "concept_niche_sel" not in st.session_state:
    st.session_state.concept_niche_sel = FACELESS_NICHES[0]

st.markdown(
    """
    <div class="inshot-topbar">
        <div>
            <span class="inshot-pill">INSHOT-STYLE AI CINEMA STUDIO</span>
            <span style="font-weight:700;font-size:17px;margin-left:8px;">✨ One-Liner Concept Studio</span>
        </div>
        <span style="color:#9da7b3;font-size:12px;">2-Gmail AI Pool • Veo 2 / Wan 2.1 • Lip-Sync • Real-Time Monitor</span>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("💡 Step 1: Enter Your Single-Liner Concept & Niche", expanded=True):
    c1, c2 = st.columns([2.5, 1])
    with c1:
        one_liner = st.text_input(
            "Single-Liner Idea",
            value="A quiet person who stays calm under pressure always controls the room.",
            placeholder="e.g., Why waking up at 5 AM changes your brain in 14 days...",
            key="concept_one_liner",
        )
    with c2:
        num_scenes = st.slider("Scenes", 2, 8, len(st.session_state.scenes), key="concept_num_sc")

    new_niche = button_selector("Faceless Niche", FACELESS_NICHES, st.session_state.concept_niche_sel, "c_niche", cols=4)
    if new_niche != st.session_state.concept_niche_sel:
        st.session_state.concept_niche_sel = new_niche
        st.rerun()

    if st.button("✨ Build Full Story & Scenes from One-Liner", type="primary", use_container_width=True):
        record_undo_step("One-Liner Concept")
        with st.spinner("Expanding your single-liner into scenes, visuals, and dialogue..."):
            scenes_out, note = generate_ai_script(
                gemini_key=keys["gemini_key"],
                story_cmd=one_liner,
                num_scenes=int(num_scenes),
                cast_list=st.session_state.cast,
                style_name=st.session_state.animation_style_name,
                niche=st.session_state.concept_niche_sel,
            )
            if scenes_out:
                st.session_state.scenes = scenes_out
                st.session_state.gen_batch_id += 1
                st.session_state.preview_scene_idx = 0
                st.session_state.top_hook_text = one_liner.upper()[:56]
                st.success(f"Created {len(scenes_out)} scenes! ({note or 'Gemini AI'})")
                st.rerun()

render_inshot_studio("concept", width, height, keys, out_prefix="Concept_Reel")
