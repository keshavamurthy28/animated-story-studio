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

# ==============================================================================
# CONSTANTS & PRESETS
# ==============================================================================
ANIMATION_FPS = 30

FORMAT_PRESETS = {
    "9:16 Reels / Shorts": (720, 1280, "9:16"),
    "16:9 YouTube / Movie": (1280, 720, "16:9"),
    "1:1 Square Post": (1080, 1080, "1:1"),
    "4:5 Portrait Feed": (1080, 1350, "4:5"),
}

ART_STYLES = {
    "Cinematic Photorealistic Drama": (
        "Photorealistic 35mm cinema film still, anamorphic shallow depth of field, moody dramatic studio lighting, "
        "sharp facial detail, realistic skin texture, luxury film set, 8k raw cinema look, no text, no watermarks"
    ),
    "Unreal Engine 5 3D Mythological": (
        "Unreal Engine 5 epic 3D mythological cinema, hyper-detailed ancient armor and divine golden aura, "
        "dramatic rim lighting, volumetric fog, glowing particles, IMAX movie framing, 8k render, no text"
    ),
    "Dark Fantasy 4K": (
        "Dark fantasy 4K live-action cinema still, dramatic chiaroscuro lighting, mist and embers, "
        "intricate medieval textures, brooding atmosphere, shallow depth of field, no text"
    ),
    "Pixar 3D": (
        "3D animated feature film style like Pixar and DreamWorks, expressive faces, "
        "volumetric global illumination, rich textures, dynamic cinema camera, 8k render, no text"
    ),
    "Ink & Charcoal Philosophy": (
        "High-contrast hand-drawn black ink stipple and charcoal illustration on textured off-white parchment, "
        "dramatic surreal minimalism, lone silhouetted figure, spiritual philosophy aesthetic, crisp ink lines, no text"
    ),
}

GENRE_PRESETS = {
    "Romantic Drama: Billionaire Boss & Bakery Girl": {
        "one_liner": "A humble bakery girl accidentally spills coffee on a cold billionaire CEO, sparking an unexpected love story.",
        "style": "Cinematic Photorealistic Drama",
        "bgm": "Romantic Piano",
        "cast": [
            {
                "name": "Elena",
                "age": "24",
                "outfit": "Cream knit sweater, flour-dusted linen apron",
                "face": "Warm expressive hazel eyes, soft smile, wavy chestnut hair in a loose bun",
                "voice": "English (Female - Warm / Aria)",
                "style_seed": 101,
                "ref_photo": "",
            },
            {
                "name": "Julian",
                "age": "31",
                "outfit": "Tailored charcoal three-piece suit, black silk tie, silver watch",
                "face": "Sharp jawline, slicked-back dark hair, intense piercing eyes, trimmed beard",
                "voice": "English (Male - Deep Boss / Christopher)",
                "style_seed": 101,
                "ref_photo": "",
            },
        ],
        "scenes": [
            {
                "speaker": "Elena",
                "narration": "I only had five dollars left in my register when he walked through the bakery door.",
                "emotion": "Nervous & Hopeful",
                "visual": "Cozy sunlit artisan bakery interior, Elena behind the counter looking surprised as rain falls outside",
                "motion": "Slow Push-In",
                "atmosphere": "Dust Particles",
                "sfx": "Whoosh",
                "duration": 4.0,
            },
            {
                "speaker": "Julian",
                "narration": "You ruined a two-thousand-dollar suit. Tell me why I shouldn't buy this whole street.",
                "emotion": "Cold & Commanding",
                "visual": "Close-up of Julian in a rain-speckled tailored charcoal suit holding a stained coffee cup, warm bakery bokeh",
                "motion": "Handheld Drift",
                "atmosphere": "Falling Rain",
                "sfx": "Heartbeat",
                "duration": 4.2,
            },
            {
                "speaker": "Elena",
                "narration": "Because even a billionaire can't buy the only warm croissant left in town.",
                "emotion": "Playful & Brave",
                "visual": "Medium shot of Elena smiling warmly while handing over a golden croissant across the wooden counter",
                "motion": "Dramatic Zoom-Out",
                "atmosphere": "Lens Flare",
                "sfx": "Impact",
                "duration": 3.8,
            },
        ],
    },
    "Dark Fantasy: Mother of Dragons": {
        "one_liner": "A exiled queen awakens three ancient elemental dragons beneath a frozen mountain to reclaim her throne.",
        "style": "Dark Fantasy 4K",
        "bgm": "Epic Orchestral",
        "cast": [
            {
                "name": "Queen Lyra",
                "age": "26",
                "outfit": "Heavy fur-lined obsidian cloak, silver dragon-scale pauldrons",
                "face": "Fierce ice-blue eyes, braided silver-white hair, soot-smudged cheek",
                "voice": "English (Female - Dramatic / Jenny)",
                "style_seed": 204,
                "ref_photo": "",
            }
        ],
        "scenes": [
            {
                "speaker": "Queen Lyra",
                "narration": "They cast me into the frost, believing the fire of my bloodline was dead.",
                "emotion": "Fierce & Defiant",
                "visual": "Queen Lyra kneeling on dark ice cradling three glowing baby dragons (crimson, frost blue, silver), dramatic torchlight",
                "motion": "Slow Push-In",
                "atmosphere": "Floating Embers",
                "sfx": "Thunder",
                "duration": 4.2,
            },
            {
                "speaker": "Queen Lyra",
                "narration": "Tonight, the mountain cracks—and the sky remembers who rules the ash.",
                "emotion": "Epic & Triumphant",
                "visual": "Wide cinematic shot of Queen Lyra standing on a cliff edge as three dragons spread wings against a stormy twilight sky",
                "motion": "Dramatic Zoom-Out",
                "atmosphere": "Soft Fog",
                "sfx": "Impact",
                "duration": 4.0,
            },
        ],
    },
    "3D Mythology: Ramayan / Mahabharat": {
        "one_liner": "Lord Hanuman leaps across the vast ocean toward Lanka as thunder and divine energy light the sky.",
        "style": "Unreal Engine 5 3D Mythological",
        "bgm": "Flute / Mythological",
        "cast": [
            {
                "name": "Narrator",
                "age": "Timeless",
                "outfit": "Divine golden armor, glowing sacred rudraksha, crimson silk dhoti",
                "face": "Majestic serene strength, glowing golden eyes, radiant tilak",
                "voice": "Hindi (Male - Madhur)",
                "style_seed": 309,
                "ref_photo": "",
            }
        ],
        "scenes": [
            {
                "speaker": "Narrator",
                "narration": "When the mountain trembled, Hanuman remembered the limitless strength sleeping within his heart.",
                "emotion": "Awe & Devotion",
                "visual": "Lord Hanuman standing atop Mahendra mountain overlooking crashing ocean waves, golden aura and storm clouds",
                "motion": "Slow Push-In",
                "atmosphere": "Floating Embers",
                "sfx": "Thunder",
                "duration": 4.5,
            },
            {
                "speaker": "Narrator",
                "narration": "With one mighty roar, he shattered the horizon and crossed the endless sea.",
                "emotion": "Heroic & Powerful",
                "visual": "Dynamic low-angle shot of Hanuman soaring through golden clouds above the dark ocean with divine light trails",
                "motion": "Whip Zoom",
                "atmosphere": "Lens Flare",
                "sfx": "Sword Clash",
                "duration": 4.0,
            },
        ],
    },
    "Stoic / Psychology Reel": {
        "one_liner": "Why staying silent for three seconds in any argument gives you total control of the room.",
        "style": "Ink & Charcoal Philosophy",
        "bgm": "Lo-Fi Stoic",
        "cast": [
            {
                "name": "Philosopher",
                "age": "35",
                "outfit": "Minimalist dark coat",
                "face": "Calm stoic silhouette",
                "voice": "English (Male - Deep Boss / Christopher)",
                "style_seed": 412,
                "ref_photo": "",
            }
        ],
        "scenes": [
            {
                "speaker": "Philosopher",
                "narration": "When someone tries to provoke you, stay completely silent for three full seconds.",
                "emotion": "Calm & Commanding",
                "visual": "Lone silhouetted figure standing calmly under a giant ink-drawn hand in swirling charcoal mist",
                "motion": "Slow Push-In",
                "atmosphere": "Dust Particles",
                "sfx": "Heartbeat",
                "duration": 3.5,
            },
            {
                "speaker": "Philosopher",
                "narration": "Silence forces them to hear their own words—and shifts every ounce of power to you.",
                "emotion": "Wise & Final",
                "visual": "Minimalist ink illustration of a glowing golden orb floating between two silhouetted figures on a mountain peak",
                "motion": "Pan Right",
                "atmosphere": "Soft Fog",
                "sfx": "Whoosh",
                "duration": 3.5,
            },
        ],
    },
    "Kannada Mystery / History": {
        "one_liner": "12 ವರ್ಷಗಳಲ್ಲಿ ಕೈಲಾಸ ದೇವಾಲಯವನ್ನು ಒಂದೇ ಬಂಡೆಯಿಂದ ಹೇಗೆ ಕೆತ್ತಲಾಯಿತು?",
        "style": "Unreal Engine 5 3D Mythological",
        "bgm": "Dark Suspense",
        "cast": [
            {
                "name": "Kannada Narrator",
                "age": "30",
                "outfit": "Explorer silhouette",
                "face": "Mysterious shadow",
                "voice": "Kannada (Male - Gagan)",
                "style_seed": 515,
                "ref_photo": "",
            }
        ],
        "scenes": [
            {
                "speaker": "Kannada Narrator",
                "narration": "ಇತಿಹಾಸಕಾರರೇ ಅಚ್ಚರಿಪಡುವ ಕೈಲಾಸ ದೇವಾಲಯದ ರಹಸ್ಯ ನಿಮಗೆ ಗೊತ್ತೇ?",
                "emotion": "Mysterious",
                "visual": "Aerial cinematic shot of ancient carved monolithic stone Kailasa temple surrounded by mist and mountain cliffs",
                "motion": "Slow Push-In",
                "atmosphere": "Soft Fog",
                "sfx": "Thunder",
                "duration": 4.0,
            },
            {
                "speaker": "Kannada Narrator",
                "narration": "ಮೇಲಿನಿಂದ ಕೆಳಕ್ಕೆ ಒಂದೇ ಬಂಡೆಯನ್ನು ಕತ್ತರಿಸಿ ಕಟ್ಟಿದ ಅದ್ಭುತ ವಾಸ್ತುಶಿಲ್ಪ ಇದು.",
                "emotion": "Awe",
                "visual": "Sunbeams piercing through ancient carved stone pillars and intricate temple sculptures, golden dust motes",
                "motion": "Pan Left",
                "atmosphere": "Dust Particles",
                "sfx": "Impact",
                "duration": 4.0,
            },
        ],
    },
}

