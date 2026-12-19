import asyncio
import json
import os
import feedparser
import edge_tts
from google import genai
from google.genai import types

CHANNEL_THEME = """
Channel Name: QuickMind Explainers
Niche: Science, tech, and curious everyday facts
Tone: Punchy, curious, zero fluff, 8th-grade reading level
Colors: Deep navy (#0B1020) background, cyan (#38BDF8) accent, white text
Target length: 30-40 seconds (~75-95 spoken words)
"""

RSS_URL = "https://trends.google.com/trending/rss?geo=US"
VOICE = "en-US-AndrewNeural"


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


def generate_reel_plan(trends):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
You run a faceless vertical video channel with this permanent style guide:
{CHANNEL_THEME}

Here are today's fresh trending topics:
{json.dumps(trends, indent=2)}

Pick the single BEST topic that fits the channel theme and can be explained clearly in 30-40 seconds.
Return ONLY valid JSON with this exact schema:
{{
  "chosen_topic": "exact topic from the list",
  "seo_title": "catchy YouTube Shorts title under 65 characters",
  "seo_caption": "2-line engaging caption with 4 relevant hashtags",
  "narration": "full spoken script (75-95 words, strong 3-second hook, clean ending)",
  "scenes": [
    {{
      "heading": "2-4 word visual headline",
      "subtext": "short 5-10 word visual takeaway",
      "emoji": "single relevant emoji",
      "bg": "#0B1020",
      "accent": "#38BDF8"
    }}
  ]
}}
Include 4 to 6 scenes paced evenly across the narration.
"""
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        ),
    )
    return json.loads(response.text)


async def generate_voiceover(text, output_path="public/voice.mp3"):
    os.makedirs("public", exist_ok=True)
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(output_path)


def estimate_duration_seconds(text):
    words = max(1, len(text.split()))
    return round((words / 2.5) + 1.5, 1)


def main():
    history = load_history()
    trends = get_fresh_trends(history)
    if not trends:
        raise RuntimeError("No fresh trends found.")

    plan = generate_reel_plan(trends)
    asyncio.run(generate_voiceover(plan["narration"]))

    plan["durationSeconds"] = estimate_duration_seconds(plan["narration"])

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
    print(f"Generated plan for: {plan['chosen_topic']}")


if __name__ == "__main__":
    main()
