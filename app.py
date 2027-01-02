import streamlit as st

st.set_page_config(
    page_title="Animated Story Studio Pro (InShot-Style Free AI Studio)",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = [
    st.Page("pages/1_Story_Cast_Writer.py", title="1. Story & Cast Writer", icon="📝", default=True),
    st.Page("pages/2_InShot_Studio.py", title="2. Visual & AI Video Studio", icon="🎬"),
    st.Page("pages/3_Viral_Reels.py", title="3. Viral Reels Templates", icon="🔥"),
    st.Page("pages/4_Gallery_Projects.py", title="4. My Gallery & Projects", icon="🖼️"),
    st.Page("pages/5_Audio_SFX_Hub.py", title="5. Free Audio, Music & SFX", icon="🎵"),
]

nav = st.navigation(pages)
nav.run()
