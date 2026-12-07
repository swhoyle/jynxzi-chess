"""Download and combine a Twitch VOD's Chess chapters in a temporary directory."""

import os
import subprocess

if __package__:
    from . import paths
else:
    import paths


TWITCH_CLI = os.environ.get("TWITCH_DOWNLOADER_CLI") or (
    paths.PROJECT_ROOT / "TwitchDownloaderCLI" / "TwitchDownloaderCLI.exe"
)


def video_filename(video):
    return f"{video['upload_date']}_{video['id'].removeprefix('v')}.mp4"


def download_video(video_id, start_time, end_time, output_path):
    result = subprocess.run([
        str(TWITCH_CLI),
        "videodownload",
        "--id", video_id.removeprefix("v"),
        "--beginning", str(int(start_time)),
        "--ending", str(int(end_time)),
        "--output", str(output_path),
        "--ffmpeg-path", str(paths.FFMPEG_PATH),
        "--trim-mode", "Safe",
    ], capture_output=True, text=True)

    if result.returncode != 0:
        output_path.unlink(missing_ok=True)
        print(f"Download: {output_path.name} failed (TwitchDownloaderCLI exit {result.returncode}).", flush=True)
        for output in (result.stdout.strip(), result.stderr.strip()):
            if output:
                print(output, flush=True)
        return


def combine_videos(files, output_file):
    if len(files) == 1:
        return files[0].replace(output_file)

    print(f"Download: Combining {len(files)} clips into {output_file.name}.", flush=True)
    concat_file = output_file.with_suffix(".txt")
    entries = []
    for file in files:
        escaped = file.resolve().as_posix().replace("'", "'\\''")
        entries.append(f"file '{escaped}'")
    concat_file.write_text("\n".join(entries), encoding="utf-8")

    try:
        subprocess.run([
            str(paths.FFMPEG_PATH),
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_file)
        ], check=True)
    finally:
        concat_file.unlink(missing_ok=True)

    return output_file


def download_chess_video(video, scratch):
    clips = []
    chapter_count = len(video["chapters"])
    for i, chapter in enumerate(video["chapters"], start=1):
        clip = scratch / f"chapter_{i}.mp4"
        start, end = chapter["start_time"], chapter["end_time"]
        print(
            f"Download: VOD {video['id']}, chapter {i}/{chapter_count} "
            f"({int(start)}–{int(end)} seconds into the stream).",
            flush=True,
        )
        download_video(video["id"], start, end, clip)
        if not clip.is_file() or clip.stat().st_size == 0:
            raise FileNotFoundError(f"Could not download chapter {i} for Twitch VOD {video['id']}")
        clips.append(clip)
        print(f"Download: Saved chapter {i}/{chapter_count} ({clip.stat().st_size / 1024**2:,.1f} MiB).", flush=True)

    output = combine_videos(clips, scratch / video_filename(video))
    print(f"Download: {output.name} is ready ({output.stat().st_size / 1024**2:,.1f} MiB).", flush=True)
    return output