CAMERA_MOTIONS = [
    "Slow Push-In",
    "Dramatic Zoom-Out",
    "Pan Left",
    "Pan Right",
    "Handheld Drift",
    "Whip Zoom",
]

EMOTION_CHOICES = [
    "Dramatic",
    "Happy / Smiling",
    "Furious / Intense",
    "Sad / Crying",
    "Shocked / Fearful",
    "Romantic / Soft",
    "Calm / Mysterious",
]

VIDEO_MODES = [
    "Image to Video",
    "Character to Video",
    "Text to Video",
    "Frames to Video",
]

ATMOSPHERE_OVERLAYS = [
    "None",
    "Falling Rain",
    "Floating Embers",
    "Dust Particles",
    "Soft Fog",
    "Lens Flare",
]

FILTER_PRESETS = [
    "None",
    "Cinematic Vignette",
    "Warm Golden",
    "Cool Noir",
    "Vibrant Pop",
    "Film Grain",
    "Vintage Sepia",
]

TRANSITION_PRESETS = [
    "Crossfade",
    "Dip to Black",
    "Slide Left",
    "Slide Right",
    "None (Hard Cut)",
]

TTS_VOICES = {
    "English (Male - Deep Boss / Christopher)": "en-US-ChristopherNeural",
    "English (Male - Energetic / Guy)": "en-US-GuyNeural",
    "English (Female - Warm / Aria)": "en-US-AriaNeural",
    "English (Female - Dramatic / Jenny)": "en-US-JennyNeural",
    "Hindi (Male - Madhur)": "hi-IN-MadhurNeural",
    "Hindi (Female - Swara)": "hi-IN-SwaraNeural",
    "Urdu (Male - Asad)": "ur-PK-AsadNeural",
    "Urdu (Female - Uzma)": "ur-PK-UzmaNeural",
    "Kannada (Male - Gagan)": "kn-IN-GaganNeural",
    "Kannada (Female - Sapna)": "kn-IN-SapnaNeural",
    "English India (Male - Prabhat)": "en-IN-PrabhatNeural",
    "English India (Female - Neerja)": "en-IN-NeerjaNeural",
}

BGM_MOODS = {
    "None": "",
    "Romantic Piano": "builtin:romantic_piano",
    "Epic Orchestral": "builtin:epic_orchestral",
    "Dark Suspense": "builtin:dark_suspense",
    "Flute / Mythological": "builtin:flute_myth",
    "Lo-Fi Stoic": "builtin:lofi_stoic",
}

SFX_LIBRARY = {
    "None": "",
    "Rain": "builtin:rain",
    "Thunder": "builtin:thunder",
    "Whoosh": "builtin:whoosh",
    "Sword Clash": "builtin:sword_clash",
    "Heartbeat": "builtin:heartbeat",
    "Impact": "builtin:impact",
}

VIRAL_REEL_TEMPLATES = {
    "🔥 Stoic 3-Second Rule (2.8s Fast Cuts)": {
        "hook": "NEVER SPEAK FIRST IN AN ARGUMENT",
        "highlights": "NEVER, FIRST",
        "genre": "Stoic / Psychology Reel",
        "caption_style": "Word-by-Word",
        "clip_duration": 2.8,
    },
    "💔 Billionaire Romance Hook (3.2s Drama)": {
        "hook": "HE BOUGHT THE WHOLE BAKERY FOR HER",
        "highlights": "WHOLE BAKERY",
        "genre": "Romantic Drama: Billionaire Boss & Bakery Girl",
        "caption_style": "Word-by-Word",
        "clip_duration": 3.2,
    },
    "🐉 Dragon Mother Epic (3.5s Fantasy)": {
        "hook": "SHE AWAKENED 3 ANCIENT DRAGONS",
        "highlights": "3 ANCIENT DRAGONS",
        "genre": "Dark Fantasy: Mother of Dragons",
        "caption_style": "Phrase",
        "clip_duration": 3.5,
    },
    "🏹 Hanuman Epic Leap (3.0s 3D Mythology)": {
        "hook": "ONE LEAP THAT SHOOK THE OCEAN",
        "highlights": "ONE LEAP, OCEAN",
        "genre": "3D Mythology: Ramayan / Mahabharat",
        "caption_style": "Word-by-Word",
        "clip_duration": 3.0,
    },
    "🛕 Kannada Temple Mystery (3.5s Documentary)": {
        "hook": "12 ವರ್ಷಗಳಲ್ಲಿ ಕಟ್ಟಿದ ಅದ್ಭುತ ರಹಸ್ಯ",
        "highlights": "12, ರಹಸ್ಯ",
        "genre": "Kannada Mystery / History",
        "caption_style": "Phrase",
        "clip_duration": 3.5,
    },
}


# ==============================================================================
# KEYS, SECRETS & PROJECT STORAGE
# ==============================================================================
KEYS_FILE_PATH = ".studio_keys.json"
PROJECTS_DIR = "saved_projects"


def _get_secret(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name])
    except Exception:
        pass
    return os.environ.get(key_name, "")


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


def parse_key_pool(*keys) -> list:
    pool = []
    for raw in keys:
        if not raw:
            continue
        for part in str(raw).replace("\n", ",").split(","):
            k = part.strip()
            if k and k not in pool:
                pool.append(k)
    return pool


def _slugify(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in (text or "project"))
    return "_".join(cleaned.strip().lower().split())[:60] or "project"


