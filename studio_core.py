import asyncio
import base64
import gc
import json
import math
import os
import textwrap
import time
import urllib.parse
import wave
from io import BytesIO

import edge_tts
import numpy as np
import requests
import streamlit as st
from google import genai
from google.genai import types
from huggingface_hub import InferenceClient
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    from moviepy.editor import (
        AudioFileClip,
        CompositeAudioClip,
        VideoFileClip,
        concatenate_videoclips,
    )
    from moviepy.video.VideoClip import VideoClip as DynamicVideoClip

    MOVIEPY_V2 = False
except ModuleNotFoundError:
    from moviepy import (
        AudioFileClip,
        CompositeAudioClip,
        VideoFileClip,
        concatenate_videoclips,
    )
    from moviepy.video.VideoClip import VideoClip as DynamicVideoClip

    MOVIEPY_V2 = True

# --- PRESETS & CONSTANTS ---
FORMAT_PRESETS = {
    "9:16 Reels / Shorts / Vertical Drama": (720, 1280, "9:16"),
    "16:9 Movie / YouTube": (1280, 720, "16:9"),
    "1:1 Square Post": (1080, 1080, "1:1"),
    "4:5 Portrait Feed": (1080, 1350, "4:5"),
}

ANIMATION_STYLES = {
    "Ink & Charcoal Philosophy (Eye of Wisdom Style)": (
        "High-contrast hand-drawn black ink stipple and charcoal illustration on textured off-white parchment, "
        "dramatic surreal minimalism, cosmic hands, lone silhouetted figure, spiritual philosophy aesthetic, crisp ink lines, no text"
    ),
    "Epic Kannada Mythology / 3D Cinema": (
        "Unreal Engine 5 epic Indian mythology 3D cinema, hyper-detailed ancient temples, divine golden aura, "
        "dramatic storm clouds and rim lighting, volumetric fog, IMAX movie framing, ultra-sharp 8k, no text"
    ),
    "Photorealistic AI Cinema Drama (Faceless / Vertical Series)": (
        "Photorealistic 35mm cinema film still, anamorphic shallow depth of field, moody dramatic studio lighting, "
        "sharp detail, realistic texture, luxury film set, 8k raw cinema look, no text, no watermarks"
    ),
    "3D Pixar / Disney Feature Film": (
        "3D animated feature film style like Pixar and DreamWorks, expressive characters, "
        "volumetric global illumination, rich textures, dynamic action camera, 8k render, no text"
    ),
    "Dark Mystery / Thriller Faceless": (
        "Atmospheric dark thriller cinematography, volumetric fog, chiaroscuro lighting, moody neon shadows, "
        "mysterious silhouette, ultra-detailed 8k digital film still, no text"
    ),
    "Epic 3D Unreal Engine 5 Mythological": (
        "Unreal Engine 5 cinematic 3D animation, hyper-detailed armor and divine aura, "
        "dramatic rim lighting, volumetric fog, particles, epic movie framing, no text"
    ),
    "High-Budget Anime (Ufotable / Makoto Shinkai)": (
        "High-budget theatrical anime animation, vibrant glowing effects, dynamic motion lines, "
        "detailed painted backgrounds, expressive atmosphere, dramatic sky, no text"
    ),
    "2D Warm Illustrated Reel": (
        "Warm modern 2D animated illustration style, expressive clean outlines, "
        "soft golden ambient lighting, cozy rich colors, clean digital art, no text"
    ),
}

VIDEO_FX_CHOICES = [
    "None",
    "Cinematic Vignette",
    "Warm Golden",
    "Cool Noir",
    "Vibrant Pop",
    "Film Grain",
    "Neon Cyber",
    "Zoom Punch",
    "Shake",
    "Flash White",
    "Glitch RGB",
    "Vintage Sepia",
]

MOTION_CHOICES = ["Auto Alternate", "Zoom In", "Zoom Out", "Pan Right", "Pan Left", "Ken Burns Orbit"]
MOTION_INTENSITY_CHOICES = ["Strong & Smooth (Recommended)", "Dramatic Sweeping", "Subtle"]
TRANSITION_CHOICES = [
    "Crossfade (Smooth Dissolve)",
    "Fade Through Black",
    "Slide Left",
    "Slide Right",
    "Zoom Transition",
    "Wipe Up",
    "None (Hard Cut)",
]
SUBTITLE_POSITIONS = ["Bottom", "Center", "Top"]
ANIMATION_FPS = 24
MAX_HISTORY_STEPS = 5

TTS_VOICES = {
    "English (Male - Deep Boss / Storyteller)": "en-US-ChristopherNeural",
    "English (Male - Young / Energetic)": "en-US-GuyNeural",
    "English (Female - Warm / Lead)": "en-US-AriaNeural",
    "English (Female - Dramatic)": "en-US-JennyNeural",
    "English India (Male - Prabhat)": "en-IN-PrabhatNeural",
    "English India (Female - Neerja)": "en-IN-NeerjaNeural",
    "Kannada (Male - Gagan)": "kn-IN-GaganNeural",
    "Kannada (Female - Sapna)": "kn-IN-SapnaNeural",
    "Hindi (Male - Madhur)": "hi-IN-MadhurNeural",
    "Hindi (Female - Swara)": "hi-IN-SwaraNeural",
}

FREE_SFX_LIBRARY = {
    "None": "",
    "⚡ Thunder Strike": "https://assets.mixkit.co/active_storage/sfx/1271/1271-preview.mp3",
    "🔥 Lighter / Fire Flicker": "https://assets.mixkit.co/active_storage/sfx/2435/2435-preview.mp3",
    "💨 Wind / Whoosh": "https://assets.mixkit.co/active_storage/sfx/2673/2673-preview.mp3",
    "🌊 Ocean / River Waves": "https://assets.mixkit.co/active_storage/sfx/1188/1188-preview.mp3",
    "🚪 Heavy Door / Footsteps": "https://assets.mixkit.co/active_storage/sfx/2578/2578-preview.mp3",
    "💥 Deep Bass Boom (Built-in Free)": "builtin:boom",
    "✨ Magic Shimmer (Built-in Free)": "builtin:shimmer",
    "💓 Suspense Heartbeat (Built-in Free)": "builtin:heartbeat",
    "🔔 Crisp Pop / Ding (Built-in Free)": "builtin:pop",
    "🌪️ Transition Swoosh (Built-in Free)": "builtin:swoosh",
}

FREE_BGM_PRESETS = {
    "None": "",
    "🎬 Dark Cinema Tension (Free Built-in)": "builtin:dark_tension",
    "🌙 Lo-Fi Chill Storytelling (Free Built-in)": "builtin:lofi_chill",
    "🚀 Upbeat Viral Tech Pulse (Free Built-in)": "builtin:viral_pulse",
    "✨ Emotional Warm Ambient (Free Built-in)": "builtin:warm_ambient",
    "⚡ Epic Motivational Riser (Free Built-in)": "builtin:epic_riser",
}

FACELESS_NICHES = [
    "Dark Psychology & Mindset",
    "Luxury & Boss Drama",
    "Mind-Blowing AI & Science Facts",
    "Scary / True Mystery Story",
    "Personal Finance & Wealth Habits",
    "Mythology & Ancient Wisdom",
    "Daily Stoic & Motivation",
]

