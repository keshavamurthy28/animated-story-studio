import copy
import os

import streamlit as st

from studio_core import (
    ART_STYLES,
    FORMAT_PRESETS,
    GENRE_PRESETS,
    TRANSITION_PRESETS,
    _get_secret,
    load_studio_keys,
    parse_key_pool,
    save_studio_keys,
)


def init_studio_state():
    saved_keys = load_studio_keys()
    default_genre = list(GENRE_PRESETS.keys())[0]
    preset = GENRE_PRESETS[default_genre]

    defaults = {
        "project_name": "My Animated Story",
        "genre_name": default_genre,
        "art_style_name": preset["style"],
        "format_preset": "9:16 Reels / Shorts",
        "bg_fit_mode": "Crop Fill",
        "cast": copy.deepcopy(preset["cast"]),
        "scenes": [dict(s, trim_start=0.0, trim_end=0.0) for s in copy.deepcopy(preset["scenes"])],
        "images": [],
        "scene_videos": [],
        "audio_files": [],
        "active_scene_idx": 0,
        "preview_motion_mp4": "",
        "final_mp4_path": "",
        "caption_mode": "Word-by-Word",
        "caption_pos": "Bottom",
        "caption_scale": 0.95,
        "hook_enabled": True,
        "hook_text": "THEY NEVER EXPECTED THIS TWIST",
        "hook_highlights": "NEVER, TWIST",
        "filter_name": "Cinematic Vignette",
        "brightness": 1.0,
        "contrast": 1.05,
        "saturation": 1.08,
        "sharpness": 1.10,
        "transition_name": TRANSITION_PRESETS[0],
        "transition_dur": 0.45,
        "bgm_mood": preset["bgm"],
        "bgm_custom_path": "",
        "bgm_vol": 0.22,
        "bgm_duck": True,
        "bgm_duck_vol": 0.07,
        "voice_vol": 1.0,
        "sfx_vol": 0.55,
        "use_ai_video": True,
        "video_mode": "Image to Video",
        "local_wan2gp_url": saved_keys.get("local_wan2gp_url", ""),
        "gemini_key_1": saved_keys.get("gemini_key_1") or _get_secret("GEMINI_API_KEY"),
        "gemini_key_2": saved_keys.get("gemini_key_2") or _get_secret("GEMINI_API_KEY_2"),
        "hf_token_1": saved_keys.get("hf_token_1") or _get_secret("HF_TOKEN"),
        "hf_token_2": saved_keys.get("hf_token_2") or _get_secret("HF_TOKEN_2"),
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def button_selector(label: str, options: list, current_val: str, key_prefix: str, cols: int = 4, short_labels: dict = None) -> str:
    """Renders tightly packed, zero-gap small pill buttons instead of dropdowns."""
    if label:
        st.markdown(f"**{label}**")
    selected = current_val if current_val in options else options[0]
    col_objs = st.columns(len(options))
    for idx_c, opt in enumerate(options):
        disp = short_labels.get(opt, opt) if short_labels else opt
        is_active = opt == selected
        btn_type = "primary" if is_active else "secondary"
        prefix = "✓ " if is_active else ""
        if col_objs[idx_c].button(f"{prefix}{disp}", key=f"{key_prefix}_b_{idx_c}", type=btn_type):
            return opt
    return selected


def get_api_pools() -> tuple:
    g_pool = parse_key_pool(st.session_state.gemini_key_1, st.session_state.gemini_key_2)
    h_pool = parse_key_pool(st.session_state.hf_token_1, st.session_state.hf_token_2)
    return g_pool, h_pool


def render_studio_css():
    st.markdown(
        """
        <style>
        html, body, [class*="css"] { font-size: 14px; }
        .inshot-header {
            display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
            gap: 8px; background: linear-gradient(90deg, #111827 0%, #1e1b4b 100%);
            color: #ffffff !important; border: 1px solid #334155;
            border-radius: 12px; padding: 10px 16px; margin-bottom: 10px;
        }
        .inshot-header span { color: #ffffff !important; }
        .inshot-badge {
            background: linear-gradient(90deg, #ff2e63, #ff7a3d); color: #ffffff !important;
            font-weight: 800; font-size: 11px; padding: 3px 10px; border-radius: 999px;
        }
        .stButton > button, .stDownloadButton > button {
            border-radius: 7px; padding: 0.22rem 0.72rem !important; font-weight: 600;
            min-height: 28px !important; height: auto !important; font-size: 12.5px !important;
            width: auto !important; white-space: nowrap !important; display: inline-flex !important;
        }
        div[data-testid="stButton"], div[data-testid="stDownloadButton"] {
            width: fit-content !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stButton"]) {
            flex-wrap: wrap !important; gap: 6px !important; justify-content: flex-start !important;
        }
        div[data-testid="stColumn"]:has(> div > div > div[data-testid="stButton"]) {
            flex: 0 0 auto !important; width: auto !important; min-width: fit-content !important;
        }
        button[data-testid="stBaseButton-secondary"], button[kind="secondary"] {
            background-color: #1e293b !important; color: #ffffff !important; border: 1px solid #475569 !important;
        }
        button[data-testid="stBaseButton-secondary"]:hover, button[kind="secondary"]:hover {
            background-color: #334155 !important; border-color: #94a3b8 !important;
        }
        button[data-testid="stBaseButton-primary"], button[kind="primary"] {
            background-color: #e11d48 !important; color: #ffffff !important; border: 1px solid #fb7185 !important;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 4px; background: #1e293b; padding: 4px; border-radius: 10px; border: 1px solid #334155; overflow-x: auto;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 7px; padding: 4px 10px; font-weight: 600; font-size: 12.5px; color: #f8fafc !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> tuple:
    g_pool, h_pool = get_api_pools()
    with st.sidebar:
        st.caption("Step 1 → Step 2 → Step 3 → Export")
        with st.expander("⚙️ Settings / Free APIs", expanded=False):
            g_dot = "🟢" if g_pool else "🔴"
            h_dot = "🟢" if h_pool else "🔴"
            w_dot = "🟢" if st.session_state.local_wan2gp_url.strip() else "⚪"
            st.markdown(
                f"- {g_dot} **Gemini / Nano Banana** ({len(g_pool)} key{'s' if len(g_pool) != 1 else ''})\n"
                f"- 🟢 **Pollinations (No-Key)**\n"
                f"- {h_dot} **Hugging Face** ({len(h_pool)} token{'s' if len(h_pool) != 1 else ''})\n"
                f"- {w_dot} **Local Wan2GP / Pinokio** (`localhost:7860`)\n"
                f"- 🟢 **Edge-TTS Voices**"
            )
            st.session_state.gemini_key_1 = st.text_input("Gemini Key #1 (Free)", value=st.session_state.gemini_key_1, type="password")
            st.session_state.gemini_key_2 = st.text_input("Gemini Key #2 (Rotation)", value=st.session_state.gemini_key_2, type="password")
            st.session_state.hf_token_1 = st.text_input("Hugging Face Token #1", value=st.session_state.hf_token_1, type="password")
            st.session_state.hf_token_2 = st.text_input("Hugging Face Token #2", value=st.session_state.hf_token_2, type="password")
            st.session_state.local_wan2gp_url = st.text_input("Local Wan2GP URL (Optional, e.g. http://localhost:7860)", value=st.session_state.local_wan2gp_url)
            if st.button("💾 Save Keys Locally"):
                save_studio_keys({
                    "gemini_key_1": st.session_state.gemini_key_1,
                    "gemini_key_2": st.session_state.gemini_key_2,
                    "hf_token_1": st.session_state.hf_token_1,
                    "hf_token_2": st.session_state.hf_token_2,
                    "local_wan2gp_url": st.session_state.local_wan2gp_url,
                })
                st.success("Saved!")

    w, h, _ = FORMAT_PRESETS[st.session_state.format_preset]
    return w, h, g_pool, h_pool
