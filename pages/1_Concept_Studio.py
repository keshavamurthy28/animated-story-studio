import streamlit as st

from studio_core import FACELESS_NICHES, generate_ai_script
from studio_ui import (
    button_selector,
    init_studio_state,
    record_undo_step,
    render_audio_mixer_and_captions,
    render_final_export_panel,
    render_live_preview_panel,
    render_scene_script_editor,
    render_sidebar,
    render_studio_css,
    render_visual_generation_and_timeline,
)

init_studio_state()
render_studio_css()
width, height, keys = render_sidebar()

if "concept_niche_sel" not in st.session_state:
    st.session_state.concept_niche_sel = FACELESS_NICHES[0]
if "character_bible" not in st.session_state:
    st.session_state.character_bible = (
        "Calm protagonist in mid-30s, dark charcoal blazer, sharp jawline, subtle rim light, consistent face across shots."
    )
if "place_bible" not in st.session_state:
    st.session_state.place_bible = (
        "Ancient peepal tree courtyard at dusk, warm lantern glow, moody shadows, shallow depth of field."
    )
if "visual_style_lock" not in st.session_state:
    st.session_state.visual_style_lock = (
        "Expressive animated cinema, fluid character motion, volumetric lighting, no text, no watermarks."
    )

st.markdown(
    """
    <div class="studio-banner">
        <div class="studio-badge">100% FREE • FACELESS CREATOR STUDIO</div>
        <h2 style="margin:0;">✨ One-Liner Concept to Video Studio</h2>
        <p style="margin:4px 0 0 0;color:#9da7b3;">Lock your character & place, type one line → preview live, generate clips, mix audio & export MP4.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

main_col, preview_col = st.columns([1.65, 1.05])

with main_col:
    st.markdown("### Step 1: Concept, Character & Place Bible")
    one_liner = st.text_input(
        "Your Single-Liner Idea",
        value="A quiet person who stays calm under pressure always controls the room.",
        placeholder="e.g., Why waking up at 5 AM changes your brain in 14 days...",
        key="concept_one_liner",
    )

    with st.expander("🎭 Character & Place Consistency Bible (Used for All Scenes)", expanded=True):
        cb1, cb2 = st.columns(2)
        with cb1:
            st.session_state.character_bible = st.text_area(
                "Character Description (Face, Outfit, Motion)",
                value=st.session_state.character_bible,
                height=90,
                key="p1_char_bible",
            )
        with cb2:
            st.session_state.place_bible = st.text_area(
                "Place / Background Description (Setting, Lighting)",
                value=st.session_state.place_bible,
                height=90,
                key="p1_place_bible",
            )
        st.session_state.visual_style_lock = st.text_input(
            "Style & Motion Lock (Camera / Quality Rules)",
            value=st.session_state.visual_style_lock,
            key="p1_style_lock",
        )

    new_niche = button_selector("Faceless Channel Niche", FACELESS_NICHES, st.session_state.concept_niche_sel, "c_niche", cols=3)
    if new_niche != st.session_state.concept_niche_sel:
        st.session_state.concept_niche_sel = new_niche
        st.rerun()

    cur_scenes = st.session_state.get("scenes") or []
    default_n = len(cur_scenes) if cur_scenes else 3
    num_scenes = st.slider("Number of Scenes", 2, 8, max(2, min(8, default_n)), key="concept_num_sc")

    if st.button("✨ Build Full Story & Scenes from One-Liner", type="primary", use_container_width=True):
        record_undo_step("One-Liner Concept")
        enriched_inspiration = (
            f"MAIN CHARACTER: {st.session_state.character_bible.strip()}\n"
            f"SETTING / PLACE: {st.session_state.place_bible.strip()}\n"
            f"STYLE LOCK: {st.session_state.visual_style_lock.strip()}"
        )
        cast_payload = st.session_state.get("cast") or [st.session_state.character_bible.strip()]
        with st.spinner("Expanding your single-liner into scenes, visuals, and dialogue..."):
            scenes_out, note = generate_ai_script(
                gemini_key=keys.get("gemini_key", ""),
                story_cmd=one_liner,
                num_scenes=int(num_scenes),
                cast_list=cast_payload,
                style_name=st.session_state.animation_style_name,
                source_inspiration=enriched_inspiration,
                niche=st.session_state.concept_niche_sel,
            )
            if scenes_out:
                for idx, sc in enumerate(scenes_out):
                    if isinstance(sc, dict):
                        base_p = (sc.get("visual_prompt") or sc.get("prompt") or "").strip()
                        sc["character_desc"] = st.session_state.character_bible.strip()
                        sc["place_desc"] = st.session_state.place_bible.strip()
                        sc["compiled_prompt"] = (
                            f"{st.session_state.animation_style_name}. "
                            f"Character: {st.session_state.character_bible.strip()}. "
                            f"Location: {st.session_state.place_bible.strip()}. "
                            f"Scene {idx + 1} action: {base_p}. "
                            f"{st.session_state.visual_style_lock.strip()}"
                        ).strip()
                st.session_state.scenes = scenes_out
                st.session_state.gen_batch_id = st.session_state.get("gen_batch_id", 0) + 1
                st.session_state.top_hook_text = one_liner.upper()[:56]
                st.success(f"Created {len(scenes_out)} scenes with locked Character & Place! ({note or 'Gemini AI'})")
                st.rerun()

    st.divider()
    st.markdown("### Step 2: Modify Script, Color Grade & Edit Video Clips")
    render_scene_script_editor("concept")
    render_visual_generation_and_timeline("concept", width, height, keys)

    st.divider()
    st.markdown("### Step 3: Voiceover, Sound Effects, Music Mix & Transitions")
    render_audio_mixer_and_captions("concept")

    st.divider()
    st.markdown("### Step 4: Render & Download Final Video")
    render_final_export_panel("concept", width, height, out_prefix="Concept_Reel")

with preview_col:
    render_live_preview_panel("concept", width, height)
