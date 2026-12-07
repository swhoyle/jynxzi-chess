"""Resolve project and media tool paths and read or write the video catalog."""

import json
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = PROJECT_ROOT / "data"
VIDEOS_PATH = CATALOG_PATH / "twitch_videos.json"
YOUTUBE_VIDEOS_PATH = CATALOG_PATH / "youtube_videos.json"


def media_tool(name):
    local_exe = PROJECT_ROOT / f"{name}.exe"
    return str(local_exe) if local_exe.is_file() else shutil.which(name) or name


FFMPEG_PATH = media_tool("ffmpeg")


def read_catalog(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_youtube_videos(uploads):
    return write_catalog(YOUTUBE_VIDEOS_PATH, [uploads[vod_id] for vod_id in sorted(uploads)])


def write_catalog(path, entries):
    """Write the catalog if its contents changed and return whether it was updated."""
    content = json.dumps(entries, indent=4, ensure_ascii=False) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as file:
        temporary_path = Path(file.name)
        try:
            file.write(content)
            file.close()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
    return True
