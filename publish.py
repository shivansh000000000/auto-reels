import json
import os
import time
import requests

GRAPH_VERSION = "v22.0"
VIDEO_PATH = "out/reel.mp4"
META_PATH = "out_meta.json"


def check_response(resp, step_name):
    if not resp.ok:
        print(f"META API ERROR [{step_name}]: {resp.status_code} {resp.text}")
        resp.raise_for_status()


def publish_reel():
    ig_user_id = os.environ["IG_USER_ID"].strip()
    access_token = os.environ["IG_ACCESS_TOKEN"].strip()

    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)

    caption = f"{meta.get('title', '')}\n\n{meta.get('caption', '')}".strip()
    file_size = os.path.getsize(VIDEO_PATH)

    # 1. Create a resumable Reels container
    init_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{ig_user_id}/media"
    init_payload = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": access_token,
    }
    init_resp = requests.post(init_url, data=init_payload, timeout=60)
    check_response(init_resp, "create_container")
    container_id = init_resp.json()["id"]
    print(f"Created IG Reel container: {container_id}")

    # 2. Upload the MP4 binary directly to Meta's rupload endpoint
    upload_url = f"https://rupload.facebook.com/ig-api-upload/{GRAPH_VERSION}/{container_id}"
    headers = {
        "Authorization": f"OAuth {access_token}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "video/mp4",
    }
    with open(VIDEO_PATH, "rb") as video_file:
        upload_resp = requests.post(upload_url, headers=headers, data=video_file, timeout=180)
    check_response(upload_resp, "upload_video")
    print("Uploaded reel.mp4 to Instagram servers.")

    # 3. Poll processing status until FINISHED (max ~5 minutes)
    status_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{container_id}"
    for attempt in range(15):
        time.sleep(20)
        status_resp = requests.get(
            status_url,
            params={"fields": "status_code", "access_token": access_token},
            timeout=30,
        )
        check_response(status_resp, "check_status")
        status = status_resp.json().get("status_code")
        print(f"Processing check {attempt + 1}/15: {status}")

        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram container failed with status: {status}")
    else:
        raise TimeoutError("Instagram Reel processing timed out.")

    # 4. Publish the Reel
    publish_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{ig_user_id}/media_publish"
    pub_resp = requests.post(
        publish_url,
        data={"creation_id": container_id, "access_token": access_token},
        timeout=60,
    )
    check_response(pub_resp, "media_publish")
    media_id = pub_resp.json().get("id")
    print(f"Successfully published Reel to Instagram! Media ID: {media_id}")


if __name__ == "__main__":
    publish_reel()