def save_project_json(project_name: str, state_dict: dict) -> str:
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    path = os.path.join(PROJECTS_DIR, f"{_slugify(project_name)}.json")
    payload = {
        "project_name": project_name,
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        **state_dict,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def list_saved_projects() -> list:
    if not os.path.exists(PROJECTS_DIR):
        return []
    items = []
    for fn in sorted(os.listdir(PROJECTS_DIR)):
        if fn.endswith(".json"):
            fp = os.path.join(PROJECTS_DIR, fn)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    d = json.load(f)
                items.append({
                    "path": fp,
                    "name": d.get("project_name", fn),
                    "saved_at": d.get("saved_at", ""),
                    "scenes": len(d.get("scenes", [])),
                })
            except Exception:
                pass
    return sorted(items, key=lambda x: x.get("saved_at", ""), reverse=True)


def load_project_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def delete_project_json(path: str) -> bool:
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


# ==============================================================================
# ASYNC & MOVIEPY HELPERS
# ==============================================================================
def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            nl = asyncio.new_event_loop()
            try:
                return nl.run_until_complete(coro)
            finally:
                nl.close()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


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


# ==============================================================================
# FREE PROCEDURAL BGM & SFX SYNTHESIZER
# ==============================================================================
def _write_wav_mono(path: str, samples: np.ndarray, sr: int = 22050):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_bgm_mood(mood_name: str, duration: float = 16.0) -> str:
    key = BGM_MOODS.get(mood_name, "")
    if not key:
        return ""
    slug = key.replace("builtin:", "")
    out_path = os.path.join("generated_audio", f"bgm_{slug}_{int(duration)}s.wav")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 1024:
        return out_path

    sr = 22050
    t = np.linspace(0.0, duration, int(sr * duration), endpoint=False, dtype=np.float32)

    if slug == "romantic_piano":
        notes = [261.63, 329.63, 392.00, 493.88, 220.00, 261.63, 329.63, 392.00]
        sig = np.zeros_like(t)
        step = duration / len(notes)
        for i, f0 in enumerate(notes):
            local_t = t - i * step
            mask = ((local_t >= 0) & (local_t < step)).astype(np.float32)
            env = np.exp(-np.maximum(0.0, local_t) * 2.2)
            sig += mask * env * (0.35 * np.sin(2 * np.pi * f0 * t) + 0.12 * np.sin(2 * np.pi * f0 * 2.0 * t))
    elif slug == "epic_orchestral":
        sub = 0.34 * np.sin(2 * np.pi * 65.41 * t)
        fifth = 0.24 * np.sin(2 * np.pi * 98.0 * t)
        swell = 0.45 + 0.55 * (0.5 - 0.5 * np.cos(2 * np.pi * t / max(1.0, duration)))
        drum = 0.28 * np.exp(-((t % 1.0) * 10.0)) * np.sin(2 * np.pi * 58.0 * t)
        sig = (sub + fifth) * swell + drum
    elif slug == "dark_suspense":
        drone = 0.35 * np.sin(2 * np.pi * 55.0 * t) + 0.22 * np.sin(2 * np.pi * 82.41 * t)
        pulse = 0.25 * np.sin(2 * np.pi * 110.0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.5 * t))
        sig = (drone + pulse) * 0.65
    elif slug == "flute_myth":
        scale = [293.66, 329.63, 392.00, 440.00, 523.25]
        sig = np.zeros_like(t)
        seg = duration / 5.0
        for i, f0 in enumerate(scale):
            lt = t - i * seg
            mask = ((lt >= 0) & (lt < seg)).astype(np.float32)
            env = np.sin(np.pi * np.clip(lt / seg, 0.0, 1.0))
            vib = 1.0 + 0.006 * np.sin(2 * np.pi * 5.0 * t)
            sig += mask * env * 0.32 * np.sin(2 * np.pi * f0 * vib * t)
        sig += 0.16 * np.sin(2 * np.pi * 146.83 * t)
    else:  # lofi_stoic
        chords = [220.0, 261.63, 329.63, 196.0]
        sig = np.zeros_like(t)
        seg = duration / 4.0
        for i, f0 in enumerate(chords):
            lt = t - i * seg
            mask = ((lt >= 0) & (lt < seg)).astype(np.float32)
            env = np.sin(np.pi * np.clip(lt / seg, 0.0, 1.0))
            sig += mask * env * (0.26 * np.sin(2 * np.pi * f0 * t) + 0.14 * np.sin(2 * np.pi * f0 * 1.5 * t))
        sig += 0.14 * np.exp(-((t % 0.75) * 18.0)) * np.sin(2 * np.pi * 72.0 * t)

    fade_n = min(int(sr * 0.5), len(sig) // 4)
    if fade_n > 0:
        sig[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        sig[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    _write_wav_mono(out_path, sig, sr=sr)
    return out_path


def generate_sfx_file(sfx_name: str) -> str:
    key = SFX_LIBRARY.get(sfx_name, "")
    if not key:
        return ""
    slug = key.replace("builtin:", "")
    out_path = os.path.join("generated_audio", f"sfx_{slug}.wav")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 512:
        return out_path

    sr = 22050
    rng = np.random.default_rng(77)
    if slug == "rain":
        dur = 3.0
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = 0.25 * rng.normal(0, 1, len(t)).astype(np.float32)
    elif slug == "thunder":
        dur = 2.2
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0, 1, len(t)).astype(np.float32)
        sig = 0.7 * np.exp(-t * 1.6) * (0.5 * noise + 0.5 * np.sin(2 * np.pi * 48.0 * t))
    elif slug == "sword_clash":
        dur = 1.0
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = 0.6 * np.exp(-t * 6.0) * (np.sin(2 * np.pi * 1450 * t) + np.sin(2 * np.pi * 2380 * t))
    elif slug == "heartbeat":
        dur = 2.0
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        b1 = np.exp(-((t - 0.15) ** 2) / 0.002)
        b2 = 0.7 * np.exp(-((t - 0.42) ** 2) / 0.002)
        b3 = np.exp(-((t - 1.15) ** 2) / 0.002)
        b4 = 0.7 * np.exp(-((t - 1.42) ** 2) / 0.002)
        sig = 0.75 * (b1 + b2 + b3 + b4) * np.sin(2 * np.pi * 55.0 * t)
    elif slug == "impact":
        dur = 1.2
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        sig = 0.85 * np.exp(-t * 3.8) * np.sin(2 * np.pi * (95.0 * np.exp(-t * 2.0) + 30.0) * t)
    else:  # whoosh
        dur = 0.9
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * t / dur) ** 2
        sig = 0.45 * env * rng.normal(0, 1, len(t)).astype(np.float32)

    _write_wav_mono(out_path, sig, sr=sr)
    return out_path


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
        return arr * factors[:, None] if arr.ndim == 2 else arr * factors

    return bgm_looped.transform(duck_fn) if hasattr(bgm_looped, "transform") else bgm_looped.fl(duck_fn)


# ==============================================================================
# IMAGE PROCESSING, FILTERS & ATMOSPHERE OVERLAYS
# ==============================================================================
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
        bg = bg.crop((bx, by, bx + target_w, by + target_h)).filter(ImageFilter.GaussianBlur(radius=20))
        fg_scale = min(target_w / sw, target_h / sh)
        fg = src.resize((max(1, int(round(sw * fg_scale))), max(1, int(round(sh * fg_scale)))), resampling)
        bg.paste(fg, ((target_w - fg.width) // 2, (target_h - fg.height) // 2))
        return bg

    scale = max(target_w / sw, target_h / sh)
    nw, nh = max(target_w, int(round(sw * scale))), max(target_h, int(round(sh * scale)))
    resized = src.resize((nw, nh), resampling)
    left, top = (nw - target_w) // 2, (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def apply_filters_and_grade(pil_img, brightness=1.0, contrast=1.0, saturation=1.0, sharpness=1.05, filter_name="None"):
    out = pil_img.convert("RGB")
    if abs(brightness - 1.0) > 0.01:
        out = ImageEnhance.Brightness(out).enhance(brightness)
    if abs(contrast - 1.0) > 0.01:
        out = ImageEnhance.Contrast(out).enhance(contrast)
    if abs(saturation - 1.0) > 0.01:
        out = ImageEnhance.Color(out).enhance(saturation)
    if abs(sharpness - 1.0) > 0.01:
        out = ImageEnhance.Sharpness(out).enhance(sharpness)

    if filter_name == "Vintage Sepia":
        arr = np.asarray(out, dtype=np.float32)
        r = arr[..., 0] * 0.393 + arr[..., 1] * 0.769 + arr[..., 2] * 0.189
        g = arr[..., 0] * 0.349 + arr[..., 1] * 0.686 + arr[..., 2] * 0.168
        b = arr[..., 0] * 0.272 + arr[..., 1] * 0.534 + arr[..., 2] * 0.131
        out = Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8))
    elif filter_name == "Warm Golden":
        arr = np.asarray(out, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 1.10, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 1.04, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 0.88, 0, 255)
        out = Image.fromarray(arr.astype(np.uint8))
    elif filter_name == "Cool Noir":
        out = ImageEnhance.Color(out).enhance(0.45)
        arr = np.asarray(out, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 0.90, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 1.14, 0, 255)
        out = Image.fromarray(arr.astype(np.uint8))
    elif filter_name == "Vibrant Pop":
        out = ImageEnhance.Color(out).enhance(1.35)
        out = ImageEnhance.Contrast(out).enhance(1.15)
    elif filter_name == "Film Grain":
        arr = np.asarray(out, dtype=np.float32)
        rng = np.random.default_rng(int(arr[0, 0, 0]) + 11)
        noise = rng.normal(0.0, 8.0, size=arr.shape[:2])[..., None]
        out = Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))
    elif filter_name == "Cinematic Vignette":
        arr = np.asarray(out, dtype=np.float32)
        h, w = arr.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt(((xx - w / 2.0) / (w / 2.0)) ** 2 + ((yy - h / 2.0) / (h / 2.0)) ** 2)
        vig = np.clip(1.0 - 0.45 * (dist ** 1.7), 0.38, 1.0)[..., None]
        out = Image.fromarray(np.clip(arr * vig, 0, 255).astype(np.uint8))
    return out


def apply_atmosphere_overlay(pil_img: Image.Image, atmosphere: str, t_sec: float, seed: int = 42) -> Image.Image:
    """Renders animated rain, embers, dust particles, soft fog, or lens flare onto a frame."""
    if not atmosphere or atmosphere == "None":
        return pil_img
    w, h = pil_img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng = np.random.default_rng(seed)

    if atmosphere == "Falling Rain":
        for _ in range(55):
            x0 = int(rng.integers(0, w))
            y_base = int(rng.integers(0, h))
            y0 = int((y_base + t_sec * 520) % h)
            draw.line([(x0, y0), (x0 - 8, y0 + 28)], fill=(200, 225, 255, 110), width=2)
    elif atmosphere == "Floating Embers":
        for _ in range(28):
            x_base = int(rng.integers(0, w))
            y_base = int(rng.integers(0, h))
            x = int((x_base + math.sin(t_sec * 2.5 + y_base) * 18) % w)
            y = int((y_base - t_sec * 110) % h)
            r = int(rng.integers(2, 5))
            draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, int(rng.integers(90, 190)), 30, 190))
    elif atmosphere == "Dust Particles":
        for _ in range(30):
            x_base = int(rng.integers(0, w))
            y_base = int(rng.integers(0, h))
            x = int((x_base + math.sin(t_sec * 1.2 + y_base * 0.1) * 14) % w)
            y = int((y_base + math.cos(t_sec * 0.9 + x_base * 0.1) * 12) % h)
            r = int(rng.integers(1, 4))
            draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 245, 210, 120))
    elif atmosphere == "Soft Fog":
        fog_y = int(h * 0.62)
        draw.rectangle([0, fog_y, w, h], fill=(210, 225, 240, 48))
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=28))
    elif atmosphere == "Lens Flare":
        fx = int(w * (0.25 + 0.15 * math.sin(t_sec * 0.8)))
        fy = int(h * 0.18)
        rad = int(min(w, h) * 0.22)
        draw.ellipse([fx - rad, fy - rad, fx + rad, fy + rad], fill=(255, 220, 150, 75))
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=22))

    return Image.alpha_composite(pil_img.convert("RGBA"), overlay).convert("RGB")


