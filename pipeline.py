import asyncio
import json
import os
import time
import edge_tts
from google import genai
from google.genai import types

# Change this single line whenever you want a Reel on a new topic
STORY_TOPIC = "Log tabhi sunte hain jab tum chup ho kar mehnat karte ho — late-night overthinking to self-belief"

VOICE = "hi-IN-MadhurNeural"
VOICE_RATE = "-6%"

# Actual mood descriptions so Gemini picks the right track from public/bgm/
BGM_MOODS = {
    "lofi_beat.mp3": "soft chill lo-fi Rhodes/keys beat (best for quiet hustle, study desk, focus, self-improvement)",
    "sad_piano.mp3": "gentle emotional solo piano (best for late-night overthinking, regret, harsh reality, emotional hook)",
    "acoustic_guitar.mp3": "uplifting acoustic guitar with light harmonies (best for warm storytelling, friendship, nostalgia, hope)",
    "cinematic_piano.mp3": "warm electric guitar and atmospheric pads (best for motivation, mindset shift, rising determination)",
    "indian_flute.mp3": "deep reflective ambient piano (best for deep life lessons, quiet wisdom, emotional closure)",
}


def get_uploaded_scenes():
    folder = "public/scenes"
    valid_ext = (".png", ".jpg", ".jpeg", ".webp")
    if not os.path.isdir(folder):
        raise FileNotFoundError("public/scenes folder not found. Upload 01..12 images first.")
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(valid_ext))
    if not files:
        raise ValueError("No scene images found in public/scenes/.")
    return [f"scenes/{f}" for f in files]


def get_uploaded_bgm():
    folder = "public/bgm"
    if not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(".mp3"))


def generate_story_script(num_scenes, bgm_files):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    if bgm_files:
        bgm_list = [f"{f}: {BGM_MOODS.get(f, 'instrumental background music')}" for f in bgm_files]
        bgm_block = "Available background music tracks:\n- " + "\n- ".join(bgm_list)
    else:
        bgm_block = "No background music available."

    prompt = f"""
You write emotional, high-retention Hinglish storytelling Reels (relatable Indian life lessons starring a mascot named Kiko).
Topic / Mood: {STORY_TOPIC}
Number of visual scenes uploaded: {num_scenes}
{bgm_block}

Write a 25-32 second voiceover script (roughly 65-80 spoken words) in natural Roman Hinglish that flows from hook -> struggle -> turning point -> emotional closure.

Return ONLY valid JSON with this exact schema:
{{
  "hook_bar": "short catchy top bar title in Hinglish (max 6 words, 1 emoji)",
  "seo_title": "catchy YouTube Shorts title under 65 characters",
  "seo_caption": "2-line engaging Hinglish caption with 4 relevant hashtags",
  "narration": "full spoken script in natural Roman Hinglish (65-80 words, strong hook, emotional ending)",
  "bgm_file": "exact filename from the available background music list that best matches this story's mood, or empty string"
}}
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
            print(f"Gemini retry {attempt + 1}/4 after error: {e}")
            time.sleep(3 * (attempt + 1))


async def generate_voiceover_with_timings(text):
    os.makedirs("public", exist_ok=True)
    audio_path = "public/voice.mp3"
    communicate = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")

    words = []
    audio_chunks = bytearray()
    last_end = 0.0

    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start = chunk["offset"] / 10_000_000
            duration = chunk["duration"] / 10_000_000
            end = start + duration
            words.append({"word": chunk["text"], "start": round(start, 3), "end": round(end, 3)})
            last_end = max(last_end, end)

    with open(audio_path, "wb") as f:
        f.write(audio_chunks)

    return words, round(last_end + 0.6, 2)


def main():
    scene_files = get_uploaded_scenes()
    bgm_files = get_uploaded_bgm()
    plan = generate_story_script(len(scene_files), bgm_files)
    words, duration_sec = asyncio.run(generate_voiceover_with_timings(plan["narration"]))

    chosen_bgm = plan.get("bgm_file", "")
    if chosen_bgm not in bgm_files:
        chosen_bgm = bgm_files[0] if bgm_files else ""

    data = {
        "hookBar": plan["hook_bar"],
        "narration": plan["narration"],
        "sceneFiles": scene_files,
        "bgmFile": f"bgm/{chosen_bgm}" if chosen_bgm else "",
        "words": words,
        "durationSeconds": max(duration_sec, 10.0),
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

    print(f"Done! Scenes: {len(scene_files)}, BGM: {chosen_bgm or 'none'}, Duration: {data['durationSeconds']}s")


if __name__ == "__main__":
    main()
