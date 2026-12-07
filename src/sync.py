"""Refresh the catalog and upload pending Twitch Chess VODs to YouTube.

Run `python -m src.sync` to run the full pipeline and record upload and thumbnail status."""

import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from googleapiclient.errors import HttpError

if __package__:
    from . import download, paths, refresh, thumbnail, upload
else:
    import download
    import paths
    import refresh
    import thumbnail
    import upload


def main(*, refresh_twitch=True, oldest_only=False, retry_thumbnail=None):
    if retry_thumbnail is not None:
        print(f"Sync: Retrying the thumbnail for Twitch VOD {retry_thumbnail}.", flush=True)
    elif oldest_only:
        print("Sync: Uploading at most one video, starting with the oldest available Chess VOD.", flush=True)
    else:
        source = "after refreshing Twitch" if refresh_twitch else "from the local Twitch catalog"
        print(f"Sync: Checking for pending Chess uploads and thumbnails {source}.", flush=True)

    if refresh_twitch:
        videos, available_ids = refresh.refresh_videos()
    else:
        videos = paths.read_catalog(paths.VIDEOS_PATH, [])
        available_ids = {video["id"].removeprefix("v") for video in videos}

    youtube = upload.get_youtube_client()
    uploads = refresh.refresh_youtube(youtube, videos)

    pending = []
    for video in videos:
        chess_chapters = [chapter for chapter in video["chapters"] if chapter["title"] == "Chess"]
        if chess_chapters:
            pending.append({**video, "chapters": chess_chapters})
    if retry_thumbnail is not None:
        pending = [
            video for video in pending
            if video["id"].removeprefix("v") == retry_thumbnail.removeprefix("v")
        ]
    if not pending:
        print("No pending Chess videos.")
        return

    failures = []
    uploaded = 0
    thumbnails_set = 0
    for video in sorted(pending, key=lambda entry: (entry["upload_date"], entry.get("timestamp") or 0, entry["id"])):
        video_id = video["id"].removeprefix("v")
        record = uploads.get(video_id, {})
        youtube_id = record.get("youtube_id")
        if retry_thumbnail is not None and not youtube_id:
            raise SystemExit(f"No existing YouTube upload found for Twitch VOD {video_id}.")
        if oldest_only and youtube_id:
            continue
        if not youtube_id and video_id not in available_ids:
            print(f"Sync: Skipping Twitch VOD {video_id}. The source is no longer available.", flush=True)
            continue

        if record.get("thumbnail_set"):
            if retry_thumbnail is not None:
                print(f"Sync: YouTube video {youtube_id} already has a custom thumbnail recorded.", flush=True)
            continue

        with TemporaryDirectory(prefix="twitch-chess-") as directory:
            scratch = Path(directory)
            action = f"retrying thumbnail for {youtube_id}" if youtube_id else "preparing a new upload"
            print(f"Sync: Twitch VOD {video_id} ({video['upload_date']}), {action}.", flush=True)
            stage = "rendering the thumbnail"
            try:
                image = thumbnail.prepare_thumbnail(video, scratch)
                if not youtube_id:
                    stage = "downloading the Chess chapters"
                    output = download.download_chess_video(video, scratch)
                    title, description = upload.generate_metadata(video)
                    stage = "uploading the video"
                    youtube_id = upload.upload_video(youtube, output, title, description)
                    uploaded += 1
                    record = uploads[video_id] = {
                        "title": title,
                        "twitch_video_id": video_id,
                        "youtube_id": youtube_id,
                        "thumbnail_set": False,
                    }
                    stage = "saving the YouTube catalog"
                    paths.write_youtube_videos(uploads)

                stage = "setting the YouTube thumbnail"
                upload.set_thumbnail(youtube, youtube_id, image)
                thumbnails_set += 1
                record["thumbnail_set"] = True
                stage = "saving the YouTube catalog"
                paths.write_youtube_videos(uploads)
            except (FileNotFoundError, subprocess.CalledProcessError, HttpError) as error:
                print(f"Sync: Twitch VOD {video_id} failed while {stage}: {error}", flush=True)
                failures.append(video_id)
                if isinstance(error, HttpError) and any(
                    isinstance(detail, dict) and detail.get("reason") == "uploadLimitExceeded"
                    for detail in error.error_details
                ):
                    print("Sync: YouTube's channel upload limit was reached. Stopping this run.", flush=True)
                    break

        if oldest_only:
            break
    else:
        if oldest_only:
            print("No available Chess VODs are missing from YouTube.")

    print(
        f"Sync: {uploaded} uploaded, {thumbnails_set} thumbnails set, {len(failures)} failed.",
        flush=True,
    )
    if failures:
        raise SystemExit(f"Could not finish Twitch VODs {', '.join(failures)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync Jynxzi Chess VODs to YouTube.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--oldest-only", action="store_true",
        help="Upload just the oldest available Chess VOD missing from YouTube.",
    )
    mode.add_argument(
        "--retry-thumbnail", metavar="VOD_ID",
        help="Retry the thumbnail for an existing upload without refreshing Twitch.",
    )
    args = parser.parse_args()
    main(
        refresh_twitch=args.retry_thumbnail is None,
        oldest_only=args.oldest_only,
        retry_thumbnail=args.retry_thumbnail,
    )
