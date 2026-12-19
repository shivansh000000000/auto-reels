import base64
import json
import os
import time
import requests
from google import genai
from google.genai import types

# Change this single line (or pass via env) for a new topic anytime
STORY_TOPIC = os.environ.get(
    "STORY_TOPIC",
    "Log tabhi sunte hain jab tum chup ho kar mehnat karte ho — late-night overthinking to self-belief",
)

NUM_SCENES = 8  # 8 fresh images per 25-32s Reel (~3.5s per cut)

ALLOWED_MOTIONS = [
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "dramatic_shake",
    "slow_drift",
]

BGM_MOODS = {
    "lofi_beat.mp3": "soft chill lo-fi Rhodes/keys beat (quiet hustle, study desk, focus)",
    "sad_piano.mp3": "gentle emotional solo piano (late-night overthinking, regret, harsh reality)",
    "acoustic_guitar.mp3": "uplifting acoustic guitar (warm storytelling, friendship, hope)",
    "cinematic_piano.mp3": "warm electric guitar and ambient pads (motivation, mindset shift)",
    "indian_flute.mp3": "deep reflective ambient piano (life lessons, quiet wisdom, closure)",
}

KIKO_STYLE = (
    "flat 2D vector storybook illustration, vertical 9:16 composition, "
    "cute young brown monkey mascot named Kiko wearing a dark navy hoodie (#1f2a5a), "
    "mustard yellow scarf (#f6c445), brown fur (#8a5a3a), two small hair tufts, "
    "thick dark-brown outlines (#2b1b16), warm sunset or moody midnight lighting, "
    "clean full-bleed background, no text, no watermarks, no borders"
)


def get_uploaded_bgm():
    folder = "public/bgm"
    if not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(".mp3"))


def generate_plan(bgm_files):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    if bgm_files:
        bgm_list = [f"{f}: {BGM_MOODS.get(f, 'instrumental')}" for f in bgm_files]
        bgm_block = "Available BGM:\n- " + "\n- ".join(bgm_list)
    else:
        bgm_block = "No BGM available."

    prompt = f"""
You write viral, high-retention Hinglish storytelling Reels starring a mascot named Kiko.
Topic: {STORY_TOPIC}
{bgm_block}

Allowed animation motions for scenes: {json.dumps(ALLOWED_MOTIONS)}

Return ONLY valid JSON with this exact schema:
{{
  "hook_bar": "short catchy top bar title in Roman Hinglish (max 6 words, 1 emoji)",
  "seo_title": "catchy YouTube Shorts title under 65 characters",
  "seo_caption": "2-line engaging Hinglish caption with 4 relevant hashtags",
  "narration_roman": "full 25-32 second spoken script (65-80 words) in Roman Hinglish for on-screen captions",
  "narration_tts": "exact same script written with Hindi words in Devanagari and English words in English for best Sarvam AI pronunciation",
  "bgm_file": "exact filename from Available BGM that best fits the mood, or empty string",
  "scenes": [
    {{
      "prompt": "short English visual description of what Kiko is doing in this scene",
      "motion": "one motion from Allowed animation motions that matches the emotion of this scene"
    }}
  ]
}}
Create exactly {NUM_SCENES} items inside "scenes", progressing from hook -> struggle -> turning point -> closure.
"""
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.8,
                ),
            )
            return json.loads(response.text)
        except Exception as e:
            if attempt == 3:
                raise
            print(f"Gemini retry {attempt + 1}/4: {e}")
            time.sleep(3 * (attempt + 1))


def generate_voice_sarvam(text_tts):
    os.makedirs("public", exist_ok=True)
    url = "https://api.sarvam.ai/text-to-speech"
    headers = {
        "api-subscription-key": os.environ["SARVAM_API_KEY"],
        "Content-Type": "application/json",
    }
    payload = {
        "text": text_tts,
        "target_language_code": "hi-IN",
        "model": "bulbul:v4-flash",
        "pace": 1.0,
        "output_audio_codec": "mp3",
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    audio_b64 = resp.json()["audios"][0]
    with open("public/voice.mp3", "wb") as f:
        f.write(base64.b64decode(audio_b64))
    print("Generated natural Hinglish voiceover via Sarvam AI (bulbul:v4-flash).")


def generate_images_cloudflare(scenes_plan):
    out_dir = "public/scenes"
    os.makedirs(out_dir, exist_ok=True)
    account_id = os.environ["CF_ACCOUNT_ID"]
    token = os.environ["CF_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    headers = {"Authorization": f"Bearer {token}"}

    rendered_scenes = []
    for i, item in enumerate(scenes_plan[:NUM_SCENES], start=1):
        full_prompt = f"{item['prompt']}, {KIKO_STYLE}"
        resp = requests.post(
            url,
            headers=headers,
            json={"prompt": full_prompt, "steps": 6},
            timeout=90,
        )
        resp.raise_for_status()
        img_b64 = resp.json()["result"]["image"]
        filename = f"auto_{i:02d}.jpg"
        with open(os.path.join(out_dir, filename), "wb") as f:
            f.write(base64.b64decode(img_b64))

        motion = item.get("motion", "zoom_in")
        if motion not in ALLOWED_MOTIONS:
            motion = "zoom_in"

        rendered_scenes.append({
            "file": f"scenes/{filename}",
            "motion": motion,
        })
        print(f"Generated scene {i}/{len(scenes_plan[:NUM_SCENES])}: {filename} ({motion})")

    return rendered_scenes


def estimate_word_timings(narration_roman, duration_sec):
    words_list = narration_roman.split()
    if not words_list:
        return []
    step = duration_sec / len(words_list)
    return [
        {"word": w, "start": round(i * step, 3), "end": round((i + 1) * step, 3)}
        for i, w in enumerate(words_list)
    ]


def main():
    bgm_files = get_uploaded_bgm()
    plan = generate_plan(bgm_files)

    generate_voice_sarvam(plan["narration_tts"])
    scenes_data = generate_images_cloudflare(plan["scenes"])

    est_duration = max(round(len(plan["narration_roman"].split()) / 2.4 + 0.8, 2), 18.0)
    words = estimate_word_timings(plan["narration_roman"], est_duration)

    chosen_bgm = plan.get("bgm_file", "")
    if chosen_bgm not in bgm_files:
        chosen_bgm = bgm_files[0] if bgm_files else ""

    data = {
        "hookBar": plan["hook_bar"],
        "narration": plan["narration_roman"],
        "scenes": scenes_data,
        "bgmFile": f"bgm/{chosen_bgm}" if chosen_bgm else "",
        "words": words,
        "durationSeconds": est_duration,
    }

    os.makedirs("src", exist_ok=True)
    with open("src/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    with open("out_meta.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "title": plan["seo_title"],
                "caption": plan["seo_caption"],
                "bgm_used": chosen_bgm,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Done! {len(scenes_data)} animated scenes, BGM: {chosen_bgm or 'none'}, Est duration: {est_duration}s")


if __name__ == "__main__":
    main()