VIRAL_REEL_TEMPLATES = {
    "🔥 Dark Psychology: The 3-Second Silence Rule": {
        "niche": "Dark Psychology & Mindset",
        "hook": "NEVER SPEAK FIRST IN AN ARGUMENT",
        "highlights": "NEVER, FIRST",
        "style": "Dark Mystery / Thriller Faceless",
        "bgm": "🎬 Dark Cinema Tension (Free Built-in)",
        "transition": "Crossfade (Smooth Dissolve)",
        "scenes": [
            {
                "speaker": "Narrator (Deep Voice)",
                "narration": "When someone tries to provoke you, stay completely silent for three full seconds.",
                "kannada_narration": "ಯಾರಾದರೂ ನಿಮ್ಮನ್ನು ಕೆರಳಿಸಲು ಪ್ರಯತ್ನಿಸಿದಾಗ, ಮೂರು ಸೆಕೆಂಡುಗಳ ಕಾಲ ಸಂಪೂರ್ಣ ಮೌನವಾಗಿರಿ.",
                "emotion": "Cold & Commanding",
                "motion": "Zoom In",
                "action_motion": "Slow dramatic push-in on a mysterious figure in a dimly lit room, intense calm aura",
                "suggested_fx": "Cinematic Vignette",
                "suggested_sfx": "💥 Deep Bass Boom (Built-in Free)",
                "visual": "Silhouette of a sharp-dressed person standing in moody blue and amber shadows, dramatic rim light, shallow depth of field",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Narrator (Deep Voice)",
                "narration": "Silence forces their brain to replay what they just said, shifting all the pressure back onto them.",
                "kannada_narration": "ಮೌನವು ಅವರು ಆಡಿದ ಮಾತನ್ನು ಮತ್ತೆ ಯೋಚಿಸುವಂತೆ ಮಾಡುತ್ತದೆ ಮತ್ತು ಒತ್ತಡವನ್ನು ಅವರಿಗೇ ತಿರುಗಿಸುತ್ತದೆ.",
                "emotion": "Analytical & Sharp",
                "motion": "Pan Right",
                "action_motion": "Slow camera glide past a luxury chess board in candlelit shadow",
                "suggested_fx": "Cool Noir",
                "suggested_sfx": "💓 Suspense Heartbeat (Built-in Free)",
                "visual": "Close-up of a glass and obsidian chess board on a dark mahogany table, moody dramatic lighting, cinematic bokeh",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Narrator (Deep Voice)",
                "narration": "Control your reaction, and you instantly control the entire room.",
                "kannada_narration": "ನಿಮ್ಮ ಪ್ರತಿಕ್ರಿಯೆಯನ್ನು ನಿಯಂತ್ರಿಸಿದರೆ, ಇಡೀ ಕೋಣೆಯನ್ನು ನೀವೇ ನಿಯಂತ್ರಿಸಬಹುದು.",
                "emotion": "Powerful & Final",
                "motion": "Zoom Out",
                "action_motion": "Smooth pull-back from a skyline window overlooking a glowing night city",
                "suggested_fx": "Cinematic Vignette",
                "suggested_sfx": "🌪️ Transition Swoosh (Built-in Free)",
                "visual": "Person in tailored dark coat looking out floor-to-ceiling penthouse windows at a glowing night city skyline",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
        ],
    },
    "🚀 AI & Future: 3 Websites That Feel Illegal to Know": {
        "niche": "Mind-Blowing AI & Science Facts",
        "hook": "3 FREE AI TOOLS THAT FEEL ILLEGAL",
        "highlights": "FREE, ILLEGAL",
        "style": "Photorealistic AI Cinema Drama (Faceless / Vertical Series)",
        "bgm": "🚀 Upbeat Viral Tech Pulse (Free Built-in)",
        "transition": "Slide Left",
        "scenes": [
            {
                "speaker": "Narrator (Energetic)",
                "narration": "Stop paying for expensive software when these three free tools do it in seconds.",
                "kannada_narration": "ದುಬಾರಿ ಸಾಫ್ಟ್‌ವೇರ್‌ಗಳಿಗೆ ಹಣ ಕೊಡುವುದನ್ನು ನಿಲ್ಲಿಸಿ, ಈ ಉಚಿತ ಟೂಲ್ಸ್ ಸೆಕೆಂಡುಗಳಲ್ಲಿ ಕೆಲಸ ಮಾಡುತ್ತವೆ.",
                "emotion": "Urgent & Exciting",
                "motion": "Zoom In",
                "action_motion": "Fast energetic push-in toward a futuristic glowing holographic workstation",
                "suggested_fx": "Vibrant Pop",
                "suggested_sfx": "🔔 Crisp Pop / Ding (Built-in Free)",
                "visual": "Sleek futuristic desk with glowing neon holographic screens in a dark studio, ultra-crisp 8k tech photography",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Narrator (Energetic)",
                "narration": "First, turn any single sentence into a full animated reel with voiceover and music.",
                "kannada_narration": "ಮೊದಲನೆಯದಾಗಿ, ಒಂದೇ ಸಾಲಿನಿಂದ ಧ್ವನಿ ಮತ್ತು ಸಂಗೀತವಿರುವ ಸಂಪೂರ್ಣ ಅನಿಮೇಟೆಡ್ ರೀಲ್ ತಯಾರಿಸಿ.",
                "emotion": "Inspiring",
                "motion": "Pan Left",
                "action_motion": "Smooth pan across floating 3D video timeline layers and audio waveforms",
                "suggested_fx": "None",
                "suggested_sfx": "✨ Magic Shimmer (Built-in Free)",
                "visual": "Abstract 3D glowing cinema timeline, floating luminous film frames and golden audio waves in dark space",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Narrator (Energetic)",
                "narration": "Save this reel right now before it disappears from your feed.",
                "kannada_narration": "ನಿಮ್ಮ ಫೀಡ್‌ನಿಂದ ಕಣ್ಮರೆಯಾಗುವ ಮೊದಲು ಈ ರೀಲ್ ಅನ್ನು ಈಗಲೇ ಸೇವ್ ಮಾಡಿ.",
                "emotion": "Urgent CTA",
                "motion": "Zoom Out",
                "action_motion": "Dynamic zoom out from a glowing smartphone screen in neon studio light",
                "suggested_fx": "Zoom Punch",
                "suggested_sfx": "🌪️ Transition Swoosh (Built-in Free)",
                "visual": "Close-up of a glowing smartphone floating over a dark reflective surface with dramatic cyan and orange rim light",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
        ],
    },
    "👑 Luxury Boss Drama: The Silent Comeback": {
        "niche": "Luxury & Boss Drama",
        "hook": "THEY LAUGHED UNTIL HE WALKED IN",
        "highlights": "LAUGHED, WALKED IN",
        "style": "Photorealistic AI Cinema Drama (Faceless / Vertical Series)",
        "bgm": "⚡ Epic Motivational Riser (Free Built-in)",
        "transition": "Fade Through Black",
        "scenes": [
            {
                "speaker": "Don Julian (Deep Boss)",
                "narration": "Keep your voice down, and watch how quickly the room goes quiet.",
                "kannada_narration": "ನಿನ್ನ ಧ್ವನಿಯನ್ನು ತಗ್ಗಿಸು, ಇಡೀ ಕೋಣೆ ಹೇಗೆ ಮೌನವಾಗುತ್ತದೆ ನೋಡು.",
                "emotion": "Cold & Commanding",
                "motion": "Zoom In",
                "action_motion": "Close-up cinema push-in in a dark mahogany library with warm lamp light",
                "suggested_fx": "Warm Golden",
                "suggested_sfx": "🔥 Lighter / Fire Flicker",
                "visual": "Luxury dark mahogany study with warm golden desk lamp, leather chair, dramatic cinema shadows, 35mm film grain",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Don Julian (Deep Boss)",
                "narration": "I never needed their permission to build an empire from nothing.",
                "kannada_narration": "ಶೂನ್ಯದಿಂದ ಸಾಮ್ರಾಜ್ಯ ಕಟ್ಟಲು ನನಗೆ ಯಾರ ಅನುಮತಿಯೂ ಬೇಕಾಗಿರಲಿಲ್ಲ.",
                "emotion": "Furious & Dominant",
                "motion": "Pan Right",
                "action_motion": "Slow luxury pan across a tailored black suit and gold watch in dramatic lighting",
                "suggested_fx": "Cinematic Vignette",
                "suggested_sfx": "💥 Deep Bass Boom (Built-in Free)",
                "visual": "Close-up of a man in a bespoke black suit adjusting a luxury watch inside a rainy evening car",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Don Julian (Deep Boss)",
                "narration": "Work in silence. Let your results make all the noise.",
                "kannada_narration": "ಮೌನವಾಗಿ ಕೆಲಸ ಮಾಡು. ನಿನ್ನ ಯಶಸ್ಸು ಎಲ್ಲರಿಗೂ ಉತ್ತರ ನೀಡಲಿ.",
                "emotion": "Calm Victory",
                "motion": "Zoom Out",
                "action_motion": "Sweeping pull-back from a luxury sports car parked in front of a glowing skyscraper",
                "suggested_fx": "Warm Golden",
                "suggested_sfx": "🚪 Heavy Door / Footsteps",
                "visual": "Sleek black luxury car parked outside a grand illuminated marble entrance at night, rain reflections on pavement",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
        ],
    },
    "🌌 Ancient Mystery: The Lost Library": {
        "niche": "Mythology & Ancient Wisdom",
        "hook": "THE SECRET HISTORY HIDDEN FOR 2000 YEARS",
        "highlights": "SECRET, 2000 YEARS",
        "style": "Epic 3D Unreal Engine 5 Mythological",
        "bgm": "✨ Emotional Warm Ambient (Free Built-in)",
        "transition": "Crossfade (Smooth Dissolve)",
        "scenes": [
            {
                "speaker": "Storyteller (Warm)",
                "narration": "Deep beneath the desert sands lies a vault no modern map has ever recorded.",
                "kannada_narration": "ಮರುಭೂಮಿಯ ಮರಳಿನ ಆಳದಲ್ಲಿ ಯಾವ ನಕ್ಷೆಯಲ್ಲೂ ಇಲ್ಲದ ರಹಸ್ಯ ನಿಧಿಯಿದೆ.",
                "emotion": "Mysterious & Awe",
                "motion": "Zoom In",
                "action_motion": "Slow sweeping push-in toward massive ancient carved stone temple doors glowing with golden dust",
                "suggested_fx": "Warm Golden",
                "suggested_sfx": "💨 Wind / Whoosh",
                "visual": "Massive ancient carved stone temple entrance half-buried in golden desert sand, sunbeams piercing through dust",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Storyteller (Warm)",
                "narration": "Inside, thousands of golden scrolls held forgotten truths about time, stars, and human destiny.",
                "kannada_narration": "ಒಳಗೆ ಸಾವಿರಾರು ಚಿನ್ನದ ಗ್ರಂಥಗಳು ಕಾಲ ಮತ್ತು ನಕ್ಷತ್ರಗಳ ರಹಸ್ಯವನ್ನು ಹಿಡಿದಿಟ್ಟಿದ್ದವು.",
                "emotion": "Wonder",
                "motion": "Pan Right",
                "action_motion": "Floating camera glide through a towering ancient library lit by floating lanterns",
                "suggested_fx": "Cinematic Vignette",
                "suggested_sfx": "✨ Magic Shimmer (Built-in Free)",
                "visual": "Towering ancient library hall filled with glowing golden scrolls, floating dust motes, dramatic volumetric sunbeams",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
            {
                "speaker": "Storyteller (Warm)",
                "narration": "The greatest wisdom was never lost—it was simply waiting for someone brave enough to look.",
                "kannada_narration": "ಮಹಾನ್ ಜ್ಞಾನ ಎಂದಿಗೂ ನಾಶವಾಗಲಿಲ್ಲ—ಅದು ಹುಡುಕುವ ಧೈರ್ಯವಂತರಿಗಾಗಿ ಕಾಯುತ್ತಿತ್ತು.",
                "emotion": "Profound",
                "motion": "Zoom Out",
                "action_motion": "Majestic pull-back revealing a starry cosmic sky above the ancient ruins",
                "suggested_fx": "None",
                "suggested_sfx": "⚡ Thunder Strike",
                "visual": "Ancient stone observatory open to a breathtaking Milky Way night sky, glowing runes on marble floor",
                "trim_start": 0.0,
                "trim_end": 0.0,
            },
        ],
    },
}

DEFAULT_CAST = [
    {
        "name": "Narrator (Deep Voice)",
        "appearance": "Faceless cinematic storyteller aesthetic, moody dramatic lighting, sharp visual focus",
        "voice": "English (Male - Deep Boss / Storyteller)",
        "ref_photo": "",
    },
    {
        "name": "Narrator (Energetic)",
        "appearance": "Vibrant modern creator aesthetic, crisp studio lighting, high energy framing",
        "voice": "English (Male - Young / Energetic)",
        "ref_photo": "",
    },
    {
        "name": "Storyteller (Warm)",
        "appearance": "Warm expressive cinematic atmosphere, golden hour lighting, rich textures",
        "voice": "English (Female - Warm / Lead)",
        "ref_photo": "",
    },
    {
        "name": "Don Julian (Deep Boss)",
        "appearance": "Handsome 30-year-old man with slicked-back dark hair, tailored black suit, moody luxury study",
        "voice": "English (Male - Deep Boss / Storyteller)",
        "ref_photo": "",
    },
]

DEFAULT_SCENES = list(VIRAL_REEL_TEMPLATES["🔥 Dark Psychology: The 3-Second Silence Rule"]["scenes"])


def _get_secret(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name])
    except Exception:
        pass
    return os.environ.get(key_name, "")


def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            new_loop = asyncio.new_event_loop()
            try:
                return new_loop.run_until_complete(coro)
            finally:
                new_loop.close()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


def compile_scene_prompt(scene: dict, style_desc: str, character_bible: str = "", place_bible: str = "", style_lock: str = "") -> str:
    if isinstance(scene, dict) and (scene.get("compiled_prompt") or "").strip():
        return " ".join(str(scene["compiled_prompt"]).split())[:1400]
    sc_vis = (scene.get("visual") or scene.get("visual_prompt") or "").strip() if isinstance(scene, dict) else ""
    char_txt = (character_bible or (scene.get("character_desc") if isinstance(scene, dict) else "") or "").strip()
    place_txt = (place_bible or (scene.get("place_desc") if isinstance(scene, dict) else "") or "").strip()
    lock_txt = (style_lock or "").strip()
    parts = [
        style_desc.strip() if style_desc else "",
        f"Character: {char_txt}" if char_txt else "",
        f"Setting: {place_txt}" if place_txt else "",
        sc_vis,
        lock_txt,
    ]
    return " | ".join(p for p in parts if p)[:1400]


# --- MOVIEPY V1/V2 COMPATIBILITY HELPERS ---
def apply_duration(clip, duration):
    return clip.with_duration(duration) if hasattr(clip, "with_duration") else clip.set_duration(duration)


def apply_audio(clip, audio):
    return clip.with_audio(audio) if hasattr(clip, "with_audio") else clip.set_audio(audio)


def subclip_safe(clip, start_t, end_t):
    if hasattr(clip, "subclipped"):
        return clip.subclipped(start_t, end_t)
    return clip.subclip(start_t, end_t)


def scale_audio_volume(clip, factor):
    if hasattr(clip, "with_volume_scaled"):
        return clip.with_volume_scaled(factor)
    if hasattr(clip, "volumex"):
        return clip.volumex(factor)
    return clip


def loop_clip_safe(clip, target_duration):
    dur = float(clip.duration or 1.0)
    if dur >= target_duration:
        return subclip_safe(clip, 0, target_duration)
    reps = max(1, int(math.ceil(target_duration / max(0.2, dur))))
    return subclip_safe(concatenate_videoclips([clip] * reps, method="compose"), 0, target_duration)


# --- FREE BUILT-IN PROCEDURAL BGM & SFX SYNTHESIZER ---
def _write_wav_mono(path: str, samples: np.ndarray, sr: int = 22050):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_procedural_bgm(preset_key: str, duration: float = 16.0, out_dir: str = "generated_audio") -> str:
    kind = preset_key.replace("builtin:", "")
    out_path = os.path.join(out_dir, f"bgm_{kind}_{int(duration)}s.wav")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 1024:
        return out_path

    sr = 22050
    t = np.linspace(0.0, duration, int(sr * duration), endpoint=False, dtype=np.float32)

    if kind == "dark_tension":
        drone = 0.35 * np.sin(2 * np.pi * 55.0 * t) + 0.22 * np.sin(2 * np.pi * 82.41 * t)
        pulse = 0.28 * np.sin(2 * np.pi * 110.0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.5 * t))
        sig = (drone + pulse) * 0.65
    elif kind == "lofi_chill":
        chords = [220.0, 261.63, 329.63, 196.0]
        sig = np.zeros_like(t)
        seg = duration / 4.0
        for idx, f0 in enumerate(chords):
            mask = ((t >= idx * seg) & (t < (idx + 1) * seg)).astype(np.float32)
            env = np.sin(np.pi * np.clip((t - idx * seg) / seg, 0.0, 1.0))
            sig += mask * env * (0.28 * np.sin(2 * np.pi * f0 * t) + 0.16 * np.sin(2 * np.pi * f0 * 1.5 * t))
        beat = 0.14 * np.exp(-((t % 0.75) * 18.0)) * np.sin(2 * np.pi * 75.0 * t)
        sig = sig + beat
    elif kind == "viral_pulse":
        beat_env = np.exp(-((t % 0.5) * 14.0))
        kick = 0.38 * beat_env * np.sin(2 * np.pi * (95.0 - 45.0 * (t % 0.5)) * t)
        arp_notes = [261.63, 329.63, 392.0, 523.25]
        step_idx = ((t * 4.0).astype(np.int32)) % len(arp_notes)
        arp_freq = np.array([arp_notes[i] for i in step_idx], dtype=np.float32)
        arp = 0.18 * np.exp(-((t % 0.25) * 10.0)) * np.sin(2 * np.pi * arp_freq * t)
        sig = kick + arp
    elif kind == "epic_riser":
        sub = 0.32 * np.sin(2 * np.pi * 65.41 * t)
        fifth = 0.22 * np.sin(2 * np.pi * 98.0 * t)
        swell = 0.4 + 0.6 * (0.5 - 0.5 * np.cos(2 * np.pi * t / max(1.0, duration)))
        drum = 0.25 * np.exp(-((t % 1.0) * 10.0)) * np.sin(2 * np.pi * 60.0 * t)
        sig = (sub + fifth) * swell + drum
    else:
        sig = (
            0.25 * np.sin(2 * np.pi * 174.61 * t)
            + 0.20 * np.sin(2 * np.pi * 220.0 * t)
            + 0.15 * np.sin(2 * np.pi * 261.63 * t)
        ) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.2 * t))

    fade_n = min(int(sr * 0.6), len(sig) // 4)
    if fade_n > 0:
        sig[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        sig[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)

    _write_wav_mono(out_path, sig, sr=sr)
    return out_path


def generate_procedural_sfx(sfx_key: str, out_dir: str = "generated_audio") -> str:
    kind = sfx_key.replace("builtin:", "")
    out_path = os.path.join(out_dir, f"sfx_{kind}.wav")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 512:
        return out_path

    sr = 22050
    if kind == "boom":
        dur = 1.4
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = 0.8 * np.exp(-t * 3.5) * np.sin(2 * np.pi * (90.0 * np.exp(-t * 1.8) + 32.0) * t)
    elif kind == "shimmer":
        dur = 1.5
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * t / dur)
        sig = env * (0.25 * np.sin(2 * np.pi * 880 * t) + 0.22 * np.sin(2 * np.pi * 1318.5 * t) + 0.18 * np.sin(2 * np.pi * 1760 * t))
    elif kind == "heartbeat":
        dur = 2.0
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        b1 = np.exp(-((t - 0.15) ** 2) / 0.002)
        b2 = 0.7 * np.exp(-((t - 0.42) ** 2) / 0.002)
        b3 = np.exp(-((t - 1.15) ** 2) / 0.002)
        b4 = 0.7 * np.exp(-((t - 1.42) ** 2) / 0.002)
        sig = 0.75 * (b1 + b2 + b3 + b4) * np.sin(2 * np.pi * 55.0 * t)
    elif kind == "pop":
        dur = 0.35
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = 0.65 * np.exp(-t * 18.0) * np.sin(2 * np.pi * (520.0 + 600.0 * t) * t)
    else:
        dur = 0.9
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        rng = np.random.default_rng(42)
        noise = rng.normal(0, 1, len(t)).astype(np.float32)
        env = np.sin(np.pi * t / dur) ** 2
        sig = 0.45 * env * noise

    _write_wav_mono(out_path, sig, sr=sr)
    return out_path


def resolve_sfx_path(sfx_name: str, idx: int = 0) -> str:
    val = FREE_SFX_LIBRARY.get(sfx_name, "")
    if not val:
        return ""
    if val.startswith("builtin:"):
        return generate_procedural_sfx(val)
    return download_media_or_youtube(val, media_kind="audio", prefix=f"sfx_{idx}")


def resolve_bgm_path(bgm_preset_name: str, custom_path: str = "", total_dur: float = 16.0) -> str:
    if custom_path and os.path.exists(custom_path):
        return custom_path
    val = FREE_BGM_PRESETS.get(bgm_preset_name, "")
    if val.startswith("builtin:"):
        return generate_procedural_bgm(val, duration=max(12.0, total_dur + 2.0))
    return ""


def build_ducked_bgm_clip(bgm_raw, total_dur, dialogue_intervals, base_vol, duck_vol):
    bgm_looped = loop_clip_safe(bgm_raw, total_dur)
    fade_pad = 0.25

    def duck_factor(t_val):
        factor = float(base_vol)
        for s_t, e_t in dialogue_intervals:
            if (s_t - fade_pad) <= t_val <= (e_t + fade_pad):
                if t_val < s_t:
                    alpha = max(0.0, min(1.0, (t_val - (s_t - fade_pad)) / fade_pad))
                    factor = min(factor, base_vol + (duck_vol - base_vol) * alpha)
                elif t_val > e_t:
                    alpha = max(0.0, min(1.0, (t_val - e_t) / fade_pad))
                    factor = min(factor, duck_vol + (base_vol - duck_vol) * alpha)
                else:
                    factor = min(factor, float(duck_vol))
        return factor

    def duck_fn(gf, t):
        arr = gf(t)
        if np.ndim(t) == 0:
            return arr * duck_factor(float(t))
        factors = np.array([duck_factor(float(tv)) for tv in t], dtype=np.float32)
        if arr.ndim == 2:
            return arr * factors[:, None]
        return arr * factors

    if hasattr(bgm_looped, "transform"):
        return bgm_looped.transform(duck_fn)
    return bgm_looped.fl(duck_fn)


# --- IMAGE PROCESSING & PHOTO ENHANCER ---
def ensure_exact_size(pil_img, target_w, target_h, bg_mode="Crop Fill"):
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    src = pil_img.convert("RGB")
    sw, sh = src.size
    if sw == target_w and sh == target_h:
        return src

    if bg_mode == "Blur Canvas":
        bg_scale = max(target_w / sw, target_h / sh)
        bg = src.resize((int(round(sw * bg_scale)), int(round(sh * bg_scale))), resampling)
        bx, by = (bg.width - target_w) // 2, (bg.height - target_h) // 2
        bg = bg.crop((bx, by, bx + target_w, by + target_h)).filter(ImageFilter.GaussianBlur(radius=22))
        fg_scale = min(target_w / sw, target_h / sh)
        fg = src.resize((max(1, int(round(sw * fg_scale))), max(1, int(round(sh * fg_scale)))), resampling)
        bg.paste(fg, ((target_w - fg.width) // 2, (target_h - fg.height) // 2))
        return bg

    scale = max(target_w / sw, target_h / sh)
    nw, nh = max(target_w, int(round(sw * scale))), max(target_h, int(round(sh * scale)))
    resized = src.resize((nw, nh), resampling)
    left, top = (nw - target_w) // 2, (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def _shift_channel_clamped(channel: Image.Image, offset_x: int) -> Image.Image:
    arr = np.asarray(channel)
    out = np.empty_like(arr)
    w = arr.shape[1]
    if offset_x > 0:
        shift = min(offset_x, w)
        out[:, shift:] = arr[:, : w - shift]
        out[:, :shift] = arr[:, :1]
    elif offset_x < 0:
        shift = min(-offset_x, w)
        out[:, : w - shift] = arr[:, shift:]
        out[:, w - shift :] = arr[:, -1:]
    else:
        return channel
    return Image.fromarray(out)


def apply_pil_effects(pil_img, brightness=1.0, contrast=1.0, saturation=1.0, blur_radius=0.0, video_fx="None", sharpness=1.0):
    out = pil_img.convert("RGB")
    if abs(brightness - 1.0) > 0.01:
        out = ImageEnhance.Brightness(out).enhance(brightness)
    if abs(contrast - 1.0) > 0.01:
        out = ImageEnhance.Contrast(out).enhance(contrast)
    if abs(saturation - 1.0) > 0.01:
        out = ImageEnhance.Color(out).enhance(saturation)
    if abs(sharpness - 1.0) > 0.01:
        out = ImageEnhance.Sharpness(out).enhance(sharpness)
    if blur_radius > 0.1:
        out = out.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    if video_fx == "Vintage Sepia":
        arr = np.asarray(out, dtype=np.float32)
        r = arr[..., 0] * 0.393 + arr[..., 1] * 0.769 + arr[..., 2] * 0.189
        g = arr[..., 0] * 0.349 + arr[..., 1] * 0.686 + arr[..., 2] * 0.168
        b = arr[..., 0] * 0.272 + arr[..., 1] * 0.534 + arr[..., 2] * 0.131
        out = Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8))
    elif video_fx == "Warm Golden":
        arr = np.asarray(out, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 1.10, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 1.04, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 0.88, 0, 255)
        out = Image.fromarray(arr.astype(np.uint8))
    elif video_fx == "Cool Noir":
        out = ImageEnhance.Color(out).enhance(0.45)
        arr = np.asarray(out, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 0.90, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 1.14, 0, 255)
        out = Image.fromarray(arr.astype(np.uint8))
    elif video_fx == "Vibrant Pop":
        out = ImageEnhance.Color(out).enhance(1.35)
        out = ImageEnhance.Contrast(out).enhance(1.15)
    elif video_fx == "Film Grain":
        arr = np.asarray(out, dtype=np.float32)
        rng = np.random.default_rng(int(arr[0, 0, 0]) + 7)
        noise = rng.normal(0.0, 9.5, size=arr.shape[:2])[..., None]
        out = Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))
    elif video_fx == "Neon Cyber":
        out = ImageEnhance.Contrast(out).enhance(1.22)
        arr = np.asarray(out, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 1.08, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 0.94, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 1.24, 0, 255)
        out = Image.fromarray(arr.astype(np.uint8))
    elif video_fx == "Cinematic Vignette":
        arr = np.asarray(out, dtype=np.float32)
        h, w = arr.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt(((xx - w / 2.0) / (w / 2.0)) ** 2 + ((yy - h / 2.0) / (h / 2.0)) ** 2)
        vig = np.clip(1.0 - 0.50 * (dist ** 1.7), 0.35, 1.0)[..., None]
        out = Image.fromarray(np.clip(arr * vig, 0, 255).astype(np.uint8))
    elif video_fx == "Glitch RGB":
        r, g, b = out.split()
        r = _shift_channel_clamped(r, 8)
        b = ImageEnhance.Contrast(b).enhance(1.20)
        out = Image.merge("RGB", (r, g, b))
    return out


