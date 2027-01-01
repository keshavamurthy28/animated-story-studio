import streamlit as st

st.set_page_config(
    page_title="Animated Story Studio Pro (Free Faceless & Reels Studio)",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="auto",
)

pages = [
    st.Page("pages/1_Concept_Studio.py", title="✨ 1. One-Liner Concept Studio", default=True),
    st.Page("pages/2_Viral_Reels_Studio.py", title="🔥 2. Viral Reels Studio"),
    st.Page("pages/3_Gallery_Studio.py", title="🖼️ 3. My Gallery Studio"),
    st.Page("pages/4_Media_Audio_Hub.py", title="🔍 4. Social Search, SFX & Music"),
    st.Page("pages/5_Story_Novel_Writer.py", title="📖 5. Story, Book & Movie Writer"),
]

nav = st.navigation(pages)
nav.run()
