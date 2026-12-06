"""Import a single public YouTube video using the bundled downloader."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import resources
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
DOWNLOADER = ROOT / "tools" / "yt-dlp.exe"


def canonical_url(value):
    if not isinstance(value, str) or len(value) > 2000:
        raise ValueError("Paste a YouTube video link.")
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or parts.username or parts.password or parts.port:
        raise ValueError("Paste a YouTube video link.")
    host = parts.hostname
    if host == "youtu.be":
        video_id = parts.path.strip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        segments = parts.path.strip("/").split("/")
        video_id = (parse_qs(parts.query).get("v", [""])[0] if parts.path == "/watch" else
                    segments[1] if len(segments) == 2 and segments[0] in {"shorts", "live", "embed"} else "")
    else:
        raise ValueError("Use a youtube.com or youtu.be video link.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("The link must point to one YouTube video.")
    return f"https://www.youtube.com/watch?v={video_id}"


def download(url, directory, update, max_duration=10800, max_bytes=2*1024**3):
    if not DOWNLOADER.is_file():
        raise RuntimeError("The YouTube downloader is missing from the tools folder.")
    base = [str(DOWNLOADER), "--ignore-config", "--no-playlist", "--no-colors",
            "--socket-timeout", "25", "--retries", "2", "--fragment-retries", "2",
            "--js-runtimes", "node", "--ffmpeg-location", str(Path(shutil.which("ffmpeg")).parent)]
    update(3, "Reading YouTube video details")
    result = resources.run([*base, "--skip-download", "--dump-single-json", url],
                            capture_output=True, timeout=150, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("YouTube could not provide this video. It may be unavailable, restricted, or require sign-in. Try a public video link.")
    details = json.loads(result.stdout)
    duration = details.get("duration")
    if details.get("is_live") or details.get("live_status") == "is_upcoming":
        raise RuntimeError("Use a completed recording. Live and upcoming streams cannot be clipped yet.")
    if not duration or not .5 <= duration <= min(10800,max_duration):
        raise RuntimeError("The recording exceeds the configured duration limit.")
    if shutil.disk_usage(directory).free < max_bytes + 1024**3:
        raise RuntimeError("Free more disk space before importing a YouTube recording.")
    update(8, "Downloading the YouTube recording")
    # A fixed output name and normalized YouTube URL keep titles out of filesystem paths.
    result = resources.run(
        [*base, "--no-progress", "--max-filesize", str(max_bytes), "--format",
         "bv*[height<=1080]+ba/b[height<=1080]", "--merge-output-format", "mkv",
         "--remux-video", "mkv", "--output", str(directory / "source.%(ext)s"), url],
        capture_output=True, timeout=3600, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    source = directory / "source.mkv"
    if result.returncode or not source.is_file():
        raise RuntimeError("The YouTube download did not finish. Try again or use another public video link.")
    if source.stat().st_size > max_bytes:
        source.unlink()
        raise RuntimeError("The recording exceeds the configured file size limit.")
    return source.name, details.get("title", "YouTube recording")[:240], source.stat().st_size
