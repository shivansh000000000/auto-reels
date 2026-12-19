import base64
import json
import os
import re
import wave
from datetime import datetime, timezone
from pathlib import Path

import requests
from google import genai
from google.genai import types

# --- Configuration ---
HISTORY_FILE = Path("history.json")
PUBLIC_DIR = Path("public")
SCENES_DIR = PUBLIC_DIR / "scenes"
AUDIO_FILE = PUBLIC_DIR / "voiceover.wav"
DATA_FILE = PUBLIC_DIR / "reel_data.json"
META_FILE = Path("out_meta.json")

# Gemini Developer API image generation model (via generate_content)
IMAGE_MODEL = "gemini-nano-banana-2.1"
FPS = 30

SARVAM_SPEAKER = os.environ.get("SARVAM_SPEAKER", "shubh_enhi_ads").strip()

STYLE_LOCK = (
    "A cozy, warm, nostalgic 2D stylized paper-cutout collage illustration and textured storybook aesthetic. "
    "Subtle torn-paper edge layers, soft paper grain, warm golden hour and sunset Indian lighting, "
    "rich vintage palette with soft amber, terracotta, and deep navy. Expressive, emotional, and cinematic handcrafted feel. "
    "Clear central subject, zero text, zero watermark, zero logos, no typography. Scene: "
)

MOTIONS = ["gentle_bob", "slow_zoom", "soft_sway", "lean_in"]


def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_history(history: list) -> None:
    HISTORY_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def get_wav_duration_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate)


def generate_plan(recent_topics: list[str]) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    avoid_list = ", ".join(recent_topics[-25:]) if recent_topics else "none yet"

    prompt = f"""
You are a senior Hindi/Hinglish storyteller writing for "Kiko Ki Kahani" (@kikokikahani),
an Instagram Reels page built around nostalgic, deeply relatable storytelling for 18-26 year olds in India.

Pick ONE nostalgic cartoon, game, childhood character, or 2010s memory that Indians grew up with—rotate freely across
topics like: Oggy and the Cockroaches, Mr. Bean & his teddy, Chhota Bheem / Dholakpur, Doraemon / Nobita, Shinchan / Shiro,
Clash of Clans Builder, Tom & Jerry, Ben 10, Pokémon, Courage the Cowardly Dog, Power Rangers, old Nokia games,
cyber cafes, school last bench, childhood cricket bat, evening TV cartoons, etc.

Avoid repeating these recent topics: {avoid_list}

STORYTELLING FORMULA:
1. Start with that familiar nostalgic character, sidekick, or childhood memory.
2. Describe the quiet, overlooked effort, loyalty, or joy we took completely for granted back then.
3. Slowly shift into a quiet ache—we grew up, closed the screen, and moved on.
4. End on ONE sharp, simple real-life parallel ("Bilkul un logon ki tarah jinke paas hum saalon se laute nahi...").

VOICE & HINDI ACCURACY RULES:
- Calm, intimate, reflective—like a real human talking softly late at night.
- Write `narration_tts` in clean, natural spoken Devanagari Hindi (keep only simple everyday English nouns in English letters if needed, or write them clearly in Devanagari so TTS pronounces them smoothly).
- ZERO grammar mistakes: double-check gender agreement (था/थी, रहा/रही, करता/करती), plural forms, and every matra.
- Use clean commas (`,`) and purna virams (`।`) for breathing pauses. Do NOT spam `...` (it sounds glitchy in TTS).
- BANNED: fairy-tale morals, "believe in yourself", "time heals", childish rhymes, or generic motivational quotes.

Return ONLY valid JSON (no markdown fences) with this exact schema:
{{
  "topic": "Short topic label (e.g. 'Mr Bean Teddy', 'Doraemon Pocket', 'Oggy House')",
  "title": "Short nostalgic hook (max 42 chars, e.g. 'Hum sabne usse bhula diya')",
  "caption": "2-line emotional Hinglish caption ending with a soft question for comments + 5 hashtags including #KikoKiKahani",
  "narration_tts": "Complete spoken Hindi/Hinglish monologue (95-115 words) written cleanly for voiceover with commas and '।' pauses.",
  "scenes": [
    {{
      "caption": "Short 2-4 word Hinglish subtitle phrase matching this beat",
      "highlight_word": "ONE word from caption to highlight in red",
      "image_prompt": "Describe a nostalgic, copyright-safe visual metaphor or cozy stylized scene matching this exact line (e.g. 'a small stitched brown teddy bear sitting alone on a wooden windowsill in warm afternoon sunlight'). Keep it simple, warm, and free of text.",
      "motion": "one of: gentle_bob, slow_zoom, soft_sway, lean_in"
    }}
  ]
}}

Rules:
- Provide 8 to 10 scenes covering the full monologue evenly.
- Make sure `highlight_word` appears inside `caption`.
- Keep every `image_prompt` under 200 characters.
"""

    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw = resp.text.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    plan = json.loads(raw)

    if "scenes" not in plan or len(plan["scenes"]) < 5:
        raise ValueError(f"Expected at least 5 scenes from Gemini, got {len(plan.get('scenes', []))}")
    return plan


