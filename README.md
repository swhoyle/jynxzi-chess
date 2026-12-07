# Jynxzi Chess

This project automatically uploads Jynxzi's unedited Chess sessions from Twitch
to [Jynxzi Chess](https://www.youtube.com/@JynxziChess). Each stream that
includes Chess gets one YouTube video with all its Chess chapters.

## Why I built it

I like watching Jynxzi's unedited Chess sessions. I wanted one place to watch
them without digging through full Twitch streams or sorting through highlight
clips on YouTube.

## How it works

The app checks Twitch for new VODs, compares them with the channel's YouTube
uploads, and downloads only the Chess chapters from streams it still needs to
upload. It generates a title, description, and dated thumbnail for each upload
and uses temporary storage for the media.

- `src/refresh.py` updates both catalogs without downloading or uploading.
- `src/sync.py` runs the full pipeline. `src/download.py`, `src/thumbnail.py`, and
  `src/upload.py` handle the media and YouTube upload.
- `data/twitch_videos.json` stores Twitch VODs and all their chapters.
  `data/youtube_videos.json` tracks uploads and thumbnail status.
- `thumbnail.png` is the template for the dated thumbnails.

## Setup and GitHub Actions

1. Enable **YouTube Data API v3** in your Google Cloud project. Create a
   **Desktop app** OAuth client and save its downloaded JSON as `client.json`
   in the project root.
2. Install `uv`, run `uv sync --locked`, then run `uv run --locked python -m src.refresh`.
   Authorize the target YouTube channel when prompted. This creates `token.json`.
3. Add the full contents of `token.json` as the GitHub Actions secret
   `YOUTUBE_TOKEN_JSON`. Keep both credential files out of Git.

The [workflow](.github/workflows/youtube.yml) runs daily at **6:17 a.m. Pacific**
on `main` to avoid GitHub Actions' busier top-of-hour scheduling window.
It refreshes both catalogs, uploads at most one video per run (the oldest
available Chess VOD missing from YouTube), and commits changed catalogs after
a successful run. Set `main` as the default branch and allow the workflow
token to push catalog commits to it.

For local uploads, install FFmpeg, set `TWITCH_DOWNLOADER_CLI` to your
TwitchDownloaderCLI executable, and run `uv run --locked python -m src.sync`.
