"""Manage YouTube credentials, upload metadata, videos, and thumbnails.

Run `python -m src.upload` to process the existing catalog without refreshing Twitch."""

import json
import os
import re
from datetime import datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

if __package__:
    from . import paths
    from .google_oauth import authorize
else:
    import paths
    from google_oauth import authorize


SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly"
]

TOKEN_PATH = paths.PROJECT_ROOT / "token.json"
PRIVACY = "private"


def get_youtube_client():
    if os.environ.get("GITHUB_ACTIONS") == "true":
        token_json = os.environ.get("YOUTUBE_TOKEN_JSON")
        if not token_json:
            raise RuntimeError("Set the YOUTUBE_TOKEN_JSON GitHub Actions secret.")
        creds = Credentials.from_authorized_user_info(json.loads(token_json), SCOPES)
        print("YouTube auth: Refreshing the GitHub Actions credentials.", flush=True)
        creds.refresh(Request())
        return build("youtube", "v3", credentials=creds)

    creds = None

    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(
            str(TOKEN_PATH), SCOPES
        )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("YouTube auth: Refreshing the saved token.", flush=True)
            creds.refresh(Request())
        else:
            creds = authorize(SCOPES)

        TOKEN_PATH.write_text(creds.to_json())
        print(f"YouTube auth: Saved {TOKEN_PATH.name}.", flush=True)
    else:
        print(f"YouTube auth: Using {TOKEN_PATH.name}.", flush=True)

    return build("youtube", "v3", credentials=creds)


def get_uploaded_videos(youtube):
    response = youtube.channels().list(
        part="snippet,contentDetails",
        mine=True
    ).execute()

    channel = response["items"][0]

    print(f"Channel: {channel['snippet']['title']}")

    playlist_id = channel["contentDetails"][
        "relatedPlaylists"
    ]["uploads"]

    uploads = {}
    page_token = None

    while True:
        response = youtube.playlistItems().list(
            part="snippet",
            playlistId=playlist_id,
            maxResults=50,
            pageToken=page_token
        ).execute()

        for item in response["items"]:
            description = item["snippet"].get(
                "description", ""
            )

            matches = re.findall(
                r"(?:Twitch VOD ID:\s*|twitch\.tv/videos/)(\d+)",
                description
            )

            youtube_id = item["snippet"].get("resourceId", {}).get("videoId")
            if youtube_id:
                for vod_id in matches:
                    uploads.setdefault(vod_id, {
                        "title": item["snippet"]["title"],
                        "twitch_video_id": vod_id,
                        "youtube_id": youtube_id,
                    })

        page_token = response.get("nextPageToken")

        if not page_token:
            break

    return uploads


def generate_metadata(video):
    video_id = video["id"].removeprefix("v")
    date = datetime.strptime(video["upload_date"], "%Y%m%d")
    title = f"Jynxzi Plays Chess | {date:%B} {date.day}, {date.year}"
    description = (
        f"Original Twitch Stream: https://www.twitch.tv/videos/{video_id}\n\n"
        "Jynxzi on Twitch: https://www.twitch.tv/jynxzi\n"
        "Jynxzi on YouTube: https://www.youtube.com/@Jynxzi\n\n"
        "#Jynxzi #Chess #ChessCom"
    )
    return title, description


def upload_video(youtube, file_path, title, description):
    print(f"YouTube: Uploading {title!r} ({PRIVACY}, {file_path.stat().st_size / 1024**2:,.1f} MiB).", flush=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": title,
                "description": description,
                "tags": [
                    "Jynxzi",
                    "Chess",
                    "Chess.com",
                    "Jynxzi Chess"
                ],
                "categoryId": "20"
            },
            "status": {
                "privacyStatus": PRIVACY,
                "selfDeclaredMadeForKids": False
            }
        },
        media_body=MediaFileUpload(
            str(file_path),
            mimetype="video/mp4",
            chunksize=8 * 1024 * 1024,
            resumable=True
        )
    )

    response = None

    while response is None:
        status, response = request.next_chunk(num_retries=3)

        if status:
            print(
                f"YouTube: Upload progress {status.progress():.1%}.",
                flush=True
            )

    youtube_id = response["id"]

    print(f"YouTube: Uploaded https://youtu.be/{youtube_id}", flush=True)

    return youtube_id


def set_thumbnail(youtube, youtube_id, thumbnail_path):
    print(f"YouTube: Setting the custom thumbnail for {youtube_id}.", flush=True)
    youtube.thumbnails().set(
        videoId=youtube_id,
        media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
    ).execute(num_retries=3)
    print(f"YouTube: Set {thumbnail_path.name} as the thumbnail for {youtube_id}.", flush=True)


def main():
    if __package__:
        from .sync import main as sync
    else:
        from sync import main as sync
    sync(refresh_twitch=False)


if __name__ == "__main__":
    main()