def polish_hindi_narration(narration_tts: str) -> str:
    """Dedicated proofreading pass so Sarvam AI reads clean, error-free Hindi."""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    proof_prompt = f"""
You are a native Hindi copy-editor and voiceover director.
Proofread and polish this voiceover script so that a Hindi TTS voice reads it smoothly with zero mistakes:

1. Fix ANY Hindi grammar error, wrong matra, nukta, or gender/verb agreement (था/थी, रहा/रही, करता/करती, अपना/अपनी).
2. Replace awkward literal translations or weird spellings with natural, everyday spoken Hindi.
3. Replace excessive ellipses (`...`) with clean commas (`,`) or purna virams (`।`) for natural breathing pauses.
4. Keep the exact same meaning, emotion, and word count—do NOT add extra intro/outro lines.
5. Return ONLY the final polished script text (no quotes, no explanations, no markdown).

Script:
{narration_tts}
"""
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=proof_prompt,
    )
    polished = resp.text.strip().strip('"').strip("'")
    polished = re.sub(r"\.{2,}", "।", polished)
    polished = re.sub(r"\s+", " ", polished).strip()
    return polished or narration_tts


def generate_voiceover_sarvam(narration_tts: str) -> float:
    api_key = os.environ["SARVAM_API_KEY"].strip()
    url = "https://api.sarvam.ai/text-to-speech"
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": narration_tts[:2500],
        "target_language_code": "hi-IN",
        "model": "bulbul:v4-flash",
        "speaker": SARVAM_SPEAKER,
        "pace": 0.92,
        "pitch": 0.0,
        "loudness": 1.0,
        "speech_sample_rate": 22050,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=90)
    if not resp.ok:
        print(f"SARVAM ERROR: {resp.status_code} {resp.text}")
        resp.raise_for_status()

    data = resp.json()
    audios = data.get("audios") or []
    if not audios:
        raise RuntimeError(f"Sarvam AI returned no audio: {data}")

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_FILE.write_bytes(base64.b64decode(audios[0]))
    duration_sec = get_wav_duration_seconds(AUDIO_FILE)
    print(f"Generated voiceover via Sarvam AI ({duration_sec:.2f}s, speaker={SARVAM_SPEAKER}).")
    return duration_sec


def extract_image_bytes(response) -> bytes | None:
    """Safely extract raw image bytes from a generate_content response."""
    parts = getattr(response, "parts", None)
    if not parts and getattr(response, "candidates", None):
        parts = response.candidates[0].content.parts
    for part in parts or []:
        inline = getattr(part, "inline_data", None)
        if inline and getattr(inline, "data", None):
            data = inline.data
            if isinstance(data, str):
                return base64.b64decode(data)
            return bytes(data)
    return None


def generate_images_gemini(scenes: list[dict]) -> list[dict]:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    output_scenes = []

    fallback_scenes = [
        "a vintage CRT television glowing softly in a cozy Indian living room at dusk",
        "a warm wooden study desk with an old notebook, pencil, and cup of chai by the window",
        "a nostalgic sunlit rooftop overlooking quiet city rooftops during golden hour",
        "an empty wooden bench under a large tree with soft afternoon paper-cutout leaves",
    ]

    for idx, scene in enumerate(scenes):
        raw_prompt = str(scene.get("image_prompt", "")).strip()
        if not raw_prompt:
            raw_prompt = fallback_scenes[idx % len(fallback_scenes)]

        full_prompt = f"{STYLE_LOCK}{raw_prompt}"
        img_bytes = None

        for attempt in range(2):
            print(f"Generating image {idx + 1}/{len(scenes)} via {IMAGE_MODEL}...")
            response = client.models.generate_content(
                model=IMAGE_MODEL,
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(
                        aspect_ratio="9:16",
                    ),
                ),
            )
            img_bytes = extract_image_bytes(response)
            if img_bytes:
                break
            if attempt == 0:
                print(f"No image returned for scene {idx + 1}, retrying with safe fallback prompt...")
                full_prompt = f"{STYLE_LOCK}{fallback_scenes[idx % len(fallback_scenes)]}"

        if not img_bytes:
            raise RuntimeError(f"Gemini ({IMAGE_MODEL}) returned no image data for scene {idx + 1}")

        img_path = SCENES_DIR / f"scene_{idx}.jpg"
        img_path.write_bytes(img_bytes)

        motion = str(scene.get("motion", MOTIONS[idx % len(MOTIONS)])).strip().lower()
        if motion not in MOTIONS:
            motion = MOTIONS[idx % len(MOTIONS)]

        output_scenes.append(
            {
                "file": f"scenes/scene_{idx}.jpg",
                "caption": str(scene.get("caption", "")).strip(),
                "highlight_word": str(scene.get("highlight_word", "")).strip(),
                "motion": motion,
            }
        )
        print(f"Successfully generated scene image {idx + 1}/{len(scenes)}.")

    return output_scenes


def main() -> None:
    history = load_history()
    recent_topics = [item.get("topic", "") for item in history if isinstance(item, dict)]

    plan = generate_plan(recent_topics)
    print(f"Generated nostalgic script for topic: {plan.get('topic')}")

    clean_narration = polish_hindi_narration(plan["narration_tts"])
    print("Proofread Hindi narration for clean TTS delivery.")

    duration_sec = generate_voiceover_sarvam(clean_narration)
    duration_in_frames = max(300, int((duration_sec + 1.0) * FPS))

    scenes_data = generate_images_gemini(plan["scenes"])

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    reel_data = {
        "title": plan["title"],
        "audio": "voiceover.wav",
        "fps": FPS,
        "duration_in_seconds": round(duration_sec + 1.0, 2),
        "duration_in_frames": duration_in_frames,
        "scenes": scenes_data,
    }
    DATA_FILE.write_text(json.dumps(reel_data, indent=2, ensure_ascii=False), encoding="utf-8")

    meta = {
        "topic": plan["topic"],
        "title": plan["title"],
        "caption": plan["caption"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    history.append(meta)
    save_history(history)
    print(f"Saved reel_data.json ({duration_in_frames} frames @ {FPS}fps), out_meta.json, and history.json.")


if __name__ == "__main__":
    main()
