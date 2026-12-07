"""Render a YouTube thumbnail from thumbnail.png with the Twitch stream date."""

import os
import subprocess
from datetime import datetime
from pathlib import Path

if __package__:
    from . import download, paths
else:
    import download
    import paths


TEMPLATE_NAME = "thumbnail.png"


def render_thumbnail(template, output, upload_date):
    if os.name == "nt":
        font = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arialbd.ttf"
    else:
        font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

    date = datetime.strptime(upload_date, "%Y%m%d")
    month = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
             "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")[date.month - 1]
    date_filter = (
        f"drawtext=fontfile={font.name}:text='{month} {date.day}, {date.year}':"
        "fontcolor=white:fontsize=h*0.064:x=w*0.533-tw/2:y=h*0.942-th/2"
    )
    subprocess.run([
        str(paths.FFMPEG_PATH), "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(template.resolve()),
        "-vf", rf"scale=w=min(iw\,1280):h=-2,{date_filter}",
        "-frames:v", "1", "-q:v", "2", str(output.resolve()),
    ], cwd=font.parent, check=True)


def prepare_thumbnail(video, scratch):
    output = (scratch / download.video_filename(video)).with_suffix(".jpg")
    print(f"Thumbnail: Rendering {output.name} from {TEMPLATE_NAME}.", flush=True)
    render_thumbnail(paths.PROJECT_ROOT / TEMPLATE_NAME, output, video["upload_date"])
    print(f"Thumbnail: Rendered {output.name} ({output.stat().st_size / 1024:,.0f} KiB).", flush=True)
    return output
