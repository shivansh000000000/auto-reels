import asyncio
import json
import os
import time
import feedparser
import edge_tts
from google import genai
from google.genai import types

CHANNEL_THEME = """
Channel Style: Relatable Hinglish/Hindi animated storytelling Reels
Niche: Life lessons, everyday Indian stories, mindset, and trending thoughts
Tone: Emotional, simple, punchy, conversational Hinglish (Roman Hindi)
Target length: 25-35 seconds (~65-85 spoken words)
"""

CHARACTER_STYLE = (
    "2D flat cartoon illustration, warm clean line art, Indian young man in his early 20s "
    "wearing a black jacket over a red t-shirt and blue jeans, dark neat hair, expressive face, "
    "vibrant Indian evening lighting, no text, no watermark, high quality"
)

RSS_URL = "https://trends.google.com/trending/rss?geo=IN"
VOICE = "hi-IN-MadhurNeural"
IMAGE_MODEL = "gemini-nano-banana-3"  # Or try "gemini-3.1-flash-lite-image"


def load_history():
    if os.path.exists("history.json"):
        with open("history.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_history(history):
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history[-200:], f, indent=2)


def get_fresh_trends(history):
    feed = feedparser.parse(RSS_URL)
    seen = set(h.lower() for h in history)
    fresh = []
    for entry in feed.entries[:25]:
        title = entry.title.strip()
        if title.lower() not in seen:
            fresh.append(title)
    return fresh[:15]


def generate_story_plan(client, trends):
    prompt = f"""
You create viral illustrated Hinglish storytelling Reels with this permanent guide:
{CHANNEL_THEME}

Here are today's fresh trending topics in India:
{json.dumps(trends, indent=2)}

Pick the single BEST topic that can be turned into a relatable, emotional 25-35 second story or life lesson.
Return ONLY valid JSON with this exact schema:
{{
  "chosen_topic": "exact topic from the list",
  "hook_bar": "short catchy top bar title in Hinglish (max 6 words, 1 emoji)",
  "seo_title": "catchy title under 65 characters",
  "seo_caption": "2-line engaging Hinglish caption with 4 relevant hashtags",
  "narration": "full spoken script in natural Roman Hinglish (65-85 words, strong opening hook, memorable ending)",
  "image_prompts": [
    "scene 1 action & setting description (do NOT include text inside the image)",
    "scene 2 action & setting description",
    "scene 3 action & setting description",
    "scene 4 action & setting description",
    "scene 5 action & setting description",
    "scene 6 action & setting description"
  ]
}}
"""
    response = None
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                ),
            )
            break
        except Exception as e:
            if attempt == 3:
                raise
            wait_sec = 10 * (attempt + 1)
            print(f"Gemini temporary error ({e}). Retrying in {wait_sec}s...")
            time.sleep(wait_sec)
    return json.loads(response.text)


def generate_scene_images(client, image_prompts):
    os.makedirs("public", exist_ok=True)
    saved_files = []

    for idx, scene_desc in enumerate(image_prompts):
        full_prompt = f"{CHARACTER_STYLE}, {scene_desc}. Vertical 9:16 portrait composition."
        response = client.models.generate_content(
            model=IMAGE_MODEL,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
            ),
        )

        image_bytes = None
        for part in response.candidates[0].content.parts:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                image_bytes = part.inline_data.data
                break

        if not image_bytes:
            raise RuntimeError(f"No image returned by {IMAGE_MODEL} for scene {idx}.")

        out_path = f"public/scene_{idx}.jpg"
        with open(out_path, "wb") as img:
            img.write(image_bytes)
        saved_files.append(f"scene_{idx}.jpg")
        print(f"Saved {out_path}")

    return saved_files


async def generate_voiceover_with_timings(text, output_path="public/voice.mp3"):
    os.makedirs("public", exist_ok=True)
    communicate = edge_tts.Communicate(text, VOICE, boundary="WordBoundary")
    words = []
    last_end_sec = 0.0

    with open(output_path, "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_sec = chunk["offset"] / 10_000_000
                dur_sec = chunk["duration"] / 10_000_000
                end_sec = start_sec + dur_sec
                words.append({
                    "word": chunk["text"],
                    "start": round(start_sec, 3),
                    "end": round(end_sec, 3),
                })
                last_end_sec = max(last_end_sec, end_sec)

    return words, round(last_end_sec + 0.8, 2)


def main():
    history = load_history()
    trends = get_fresh_trends(history)
    if not trends:
        raise RuntimeError("No fresh trends found.")

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    plan = generate_story_plan(client, trends)
    scene_files = generate_scene_images(client, plan["image_prompts"])
    words, duration_sec = asyncio.run(generate_voiceover_with_timings(plan["narration"]))

    plan["sceneFiles"] = scene_files
    plan["words"] = words
    plan["durationSeconds"] = max(duration_sec, 10.0)

    os.makedirs("src", exist_ok=True)
    with open("src/data.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    with open("out_meta.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "title": plan["seo_title"],
                "caption": plan["seo_caption"],
                "topic": plan["chosen_topic"],
            },
            f,
            indent=2,
        )

    history.append(plan["chosen_topic"])
    save_history(history)
    print(f"Generated illustrated story for: {plan['chosen_topic']} ({len(scene_files)} scenes)")


if __name__ == "__main__":
    main()