# ==============================================================================
# AI STORY & CAST CONSISTENCY GENERATOR
# ==============================================================================
def generate_story_and_cast(
    gemini_keys: list,
    one_liner: str,
    genre_name: str,
    art_style_name: str,
    num_scenes: int = 4,
) -> tuple:
    """Generates Character Consistency Sheet + Scene Breakdown from one-liner or genre preset."""
    preset = GENRE_PRESETS.get(genre_name, list(GENRE_PRESETS.values())[0])
    clean_idea = (one_liner or "").strip() or preset["one_liner"]

    for gk in (gemini_keys or []):
        if not gk.strip():
            continue
        try:
            client = genai.Client(api_key=gk.strip())
            prompt = f"""
You are a master film director and story writer.
Turn this concept into a {num_scenes}-scene animated story with a locked Character Consistency Sheet.
Concept: {clean_idea}
Genre: {genre_name}
Art Style: {art_style_name}

Return ONLY valid JSON (no markdown fences) with two keys:
1. "cast": array of 1-3 main characters, each with:
   - "name", "age", "outfit", "face" (hair, eyes, features), "voice" (one of {list(TTS_VOICES.keys())}), "style_seed" (int)
2. "scenes": array of {num_scenes} scenes, each with:
   - "speaker": character name from cast
   - "narration": crisp 1-2 sentence spoken line
   - "emotion": short emotion label
   - "visual": vivid visual scene description (no text in image)
   - "motion": one of {CAMERA_MOTIONS}
   - "atmosphere": one of {ATMOSPHERE_OVERLAYS}
   - "sfx": one of {list(SFX_LIBRARY.keys())}
   - "duration": float between 3.0 and 5.0
"""
            for model_id in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    resp = client.models.generate_content(model=model_id, contents=prompt)
                    raw = (resp.text or "").strip()
                    if raw.startswith("```"):
                        raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
                    data = json.loads(raw)
                    if isinstance(data, dict) and data.get("scenes"):
                        cast_out = data.get("cast") or preset["cast"]
                        for c in cast_out:
                            c.setdefault("ref_photo", "")
                            c.setdefault("style_seed", 101)
                        scenes_out = data["scenes"][:num_scenes]
                        for s in scenes_out:
                            s.setdefault("trim_start", 0.0)
                            s.setdefault("trim_end", 0.0)
                        return cast_out, scenes_out, f"Gemini ({model_id})"
                except Exception:
                    continue
        except Exception:
            continue

    # Offline / No-Key smart fallback using preset + user's one-liner
    cast_out = json.loads(json.dumps(preset["cast"]))
    base_scenes = json.loads(json.dumps(preset["scenes"]))
    if one_liner.strip() and one_liner.strip() != preset["one_liner"]:
        base_scenes[0]["narration"] = one_liner.strip()
        base_scenes[0]["visual"] = f"Cinematic opening scene illustrating: {one_liner.strip()}"
    while len(base_scenes) < num_scenes:
        idx = len(base_scenes)
        src = base_scenes[idx % len(preset["scenes"])]
        base_scenes.append(json.loads(json.dumps(src)))
    for s in base_scenes:
        s.setdefault("trim_start", 0.0)
        s.setdefault("trim_end", 0.0)
    return cast_out, base_scenes[:num_scenes], "Smart Preset Builder (Free Offline)"


# ==============================================================================
# MULTI-ENGINE AI IMAGE KEYFRAME GENERATOR (WITH CHARACTER LOCK)
# ==============================================================================
def build_locked_image_prompt(
    scene_visual: str,
    art_style_name: str,
    cast_list: list,
    speaker_name: str,
    emotion: str = "",
    place: str = "",
) -> tuple:
    style_suffix = ART_STYLES.get(art_style_name, list(ART_STYLES.values())[0])
    char_obj = next((c for c in cast_list if c["name"] == speaker_name), cast_list[0] if cast_list else None)
    if char_obj:
        char_lock = f"Character {char_obj['name']} ({char_obj.get('age', '')}yo): {char_obj.get('face', '')}, wearing {char_obj.get('outfit', '')}."
        seed = int(char_obj.get("style_seed", 101))
        ref_photo = char_obj.get("ref_photo", "")
    else:
        char_lock = ""
        seed = 101
        ref_photo = ""
    emo_part = f"Expression & Emotion: {emotion}." if emotion else ""
    place_part = f"Location & Setting: {place}." if place else ""
    full_prompt = f"{style_suffix}. {char_lock} {emo_part} {place_part} Scene: {scene_visual}".strip()
    return full_prompt, seed, ref_photo


def _build_offline_styled_card(prompt_text: str, target_w: int, target_h: int, seed: int = 42) -> Image.Image:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    nx = xx / max(1.0, float(target_w))
    ny = yy / max(1.0, float(target_h))
    c1 = np.array([16, 22, 38], dtype=np.float32)
    c2 = np.array([45, 58, 92], dtype=np.float32)
    grad = (0.7 * ny + 0.3 * nx)[..., None]
    base = np.clip(c1 * (1.0 - grad) + c2 * grad, 0, 255).astype(np.uint8)
    return Image.fromarray(base)