# --- SOCIAL MEDIA SEARCH & DOWNLOADER (FREE YT-DLP) ---
def search_social_media_ytdlp(query: str, max_results: int = 8) -> list:
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    import yt_dlp

    ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    results = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{clean_q}", download=False)
        for entry in (info or {}).get("entries") or []:
            vid_id = entry.get("id") or ""
            url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
            if not url.startswith("http") and vid_id:
                url = f"https://www.youtube.com/watch?v={vid_id}"
            results.append({
                "title": entry.get("title") or "Untitled Video",
                "url": url,
                "duration": entry.get("duration") or 0,
                "uploader": entry.get("uploader") or entry.get("channel") or "Creator",
                "thumbnail": entry.get("thumbnail") or (f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg" if vid_id else ""),
            })
    return results


def download_media_or_youtube(raw_url, media_kind="video", prefix="media"):
    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise ValueError("Empty URL provided.")
    os.makedirs("uploaded_studio_media", exist_ok=True)
    social_domains = ("youtube.com", "youtu.be", "instagram.com", "tiktok.com", "facebook.com", "fb.watch", "reddit.com", "x.com", "twitter.com")
    is_social = any(d in cleaned.lower() for d in social_domains)

    if is_social:
        import yt_dlp

        out_tmpl = os.path.join("uploaded_studio_media", f"{prefix}_social_{int(time.time())}.%(ext)s")
        if media_kind == "video":
            attempts = [
                {
                    "format": "bv*[ext=mp4][height<=1080]+ba[ext=m4a]/bv*[height<=1080]+ba/b[ext=mp4]/b",
                    "merge_output_format": "mp4",
                },
                {
                    "format": "bestvideo+bestaudio/best",
                    "merge_output_format": "mp4",
                    "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
                },
                {
                    "format": "best",
                    "extractor_args": {"youtube": {"player_client": ["ios", "android"]}},
                },
            ]
        else:
            attempts = [
                {"format": "bestaudio[ext=m4a]/bestaudio/best"},
                {"format": "bestaudio/best", "extractor_args": {"youtube": {"player_client": ["android", "web"]}}},
            ]

        last_err = None
        for extra_opts in attempts:
            ydl_opts = {
                "outtmpl": out_tmpl,
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "nocheckcertificate": True,
                **extra_opts,
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(cleaned, download=True)
                    downloaded_path = ydl.prepare_filename(info)
                    if not os.path.exists(downloaded_path):
                        base_p = os.path.splitext(downloaded_path)[0]
                        for ext in (".mp4", ".webm", ".mkv", ".m4a", ".mp3"):
                            if os.path.exists(base_p + ext):
                                downloaded_path = base_p + ext
                                break
                    if os.path.exists(downloaded_path) and os.path.getsize(downloaded_path) > 4096:
                        return downloaded_path
            except Exception as exc:
                last_err = exc
                continue
        raise RuntimeError(f"Social media download failed: {last_err}")

    resp = requests.get(cleaned, headers={"User-Agent": "Mozilla/5.0"}, stream=True, timeout=60)
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status_code} fetching {cleaned}")
    ct = (resp.headers.get("Content-Type") or "").lower()
    if "text/html" in ct:
        raise RuntimeError("URL points to a webpage (HTML), not a direct MP4/MP3 file.")
    ext = ".mp4" if media_kind == "video" else ".mp3"
    out_path = os.path.join("uploaded_studio_media", f"{prefix}_{int(time.time() * 1000)}{ext}")
    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=131072):
            if chunk:
                f.write(chunk)
    return out_path


