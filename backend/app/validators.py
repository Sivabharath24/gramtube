from __future__ import annotations

import re
from urllib.parse import urlparse
from fastapi import HTTPException
from .models import PlatformType

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

INSTAGRAM_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
}

_UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")
_TIMESTAMP_RE = re.compile(r"^(?:(\d{1,2}):)?([0-5]?\d):([0-5]?\d(?:\.\d{1,3})?)$|^(\d+(?:\.\d{1,3})?)$")


def validate_media_url(raw_url: str) -> tuple[str, PlatformType]:
    """
    Validate that the input URL is an HTTP(S) link from YouTube or Instagram only.
    Rejects everything else with a 400 error.
    """
    url = (raw_url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="Please paste a YouTube or Instagram link.")

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(
            status_code=400,
            detail="Unsupported link. Only valid YouTube and Instagram URLs are allowed.",
        )

    host = (parsed.hostname or "").lower().rstrip(".")
    if host in YOUTUBE_HOSTS or host.endswith(".youtube.com"):
        return url, "youtube"
    if host in INSTAGRAM_HOSTS or host.endswith(".instagram.com"):
        return url, "instagram"

    raise HTTPException(
        status_code=400,
        detail="Unsupported link. Gramtube only supports youtube.com, youtu.be, and instagram.com URLs.",
    )


def sanitize_filename(name: str, max_len: int = 120) -> str:
    """Strip unsafe path characters and collapse whitespace for safe downloads."""
    cleaned = _UNSAFE_FILENAME_RE.sub("", name or "")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip(" .")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(" .")
    return cleaned or "gramtube_media"


def parse_timestamp_seconds(value: str | None) -> float | None:
    """
    Parse a clip timestamp ('90', '01:30', '01:02:30.5') into seconds.
    Returns None if input is empty/None, or raises HTTPException(400) if invalid.
    """
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None

    match = _TIMESTAMP_RE.match(text)
    if not match:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid timestamp '{value}'. Use seconds (e.g. 90) or HH:MM:SS / MM:SS.",
        )

    if match.group(4) is not None:
        return float(match.group(4))

    hours = int(match.group(1) or 0)
    minutes = int(match.group(2))
    seconds = float(match.group(3))
    return hours * 3600 + minutes * 60 + seconds


def format_seconds_hhmmss(seconds: float) -> str:
    """Format seconds into HH:MM:SS(.mmm) for ffmpeg."""
    total = max(0.0, seconds)
    hrs = int(total // 3600)
    mins = int((total % 3600) // 60)
    secs = total % 60
    if abs(secs - round(secs)) < 1e-3:
        return f"{hrs:02d}:{mins:02d}:{int(round(secs)):02d}"
    return f"{hrs:02d}:{mins:02d}:{secs:06.3f}"


def apply_filename_template(
    template: str,
    *,
    title: str,
    quality: str,
    uploader: str = "",
    platform: str = "",
    ext: str = "mp4",
) -> str:
    """Render a safe download filename from the user's configured naming template."""
    safe_title = sanitize_filename(title, max_len=90)
    safe_quality = sanitize_filename(quality or "best", max_len=24)
    safe_uploader = sanitize_filename(uploader or "unknown", max_len=40)
    safe_platform = sanitize_filename(platform or "media", max_len=16)

    rendered = template or "{title} - {quality}"
    rendered = (
        rendered.replace("{title}", safe_title)
        .replace("{quality}", safe_quality)
        .replace("{uploader}", safe_uploader)
        .replace("{platform}", safe_platform)
    )
    rendered = sanitize_filename(rendered, max_len=140)
    clean_ext = ext.lstrip(".").lower() or "mp4"
    return f"{rendered}.{clean_ext}"
