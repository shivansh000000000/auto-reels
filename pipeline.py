import base64
import json
import os
import re
import wave
from datetime import datetime, timezone
from pathlib import Path

import requests
from google import genai

# --- Configuration ---
HISTORY_FILE = Path("history.json")
PUBLIC_DIR = Path("public")
SCENES_DIR = PUBLIC_DIR / "scenes"
AUDIO_FILE = PUBLIC_DIR / "voiceover.wav"
DATA_FILE = PUBLIC_DIR / "reel_data.json"
META_FILE = Path("out_meta.json")

CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"
CF_MAX_PROMPT_LEN = 2048
CF_STEPS = 4
FPS = 30

# Locked visual identity prepended to EVERY image prompt.
# Avoids the words "Kiko" and "mascot" so FLUX never draws a fox/dog.
CHARACTER_LOCK = (
    "Clean stylized 2D comic-illustrated animation frame of a 19-year-old human Indian boy, "
    "warm brown skin, messy short black hair, round black-rimmed glasses, wearing a mustard yellow "
    "hoodie (#F6C445) in a warm sunset / moody midnight navy (#1F2A5A) Indian rooftop, street, or "
    "neighborhood setting with expressive emotional lighting. "
    "Human boy only, no animals, no animal ears, no text, no watermark. Scene: "
)

MOTIONS = [
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "dramatic_shake",
    "slow_drift",
]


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
    avoid_list = ", ".join(recent_topics[-15:]) if recent_topics else "none yet"

    prompt = f"""
You are the writer for "Kiko Ki Kahani" (@kikokikahani), an Instagram Reels storytelling page
for young adults (18-25) in India.

Write ONE original, emotionally powerful, poetic Hinglish monologue **STRICTLY FOR AN INSTAGRAM REEL**
(do NOT write a YouTube script, blog post, or podcast—make it punchy, scroll-stopping, visual, and
built specifically for vertical short-form Reel viewing).

Creative freedom:
- You are NOT bound to rigid timestamps or a formulaic checklist—let the emotion and pacing breathe naturally.
- Capture the raw, relatable, introspective Indian storytelling vibe (like "Maine bas itna dekha hai..."),
  using poetic repetition (for example repeating "Maine dekha hai...", "Log kehte hain...", or "Kabhi mehsoos kiya hai...")
  to build emotional weight about real life, friendships, family, love, dreams, silence, or growing up.
- End on a memorable, lingering final line that hits hard (keep it natural and authentic to a Reel).

Avoid repeating these recent topics: {avoid_list}

Return ONLY valid JSON (no markdown fences) with this exact schema:
{{
  "topic": "Short internal topic label",
  "title": "Short scroll-stopping Hinglish top hook (max 45 chars, e.g. 'Maine bas itna dekha hai')",
  "caption": "Relatable 1-2 line Hinglish caption ending with a soft question for comments + 5 hashtags including #KikoKiKahani",
  "narration_tts": "Complete spoken Hinglish monologue written strictly for an Instagram Reel. Use Devanagari Hindi for Hindi words and English letters for natural English words. Raw, poetic, deep, conversational, not robotic or preachy.",
  "scenes": [
    {{
      "caption": "Short 4-7 word Hinglish subtitle phrase matching that line",
      "image_prompt": "Describe ONLY the boy's pose, facial expression, action, and Indian setting (e.g. 'standing alone on a rooftop at sunset looking over city lights, calm determined face, warm orange and purple sky'). Do NOT mention any character name, mascot, animal, or text.",
      "motion": "one of: zoom_in, zoom_out, pan_left, pan_right, tilt_up, dramatic_shake, slow_drift"
    }}
  ]
}}

Rules:
- Provide 8 to 10 scenes that match the emotional flow of the narration line by line.
- Keep every "image_prompt" under 220 characters describing ONLY pose, expression, and setting.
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
        "speaker": "shubh_enhi_ads",
        "pace": 0.96,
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
    print(f"Generated voiceover via Sarvam AI ({duration_sec:.2f}s).")
    return duration_sec


def generate_images_cloudflare(scenes: list[dict]) -> list[dict]:
    account_id = os.environ["CF_ACCOUNT_ID"].strip()
    api_token = os.environ["CF_API_TOKEN"].strip()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CF_MODEL}"
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }

    fallback_scenes = [
        "standing on a sunlit rooftop overlooking a quiet Indian city skyline at sunset, warm orange sky",
        "sitting at a wooden desk by an open window with a ceramic chai mug and notebook, calm afternoon light",
        "walking down a peaceful tree-lined Indian street during golden hour, soft warm shadows",
        "looking out over a balcony railing at evening city lights, serene thoughtful mood",
    ]

    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    output_scenes = []

    for idx, scene in enumerate(scenes):
        raw_prompt = str(scene.get("image_prompt", "")).strip()
        raw_prompt = re.sub(r"\b(kiko|mascot)\b", "", raw_prompt, flags=re.IGNORECASE).strip()
        if not raw_prompt:
            raw_prompt = fallback_scenes[idx % len(fallback_scenes)]

        full_prompt = f"{CHARACTER_LOCK}{raw_prompt}"[:CF_MAX_PROMPT_LEN]
        img_bytes = None

        for attempt in range(2):
            payload = {
                "prompt": full_prompt,
                "steps": CF_STEPS,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=90)

            if resp.ok:
                content_type = resp.headers.get("Content-Type", "")
                if "application/json" in content_type:
                    body = resp.json()
                    b64_img = body.get("result", {}).get("image") or body.get("image")
                    if not b64_img:
                        raise RuntimeError(f"Cloudflare returned no image for scene {idx + 1}: {body}")
                    img_bytes = base64.b64decode(b64_img)
                else:
                    img_bytes = resp.content
                break

            if attempt == 0 and ("8007" in resp.text or "NSFW" in resp.text):
                print(f"NSFW false positive on scene {idx + 1}, retrying with safe fallback prompt...")
                safe_scene = fallback_scenes[idx % len(fallback_scenes)]
                full_prompt = f"{CHARACTER_LOCK}{safe_scene}"[:CF_MAX_PROMPT_LEN]
                continue

            print(f"CLOUDFLARE ERROR [scene {idx + 1}]: {resp.status_code} {resp.text}")
            resp.raise_for_status()

        img_path = SCENES_DIR / f"scene_{idx}.jpg"
        img_path.write_bytes(img_bytes)

        motion = scene.get("motion", MOTIONS[idx % len(MOTIONS)])
        if motion not in MOTIONS:
            motion = MOTIONS[idx % len(MOTIONS)]

        output_scenes.append(
            {
                "file": f"scenes/scene_{idx}.jpg",
                "caption": scene.get("caption", ""),
                "motion": motion,
            }
        )
        print(f"Generated scene image {idx + 1}/{len(scenes)} via Cloudflare FLUX.1 Schnell.")

    return output_scenes


def main() -> None:
    history = load_history()
    recent_topics = [item.get("topic", "") for item in history if isinstance(item, dict)]

    plan = generate_plan(recent_topics)
    print(f"Generated script for topic: {plan.get('topic')}")

    duration_sec = generate_voiceover_sarvam(plan["narration_tts"])
    duration_in_frames = max(300, int((duration_sec + 0.6) * FPS))

    scenes_data = generate_images_cloudflare(plan["scenes"])

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    reel_data = {
        "title": plan["title"],
        "audio": "voiceover.wav",
        "fps": FPS,
        "duration_in_seconds": round(duration_sec + 0.6, 2),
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