# --- PROCEDURAL FALLBACK GRAPHIC ---
def build_procedural_cinema_card(prompt_text: str, target_w: int, target_h: int, seed: int = 42) -> Image.Image:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    nx = xx / max(1.0, float(target_w))
    ny = yy / max(1.0, float(target_h))
    c1 = rng.integers(15, 55, size=3)
    c2 = rng.integers(80, 195, size=3)
    grad = (0.65 * ny + 0.35 * nx)[..., None]
    base = np.clip(c1 * (1.0 - grad) + c2 * grad, 0, 255).astype(np.uint8)
    img = Image.fromarray(base).convert("RGBA")
    overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for _ in range(12):
        cx = int(rng.integers(0, target_w))
        cy = int(rng.integers(0, target_h))
        rad = int(rng.integers(min(target_w, target_h) // 10, min(target_w, target_h) // 3))
        col = (int(rng.integers(140, 255)), int(rng.integers(90, 220)), int(rng.integers(120, 255)), 48)
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=18))
    return Image.alpha_composite(img, overlay).convert("RGB")


# --- MULTI-ENGINE AI CHARACTER & SCENE KEYFRAME GENERATOR ---
def generate_ai_keyframe(
    engine_choice,
    cf_account_id,
    cf_api_token,
    hf_token,
    gemini_key,
    prompt_text,
    target_w,
    target_h,
    ref_photo_path=None,
    seed=42,
):
    errors = []
    clean_p = " ".join((prompt_text or "").split())[:1500]

    def run_gemini():
        if not gemini_key or not gemini_key.strip():
            raise RuntimeError("Gemini API key missing")
        client = genai.Client(api_key=gemini_key.strip())
        last_e = RuntimeError("Gemini image generation failed")
        for model_id in ["gemini-2.5-flash-image"]:
            try:
                contents = [clean_p]
                if ref_photo_path and os.path.exists(ref_photo_path):
                    with Image.open(ref_photo_path) as ref_im:
                        contents = [
                            ref_im.convert("RGB"),
                            f"Preserve the exact facial features, hair, and clothing of the character in this reference photo. {clean_p}",
                        ]
                resp = client.models.generate_content(
                    model=model_id,
                    contents=contents,
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                )
                for cand in getattr(resp, "candidates", None) or []:
                    for part in getattr(getattr(cand, "content", None), "parts", None) or []:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            return ensure_exact_size(Image.open(BytesIO(inline.data)), target_w, target_h), f"Gemini {model_id}"
            except Exception as e:
                last_e = e
        raise RuntimeError(str(last_e))

    def run_hf():
        if not hf_token or not hf_token.strip():
            raise RuntimeError("Hugging Face token missing")
        client = InferenceClient(token=hf_token.strip())
        w_hf = max(512, min(1024, (target_w // 8) * 8))
        h_hf = max(512, min(1024, (target_h // 8) * 8))
        last_e = "HF error"
        for model_id in ["black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-xl-base-1.0"]:
            try:
                img = client.text_to_image(prompt=clean_p, model=model_id, width=w_hf, height=h_hf)
                return ensure_exact_size(img, target_w, target_h), f"HF {model_id}"
            except Exception as e:
                last_e = e
        raise RuntimeError(str(last_e))

    def run_cf():
        if not (cf_account_id and cf_account_id.strip() and cf_api_token and cf_api_token.strip()):
            raise RuntimeError("Cloudflare credentials missing")
        url = f"https://api.cloudflare.com/client/v4/accounts/{cf_account_id.strip()}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        headers = {"Authorization": f"Bearer {cf_api_token.strip()}", "Content-Type": "application/json"}
        resp = requests.post(url, headers=headers, json={"prompt": clean_p}, timeout=90)
        if not resp.ok:
            raise RuntimeError(f"CF HTTP {resp.status_code}")
        if "image/" in resp.headers.get("Content-Type", ""):
            return ensure_exact_size(Image.open(BytesIO(resp.content)), target_w, target_h), "Cloudflare FLUX.1"
        b64 = resp.json().get("result", {}).get("image")
        if b64:
            return ensure_exact_size(Image.open(BytesIO(base64.b64decode(b64))), target_w, target_h), "Cloudflare FLUX.1"
        raise RuntimeError("Cloudflare returned no image")

    def run_pollinations():
        w_p = max(512, min(1024, (target_w // 8) * 8))
        h_p = max(512, min(1024, (target_h // 8) * 8))
        enc = urllib.parse.quote(clean_p[:350], safe="")
        last_status = "unknown"
        for m_name in ("flux", "turbo"):
            url = f"https://image.pollinations.ai/prompt/{enc}?width={w_p}&height={h_p}&seed={seed}&model={m_name}&nologo=true"
            try:
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
                last_status = str(r.status_code)
                if r.ok and "image/" in r.headers.get("Content-Type", ""):
                    return ensure_exact_size(Image.open(BytesIO(r.content)), target_w, target_h), f"Pollinations {m_name} (Free)"
            except Exception as exc:
                last_status = str(exc)
            time.sleep(1.0)
        raise RuntimeError(f"Pollinations failed ({last_status})")

    def run_hf_space_flux():
        from gradio_client import Client

        w_p = max(512, min(1024, (target_w // 8) * 8))
        h_p = max(512, min(1024, (target_h // 8) * 8))
        client = Client("black-forest-labs/FLUX.1-schnell", hf_token=(hf_token.strip() if hf_token else None))
        res = client.predict(
            prompt=clean_p,
            seed=int(seed),
            randomize_seed=False,
            width=w_p,
            height=h_p,
            num_inference_steps=4,
            api_name="/infer",
        )
        img_out = res[0] if isinstance(res, (list, tuple)) else res
        if isinstance(img_out, dict):
            img_out = img_out.get("path") or img_out.get("url")
        if img_out and os.path.exists(str(img_out)):
            return ensure_exact_size(Image.open(str(img_out)), target_w, target_h), "HF Free Space (FLUX.1-schnell)"
        raise RuntimeError("HF Space returned no image path")

    order = [
        ("Pollinations", run_pollinations),
        ("HF Space FLUX", run_hf_space_flux),
        ("Gemini", run_gemini),
        ("Hugging Face", run_hf),
        ("Cloudflare", run_cf),
    ]
    if "Gemini" in engine_choice:
        order = [("Gemini", run_gemini), ("Pollinations", run_pollinations), ("HF Space FLUX", run_hf_space_flux), ("Hugging Face", run_hf), ("Cloudflare", run_cf)]
    elif "Hugging Face" in engine_choice:
        order = [("Hugging Face", run_hf), ("HF Space FLUX", run_hf_space_flux), ("Pollinations", run_pollinations), ("Gemini", run_gemini), ("Cloudflare", run_cf)]
    elif "Cloudflare" in engine_choice:
        order = [("Cloudflare", run_cf), ("Pollinations", run_pollinations), ("HF Space FLUX", run_hf_space_flux), ("Gemini", run_gemini), ("Hugging Face", run_hf)]

    for name, fn in order:
        try:
            img, src = fn()
            return img, src, errors
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    if ref_photo_path and os.path.exists(ref_photo_path):
        with Image.open(ref_photo_path) as im:
            return ensure_exact_size(im, target_w, target_h), "Uploaded Reference", errors

    return build_procedural_cinema_card(clean_p, target_w, target_h, seed=seed), "Procedural Cinema Graphic (Offline Fallback)", errors


# --- TRUE AI VIDEO GENERATION ---
def generate_true_ai_video_clip(
    video_engine,
    hf_token,
    gemini_key,
    fal_key,
    prompt_text,
    action_motion,
    keyframe_path,
    out_mp4_path,
    target_w,
    target_h,
):
    errors = []
    full_motion_prompt = f"{prompt_text}. Action & camera movement: {action_motion}. Smooth 24fps cinema film."[:1000]

    if gemini_key and gemini_key.strip() and ("Veo" in video_engine or "Auto" in video_engine):
        try:
            client = genai.Client(api_key=gemini_key.strip())
            aspect = "9:16" if target_h > target_w else "16:9"
            op = client.models.generate_videos(
                model="veo-2.0-generate-001",
                prompt=full_motion_prompt,
                config=types.GenerateVideosConfig(aspect_ratio=aspect, person_generation="allow_adult"),
            )
            waited = 0
            while not op.done and waited < 180:
                time.sleep(6)
                waited += 6
                op = client.operations.get(op)
            if op.done and getattr(op.response, "generated_videos", None):
                gen_vid = op.response.generated_videos[0]
                client.files.download(file=gen_vid.video)
                gen_vid.video.save(out_mp4_path)
                if os.path.exists(out_mp4_path) and os.path.getsize(out_mp4_path) > 5000:
                    return out_mp4_path, "Google Veo 2.0", errors
        except Exception as exc:
            errors.append(f"Google Veo: {exc}")

    if hf_token and hf_token.strip() and ("Hugging Face" in video_engine or "Auto" in video_engine):
        client = InferenceClient(token=hf_token.strip())
        if keyframe_path and os.path.exists(keyframe_path) and hasattr(client, "image_to_video"):
            with open(keyframe_path, "rb") as f:
                img_bytes = f.read()
            for i2v_model in ["Wan-AI/Wan2.1-I2V-14B-480P", "Lightricks/LTX-Video"]:
                try:
                    vid_bytes = client.image_to_video(image=img_bytes, prompt=full_motion_prompt, model=i2v_model)
                    if vid_bytes and len(vid_bytes) > 5000:
                        with open(out_mp4_path, "wb") as out_f:
                            out_f.write(vid_bytes)
                        return out_mp4_path, f"HF I2V ({i2v_model})", errors
                except Exception as exc:
                    errors.append(f"HF I2V {i2v_model}: {exc}")

    if fal_key and fal_key.strip() and ("fal.ai" in video_engine or "Auto" in video_engine):
        try:
            headers = {"Authorization": f"Key {fal_key.strip()}", "Content-Type": "application/json"}
            payload = {"prompt": full_motion_prompt}
            if keyframe_path and os.path.exists(keyframe_path):
                with open(keyframe_path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                payload["image_url"] = f"data:image/png;base64,{b64}"
                endpoint = "https://fal.run/fal-ai/wan-i2v"
            else:
                endpoint = "https://fal.run/fal-ai/wan-t2v"
            r = requests.post(endpoint, headers=headers, json=payload, timeout=180)
            if r.ok:
                vid_url = r.json().get("video", {}).get("url")
                if vid_url:
                    vr = requests.get(vid_url, timeout=90)
                    with open(out_mp4_path, "wb") as f:
                        f.write(vr.content)
                    return out_mp4_path, "fal.ai Wan Video", errors
            else:
                errors.append(f"fal.ai HTTP {r.status_code}")
        except Exception as exc:
            errors.append(f"fal.ai: {exc}")

    return None, None, errors


# --- SMOOTH 2.5D DEPTH PARALLAX + CINEMA MOTION ENGINE ---
def build_25d_parallax_clip(
    img_path,
    out_path,
    target_w,
    target_h,
    duration=4.0,
    motion_mode="Zoom In",
    scene_idx=0,
    brightness=1.0,
    contrast=1.06,
    saturation=1.08,
    blur_radius=0.0,
    video_fx="None",
    bg_mode="Crop Fill",
    motion_strength="Strong & Smooth (Recommended)",
    bake_effects=True,
):
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    bilinear = getattr(Image, "Resampling", Image).BILINEAR
    safe_dur = max(1.5, float(duration))
    modes = ["Zoom In", "Pan Right", "Zoom Out", "Pan Left"]
    active_mode = modes[scene_idx % len(modes)] if motion_mode == "Auto Alternate" else motion_mode

    if "Subtle" in motion_strength:
        zoom_span, pan_px, roll_deg, light_amp = 0.14, 24.0, 0.7, 0.05
    elif "Dramatic Sweeping" in motion_strength:
        zoom_span, pan_px, roll_deg, light_amp = 0.28, 56.0, 1.8, 0.11
    else:
        zoom_span, pan_px, roll_deg, light_amp = 0.22, 42.0, 1.25, 0.08

    with Image.open(img_path) as im:
        base_rgb = ensure_exact_size(im.convert("RGB"), target_w, target_h, bg_mode=bg_mode)
    if bake_effects:
        base_rgb = apply_pil_effects(base_rgb, brightness, contrast, saturation, blur_radius, video_fx)

    overscan = 1.32
    cw, ch = int(round(target_w * overscan)), int(round(target_h * overscan))
    layered_canvas = base_rgb.resize((cw, ch), resampling)

    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    nx = (xx - target_w * 0.5) / max(1.0, target_w * 0.5)
    ny = (yy - target_h * 0.42) / max(1.0, target_h * 0.45)
    radial = np.clip(1.0 - 0.35 * np.sqrt(nx * nx + ny * ny), 0.55, 1.0)[..., None]

    def make_frame(t):
        u = max(0.0, min(1.0, float(t) / safe_dur))
        smooth_u = u * u * u * (u * (u * 6.0 - 15.0) + 10.0)
        wave_u = 0.5 - 0.5 * math.cos(u * math.pi * 2.0)

        if video_fx == "Zoom Punch":
            scale = 1.06 + (zoom_span * 0.75) * math.sin(u * math.pi)
        elif active_mode == "Zoom In":
            scale = 1.04 + zoom_span * smooth_u
        elif active_mode == "Zoom Out":
            scale = (1.06 + zoom_span) - zoom_span * smooth_u
        else:
            scale = 1.12 + (zoom_span * 0.35) * wave_u

        win_w = max(2, int(round(target_w / scale)))
        win_h = max(2, int(round(target_h / scale)))
        drift_x = math.sin(u * math.pi * 2.0) * (pan_px * 0.45)
        drift_y = math.cos(u * math.pi * 2.0) * (pan_px * 0.32)

        if active_mode == "Pan Right":
            x_prog = (smooth_u - 0.5) * 2.0 * pan_px + drift_x
            y_prog = drift_y
        elif active_mode == "Pan Left":
            x_prog = (0.5 - smooth_u) * 2.0 * pan_px + drift_x
            y_prog = drift_y
        else:
            x_prog = drift_x
            y_prog = (smooth_u - 0.5) * 1.4 * pan_px + drift_y

        if video_fx == "Shake":
            x_prog += math.sin(t * 28.0) * 6.0
            y_prog += math.cos(t * 32.0) * 4.5

        center_x = (cw - win_w) * 0.5 + x_prog
        center_y = (ch - win_h) * 0.5 + y_prog
        x0 = max(0, min(cw - win_w, int(round(center_x))))
        y0 = max(0, min(ch - win_h, int(round(center_y))))

        crop_im = layered_canvas.crop((x0, y0, x0 + win_w, y0 + win_h)).resize((target_w, target_h), resampling)
        roll_angle = roll_deg * math.sin(u * math.pi * 2.0) * (1.0 if scene_idx % 2 == 0 else -1.0)
        if abs(roll_angle) > 0.05:
            crop_im = crop_im.rotate(roll_angle, resample=bilinear, expand=False)

        arr = np.asarray(crop_im, dtype=np.float32)
        light_mod = 1.0 + light_amp * math.sin(u * math.pi) * (radial[..., 0] - 0.72)
        return np.clip(arr * light_mod[..., None], 0, 255).astype(np.uint8)

    clip = apply_duration(DynamicVideoClip(make_frame, duration=safe_dur), safe_dur)
    try:
        clip.write_videofile(
            out_path,
            fps=ANIMATION_FPS,
            codec="libx264",
            audio=False,
            ffmpeg_params=["-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p"],
            logger=None,
        )
        return out_path
    finally:
        try:
            clip.close()
        except Exception:
            pass


# --- VIDEO TRANSITION ENGINE ---
def concatenate_with_transitions(clips: list, transition_name: str, trans_dur: float = 0.45):
    if not clips:
        raise ValueError("No clips to concatenate.")
    if len(clips) == 1 or "None" in transition_name:
        return concatenate_videoclips(clips, method="compose")

    td = max(0.2, min(0.8, float(trans_dur)))

    def _transform(c, fn):
        return c.transform(fn) if hasattr(c, "transform") else c.fl(fn)

    if "Fade Through Black" in transition_name:
        faded = []
        for idx, c in enumerate(clips):
            dur = float(c.duration or 3.0)
            fade_t = min(td, dur * 0.25)

            def fade_fn(gf, t, d=dur, ft=fade_t, first=(idx == 0), last=(idx == len(clips) - 1)):
                frame = gf(t).astype(np.float32)
                alpha = 1.0
                if not first and t < ft:
                    alpha = min(alpha, max(0.0, t / ft))
                if not last and t > (d - ft):
                    alpha = min(alpha, max(0.0, (d - t) / ft))
                return np.clip(frame * alpha, 0, 255).astype(np.uint8)

            faded.append(_transform(c, fade_fn))
        return concatenate_videoclips(faded, method="compose")

    total_clips = len(clips)
    seg_starts = [0.0]
    for idx in range(total_clips - 1):
        d_prev = float(clips[idx].duration or 3.0)
        overlap = min(td, d_prev * 0.3, float(clips[idx + 1].duration or 3.0) * 0.3)
        seg_starts.append(seg_starts[-1] + d_prev - overlap)

    total_duration = seg_starts[-1] + float(clips[-1].duration or 3.0)
    w, h = clips[0].size

    def make_trans_frame(t):
        active = []
        for idx, c in enumerate(clips):
            st_t = seg_starts[idx]
            en_t = st_t + float(c.duration or 3.0)
            if st_t <= t < en_t or (idx == total_clips - 1 and t >= en_t - 1e-4):
                active.append((idx, c, max(0.0, min(float(c.duration or 3.0) - 1e-3, t - st_t)), st_t, en_t))

        if len(active) == 1:
            return active[0][1].get_frame(active[0][2])

        _, c_a, lt_a, _, en_a = active[0]
        _, c_b, lt_b, st_b, _ = active[1]
        ov = max(0.05, en_a - st_b)
        u = max(0.0, min(1.0, (t - st_b) / ov))
        u_smooth = u * u * (3.0 - 2.0 * u)

        f_a = c_a.get_frame(lt_a)
        f_b = c_b.get_frame(lt_b)

        if "Slide Left" in transition_name:
            shift = int(round(w * u_smooth))
            out = np.zeros_like(f_a)
            if w - shift > 0:
                out[:, : w - shift] = f_a[:, shift:]
            if shift > 0:
                out[:, w - shift :] = f_b[:, :shift]
            return out
        if "Slide Right" in transition_name:
            shift = int(round(w * u_smooth))
            out = np.zeros_like(f_a)
            if w - shift > 0:
                out[:, shift:] = f_a[:, : w - shift]
            if shift > 0:
                out[:, :shift] = f_b[:, w - shift :]
            return out
        if "Wipe Up" in transition_name:
            shift = int(round(h * u_smooth))
            out = np.zeros_like(f_a)
            if h - shift > 0:
                out[: h - shift, :] = f_a[shift:, :]
            if shift > 0:
                out[h - shift :, :] = f_b[:shift, :]
            return out
        if "Zoom" in transition_name:
            scale = 1.0 + 0.18 * u_smooth
            zw, zh = max(2, int(w / scale)), max(2, int(h / scale))
            x0, y0 = (w - zw) // 2, (h - zh) // 2
            zoom_a = np.asarray(
                Image.fromarray(f_a).crop((x0, y0, x0 + zw, y0 + zh)).resize((w, h), Image.BILINEAR),
                dtype=np.float32,
            )
            return np.clip(zoom_a * (1.0 - u_smooth) + f_b.astype(np.float32) * u_smooth, 0, 255).astype(np.uint8)

        return np.clip(f_a.astype(np.float32) * (1.0 - u_smooth) + f_b.astype(np.float32) * u_smooth, 0, 255).astype(np.uint8)

    out_vid = apply_duration(DynamicVideoClip(make_trans_frame, duration=total_duration), total_duration)

    aud_tracks = []
    for idx, c in enumerate(clips):
        if c.audio is not None:
            a = c.audio
            if hasattr(a, "with_start"):
                a = a.with_start(seg_starts[idx])
            elif hasattr(a, "set_start"):
                a = a.set_start(seg_starts[idx])
            aud_tracks.append(a)
    if aud_tracks:
        out_vid = apply_audio(out_vid, CompositeAudioClip(aud_tracks))
    return out_vid


# --- SUBTITLES & OPTIONAL TOP HOOK BANNER ---
@st.cache_resource(show_spinner=False)
def _cached_font(font_size: int, lang: str = "English"):
    if lang == "Kannada":
        tmp_font = "/tmp/NotoSansKannada-Bold.ttf"
        if not os.path.exists(tmp_font):
            try:
                r = requests.get(
                    "https://github.com/google/fonts/raw/main/ofl/notosanskannada/static/NotoSansKannada-Bold.ttf",
                    timeout=15,
                )
                if r.ok and len(r.content) > 40000:
                    os.makedirs("/tmp", exist_ok=True)
                    with open(tmp_font, "wb") as f:
                        f.write(r.content)
            except Exception:
                pass
        if os.path.exists(tmp_font):
            return ImageFont.truetype(tmp_font, int(font_size))
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "arialbd.ttf", "C:\\Windows\\Fonts\\arialbd.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, int(font_size))
    return ImageFont.load_default()


def render_cinema_captions_and_hook(
    frame_pil,
    subtitle_text,
    target_w,
    target_h,
    lang="English",
    position="Bottom",
    scale=0.90,
    hook_enabled=False,
    hook_text="",
    hook_highlights="",
):
    img_rgba = frame_pil.convert("RGBA")
    draw = ImageDraw.Draw(img_rgba)

    if hook_enabled and hook_text.strip():
        hi_set = {w.strip().lower() for w in (hook_highlights or "").split(",") if w.strip()}
        h_font = _cached_font(max(22, int(target_w * 0.042)), lang="English")
        y_cur = max(28, int(target_h * 0.05))
        for raw_line in textwrap.wrap(hook_text.strip(), width=26)[:2]:
            words = raw_line.split()
            sp_w = draw.textbbox((0, 0), " ", font=h_font)[2] - draw.textbbox((0, 0), " ", font=h_font)[0]
            widths = [draw.textbbox((0, 0), w, font=h_font)[2] - draw.textbbox((0, 0), w, font=h_font)[0] for w in words]
            tot_w = sum(widths) + max(0, len(words) - 1) * sp_w
            x_cur = max(16, (target_w - tot_w) // 2)
            for w, ww in zip(words, widths):
                clean_w = w.strip(".,!?:;\"'()").lower()
                fill_c = (255, 222, 89, 255) if clean_w in hi_set else (255, 255, 255, 255)
                draw.text((x_cur + 2, y_cur + 2), w, font=h_font, fill=(0, 0, 0, 240))
                draw.text((x_cur, y_cur), w, font=h_font, fill=fill_c)
                x_cur += ww + sp_w
            y_cur += int(target_w * 0.052)

    if subtitle_text and subtitle_text.strip() and lang != "None":
        font_size = max(20, int(round(min(target_w, target_h) * 0.033 * float(scale))))
        font = _cached_font(font_size, lang=lang)
        chars_per_line = max(20, int((target_w * 0.84) / max(9, font_size * 0.54)))
        lines = textwrap.wrap(subtitle_text.strip(), width=chars_per_line)[:2]
        if lines:
            line_h = font_size + 8
            box_h = len(lines) * line_h + 12
            if position == "Top":
                box_top = max(20, int(target_h * 0.06))
            elif position == "Center":
                box_top = (target_h - box_h) // 2
            else:
                box_top = target_h - box_h - max(130, int(target_h * 0.14))

            cur_y = box_top
            for line in lines:
                bbox = draw.textbbox((0, 0), line, font=font)
                tx = max(20, (target_w - (bbox[2] - bbox[0])) // 2)
                for ox, oy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 2)]:
                    draw.text((tx + ox, cur_y + oy), line, font=font, fill=(0, 0, 0, 235))
                draw.text((tx, cur_y), line, font=font, fill=(255, 255, 255, 255))
                cur_y += line_h

    return img_rgba.convert("RGB")


# --- ONE-LINER CONCEPT & SCRIPT GENERATOR ---
def _fallback_scenes_from_one_liner(one_liner: str, num_scenes: int, cast_list: list, niche: str = "", source_inspiration: str = ""):
    cast_names = [c["name"] for c in (cast_list or DEFAULT_CAST)] or ["Narrator (Deep Voice)"]
    clean_idea = " ".join((one_liner or source_inspiration or "A powerful untold story").split())
    motions = ["Zoom In", "Pan Right", "Zoom Out", "Pan Left"]
    fxs = ["Cinematic Vignette", "Warm Golden", "Cool Noir", "None"]
    sfxs = ["💥 Deep Bass Boom (Built-in Free)", "✨ Magic Shimmer (Built-in Free)", "🌪️ Transition Swoosh (Built-in Free)", "None"]

    beats = [
        f"Most people never notice this truth about {clean_idea.rstrip('.')}...",
        f"Here is what actually happens behind the scenes when {clean_idea.rstrip('.')}.",
        f"The turning point changes everything in a single second.",
        f"Once you understand {clean_idea.rstrip('.')}, you never look at it the same way again.",
        f"Save this and share it with someone who needs to hear this today.",
    ]
    out = []
    for i in range(max(2, int(num_scenes))):
        line = beats[i] if i < len(beats) else f"Chapter {i + 1}: {clean_idea}"
        speaker = cast_names[0] if len(cast_names) == 1 else cast_names[i % len(cast_names)]
        out.append({
            "speaker": speaker,
            "narration": line,
            "kannada_narration": f"ದೃಶ್ಯ {i + 1}: {line}",
            "emotion": "Hook & Intrigue" if i == 0 else ("Dramatic Climax" if i == num_scenes - 1 else "Engaging"),
            "motion": motions[i % len(motions)],
            "action_motion": f"Smooth cinematic camera movement illustrating: {clean_idea[:90]}",
            "suggested_fx": fxs[i % len(fxs)],
            "suggested_sfx": sfxs[i % len(sfxs)],
            "visual": f"High-contrast cinematic {niche or 'faceless'} scene {i + 1} depicting {clean_idea[:150]}, dramatic lighting, 8k",
            "trim_start": 0.0,
            "trim_end": 0.0,
        })
    return out


def generate_ai_script(
    gemini_key,
    story_cmd,
    num_scenes,
    cast_list,
    style_name,
    source_inspiration="",
    gallery_pil_images=None,
    rewrite_original=False,
    niche="Faceless Viral Story",
):
    if not gemini_key or not gemini_key.strip():
        return _fallback_scenes_from_one_liner(story_cmd, num_scenes, cast_list, niche=niche, source_inspiration=source_inspiration), "No Gemini key (used smart free offline script builder)"

    client = genai.Client(api_key=gemini_key.strip())
    cast_summary = "\n".join(f"- {c['name']}: {c['appearance']}" for c in cast_list)
    cast_names = [c["name"] for c in cast_list]

    rewrite_instruction = (
        "IMPORTANT: Rewrite the pasted social media text/caption into a fresh, original, monetizable faceless/dramatic script."
        if rewrite_original
        else "Expand the user's single-liner concept into a gripping, high-retention vertical video / faceless reel script."
    )

    prompt = f"""
{rewrite_instruction}
Niche: {niche}
Create a {num_scenes}-scene script with strong Scene 1 hook and crisp pacing.
Visual Style: {style_name}
Available Voices/Characters:
{cast_summary}

User Concept / One-Liner: {story_cmd}
Extra Inspiration / Copied Text:
{source_inspiration or "None"}

Return ONLY a valid JSON array of {num_scenes} objects (no markdown fences) with keys:
- "speaker": exact name from {cast_names}
- "narration": crisp spoken line in English (1-2 short sentences)
- "kannada_narration": natural Kannada translation
- "emotion": dramatic emotion label
- "motion": one of ["Zoom In", "Zoom Out", "Pan Right", "Pan Left"]
- "action_motion": camera and subject motion description
- "suggested_fx": one of {VIDEO_FX_CHOICES}
- "suggested_sfx": one of {list(FREE_SFX_LIBRARY.keys())}
- "visual": detailed visual prompt for AI image/motion generation (no text in image)
"""

    contents = []
    for g_img in (gallery_pil_images or [])[:2]:
        contents.append(g_img.convert("RGB"))
    contents.append(prompt)

    for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(model=model_name, contents=contents)
                raw = (resp.text or "").strip()
                if raw.startswith("```"):
                    raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
                data = json.loads(raw)
                if isinstance(data, list) and data:
                    cleaned = []
                    for item in data[:num_scenes]:
                        item.setdefault("trim_start", 0.0)
                        item.setdefault("trim_end", 0.0)
                        cleaned.append(item)
                    return cleaned, None
            except Exception as exc:
                err_str = str(exc)
                if attempt == 0 and ("503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str):
                    time.sleep(1.2)
                    continue
                break

    return _fallback_scenes_from_one_liner(story_cmd, num_scenes, cast_list, niche=niche, source_inspiration=source_inspiration), "Gemini unavailable (used smart offline script builder)"


# --- FINAL VIDEO RENDER PIPELINE ---
def render_final_video_pipeline(
    vids: list,
    scenes: list,
    audio_files: list,
    width: int,
    height: int,
    bg_fit_mode: str,
    brightness: float,
    contrast: float,
    saturation: float,
    video_fx: str,
    subtitle_lang: str,
    subtitle_position: str,
    subtitle_scale: float,
    hook_enabled: bool,
    hook_text: str,
    hook_highlights: str,
    transition_name: str,
    transition_dur: float,
    voice_volume: float,
    sfx_volume: float,
    bgm_preset_name: str,
    bgm_custom_path: str,
    bgm_volume: float,
    bgm_duck_enabled: bool,
    bgm_duck_volume: float,
    out_prefix: str = "Studio_Reel",
    effects_already_baked: bool = False,
) -> str:
    os.makedirs("final_exports", exist_ok=True)
    final_mp4 = os.path.join("final_exports", f"{out_prefix}_{int(time.time())}.mp4")
    assembled_clips, handles, dialogue_intervals = [], [], []
    running_time = 0.0

    try:
        for idx, vp in enumerate(vids):
            vc_raw = VideoFileClip(vp)
            handles.append(vc_raw)
            sc_obj = scenes[idx] if idx < len(scenes) else {}

            t_start = float(sc_obj.get("trim_start", 0.0) or 0.0)
            t_end = float(sc_obj.get("trim_end", 0.0) or 0.0)
            raw_dur = float(vc_raw.duration or 4.0)
            if t_end > t_start + 0.2:
                vc = subclip_safe(vc_raw, t_start, min(raw_dur, t_end))
                handles.append(vc)
            elif 0.0 < t_start < raw_dur - 0.3:
                vc = subclip_safe(vc_raw, t_start, raw_dur)
                handles.append(vc)
            else:
                vc = vc_raw

            aud_tracks = []
            vo_dur = 0.0
            if idx < len(audio_files) and os.path.exists(audio_files[idx]):
                vo = AudioFileClip(audio_files[idx])
                handles.append(vo)
                vo_dur = float(vo.duration or 0.0)
                aud_tracks.append(scale_audio_volume(vo, voice_volume))
                target_dur = max(float(vc.duration or 3.0), vo_dur + 0.35)
            else:
                target_dur = float(vc.duration or 4.0)

            if vo_dur > 0.1:
                dialogue_intervals.append((running_time, running_time + min(target_dur, vo_dur)))

            sfx_name = sc_obj.get("suggested_sfx", "None")
            if sfx_name and sfx_name != "None":
                try:
                    sfx_p = resolve_sfx_path(sfx_name, idx=idx)
                    if sfx_p and os.path.exists(sfx_p):
                        sfx_c = AudioFileClip(sfx_p)
                        handles.append(sfx_c)
                        sfx_trim = subclip_safe(sfx_c, 0.0, min(target_dur, float(sfx_c.duration or 2.0)))
                        aud_tracks.append(scale_audio_volume(sfx_trim, sfx_volume))
                except Exception:
                    pass

            vc_fit = loop_clip_safe(vc, target_dur)
            sub_txt = (
                sc_obj.get("kannada_narration", "")
                if subtitle_lang == "Kannada"
                else sc_obj.get("narration", "")
            )
            scene_fx = sc_obj.get("suggested_fx", "None")
            active_fx = scene_fx if scene_fx and scene_fx != "None" else video_fx

            def frame_pipeline(gf, t, s_txt=sub_txt, fx_name=active_fx):
                pil = ensure_exact_size(Image.fromarray(gf(t)), width, height, bg_fit_mode)
                if not effects_already_baked:
                    pil = apply_pil_effects(
                        pil,
                        brightness=brightness,
                        contrast=contrast,
                        saturation=saturation,
                        video_fx=fx_name,
                    )
                pil = render_cinema_captions_and_hook(
                    frame_pil=pil,
                    subtitle_text=s_txt,
                    target_w=width,
                    target_h=height,
                    lang=subtitle_lang,
                    position=subtitle_position,
                    scale=subtitle_scale,
                    hook_enabled=hook_enabled,
                    hook_text=hook_text,
                    hook_highlights=hook_highlights,
                )
                return np.asarray(pil, dtype=np.uint8)

            styled_vc = vc_fit.transform(frame_pipeline) if hasattr(vc_fit, "transform") else vc_fit.fl(frame_pipeline)
            if aud_tracks:
                styled_vc = apply_audio(styled_vc, CompositeAudioClip(aud_tracks))
            elif vc.audio is not None:
                styled_vc = apply_audio(styled_vc, loop_clip_safe(vc.audio, target_dur))

            assembled_clips.append(styled_vc)
            running_time += target_dur

        final_video = concatenate_with_transitions(assembled_clips, transition_name, trans_dur=transition_dur)
        handles.append(final_video)

        tot_d = float(final_video.duration or 4.0)
        bgm_path = resolve_bgm_path(bgm_preset_name, custom_path=bgm_custom_path, total_dur=tot_d)
        if bgm_path and os.path.exists(bgm_path):
            bgm_raw = AudioFileClip(bgm_path)
            handles.append(bgm_raw)
            if bgm_duck_enabled and dialogue_intervals:
                bgm_mixed = build_ducked_bgm_clip(
                    bgm_raw=bgm_raw,
                    total_dur=tot_d,
                    dialogue_intervals=dialogue_intervals,
                    base_vol=bgm_volume,
                    duck_vol=bgm_duck_volume,
                )
            else:
                bgm_mixed = scale_audio_volume(loop_clip_safe(bgm_raw, tot_d), bgm_volume)

            if final_video.audio is not None:
                final_video = apply_audio(final_video, CompositeAudioClip([final_video.audio, bgm_mixed]))
            else:
                final_video = apply_audio(final_video, bgm_mixed)

        final_video.write_videofile(
            final_mp4,
            fps=ANIMATION_FPS,
            codec="libx264",
            audio_codec="aac",
            ffmpeg_params=["-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p"],
            logger=None,
        )
        return final_mp4
    finally:
        for h in handles:
            try:
                h.close()
            except Exception:
                pass
        gc.collect()


# --- STORY, NOVEL & MOVIE SCREENPLAY CO-WRITER ---
WRITING_MODES = [
    "Book / Novel Chapter",
    "Movie / Web Series Screenplay",
    "Short Story / Faceless Series",
]

STORY_GENRES = {
    "Thriller / Suspense": {
        "tone": "tense, fast-paced, paranoid, high-stakes",
        "twists": [
            "An ally the protagonist trusted has been feeding information to the enemy from day one.",
            "A hidden message inside an ordinary object reveals the real deadline is tonight, not next week.",
            "The person they are chasing is actually trying to warn them about a much bigger trap.",
        ],
        "continue_template": "The silence in the room stretched a second too long. Every instinct told them someone was watching from the shadows—and the clue they had just uncovered wasn't an accident, it was a warning.",
    },
    "Mafia / Crime Drama": {
        "tone": "commanding, loyal vs betrayal, luxury shadows, sharp dialogue",
        "twists": [
            "A rival syndicate offers a truce, but only if the Don sacrifices his most loyal lieutenant.",
            "The police informant turns out to be a family member trying to protect everyone.",
            "A secret ledger surfaces that proves the empire was built on a decades-old debt.",
        ],
        "continue_template": "He set the glass down slowly, his voice barely above a whisper. 'In this family, loyalty isn't spoken—it's proven when everything is on the line.' Outside, headlights cut through the rain.",
    },
    "Sci-Fi / Cyberpunk": {
        "tone": "futuristic, atmospheric, neon-lit, philosophical",
        "twists": [
            "The AI companion begins remembering events from a past life the protagonist never lived.",
            "The city's memory-backup network has been quietly deleting everyone's true history.",
            "A glitch in the simulation reveals a second sky hidden behind the holographic dome.",
        ],
        "continue_template": "Neon rain hissed against the glass as the neural terminal flickered to life. Line after line of encrypted code scrolled across the visor—someone had rewritten the city's core protocol minutes ago.",
    },
    "Romance / Emotional Drama": {
        "tone": "warm, heartfelt, unspoken tension, emotional depth",
        "twists": [
            "An unsent letter from three years ago is accidentally delivered at the worst possible moment.",
            "Both characters realize they have been quietly helping each other anonymously.",
            "A sudden career opportunity forces a choice between staying together or chasing a lifelong dream.",
        ],
        "continue_template": "For a moment, neither of them spoke. The words they had held back for months hung gently in the air, louder than any confession, as the evening light softened across the room.",
    },
    "Horror / Supernatural": {
        "tone": "eerie, creeping dread, atmospheric shadows, chilling",
        "twists": [
            "The voice calling from downstairs belongs to someone who is standing right behind them.",
            "Every mirror in the house reflects the room as it looked fifty years ago.",
            "The protective charm they've been wearing was actually keeping the entity trapped inside.",
        ],
        "continue_template": "The floorboards creaked once—slow, deliberate, and impossibly close. When the flashlight beam swung toward the doorway, the shadow was already gone, leaving only a cold draft.",
    },
    "Mythology / Epic Fantasy": {
        "tone": "grand, poetic, ancient destiny, heroic",
        "twists": [
            "The cursed weapon refuses to obey the king, recognizing a forgotten heir in the crowd.",
            "An ancient prophecy was mistranslated—the savior and the destroyer are the same person.",
            "A sleeping guardian beneath the mountain awakens as the celestial alignment begins.",
        ],
        "continue_template": "Thunder rolled across the sacred valley as the ancient seal cracked. Golden runes flared along the stone pillars, answering a bloodline that the world believed had vanished centuries ago.",
    },
    "Mystery / Detective": {
        "tone": "observant, clever, puzzle-driven, intriguing",
        "twists": [
            "The alibi that seemed airtight actually proves the suspect was at the scene.",
            "Two seemingly unrelated cases share the exact same signature detail.",
            "The missing witness never left the building—they've been hiding in plain sight.",
        ],
        "continue_template": "The detective paused, studying the photograph one more time. Everyone else saw a simple accident, but the reflection in the window told an entirely different story.",
    },
    "Motivational / Slice of Life": {
        "tone": "inspiring, grounded, relatable, uplifting",
        "twists": [
            "A quiet rejection opens the door to the exact mentor they needed.",
            "The smallest daily habit they almost quit becomes the turning point of their year.",
            "Someone they helped years ago unexpectedly returns when they need support most.",
        ],
        "continue_template": "Looking back at the empty notebook, they realized progress never arrives with fireworks. It arrives in the quiet hours when nobody is clapping, and you decide to show up anyway.",
    },
}


def generate_story_continuation(gemini_key: str, title: str, genre: str, mode: str, draft_text: str, direction_hint: str = "") -> tuple:
    genre_info = STORY_GENRES.get(genre, STORY_GENRES["Thriller / Suspense"])
    clean_draft = (draft_text or "").strip()

    if gemini_key and gemini_key.strip():
        try:
            client = genai.Client(api_key=gemini_key.strip())
            prompt = f"""
You are an acclaimed {genre} co-writer helping the user write a {mode}.
Story Title: {title or 'Untitled'}
Genre Tone: {genre_info['tone']}
User's Direction / Idea for what happens next: {direction_hint or 'Continue naturally with strong tension and vivid imagery.'}

What the user has written so far:
---
{clean_draft[-3000:] if clean_draft else '(Opening scene — write a gripping opening)'}
---

Write the next 1-2 paragraphs (or next screenplay beat if Mode is Movie / Web Series Screenplay). Match the user's style, keep momentum high, and do NOT repeat what is already written. Return only the new continuation text.
"""
            for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    resp = client.models.generate_content(model=model_name, contents=prompt)
                    txt = (resp.text or "").strip()
                    if txt:
                        return txt, None
                except Exception:
                    continue
        except Exception as exc:
            return genre_info["continue_template"], f"Gemini fallback ({exc})"

    hint_line = f" {direction_hint.strip()}" if direction_hint and direction_hint.strip() else ""
    if "Screenplay" in mode:
        return (
            f"\n\nINT. SHADOWED LOCATION - NIGHT\n\n"
            f"{genre_info['continue_template']}{hint_line}\n\n"
            f"PROTAGONIST\n(quietly)\nWe don't have much time. Tell me what you found."
        ).strip(), "Offline Genre Co-Writer (Add free Gemini key in sidebar for custom AI continuation)"
    return f"{genre_info['continue_template']}{hint_line}".strip(), "Offline Genre Co-Writer (Add free Gemini key in sidebar for custom AI continuation)"


def generate_story_suggestions(gemini_key: str, title: str, genre: str, mode: str, draft_text: str) -> tuple:
    genre_info = STORY_GENRES.get(genre, STORY_GENRES["Thriller / Suspense"])
    clean_draft = (draft_text or "").strip()

    if gemini_key and gemini_key.strip():
        try:
            client = genai.Client(api_key=gemini_key.strip())
            prompt = f"""
You are a master {genre} story editor for a {mode}.
Story Title: {title or 'Untitled'}
Current Draft:
{clean_draft[-2500:] if clean_draft else 'No draft yet — suggest strong opening hooks.'}

Return ONLY a JSON array of 4 short, high-impact suggestions (no markdown fences), each with:
- "type": one of ["Plot Twist", "Next Scene Beat", "Sharp Dialogue", "Character Conflict"]
- "idea": 1-2 sentences the writer can immediately use or insert into their story.
"""
            for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    resp = client.models.generate_content(model=model_name, contents=prompt)
                    raw = (resp.text or "").strip()
                    if raw.startswith("```"):
                        raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
                    data = json.loads(raw)
                    if isinstance(data, list) and data:
                        return data[:4], None
                except Exception:
                    continue
        except Exception:
            pass

    fallback = [
        {"type": "Plot Twist", "idea": genre_info["twists"][0]},
        {"type": "Character Conflict", "idea": genre_info["twists"][1]},
        {"type": "Next Scene Beat", "idea": genre_info["twists"][2]},
        {"type": "Sharp Dialogue", "idea": f"Add a turning-point line that raises the stakes in this {genre} {mode.lower()}."},
    ]
    return fallback, None


# --- LIVE REAL-TIME PREVIEW RENDERER ---
def extract_preview_source_image(scene_idx: int, images: list, scene_videos: list, gallery_images: list, scenes: list, target_w: int, target_h: int) -> Image.Image:
    if scene_idx < len(images) and os.path.exists(images[scene_idx]):
        with Image.open(images[scene_idx]) as im:
            return im.convert("RGB")
    if scene_idx < len(gallery_images) and os.path.exists(gallery_images[scene_idx]):
        with Image.open(gallery_images[scene_idx]) as im:
            return im.convert("RGB")
    if scene_idx < len(scene_videos) and os.path.exists(scene_videos[scene_idx]):
        vc = None
        try:
            vc = VideoFileClip(scene_videos[scene_idx])
            t_sample = min(1.0, max(0.0, float(vc.duration or 1.0) * 0.3))
            arr = vc.get_frame(t_sample)
            return Image.fromarray(arr).convert("RGB")
        except Exception:
            pass
        finally:
            if vc is not None:
                try:
                    vc.close()
                except Exception:
                    pass
    prompt = scenes[scene_idx].get("visual", "Cinema Scene") if scene_idx < len(scenes) else "Cinema Studio"
    return build_procedural_cinema_card(prompt, target_w, target_h, seed=42 + scene_idx * 17)


def render_live_preview_frame(
    base_pil: Image.Image,
    target_w: int,
    target_h: int,
    bg_fit_mode: str,
    brightness: float,
    contrast: float,
    saturation: float,
    sharpness: float,
    blur_radius: float,
    video_fx: str,
    subtitle_text: str,
    subtitle_lang: str,
    subtitle_position: str,
    subtitle_scale: float,
    hook_enabled: bool,
    hook_text: str,
    hook_highlights: str,
) -> Image.Image:
    # Keep crisp HD preview resolution instead of blurry 0.5x downscaling
    scale_cap = min(1.0, 720.0 / max(1, min(target_w, target_h)))
    pw = max(480, int(round(target_w * scale_cap)))
    ph = max(480, int(round(target_h * scale_cap)))
    pil = ensure_exact_size(base_pil, pw, ph, bg_mode=bg_fit_mode)
    pil = apply_pil_effects(pil, brightness=brightness, contrast=contrast, saturation=saturation, blur_radius=blur_radius, video_fx=video_fx, sharpness=sharpness)
    return render_cinema_captions_and_hook(
        frame_pil=pil,
        subtitle_text=subtitle_text,
        target_w=pw,
        target_h=ph,
        lang=subtitle_lang,
        position=subtitle_position,
        scale=subtitle_scale,
        hook_enabled=hook_enabled,
        hook_text=hook_text,
        hook_highlights=hook_highlights,
    )


# --- PERSISTENT GENRE-BASED STORY, NOVEL & SCRIPT LIBRARY ---
STORIES_ROOT_DIR = "saved_stories"


def _slugify_name(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in (text or "untitled"))
    return "_".join(cleaned.strip().lower().split())[:60] or "untitled"


def save_story_to_genre_library(title: str, chapters: list) -> str:
    primary_genre = (chapters[0].get("genre") if chapters else None) or "Thriller / Suspense"
    genre_folder = os.path.join(STORIES_ROOT_DIR, _slugify_name(primary_genre))
    os.makedirs(genre_folder, exist_ok=True)
    file_path = os.path.join(genre_folder, f"{_slugify_name(title)}.json")
    payload = {
        "title": title or "Untitled Story",
        "primary_genre": primary_genre,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "chapters": chapters,
    }
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return file_path


def list_saved_stories_by_genre(genre_filter: str = "All") -> list:
    if not os.path.exists(STORIES_ROOT_DIR):
        return []
    entries = []
    target_slug = _slugify_name(genre_filter) if genre_filter != "All" else None
    for root, _, files in os.walk(STORIES_ROOT_DIR):
        folder_name = os.path.basename(root)
        if target_slug and folder_name != target_slug:
            continue
        for fn in sorted(files):
            if fn.endswith(".json"):
                fp = os.path.join(root, fn)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    entries.append({
                        "path": fp,
                        "title": data.get("title", fn),
                        "genre": data.get("primary_genre", folder_name),
                        "updated_at": data.get("updated_at", ""),
                        "chapter_count": len(data.get("chapters", [])),
                        "word_count": sum(len((c.get("content") or "").split()) for c in data.get("chapters", [])),
                    })
                except Exception:
                    pass
    return sorted(entries, key=lambda x: x.get("updated_at", ""), reverse=True)


def load_story_from_library(file_path: str) -> dict:
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def delete_story_from_library(file_path: str) -> bool:
    if os.path.exists(file_path):
        os.remove(file_path)
        return True
    return False


# --- SMART CREATOR COACH & IMPROVISATION ADVISOR ---
def analyze_project_and_coach(
    scenes: list,
    scene_videos: list,
    audio_files: list,
    bgm_preset_name: str,
    bgm_custom_path: str,
    bgm_duck_enabled: bool,
    transition_name: str,
    hook_enabled: bool,
    hook_text: str,
    subtitle_lang: str,
) -> tuple:
    score = 100
    tips = []

    if not hook_enabled or not (hook_text or "").strip():
        score -= 15
        tips.append({
            "level": "warning",
            "msg": "Top Hook Banner is off. Viral reels retain 2x more viewers with a bold 4–7 word hook in the first 2 seconds.",
            "action": "enable_hook",
            "action_label": "⚡ Turn On Hook Banner",
        })
    elif len(hook_text.split()) > 9:
        score -= 8
        tips.append({
            "level": "info",
            "msg": f"Your hook has {len(hook_text.split())} words. Shorten to 5–7 punchy words for mobile screens.",
            "action": None,
        })

    if len(scenes) < 3:
        score -= 10
        tips.append({
            "level": "info",
            "msg": "Add at least 3 scenes so your story has a clear Hook → Twist → Payoff arc.",
            "action": None,
        })

    if not scene_videos:
        score -= 20
        tips.append({
            "level": "warning",
            "msg": "No video clips in timeline yet. Click 'Generate AI Visuals & Motion Clips' or upload gallery media.",
            "action": None,
        })

    if not audio_files and subtitle_lang != "None":
        score -= 15
        tips.append({
            "level": "warning",
            "msg": "Voiceover not generated yet. Faceless channels perform best with crisp neural voiceover + captions.",
            "action": None,
        })

    if bgm_preset_name == "None" and not bgm_custom_path:
        score -= 10
        tips.append({
            "level": "info",
            "msg": "No Background Music selected. Adding subtle tension or lo-fi BGM boosts watch time.",
            "action": "enable_bgm",
            "action_label": "🎵 Add Free Cinema BGM",
        })
    elif not bgm_duck_enabled:
        score -= 5
        tips.append({
            "level": "info",
            "msg": "Enable BGM Auto-Ducking so your music automatically lowers when the narrator speaks.",
            "action": "enable_duck",
            "action_label": "🎚️ Enable Auto-Ducking",
        })

    if "None" in transition_name:
        score -= 5
        tips.append({
            "level": "info",
            "msg": "Hard cuts can feel abrupt. Try 'Crossfade' or 'Zoom Transition' for smoother pacing.",
            "action": "enable_trans",
            "action_label": "✨ Set Smooth Crossfade",
        })

    if not tips:
        tips.append({
            "level": "success",
            "msg": "Studio Check: 100/100! Hook, pacing, motion, voiceover, transitions, and ducked BGM are all dialed in.",
            "action": None,
        })

    return max(20, score), tips


# --- DUAL-GMAIL / MULTI-KEY POOL & AI LIP-SYNC ENGINE ---
def _parse_key_pool(*keys) -> list:
    pool = []
    for raw in keys:
        if not raw:
            continue
        for part in str(raw).replace("\n", ",").split(","):
            k = part.strip()
            if k and k not in pool:
                pool.append(k)
    return pool


def generate_ai_keyframe_pooled(
    engine_choice: str,
    cf_account_id: str,
    cf_api_token: str,
    hf_tokens: list,
    gemini_keys: list,
    prompt_text: str,
    target_w: int,
    target_h: int,
    ref_photo_path: str = None,
    seed: int = 42,
):
    """Rotates across multiple Gmail Gemini keys & HF tokens before falling back."""
    all_errors = []
    g_list = gemini_keys or [""]
    h_list = hf_tokens or [""]
    max_attempts = max(len(g_list), len(h_list), 1)

    for idx in range(max_attempts):
        gk = g_list[idx % len(g_list)] if g_list else ""
        hk = h_list[idx % len(h_list)] if h_list else ""
        pil_im, src, errs = generate_ai_keyframe(
            engine_choice=engine_choice,
            cf_account_id=cf_account_id,
            cf_api_token=cf_api_token,
            hf_token=hk,
            gemini_key=gk,
            prompt_text=prompt_text,
            target_w=target_w,
            target_h=target_h,
            ref_photo_path=ref_photo_path,
            seed=seed + idx * 7,
        )
        all_errors.extend(errs)
        if pil_im is not None and "Procedural" not in (src or ""):
            return pil_im, src, all_errors

    return generate_ai_keyframe(
        engine_choice=engine_choice,
        cf_account_id=cf_account_id,
        cf_api_token=cf_api_token,
        hf_token="",
        gemini_key="",
        prompt_text=prompt_text,
        target_w=target_w,
        target_h=target_h,
        ref_photo_path=ref_photo_path,
        seed=seed,
    )


def generate_true_ai_video_pooled(
    video_engine: str,
    hf_tokens: list,
    gemini_keys: list,
    fal_key: str,
    prompt_text: str,
    action_motion: str,
    keyframe_path: str,
    out_mp4_path: str,
    target_w: int,
    target_h: int,
):
    """Tries all connected Gmail Gemini keys (Veo 2.0), HF tokens (Wan 2.1 / LTX), fal.ai, and free ZeroGPU Spaces."""
    all_errors = []
    g_list = gemini_keys or [""]
    h_list = hf_tokens or [""]

    for idx in range(max(len(g_list), len(h_list), 1)):
        gk = g_list[idx % len(g_list)] if g_list else ""
        hk = h_list[idx % len(h_list)] if h_list else ""
        mp4, src, errs = generate_true_ai_video_clip(
            video_engine=video_engine,
            hf_token=hk,
            gemini_key=gk,
            fal_key=fal_key,
            prompt_text=prompt_text,
            action_motion=action_motion,
            keyframe_path=keyframe_path,
            out_mp4_path=out_mp4_path,
            target_w=target_w,
            target_h=target_h,
        )
        all_errors.extend(errs)
        if mp4 and os.path.exists(mp4):
            return mp4, src, all_errors

    # Free public Hugging Face ZeroGPU Gradio Space fallback (no paid key needed)
    if keyframe_path and os.path.exists(keyframe_path) and ("Auto" in video_engine or "Free Space" in video_engine):
        try:
            from gradio_client import Client, handle_file

            for space_id in ["Lightricks/ltx-video-distilled", "Wan-AI/Wan2.1"]:
                try:
                    hf_tok = h_list[0] if h_list and h_list[0] else None
                    client = Client(space_id, hf_token=hf_tok)
                    res = client.predict(
                        prompt=f"{prompt_text}. {action_motion}"[:500],
                        image=handle_file(keyframe_path),
                    )
                    cand_path = res[0] if isinstance(res, (list, tuple)) else res
                    if isinstance(cand_path, dict):
                        cand_path = cand_path.get("video") or cand_path.get("path")
                    if cand_path and os.path.exists(str(cand_path)):
                        with open(str(cand_path), "rb") as src_f, open(out_mp4_path, "wb") as dst_f:
                            dst_f.write(src_f.read())
                        if os.path.getsize(out_mp4_path) > 5000:
                            return out_mp4_path, f"HF Free Space ({space_id})", all_errors
                except Exception as exc:
                    all_errors.append(f"Space {space_id}: {exc}")
        except Exception as exc:
            all_errors.append(f"gradio_client: {exc}")

    return None, None, all_errors


def apply_ai_lipsync(
    face_image_path: str,
    audio_path: str,
    out_mp4_path: str,
    fal_key: str = "",
    hf_token: str = "",
):
    """Animates a character portrait/keyframe with realistic mouth lip-sync & head motion matching the voiceover audio."""
    errors = []
    if not (face_image_path and os.path.exists(face_image_path) and audio_path and os.path.exists(audio_path)):
        return None, None, ["Missing face image or voiceover audio for lip-sync."]

    # 1. fal.ai SadTalker (if key provided)
    if fal_key and fal_key.strip():
        try:
            with open(face_image_path, "rb") as f_im, open(audio_path, "rb") as f_au:
                im_b64 = base64.b64encode(f_im.read()).decode("utf-8")
                au_b64 = base64.b64encode(f_au.read()).decode("utf-8")
            headers = {"Authorization": f"Key {fal_key.strip()}", "Content-Type": "application/json"}
            payload = {
                "source_image_url": f"data:image/png;base64,{im_b64}",
                "driven_audio_url": f"data:audio/mp3;base64,{au_b64}",
            }
            r = requests.post("https://fal.run/fal-ai/sadtalker", headers=headers, json=payload, timeout=180)
            if r.ok:
                v_url = r.json().get("video", {}).get("url")
                if v_url:
                    vr = requests.get(v_url, timeout=90)
                    with open(out_mp4_path, "wb") as out_f:
                        out_f.write(vr.content)
                    if os.path.exists(out_mp4_path) and os.path.getsize(out_mp4_path) > 5000:
                        return out_mp4_path, "fal.ai SadTalker Lip-Sync", errors
            else:
                errors.append(f"fal.ai SadTalker HTTP {r.status_code}")
        except Exception as exc:
            errors.append(f"fal.ai SadTalker: {exc}")

    # 2. Free Hugging Face ZeroGPU Lip-Sync Spaces (SadTalker)
    try:
        from gradio_client import Client, handle_file

        for space_id in ["vinthony/SadTalker", "fffiloni/SadTalker"]:
            try:
                client = Client(space_id, hf_token=(hf_token.strip() if hf_token else None))
                res = client.predict(
                    handle_file(face_image_path),
                    handle_file(audio_path),
                    "crop",
                    True,
                    True,
                    0,
                    "256",
                    0,
                )
                cand = res[0] if isinstance(res, (list, tuple)) else res
                if isinstance(cand, dict):
                    cand = cand.get("video") or cand.get("path")
                if cand and os.path.exists(str(cand)):
                    with open(str(cand), "rb") as sf, open(out_mp4_path, "wb") as df:
                        df.write(sf.read())
                    if os.path.getsize(out_mp4_path) > 5000:
                        return out_mp4_path, f"Free Lip-Sync ({space_id})", errors
            except Exception as exc:
                errors.append(f"LipSync Space {space_id}: {exc}")
    except Exception as exc:
        errors.append(f"gradio_client: {exc}")

    return None, None, errors


# --- PERSISTENT LOCAL KEY & GMAIL PROFILE STORE ---
KEYS_FILE_PATH = ".studio_keys.json"


def load_studio_keys() -> dict:
    if os.path.exists(KEYS_FILE_PATH):
        try:
            with open(KEYS_FILE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_studio_keys(keys_dict: dict):
    try:
        with open(KEYS_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(keys_dict, f, indent=2)
    except Exception:
        pass