def generate_scene_keyframe(
    prompt_text: str,
    target_w: int,
    target_h: int,
    gemini_keys: list = None,
    hf_tokens: list = None,
    ref_photo_path: str = "",
    seed: int = 101,
) -> tuple:
    """Multi-engine fallback: Gemini/Nano Banana -> HF FLUX.1-schnell -> Pollinations -> HF Space."""
    errors = []
    clean_p = " ".join((prompt_text or "").split())[:1500]

    # 1. Primary: Google Gemini / Nano Banana (with key rotation)
    for idx, gk in enumerate(gemini_keys or []):
        if not gk.strip():
            continue
        try:
            client = genai.Client(api_key=gk.strip())
            contents = [clean_p]
            if ref_photo_path and os.path.exists(ref_photo_path):
                with Image.open(ref_photo_path) as ref_im:
                    contents = [
                        ref_im.convert("RGB"),
                        f"Preserve the exact facial features and identity of the person in this reference photo. {clean_p}",
                    ]
            resp = client.models.generate_content(
                model="gemini-2.5-flash-image",
                contents=contents,
                config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
            )
            for cand in getattr(resp, "candidates", None) or []:
                for part in getattr(getattr(cand, "content", None), "parts", None) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        return ensure_exact_size(Image.open(BytesIO(inline.data)), target_w, target_h), f"Gemini Nano Banana (Key #{idx + 1})", errors
        except Exception as exc:
            errors.append(f"Gemini #{idx + 1}: {exc}")

    # 2. Secondary: Hugging Face Inference API (with token rotation)
    for idx, hk in enumerate(hf_tokens or []):
        if not hk.strip():
            continue
        try:
            client = InferenceClient(token=hk.strip())
            w_hf = max(512, min(1024, (target_w // 8) * 8))
            h_hf = max(512, min(1024, (target_h // 8) * 8))
            img = client.text_to_image(prompt=clean_p, model="black-forest-labs/FLUX.1-schnell", width=w_hf, height=h_hf)
            return ensure_exact_size(img, target_w, target_h), f"HF FLUX.1 (Token #{idx + 1})", errors
        except Exception as exc:
            errors.append(f"HF #{idx + 1}: {exc}")

    # 3. Tertiary: Pollinations.ai (Zero-Key Guaranteed)
    w_p = max(512, min(1024, (target_w // 8) * 8))
    h_p = max(512, min(1024, (target_h // 8) * 8))
    enc = urllib.parse.quote(clean_p[:380], safe="")
    for m_name in ("flux", "turbo"):
        url = f"https://image.pollinations.ai/prompt/{enc}?width={w_p}&height={h_p}&seed={seed}&model={m_name}&nologo=true"
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
            if r.ok and "image/" in r.headers.get("Content-Type", ""):
                return ensure_exact_size(Image.open(BytesIO(r.content)), target_w, target_h), f"Pollinations ({m_name})", errors
            errors.append(f"Pollinations {m_name}: HTTP {r.status_code}")
        except Exception as exc:
            errors.append(f"Pollinations {m_name}: {exc}")
        time.sleep(0.8)

    # 4. HF ZeroGPU Space fallback
    try:
        from gradio_client import Client

        tok = hf_tokens[0] if hf_tokens else None
        c = Client("black-forest-labs/FLUX.1-schnell", hf_token=tok)
        res = c.predict(prompt=clean_p, seed=int(seed), randomize_seed=False, width=w_p, height=h_p, num_inference_steps=4, api_name="/infer")
        p_out = res[0] if isinstance(res, (list, tuple)) else res
        if isinstance(p_out, dict):
            p_out = p_out.get("path") or p_out.get("url")
        if p_out and os.path.exists(str(p_out)):
            return ensure_exact_size(Image.open(str(p_out)), target_w, target_h), "HF ZeroGPU Space (FLUX.1)", errors
    except Exception as exc:
        errors.append(f"HF Space: {exc}")

    if ref_photo_path and os.path.exists(ref_photo_path):
        with Image.open(ref_photo_path) as im:
            return ensure_exact_size(im, target_w, target_h), "Reference Photo Fallback", errors

    return _build_offline_styled_card(clean_p, target_w, target_h, seed=seed), "Offline Fallback Card", errors


# ==============================================================================
# AI VIDEO & 2.5D CINEMA MOTION ENGINE
# ==============================================================================
def animate_scene_clip(
    img_path: str,
    out_mp4_path: str,
    prompt_text: str,
    target_w: int,
    target_h: int,
    duration: float = 4.0,
    motion_preset: str = "Slow Push-In",
    atmosphere: str = "None",
    use_ai_video: bool = True,
    gemini_keys: list = None,
    hf_tokens: list = None,
    local_wan2gp_url: str = "",
    scene_idx: int = 0,
    bg_fit_mode: str = "Crop Fill",
) -> tuple:
    """Tries Local Wan2GP (localhost:7860) -> Google Veo 2.0 -> HF Wan 2.1 / LTX-Video -> ZeroGPU -> 30fps 2.5D Parallax."""
    errors = []
    if use_ai_video and local_wan2gp_url and local_wan2gp_url.strip():
        try:
            from gradio_client import Client, handle_file

            c = Client(local_wan2gp_url.strip())
            if img_path and os.path.exists(img_path):
                res = c.predict(prompt=prompt_text[:500], image=handle_file(img_path))
            else:
                res = c.predict(prompt=prompt_text[:500])
            cand = res[0] if isinstance(res, (list, tuple)) else res
            if isinstance(cand, dict):
                cand = cand.get("video") or cand.get("path")
            if cand and os.path.exists(str(cand)):
                with open(str(cand), "rb") as sf, open(out_mp4_path, "wb") as df:
                    df.write(sf.read())
                if os.path.getsize(out_mp4_path) > 5000:
                    return out_mp4_path, "Local Wan2GP (Unlimited Free)", errors
        except Exception as exc:
            errors.append(f"Local Wan2GP: {exc}")
    if use_ai_video:
        for idx, gk in enumerate(gemini_keys or []):
            if not gk.strip():
                continue
            try:
                client = genai.Client(api_key=gk.strip())
                aspect = "9:16" if target_h > target_w else "16:9"
                op = client.models.generate_videos(
                    model="veo-2.0-generate-001",
                    prompt=f"{prompt_text}. Smooth 24fps cinema film."[:900],
                    config=types.GenerateVideosConfig(aspect_ratio=aspect, person_generation="allow_adult"),
                )
                waited = 0
                while not op.done and waited < 150:
                    time.sleep(6)
                    waited += 6
                    op = client.operations.get(op)
                if op.done and getattr(op.response, "generated_videos", None):
                    gen_vid = op.response.generated_videos[0]
                    client.files.download(file=gen_vid.video)
                    gen_vid.video.save(out_mp4_path)
                    if os.path.exists(out_mp4_path) and os.path.getsize(out_mp4_path) > 5000:
                        return out_mp4_path, f"Google Veo 2.0 (Key #{idx + 1})", errors
            except Exception as exc:
                errors.append(f"Veo #{idx + 1}: {exc}")

    if use_ai_video and img_path and os.path.exists(img_path):
        for idx, hk in enumerate(hf_tokens or []):
            if not hk.strip():
                continue
            try:
                client = InferenceClient(token=hk.strip())
                with open(img_path, "rb") as f:
                    img_bytes = f.read()
                for m_id in ["Wan-AI/Wan2.1-I2V-14B-480P", "Lightricks/LTX-Video"]:
                    try:
                        vid_bytes = client.image_to_video(image=img_bytes, prompt=prompt_text[:600], model=m_id)
                        if vid_bytes and len(vid_bytes) > 5000:
                            with open(out_mp4_path, "wb") as out_f:
                                out_f.write(vid_bytes)
                            return out_mp4_path, f"HF AI Video ({m_id})", errors
                    except Exception as exc:
                        errors.append(f"{m_id}: {exc}")
            except Exception as exc:
                errors.append(f"HF I2V #{idx + 1}: {exc}")

    # Free public Hugging Face ZeroGPU Image-to-Video Spaces (no paid key needed)
    if use_ai_video and img_path and os.path.exists(img_path):
        try:
            from gradio_client import Client, handle_file

            tok = hf_tokens[0] if hf_tokens else None
            for space_id in ["Lightricks/ltx-video-distilled", "Wan-AI/Wan2.1"]:
                try:
                    c = Client(space_id, hf_token=tok)
                    res = c.predict(prompt=f"{prompt_text}. Smooth cinematic motion."[:500], image=handle_file(img_path))
                    cand = res[0] if isinstance(res, (list, tuple)) else res
                    if isinstance(cand, dict):
                        cand = cand.get("video") or cand.get("path")
                    if cand and os.path.exists(str(cand)):
                        with open(str(cand), "rb") as sf, open(out_mp4_path, "wb") as df:
                            df.write(sf.read())
                        if os.path.getsize(out_mp4_path) > 5000:
                            return out_mp4_path, f"HF Free Space ({space_id})", errors
                except Exception as exc:
                    errors.append(f"Space {space_id}: {exc}")
        except Exception as exc:
            errors.append(f"gradio_client: {exc}")

    # Guaranteed 30fps Multi-Layer 2.5D Depth Parallax + Cinema Lighting + Atmosphere Engine
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    bilinear = getattr(Image, "Resampling", Image).BILINEAR
    safe_dur = max(1.5, float(duration))
    with Image.open(img_path) as im:
        base_rgb = ensure_exact_size(im.convert("RGB"), target_w, target_h, bg_mode=bg_fit_mode)

    overscan = 1.30
    cw, ch = int(round(target_w * overscan)), int(round(target_h * overscan))
    fg_canvas = base_rgb.resize((cw, ch), resampling)
    bg_canvas = fg_canvas.filter(ImageFilter.GaussianBlur(radius=3))

    # Smooth center subject mask for true foreground/background parallax separation (keeps subject razor-sharp)
    subj_mask = Image.new("L", (target_w, target_h), 0)
    mdraw = ImageDraw.Draw(subj_mask)
    mdraw.ellipse([int(target_w * 0.12), int(target_h * 0.08), int(target_w * 0.88), int(target_h * 0.90)], fill=255)
    subj_mask = subj_mask.filter(ImageFilter.GaussianBlur(radius=int(min(target_w, target_h) * 0.10)))

    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    nx = (xx - target_w * 0.5) / max(1.0, target_w * 0.5)
    ny = (yy - target_h * 0.42) / max(1.0, target_h * 0.45)
    radial = np.clip(1.0 - 0.30 * np.sqrt(nx * nx + ny * ny), 0.62, 1.0)[..., None]

    def make_frame(t):
        u = max(0.0, min(1.0, float(t) / safe_dur))
        smooth_u = u * u * u * (u * (u * 6.0 - 15.0) + 10.0)
        wave_u = math.sin(u * math.pi * 2.0)

        if motion_preset == "Slow Push-In":
            fg_scale = 1.04 + 0.22 * smooth_u
            bg_scale = 1.02 + 0.12 * smooth_u
            dx, dy = wave_u * 12.0, (smooth_u - 0.5) * 18.0
        elif motion_preset == "Dramatic Zoom-Out":
            fg_scale = 1.26 - 0.22 * smooth_u
            bg_scale = 1.16 - 0.12 * smooth_u
            dx, dy = wave_u * 12.0, (0.5 - smooth_u) * 18.0
        elif motion_preset == "Pan Left":
            fg_scale, bg_scale = 1.16, 1.10
            dx, dy = (0.5 - smooth_u) * 68.0, math.cos(u * math.pi * 2.0) * 10.0
        elif motion_preset == "Pan Right":
            fg_scale, bg_scale = 1.16, 1.10
            dx, dy = (smooth_u - 0.5) * 68.0, math.cos(u * math.pi * 2.0) * 10.0
        elif motion_preset == "Whip Zoom":
            fg_scale = 1.04 + 0.26 * (u ** 2)
            bg_scale = 1.02 + 0.14 * (u ** 2)
            dx, dy = math.sin(u * math.pi) * 20.0, 0.0
        else:  # Handheld Drift
            fg_scale = 1.12 + 0.08 * math.sin(u * math.pi)
            bg_scale = 1.06 + 0.04 * math.sin(u * math.pi)
            dx = math.sin(u * math.pi * 2.0) * 24.0
            dy = math.cos(u * math.pi * 2.0) * 16.0

        # Crop foreground & background at different parallax speeds
        fw, fh = max(2, int(round(target_w / fg_scale))), max(2, int(round(target_h / fg_scale)))
        bw, bh = max(2, int(round(target_w / bg_scale))), max(2, int(round(target_h / bg_scale)))

        fx0 = max(0, min(cw - fw, int(round((cw - fw) * 0.5 + dx))))
        fy0 = max(0, min(ch - fh, int(round((ch - fh) * 0.5 + dy))))
        bx0 = max(0, min(cw - bw, int(round((cw - bw) * 0.5 + dx * 0.55))))
        by0 = max(0, min(ch - bh, int(round((ch - bh) * 0.5 + dy * 0.55))))

        fg_crop = fg_canvas.crop((fx0, fy0, fx0 + fw, fy0 + fh)).resize((target_w, target_h), resampling)
        bg_crop = bg_canvas.crop((bx0, by0, bx0 + bw, by0 + bh)).resize((target_w, target_h), resampling)
        frame_pil = Image.composite(fg_crop, bg_crop, subj_mask)

        # Subtle smooth camera roll for dynamic life
        roll_deg = 1.05 * math.sin(u * math.pi * 2.0) * (1.0 if scene_idx % 2 == 0 else -1.0)
        if abs(roll_deg) > 0.05:
            frame_pil = frame_pil.rotate(roll_deg, resample=bilinear, expand=False)

        if atmosphere and atmosphere != "None":
            frame_pil = apply_atmosphere_overlay(frame_pil, atmosphere, t, seed=42 + scene_idx)

        arr = np.asarray(frame_pil, dtype=np.float32)
        light_mod = 1.0 + 0.08 * math.sin(u * math.pi) * (radial[..., 0] - 0.72)
        return np.clip(arr * light_mod[..., None], 0, 255).astype(np.uint8)

    clip = apply_duration(DynamicVideoClip(make_frame, duration=safe_dur), safe_dur)
    try:
        clip.write_videofile(
            out_mp4_path,
            fps=ANIMATION_FPS,
            codec="libx264",
            audio=False,
            ffmpeg_params=["-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p"],
            logger=None,
        )
        return out_mp4_path, "30fps 2.5D Depth Parallax Engine", errors
    finally:
        try:
            clip.close()
        except Exception:
            pass


# ==============================================================================
# FREE NEURAL VOICEOVER (EDGE-TTS)
# ==============================================================================
def generate_scene_voiceover(text: str, voice_label: str, out_mp3_path: str) -> tuple:
    os.makedirs(os.path.dirname(out_mp3_path) or ".", exist_ok=True)
    v_code = TTS_VOICES.get(voice_label, "en-US-ChristopherNeural")
    clean_txt = (text or "").strip() or "Scene."
    run_async(edge_tts.Communicate(clean_txt, v_code).save(out_mp3_path))
    dur = 3.0
    try:
        ac = AudioFileClip(out_mp3_path)
        dur = float(ac.duration or 3.0)
        ac.close()
    except Exception:
        pass
    return out_mp3_path, dur


# ==============================================================================
# VIRAL AUTO-CAPTIONS & TOP HOOK BANNER (PILLOW + FFMPEG)
# ==============================================================================
@st.cache_resource(show_spinner=False)
def _cached_font(font_size: int, text_sample: str = ""):
    has_kannada = any("\u0C80" <= ch <= "\u0CFF" for ch in (text_sample or ""))
    has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in (text_sample or ""))
    if has_kannada:
        tmp_f = "/tmp/NotoSansKannada-Bold.ttf"
        if not os.path.exists(tmp_f):
            try:
                r = requests.get("https://github.com/google/fonts/raw/main/ofl/notosanskannada/static/NotoSansKannada-Bold.ttf", timeout=15)
                if r.ok and len(r.content) > 40000:
                    os.makedirs("/tmp", exist_ok=True)
                    with open(tmp_f, "wb") as f:
                        f.write(r.content)
            except Exception:
                pass
        if os.path.exists(tmp_f):
            return ImageFont.truetype(tmp_f, int(font_size))
    if has_devanagari:
        tmp_f = "/tmp/NotoSansDevanagari-Bold.ttf"
        if not os.path.exists(tmp_f):
            try:
                r = requests.get("https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/static/NotoSansDevanagari-Bold.ttf", timeout=15)
                if r.ok and len(r.content) > 40000:
                    os.makedirs("/tmp", exist_ok=True)
                    with open(tmp_f, "wb") as f:
                        f.write(r.content)
            except Exception:
                pass
        if os.path.exists(tmp_f):
            return ImageFont.truetype(tmp_f, int(font_size))
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "arialbd.ttf", "C:\\Windows\\Fonts\\arialbd.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, int(font_size))
    return ImageFont.load_default()


def render_captions_and_hook(
    frame_pil: Image.Image,
    subtitle_text: str,
    target_w: int,
    target_h: int,
    caption_mode: str = "Word-by-Word",
    position: str = "Bottom",
    scale: float = 0.95,
    t_rel: float = 0.0,
    clip_dur: float = 4.0,
    hook_enabled: bool = False,
    hook_text: str = "",
    hook_highlights: str = "",
) -> Image.Image:
    img_rgba = frame_pil.convert("RGBA")
    draw = ImageDraw.Draw(img_rgba)

    if hook_enabled and hook_text.strip():
        hi_set = {w.strip().lower() for w in (hook_highlights or "").split(",") if w.strip()}
        h_font = _cached_font(max(22, int(target_w * 0.044)), hook_text)
        y_cur = max(28, int(target_h * 0.05))
        for raw_line in textwrap.wrap(hook_text.strip(), width=25)[:2]:
            words = raw_line.split()
            sp_w = draw.textbbox((0, 0), " ", font=h_font)[2] - draw.textbbox((0, 0), " ", font=h_font)[0]
            widths = [draw.textbbox((0, 0), w, font=h_font)[2] - draw.textbbox((0, 0), w, font=h_font)[0] for w in words]
            tot_w = sum(widths) + max(0, len(words) - 1) * sp_w
            x_cur = max(16, (target_w - tot_w) // 2)
            for w, ww in zip(words, widths):
                clean_w = w.strip(".,!?:;\"'()").lower()
                fill_c = (255, 222, 89, 255) if clean_w in hi_set else (255, 255, 255, 255)
                for ox, oy in [(-2, -2), (2, -2), (-2, 2), (2, 2)]:
                    draw.text((x_cur + ox, y_cur + oy), w, font=h_font, fill=(0, 0, 0, 240))
                draw.text((x_cur, y_cur), w, font=h_font, fill=fill_c)
                x_cur += ww + sp_w
            y_cur += int(target_w * 0.054)

    if subtitle_text and subtitle_text.strip() and caption_mode != "Off":
        words_all = subtitle_text.strip().split()
        active_word_idx = min(len(words_all) - 1, int((t_rel / max(0.5, clip_dur)) * len(words_all))) if words_all else 0

        font_size = max(22, int(round(min(target_w, target_h) * 0.036 * float(scale))))
        font = _cached_font(font_size, subtitle_text)

        if caption_mode == "Word-by-Word" and len(words_all) > 3:
            chunk_start = (active_word_idx // 4) * 4
            visible_words = words_all[chunk_start : chunk_start + 4]
            local_active = active_word_idx - chunk_start
            lines_words = [visible_words]
        else:
            chars_per_line = max(18, int((target_w * 0.84) / max(9, font_size * 0.54)))
            lines = textwrap.wrap(subtitle_text.strip(), width=chars_per_line)[:2]
            lines_words = [ln.split() for ln in lines]
            local_active = -1

        line_h = font_size + 10
        box_h = len(lines_words) * line_h + 12
        if position == "Top":
            box_top = max(24, int(target_h * 0.07))
        elif position == "Center":
            box_top = (target_h - box_h) // 2
        else:
            box_top = target_h - box_h - max(135, int(target_h * 0.14))

        cur_y = box_top
        sp_w = draw.textbbox((0, 0), " ", font=font)[2] - draw.textbbox((0, 0), " ", font=font)[0]
        for lw in lines_words:
            widths = [draw.textbbox((0, 0), w, font=font)[2] - draw.textbbox((0, 0), w, font=font)[0] for w in lw]
            tot_w = sum(widths) + max(0, len(lw) - 1) * sp_w
            x_cur = max(16, (target_w - tot_w) // 2)
            for wi, (w, ww) in enumerate(zip(lw, widths)):
                fill_c = (255, 222, 89, 255) if wi == local_active else (255, 255, 255, 255)
                for ox, oy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 2)]:
                    draw.text((x_cur + ox, cur_y + oy), w, font=font, fill=(0, 0, 0, 240))
                draw.text((x_cur, cur_y), w, font=font, fill=fill_c)
                x_cur += ww + sp_w
            cur_y += line_h

    return img_rgba.convert("RGB")


# ==============================================================================
# TRANSITIONS & FINAL H.264 MP4 RENDERER
# ==============================================================================
def concatenate_with_transitions(clips: list, transition_name: str, trans_dur: float = 0.45):
    if len(clips) <= 1 or "None" in transition_name:
        return concatenate_videoclips(clips, method="compose")

    td = max(0.2, min(0.8, float(trans_dur)))
    if "Dip to Black" in transition_name:
        faded = []
        for idx, c in enumerate(clips):
            dur = float(c.duration or 3.0)
            ft = min(td, dur * 0.25)

            def fade_fn(gf, t, d=dur, f_t=ft, first=(idx == 0), last=(idx == len(clips) - 1)):
                frame = gf(t).astype(np.float32)
                alpha = 1.0
                if not first and t < f_t:
                    alpha = min(alpha, max(0.0, t / f_t))
                if not last and t > (d - f_t):
                    alpha = min(alpha, max(0.0, (d - t) / f_t))
                return np.clip(frame * alpha, 0, 255).astype(np.uint8)

            faded.append(c.transform(fade_fn) if hasattr(c, "transform") else c.fl(fade_fn))
        return concatenate_videoclips(faded, method="compose")

    seg_starts = [0.0]
    for idx in range(len(clips) - 1):
        d_prev = float(clips[idx].duration or 3.0)
        ov = min(td, d_prev * 0.3, float(clips[idx + 1].duration or 3.0) * 0.3)
        seg_starts.append(seg_starts[-1] + d_prev - ov)

    total_dur = seg_starts[-1] + float(clips[-1].duration or 3.0)
    w, h = clips[0].size

    def make_trans_frame(t):
        active = []
        for idx, c in enumerate(clips):
            st_t = seg_starts[idx]
            en_t = st_t + float(c.duration or 3.0)
            if st_t <= t < en_t or (idx == len(clips) - 1 and t >= en_t - 1e-4):
                active.append((c, max(0.0, min(float(c.duration or 3.0) - 1e-3, t - st_t)), st_t, en_t))
        if len(active) == 1:
            return active[0][0].get_frame(active[0][1])

        c_a, lt_a, _, en_a = active[0]
        c_b, lt_b, st_b, _ = active[1]
        u = max(0.0, min(1.0, (t - st_b) / max(0.05, en_a - st_b)))
        us = u * u * (3.0 - 2.0 * u)
        fa, fb = c_a.get_frame(lt_a), c_b.get_frame(lt_b)

        if "Slide Left" in transition_name:
            sh = int(round(w * us))
            out = np.zeros_like(fa)
            if w - sh > 0:
                out[:, : w - sh] = fa[:, sh:]
            if sh > 0:
                out[:, w - sh :] = fb[:, :sh]
            return out
        if "Slide Right" in transition_name:
            sh = int(round(w * us))
            out = np.zeros_like(fa)
            if w - sh > 0:
                out[:, sh:] = fa[:, : w - sh]
            if sh > 0:
                out[:, :sh] = fb[:, w - sh :]
            return out
        return np.clip(fa.astype(np.float32) * (1.0 - us) + fb.astype(np.float32) * us, 0, 255).astype(np.uint8)

    out_vid = apply_duration(DynamicVideoClip(make_trans_frame, duration=total_dur), total_dur)
    auds = []
    for idx, c in enumerate(clips):
        if c.audio is not None:
            a = c.audio.with_start(seg_starts[idx]) if hasattr(c.audio, "with_start") else c.audio.set_start(seg_starts[idx])
            auds.append(a)
    if auds:
        out_vid = apply_audio(out_vid, CompositeAudioClip(auds))
    return out_vid


def render_final_movie(
    vids: list,
    scenes: list,
    audio_files: list,
    width: int,
    height: int,
    bg_fit_mode: str,
    brightness: float,
    contrast: float,
    saturation: float,
    sharpness: float,
    filter_name: str,
    caption_mode: str,
    caption_pos: str,
    caption_scale: float,
    hook_enabled: bool,
    hook_text: str,
    hook_highlights: str,
    transition_name: str,
    transition_dur: float,
    voice_vol: float,
    sfx_vol: float,
    bgm_mood: str,
    bgm_custom_path: str,
    bgm_vol: float,
    bgm_duck: bool,
    bgm_duck_vol: float,
    out_prefix: str = "Animated_Story_Movie",
) -> str:
    os.makedirs("final_exports", exist_ok=True)
    final_mp4 = os.path.join("final_exports", f"{out_prefix}_{int(time.time())}.mp4")
    assembled, handles, dialogue_intervals = [], [], []
    running_t = 0.0

    try:
        for idx, vp in enumerate(vids):
            vc_raw = VideoFileClip(vp)
            handles.append(vc_raw)
            sc_obj = scenes[idx] if idx < len(scenes) else {}
            t_s = float(sc_obj.get("trim_start", 0.0) or 0.0)
            t_e = float(sc_obj.get("trim_end", 0.0) or 0.0)
            raw_d = float(vc_raw.duration or 4.0)
            vc = subclip_safe(vc_raw, t_s, min(raw_d, t_e)) if t_e > t_s + 0.2 else (subclip_safe(vc_raw, t_s, raw_d) if 0 < t_s < raw_d - 0.3 else vc_raw)
            if vc is not vc_raw:
                handles.append(vc)

            aud_tracks = []
            vo_dur = 0.0
            if idx < len(audio_files) and os.path.exists(audio_files[idx]):
                vo = AudioFileClip(audio_files[idx])
                handles.append(vo)
                vo_dur = float(vo.duration or 0.0)
                aud_tracks.append(scale_audio_volume(vo, voice_vol))
                target_d = max(float(sc_obj.get("duration", 3.5)), vo_dur + 0.3)
            else:
                target_d = float(sc_obj.get("duration", vc.duration or 3.5))

            if vo_dur > 0.1:
                dialogue_intervals.append((running_t, running_t + min(target_d, vo_dur)))

            sfx_name = sc_obj.get("sfx", "None")
            if sfx_name and sfx_name != "None":
                sfx_p = generate_sfx_file(sfx_name)
                if sfx_p and os.path.exists(sfx_p):
                    sfx_c = AudioFileClip(sfx_p)
                    handles.append(sfx_c)
                    aud_tracks.append(scale_audio_volume(subclip_safe(sfx_c, 0.0, min(target_d, float(sfx_c.duration or 1.5))), sfx_vol))

            vc_fit = loop_clip_safe(vc, target_d)
            sub_txt = sc_obj.get("narration", "")

            def frame_pipe(gf, t, s_txt=sub_txt, c_dur=target_d):
                pil = ensure_exact_size(Image.fromarray(gf(t)), width, height, bg_fit_mode)
                pil = apply_filters_and_grade(pil, brightness, contrast, saturation, sharpness, filter_name)
                pil = render_captions_and_hook(
                    pil, s_txt, width, height, caption_mode, caption_pos, caption_scale,
                    t_rel=float(t), clip_dur=c_dur, hook_enabled=hook_enabled, hook_text=hook_text, hook_highlights=hook_highlights,
                )
                return np.asarray(pil, dtype=np.uint8)

            styled = vc_fit.transform(frame_pipe) if hasattr(vc_fit, "transform") else vc_fit.fl(frame_pipe)
            if aud_tracks:
                styled = apply_audio(styled, CompositeAudioClip(aud_tracks))
            elif vc.audio is not None:
                styled = apply_audio(styled, loop_clip_safe(vc.audio, target_d))

            assembled.append(styled)
            running_t += target_d

        final_vid = concatenate_with_transitions(assembled, transition_name, trans_dur=transition_dur)
        handles.append(final_vid)

        tot_d = float(final_vid.duration or 4.0)
        bgm_p = bgm_custom_path if (bgm_custom_path and os.path.exists(bgm_custom_path)) else generate_bgm_mood(bgm_mood, duration=max(10.0, tot_d + 1.0))
        if bgm_p and os.path.exists(bgm_p):
            bgm_raw = AudioFileClip(bgm_p)
            handles.append(bgm_raw)
            bgm_mixed = build_ducked_bgm_clip(bgm_raw, tot_d, dialogue_intervals, bgm_vol, bgm_duck_vol) if (bgm_duck and dialogue_intervals) else scale_audio_volume(loop_clip_safe(bgm_raw, tot_d), bgm_vol)
            final_vid = apply_audio(final_vid, CompositeAudioClip([final_vid.audio, bgm_mixed]) if final_vid.audio is not None else bgm_mixed)

        final_vid.write_videofile(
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


# ==============================================================================
# SOCIAL MEDIA SEARCH & DOWNLOAD (YT-DLP)
# ==============================================================================
def search_youtube_ytdlp(query: str, max_results: int = 6) -> list:
    import yt_dlp

    ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    results = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{query.strip()}", download=False)
        for entry in (info or {}).get("entries") or []:
            vid_id = entry.get("id") or ""
            url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
            if not url.startswith("http") and vid_id:
                url = f"https://www.youtube.com/watch?v={vid_id}"
            results.append({
                "title": entry.get("title") or "Untitled",
                "url": url,
                "duration": entry.get("duration") or 0,
                "uploader": entry.get("uploader") or "Creator",
                "thumbnail": entry.get("thumbnail") or (f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg" if vid_id else ""),
            })
    return results


def download_social_media(raw_url: str, media_kind: str = "video", prefix: str = "social") -> str:
    import yt_dlp

    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise ValueError("Empty URL.")
    os.makedirs("uploaded_studio_media", exist_ok=True)
    out_tmpl = os.path.join("uploaded_studio_media", f"{prefix}_{int(time.time())}.%(ext)s")
    attempts = (
        [
            {"format": "bv*[ext=mp4][height<=1080]+ba[ext=m4a]/bv*[height<=1080]+ba/b[ext=mp4]/b", "merge_output_format": "mp4"},
            {"format": "bestvideo+bestaudio/best", "merge_output_format": "mp4", "extractor_args": {"youtube": {"player_client": ["android", "web"]}}},
            {"format": "best", "extractor_args": {"youtube": {"player_client": ["ios", "android"]}}},
        ]
        if media_kind == "video"
        else [{"format": "bestaudio[ext=m4a]/bestaudio/best"}, {"format": "bestaudio/best", "extractor_args": {"youtube": {"player_client": ["android", "web"]}}}]
    )
    last_err = None
    for extra in attempts:
        try:
            with yt_dlp.YoutubeDL({"outtmpl": out_tmpl, "quiet": True, "no_warnings": True, "noplaylist": True, "nocheckcertificate": True, **extra}) as ydl:
                info = ydl.extract_info(cleaned, download=True)
                p = ydl.prepare_filename(info)
                if not os.path.exists(p):
                    base = os.path.splitext(p)[0]
                    for ext in (".mp4", ".webm", ".mkv", ".m4a", ".mp3"):
                        if os.path.exists(base + ext):
                            p = base + ext
                            break
                if os.path.exists(p) and os.path.getsize(p) > 4096:
                    return p
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Download failed: {last_err}")


# ==============================================================================
# URL / VIDEO FRAME EXTRACTOR (CHARACTER & REFERENCE PHOTOS)
# ==============================================================================
def extract_frames_from_video(video_path: str, num_frames: int = 4, out_dir: str = "uploaded_studio_media") -> list:
    """Extracts crisp evenly spaced frames from a downloaded YouTube/social or uploaded video."""
    if not video_path or not os.path.exists(video_path):
        return []
    os.makedirs(out_dir, exist_ok=True)
    vc = None
    paths = []
    try:
        vc = VideoFileClip(video_path)
        dur = float(vc.duration or 4.0)
        fracs = np.linspace(0.12, 0.85, max(1, int(num_frames)))
        stamp = int(time.time())
        for i, fr in enumerate(fracs):
            t_s = min(max(0.1, dur * float(fr)), max(0.1, dur - 0.1))
            arr = vc.get_frame(t_s)
            out_p = os.path.join(out_dir, f"extracted_{stamp}_{i}.png")
            Image.fromarray(arr).convert("RGB").save(out_p)
            paths.append(out_p)
        return paths
    finally:
        if vc is not None:
            try:
                vc.close()
            except Exception:
                pass


# ==============================================================================
# AI LIP-SYNC (SADTALKER FREE ZEROGPU SPACE)
# ==============================================================================
def apply_ai_lipsync(face_image_path: str, audio_path: str, out_mp4_path: str, hf_tokens: list = None) -> tuple:
    errors = []
    if not (face_image_path and os.path.exists(face_image_path) and audio_path and os.path.exists(audio_path)):
        return None, None, ["Missing face image or voiceover audio."]
    try:
        from gradio_client import Client, handle_file

        tok = hf_tokens[0] if hf_tokens else None
        for space_id in ["vinthony/SadTalker", "fffiloni/SadTalker"]:
            try:
                client = Client(space_id, hf_token=tok)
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
                errors.append(f"{space_id}: {exc}")
    except Exception as exc:
        errors.append(f"gradio_client: {exc}")
    return None, None, errors


# ==============================================================================
# BOOK, NOVEL & MOVIE SCREENPLAY WRITER + GENRE STORY LIBRARY
# ==============================================================================
STORIES_ROOT_DIR = "saved_stories"
WRITING_MODES = ["Book / Novel Chapter", "Movie / Web Series Screenplay", "Short Story"]
STORY_GENRES = {
    "Thriller / Suspense": "tense, fast-paced, paranoid, high-stakes",
    "Mafia / Crime Drama": "commanding, loyal vs betrayal, luxury shadows",
    "Sci-Fi / Cyberpunk": "futuristic, atmospheric, neon-lit, philosophical",
    "Romance / Emotional Drama": "warm, heartfelt, unspoken tension",
    "Horror / Supernatural": "eerie, creeping dread, atmospheric shadows",
    "Mythology / Epic Fantasy": "grand, poetic, ancient destiny, heroic",
    "Mystery / Detective": "observant, clever, puzzle-driven",
    "Motivational / Slice of Life": "inspiring, grounded, uplifting",
}


def save_story_to_genre_library(title: str, chapters: list) -> str:
    primary_genre = (chapters[0].get("genre") if chapters else None) or "Thriller / Suspense"
    genre_folder = os.path.join(STORIES_ROOT_DIR, _slugify(primary_genre))
    os.makedirs(genre_folder, exist_ok=True)
    fp = os.path.join(genre_folder, f"{_slugify(title)}.json")
    with open(fp, "w", encoding="utf-8") as f:
        json.dump({"title": title, "primary_genre": primary_genre, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "chapters": chapters}, f, ensure_ascii=False, indent=2)
    return fp


def list_saved_stories_by_genre(genre_filter: str = "All") -> list:
    if not os.path.exists(STORIES_ROOT_DIR):
        return []
    entries = []
    t_slug = _slugify(genre_filter) if genre_filter != "All" else None
    for root, _, files in os.walk(STORIES_ROOT_DIR):
        folder = os.path.basename(root)
        if t_slug and folder != t_slug:
            continue
        for fn in sorted(files):
            if fn.endswith(".json"):
                fp = os.path.join(root, fn)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    entries.append({
                        "path": fp,
                        "title": d.get("title", fn),
                        "genre": d.get("primary_genre", folder),
                        "updated_at": d.get("updated_at", ""),
                        "chapters": len(d.get("chapters", [])),
                        "words": sum(len((c.get("content") or "").split()) for c in d.get("chapters", [])),
                    })
                except Exception:
                    pass
    return sorted(entries, key=lambda x: x.get("updated_at", ""), reverse=True)


def generate_story_continuation(gemini_keys: list, title: str, genre: str, mode: str, draft: str, hint: str = "") -> str:
    tone = STORY_GENRES.get(genre, "cinematic and engaging")
    for gk in (gemini_keys or []):
        if not gk.strip():
            continue
        try:
            client = genai.Client(api_key=gk.strip())
            prompt = f"Continue this {genre} ({tone}) {mode} titled '{title}'. Direction: {hint or 'Raise tension naturally.'}\n\nDraft so far:\n{(draft or '')[-2500:]}\n\nWrite the next 1-2 paragraphs only."
            for m_id in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    r = client.models.generate_content(model=m_id, contents=prompt)
                    if r.text and r.text.strip():
                        return r.text.strip()
                except Exception:
                    continue
        except Exception:
            continue
    return f"The silence deepened as the truth began to surface. {hint.strip() or 'Every choice from this moment forward would change everything.'}"


def generate_story_suggestions(gemini_keys: list, title: str, genre: str, mode: str, draft: str) -> list:
    for gk in (gemini_keys or []):
        if not gk.strip():
            continue
        try:
            client = genai.Client(api_key=gk.strip())
            prompt = f"Give 3 short plot twist or scene ideas for a {genre} {mode} titled '{title}'. Draft:\n{(draft or '')[-1800:]}\nReturn JSON array of objects with keys 'type' and 'idea' only."
            r = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            raw = (r.text or "").strip()
            if raw.startswith("```"):
                raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
            data = json.loads(raw)
            if isinstance(data, list) and data:
                return data[:3]
        except Exception:
            pass
    return [
        {"type": "Plot Twist", "idea": f"An unexpected ally in this {genre} story reveals a hidden motive."},
        {"type": "Character Conflict", "idea": "Force the main character to choose between loyalty and survival."},
        {"type": "Cinematic Beat", "idea": "Cut to a quiet close-up right before the biggest reveal."},
    ]


# ==============================================================================
# AUTO-ANALYZE IMAGE / EXTRACTED VIDEO FRAME INTO CHARACTER & PLACE
# ==============================================================================
def analyze_frame_to_character_and_place(frame_path: str, gemini_keys: list) -> dict:
    """Uses Gemini Vision to extract Character Face/Outfit, Emotion, and Background Place from any image/video frame."""
    if not frame_path or not os.path.exists(frame_path):
        return {}
    for gk in (gemini_keys or []):
        if not gk.strip():
            continue
        try:
            client = genai.Client(api_key=gk.strip())
            with Image.open(frame_path) as im:
                rgb_im = im.convert("RGB")
            prompt = (
                "Analyze this movie/animation frame. Return ONLY valid JSON (no markdown) with keys:\n"
                "- \"character_name\": short name or role\n"
                "- \"face\": detailed face, hair, age description\n"
                "- \"outfit\": detailed clothing description\n"
                "- \"emotion\": character emotion/expression\n"
                "- \"place\": detailed background location, weather, and lighting\n"
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=[rgb_im, prompt])
            raw = (resp.text or "").strip()
            if raw.startswith("```"):
                raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    return {}


# ==============================================================================
# PHOTO COLLAGE MAKER (2-GRID, 3-GRID, 4-GRID, 6-GRID)
# ==============================================================================
COLLAGE_LAYOUTS = [
    "2-Grid Side-by-Side",
    "2-Grid Top-Bottom",
    "3-Grid Story",
    "4-Grid Square",
    "6-Grid Reel",
]


def build_photo_collage(
    image_paths: list,
    layout: str,
    target_w: int = 1080,
    target_h: int = 1080,
    gap: int = 12,
    bg_color: tuple = (15, 20, 32),
) -> Image.Image:
    """Composes uploaded photos into a clean, border-gapped collage."""
    valid = [p for p in image_paths if os.path.exists(p)]
    if not valid:
        return Image.new("RGB", (target_w, target_h), bg_color)

    canvas = Image.new("RGB", (target_w, target_h), bg_color)
    g = max(0, int(gap))

    def _place(idx_img, x, y, w, h):
        p = valid[idx_img % len(valid)]
        with Image.open(p) as im:
            cell = ensure_exact_size(im.convert("RGB"), max(10, int(w)), max(10, int(h)), bg_mode="Crop Fill")
        canvas.paste(cell, (int(x), int(y)))

    if layout == "2-Grid Side-by-Side":
        cw = (target_w - 3 * g) // 2
        ch = target_h - 2 * g
        _place(0, g, g, cw, ch)
        _place(1, 2 * g + cw, g, cw, ch)
    elif layout == "2-Grid Top-Bottom":
        cw = target_w - 2 * g
        ch = (target_h - 3 * g) // 2
        _place(0, g, g, cw, ch)
        _place(1, g, 2 * g + ch, cw, ch)
    elif layout == "3-Grid Story":
        cw = target_w - 2 * g
        top_h = int((target_h - 3 * g) * 0.52)
        bot_h = target_h - 3 * g - top_h
        half_w = (target_w - 3 * g) // 2
        _place(0, g, g, cw, top_h)
        _place(1, g, 2 * g + top_h, half_w, bot_h)
        _place(2, 2 * g + half_w, 2 * g + top_h, half_w, bot_h)
    elif layout == "6-Grid Reel":
        cols, rows = 2, 3
        cw = (target_w - (cols + 1) * g) // cols
        ch = (target_h - (rows + 1) * g) // rows
        for r in range(rows):
            for c in range(cols):
                _place(r * cols + c, g + c * (cw + g), g + r * (ch + g), cw, ch)
    else:  # 4-Grid Square
        cols, rows = 2, 2
        cw = (target_w - (cols + 1) * g) // cols
        ch = (target_h - (rows + 1) * g) // rows
        for r in range(rows):
            for c in range(cols):
                _place(r * cols + c, g + c * (cw + g), g + r * (ch + g), cw, ch)

    return canvas


# ==============================================================================
# URL + INSTRUCTION -> AUTO STORY, CHARACTERS & SCENES
# ==============================================================================
def build_project_from_url_and_instruction(
    url_or_topic: str,
    instruction: str,
    art_style_name: str,
    gemini_keys: list,
    num_scenes: int = 4,
) -> tuple:
    """Downloads URL frames (if URL given), analyzes character/place, and builds full script & cast."""
    extracted_frames = []
    frame_info = {}
    cleaned = (url_or_topic or "").strip()

    if cleaned.startswith("http://") or cleaned.startswith("https://"):
        try:
            vp = download_social_media(cleaned, media_kind="video", prefix="url_dir")
            extracted_frames = extract_frames_from_video(vp, num_frames=num_scenes)
            if extracted_frames:
                frame_info = analyze_frame_to_character_and_place(extracted_frames[0], gemini_keys)
        except Exception:
            pass

    combined_prompt = (
        f"User Instruction: {instruction.strip() or 'Create a viral engaging story reel.'}\n"
        f"Source URL/Topic: {cleaned}\n"
        f"Detected Character: {frame_info.get('character_name', '')} ({frame_info.get('face', '')}, {frame_info.get('outfit', '')})\n"
        f"Detected Setting: {frame_info.get('place', '')}"
    )
    cast_out, scenes_out, src = generate_story_and_cast(
        gemini_keys=gemini_keys,
        one_liner=combined_prompt,
        genre_name=list(GENRE_PRESETS.keys())[0],
        art_style_name=art_style_name,
        num_scenes=num_scenes,
    )
    if extracted_frames and cast_out:
        cast_out[0]["ref_photo"] = extracted_frames[0]
        if frame_info.get("face"):
            cast_out[0]["face"] = frame_info["face"]
        if frame_info.get("outfit"):
            cast_out[0]["outfit"] = frame_info["outfit"]

    return cast_out, scenes_out, extracted_frames, src
