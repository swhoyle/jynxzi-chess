"""Discover Twitch Chess VODs and reconcile the YouTube upload catalog.

Run `python -m src.refresh` to refresh both catalogs without downloading or uploading."""

import yt_dlp
from yt_dlp.utils import DownloadError

if __package__:
    from . import paths, upload
else:
    import paths
    import upload


def refresh_videos():
    """Check new Twitch VODs and keep a record of completed checks."""
    videos = paths.read_catalog(paths.VIDEOS_PATH, [])
    records = {video["id"].removeprefix("v"): video for video in videos}
    seen_ids = {vod_id for vod_id, video in records.items() if video.get("chapters_complete")}
    url = "https://www.twitch.tv/jynxzi/videos?filter=archives&sort=time"

    print(f"Twitch: Fetching Jynxzi archives ({len(seen_ids)} VODs with complete chapter lists).", flush=True)
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True}) as ydl:
            twitch_videos = list(ydl.extract_info(url, download=False)["entries"])
    except DownloadError as error:
        raise SystemExit(f"Could not list Twitch VODs: {error}") from None

    available_ids = {video["id"].removeprefix("v") for video in twitch_videos if video}
    unchecked_ids = available_ids - seen_ids
    print(
        f"Twitch: Found {len(available_ids)} available VODs. "
        f"Fetching chapters for {len(unchecked_ids)} VODs.",
        flush=True,
    )
    checked = 0
    added_chess = 0
    added_other = 0
    deferred = 0

    with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
        for video in twitch_videos:
            if not video:
                continue

            video_id = video["id"].removeprefix("v")
            if video_id in seen_ids:
                continue
            seen_ids.add(video_id)
            checked += 1

            video_url = f"https://www.twitch.tv/videos/{video_id}"
            print(f"Twitch: [{checked}/{len(unchecked_ids)}] Checking VOD {video_id}.", flush=True)
            try:
                info = ydl.extract_info(video_url, download=False)
            except DownloadError as error:
                raise SystemExit(f"Could not check Twitch VOD {video_id}: {error}") from None
            if info.get("is_live") or info.get("live_status") == "post_live":
                print(f"Twitch: VOD {video_id} is still live or processing. Will check it again next refresh.")
                deferred += 1
                continue

            chapters = info.get("chapters") or []
            chess_count = sum(chapter["title"] == "Chess" for chapter in chapters)
            record = records.setdefault(video_id, {})
            record.update({
                "id": video_id,
                "title": info["title"],
                "url": video_url,
                "upload_date": info["upload_date"],
                "timestamp": info.get("timestamp"),
                "duration": info.get("duration"),
                "chapters": chapters,
                "chapters_complete": True,
            })
            if chess_count:
                added_chess += 1
                print(f"Twitch: Recorded VOD {video_id} ({len(chapters)} chapters, {chess_count} Chess).")
            else:
                added_other += 1

    print(
        f"Twitch: Recorded {added_chess} VODs with Chess and {added_other} without Chess. "
        f"{deferred} deferred.",
        flush=True,
    )
    return list(records.values()), available_ids


def refresh_youtube(youtube, videos):
    """Reconcile uploads with the channel and move legacy status out of Twitch records."""
    previous = paths.read_catalog(paths.YOUTUBE_VIDEOS_PATH, [])
    if isinstance(previous, list):
        previous = {record["twitch_video_id"]: record for record in previous}
    print(f"YouTube: Checking channel uploads ({len(previous)} in the catalog).", flush=True)
    uploads = upload.get_uploaded_videos(youtube)

    for vod_id, record in uploads.items():
        saved = previous.get(vod_id, {})
        record["thumbnail_set"] = (
            saved.get("thumbnail_youtube_id") == record["youtube_id"]
            or (saved.get("youtube_id") == record["youtube_id"] and saved.get("thumbnail_set", False))
        )

    for video in videos:
        vod_id = video["id"].removeprefix("v")
        record = uploads.get(vod_id)
        if record and video.get("thumbnail_youtube_id") == record["youtube_id"]:
            record["thumbnail_set"] = True
        for field in ("youtube_id", "thumbnail_youtube_id", "thumbnail_number"):
            video.pop(field, None)
        for chapter in video["chapters"]:
            chapter.pop("clip_duration", None)

    added = len(uploads.keys() - previous.keys())
    removed = len(previous.keys() - uploads.keys())
    replaced = sum(
        uploads[vod_id]["youtube_id"] != previous[vod_id]["youtube_id"]
        for vod_id in uploads.keys() & previous.keys()
    )
    pending = sum(not record["thumbnail_set"] for record in uploads.values())
    print(
        f"YouTube: Matched {len(uploads)} uploads. "
        f"{added} added, {removed} removed, {replaced} replaced, {pending} awaiting thumbnails.",
        flush=True,
    )
    youtube_updated = paths.write_youtube_videos(uploads)
    twitch_updated = paths.write_catalog(paths.VIDEOS_PATH, videos)
    for path, updated, count in (
        (paths.VIDEOS_PATH, twitch_updated, len(videos)),
        (paths.YOUTUBE_VIDEOS_PATH, youtube_updated, len(uploads)),
    ):
        action = "Updated" if updated else "Unchanged"
        print(f"{action}: {path.relative_to(paths.PROJECT_ROOT).as_posix()} ({count} records).", flush=True)
    return uploads


if __name__ == "__main__":
    videos, _ = refresh_videos()
    refresh_youtube(upload.get_youtube_client(), videos)
