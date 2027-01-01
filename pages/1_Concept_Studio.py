import streamlit as st

from studio_core import FACELESS_NICHES, generate_ai_script
from studio_ui import (
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
    render_scene_script_editor,
    render_sidebar,
    render_studio_css,
    render_visual_generation_and_timeline,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">100% FREE • FACELESS CREATOR STUDIO</div>
        <h2 style="margin:0;">✨ One-Liner Concept to Video Studio</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Type a single line concept → AI builds scenes, graphics, motion video, voiceover, SFX, transitions & final MP4.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("### Step 1: Enter Your Single-Liner Concept")
c1, c2, c3 = st.columns([2.2, 1.2, 0.8])
with c1:
    one_liner = st.text_input(
        "Your Single-Liner Idea",
        value="A quiet person who stays calm under pressure always controls the room.",
        placeholder="e.g., Why waking up at 5 AM changes your brain in 14 days...",
        key="concept_one_liner",
    )
with c2:
    niche = st.selectbox("Faceless Niche", FACELESS_NICHES, key="concept_niche")
with c3:
    num_scenes = st.number_input("Scenes", min_value=2, max_value=8, value=len(st.session_state.scenes), step=1, key="concept_num_sc")

if st.button("✨ Build Full Story & Scenes from One-Liner", type="primary", use_container_width=True):
    record_undo_step("One-Liner Concept")
    with st.spinner("Expanding your single-liner into scenes, visuals, and dialogue..."):
        scenes_out, note = generate_ai_script(
            gemini_key=keys["gemini_key"],
            story_cmd=one_liner,
            num_scenes=int(num_scenes),
            cast_list=st.session_state.cast,
            style_name=st.session_state.animation_style_name,
            niche=niche,
        )
        if scenes_out:
            st.session_state.scenes = scenes_out
            st.session_state.gen_batch_id += 1
            st.session_state.top_hook_text = one_liner.upper()[:56]
            st.success(f"Created {len(scenes_out)} scenes! ({note or 'Gemini AI'})")
            st.rerun()

st.divider()
st.markdown("### Step 2: Modify Script, Generate Graphics & Edit Video Clips")
render_scene_script_editor("concept")
render_visual_generation_and_timeline("concept", width, height, keys)

st.divider()
st.markdown("### Step 3: Voiceover, Sound Effects, Music Mix & Transitions")
render_audio_mixer_and_captions("concept")

st.divider()
st.markdown("### Step 4: Render & Download Final Video")
render_final_export_panel("concept", width, height, out_prefix="Concept_Reel")
