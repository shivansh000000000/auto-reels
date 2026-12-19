import base64
import json
import os
import re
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


def generate_plan(recent_topics: list[str]) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    avoid_list = ", ".join(recent_topics[-15:]) if recent_topics else "none yet"

    prompt = f"""
You are the head writer for "Kiko Ki Kahani" (@kikokikahani), an Instagram Reels storytelling page
featuring Kiko, a relatable 19-year-old Indian boy mascot (stylized 3D animated character, warm
Indian skin tone, messy dark hair, round glasses, mustard yellow hoodie `#F6C445` over midnight navy
`#1F2A5A` vibes, cozy late-night room or Indian city street backgrounds).

Create ONE viral, high-retention 30-35 second Hinglish storytelling Reel.
Avoid repeating these recent topics: {avoid_list}

Return ONLY valid JSON (no markdown fences) with this exact schema:
{{
  "topic": "Short internal topic label",
  "title": "Punchy Hinglish hook title (max 60 chars)",
  "caption": "Relatable 2-line Hinglish caption ending with a question + 5 relevant hashtags including #KikoKiKahani",
  "narration_tts": "Natural Hinglish voiceover script using Devanagari Hindi for Hindi words and English letters for English words (e.g. 'कभी सोचा है कि late night overthinking इतनी loud क्यों होती है?'), 65-85 words total.",
  "scenes": [
    {{
      "caption": "Short 4-7 word Hinglish subtitle phrase for this scene",
      "image_prompt": "Detailed visual description of Kiko (19yo Indian boy, mustard hoodie, round glasses, stylized 3D animated Pixar-inspired illustration, vertical 9:16 composition, moody midnight navy and coral lighting, no text in image)",
      "motion": "one of: zoom_in, zoom_out, pan_left, pan_right, tilt_up, dramatic_shake, slow_drift"
    }}
  ]
}}

Rules:
- Provide EXACTLY 8 scenes in "scenes".
- Keep every "image_prompt" under 350 characters and describe NO text, words, or watermarks inside the image.
- Keep "narration_tts" emotionally engaging, warm, and aimed at young adults (18-25), NOT kids.
"""

    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw = resp.text.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    plan = json.loads(raw)

    if "scenes" not in plan or len(plan["scenes"]) != 8:
        raise ValueError(f"Expected 8 scenes from Gemini, got {len(plan.get('scenes', []))}")
    return plan


def generate_voiceover_sarvam(narration_tts: str) -> None:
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
        "pace": 1.0,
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
    print("Generated natural Hinglish voiceover via Sarvam AI (bulbul:v4-flash).")


def generate_images_cloudflare(scenes: list[dict]) -> list[dict]:
    account_id = os.environ["CF_ACCOUNT_ID"].strip()
    api_token = os.environ["CF_API_TOKEN"].strip()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CF_MODEL}"
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }

    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    output_scenes = []

    for idx, scene in enumerate(scenes):
        prompt = str(scene.get("image_prompt", "")).strip()
        if not prompt:
            prompt = "19-year-old Indian boy mascot in mustard yellow hoodie and round glasses, stylized 3D animated illustration, moody midnight navy lighting, vertical composition"
        prompt = prompt[:CF_MAX_PROMPT_LEN]

        # Only send parameters supported by @cf/black-forest-labs/flux-1-schnell
        payload = {
            "prompt": prompt,
            "steps": CF_STEPS,
        }

        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        if not resp.ok:
            print(f"CLOUDFLARE ERROR [scene {idx + 1}]: {resp.status_code} {resp.text}")
            resp.raise_for_status()

        content_type = resp.headers.get("Content-Type", "")
        img_bytes = None

        if "application/json" in content_type:
            body = resp.json()
            b64_img = body.get("result", {}).get("image") or body.get("image")
            if not b64_img:
                raise RuntimeError(f"Cloudflare returned no image for scene {idx + 1}: {body}")
            img_bytes = base64.b64decode(b64_img)
        else:
            img_bytes = resp.content

        img_path = SCENES_DIR / f"scene_{idx}.jpg"
        img_path.write_bytes(img_bytes)

        motion = scene.get("motion", MOTIONS[idx % len(MOTIONS)])
        if motion not in MOTIONS:
            motion = MOTIONS[idx % len(MOTIONS)]

        output_scenes.append(
            {
                "image": f"scenes/scene_{idx}.jpg",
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

    generate_voiceover_sarvam(plan["narration_tts"])
    scenes_data = generate_images_cloudflare(plan["scenes"])

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    reel_data = {
        "title": plan["title"],
        "audio": "voiceover.wav",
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
    print("Saved reel_data.json, out_meta.json, and updated history.json.")


if __name__ == "__main__":
    main()
