from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

import httpx
import yt_dlp

from .config import settings
from .errors import sanitize_log_message
from .models import (
    AudioFormatOption,
    InfoResponse,
    MediaItem,
    PlatformType,
    SubtitleOption,
    VideoFormatOption,
)
from .validators import format_seconds_hhmmss, sanitize_filename

logger = logging.getLogger("gramtube.ytdlp")


class _SafeYtdlpLogger:
    """
    Custom logger passed to yt-dlp so all messages are sanitized before logging
    and cookie values/headers are never written to stdout or log files.
    """

    def debug(self, msg: str) -> None:
        # Suppress verbose yt-dlp debug lines in production logs
        return

    def warning(self, msg: str) -> None:
        logger.warning(sanitize_log_message(str(msg)))

    def error(self, msg: str) -> None:
        logger.error(sanitize_log_message(str(msg)))


def get_ytdlp_version() -> str:
    """Return the installed yt-dlp version string."""
    return getattr(yt_dlp.version, "__version__", "unknown")


@lru_cache(maxsize=1)
def _resolve_ffmpeg_path() -> str | None:
    """
    Locate ffmpeg binary: prefer system PATH (Docker / Linux / macOS / winget),
    and fall back to the bundled binary from imageio-ffmpeg when running locally.
    """
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    return None


def _active_cookies_path() -> Path | None:
    """Check user-uploaded cookies.txt first, then Render Secret Files mount."""
    if settings.cookies_path.is_file() and settings.cookies_path.stat().st_size > 0:
        return settings.cookies_path
    render_secret = Path("/etc/secrets/cookies.txt")
    if render_secret.is_file() and render_secret.stat().st_size > 0:
        return render_secret
    return None


def _base_ytdlp_opts() -> dict[str, Any]:
    """
    Build base yt-dlp options shared across info extraction and downloading:
    - quiet / no_warnings: keep console output clean; errors are captured via exceptions.
    - logger: custom _SafeYtdlpLogger that redacts any cookie/auth strings.
    - no_color: avoid ANSI escape sequences in exception messages.
    - geo_bypass: allow yt-dlp's built-in geo-bypass headers when permitted.
    - socket_timeout / retries: prevent hanging connections on slow CDNs.
    - ffmpeg_location: explicit ffmpeg binary path (system or imageio-ffmpeg fallback).
    - cookiefile: attached automatically when user uploaded a cookies.txt in Settings or Secret Files.
    """
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "no_color": True,
        "logger": _SafeYtdlpLogger(),
        "geo_bypass": True,
        "socket_timeout": 25,
        "retries": 3,
        "fragment_retries": 3,
        "buffersize": 65536,
        "nocheckcertificate": False,
        # Keep ffmpeg memory footprint safe for 512 MB cloud containers
        "postprocessor_args": {
            "ffmpeg": ["-threads", "1", "-max_muxing_queue_size", "512"],
        },
        # Enable Deno (Docker/Render) and Node.js as JS runtimes for YouTube EJS extraction
        "js_runtimes": {"deno": {}, "node": {}},
        # Allow yt-dlp to fetch the official EJS challenge solver script if needed for all HD/4K formats
        "remote_components": ["ejs:github"],
    }
    ffmpeg_bin = _resolve_ffmpeg_path()
    if ffmpeg_bin:
        opts["ffmpeg_location"] = ffmpeg_bin
    proxy = settings.proxy_url.strip()
    if proxy:
        opts["proxy"] = proxy
    cookie_file = _active_cookies_path()
    if cookie_file is not None:
        # Passed via an isolated temporary copy in _open_ytdlp; never logged or exposed
        opts["cookiefile"] = str(cookie_file)
    return opts


@contextmanager
def _open_ytdlp(opts: dict[str, Any]):
    """
    Open a YoutubeDL session using an isolated temporary copy of cookiefile so
    concurrent requests or Set-Cookie responses never overwrite or corrupt the
    master cookies.txt file.
    """
    call_opts = dict(opts)
    src_cookie = call_opts.get("cookiefile")
    if src_cookie and Path(src_cookie).is_file():
        with tempfile.TemporaryDirectory(prefix="gt_ck_") as ck_dir:
            tmp_cookie = Path(ck_dir) / "cookies.txt"
            shutil.copy2(src_cookie, tmp_cookie)
            call_opts["cookiefile"] = str(tmp_cookie)
            with yt_dlp.YoutubeDL(call_opts) as ydl:
                yield ydl
    else:
        with yt_dlp.YoutubeDL(call_opts) as ydl:
            yield ydl


def _is_youtube_playlist_url(url: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path.lower()
    qs = parse_qs(parsed.query)
    if "/playlist" in path and "list" in qs:
        return True
    if "list" in qs and "v" not in qs:
        return True
    return False


def _detect_codec_badge(vcodec: str | None) -> str | None:
    if not vcodec or vcodec == "none":
        return None
    vc = vcodec.lower()
    if vc.startswith("avc") or "h264" in vc:
        return "H.264"
    if vc.startswith("vp9") or "vp09" in vc:
        return "VP9"
    if vc.startswith("av01") or "av1" in vc:
        return "AV1"
    if vc.startswith("hev") or vc.startswith("hvc") or "hevc" in vc or "h265" in vc:
        return "HEVC"
    return vcodec.split(".")[0].upper()


def _detect_hdr(fmt: dict[str, Any]) -> bool:
    dyn = str(fmt.get("dynamic_range") or "").upper()
    if dyn and dyn != "SDR":
        return True
    note = str(fmt.get("format_note") or "").upper()
    if "HDR" in note:
        return True
    vcodec = str(fmt.get("vcodec") or "").lower()
    if vcodec.startswith("vp09.02") or vcodec.startswith("vp9.2"):
        return True
    return False


def _estimate_size_mb(fmt: dict[str, Any], duration: int | None, best_audio_bytes: float) -> float | None:
    raw_bytes = fmt.get("filesize") or fmt.get("filesize_approx")
    if not raw_bytes and fmt.get("tbr") and duration:
        # tbr is total bitrate in kbps
        raw_bytes = (float(fmt["tbr"]) * 1000.0 / 8.0) * float(duration)
    if not raw_bytes:
        return None
    total_bytes = float(raw_bytes)
    acodec = fmt.get("acodec")
    if not acodec or acodec == "none":
        total_bytes += best_audio_bytes
    return round(total_bytes / (1024 * 1024), 1)


def clean_video_formats(info: dict[str, Any]) -> list[VideoFormatOption]:
    """
    Normalize raw yt-dlp formats into a clean, deduplicated table of video qualities.
    Prefers MP4 (H.264 + AAC) for broad compatibility while surfacing VP9/AV1 and HDR badges.
    """
    formats = info.get("formats") or []
    duration = int(info.get("duration") or 0) or None

    # Estimate best audio stream size for merged video+audio size approximations
    best_audio_bytes = 0.0
    for fmt in formats:
        if fmt.get("vcodec") == "none" and fmt.get("acodec") not in (None, "none"):
            ab = fmt.get("filesize") or fmt.get("filesize_approx")
            if not ab and fmt.get("abr") and duration:
                ab = (float(fmt["abr"]) * 1000.0 / 8.0) * float(duration)
            if ab and float(ab) > best_audio_bytes:
                best_audio_bytes = float(ab)
    if best_audio_bytes == 0.0 and duration:
        best_audio_bytes = (128_000.0 / 8.0) * float(duration)

    # Keyed by (height, ext, codec_badge, is_hdr) -> (score, VideoFormatOption)
    buckets: dict[tuple[int, str, str, bool], tuple[tuple[int, int, float, int], VideoFormatOption]] = {}

    for fmt in formats:
        vcodec = fmt.get("vcodec")
        ext = (fmt.get("ext") or "").lower()
        protocol = (fmt.get("protocol") or "").lower()
        height = fmt.get("height")

        # Skip audio-only, storyboard/mhtml, or formats without resolution
        if not vcodec or vcodec == "none":
            continue
        if ext in ("mhtml", "none") or protocol == "mhtml":
            continue
        if not height or int(height) < 144:
            continue

        height_int = int(height)
        target_ext = "webm" if ext == "webm" else "mp4"
        codec_badge = _detect_codec_badge(vcodec) or "VIDEO"
        is_hdr = _detect_hdr(fmt)
        acodec = fmt.get("acodec")
        needs_merge = not acodec or acodec == "none"
        fps = int(round(float(fmt["fps"]))) if fmt.get("fps") else None
        tbr = float(fmt["tbr"]) if fmt.get("tbr") else None
        size_mb = _estimate_size_mb(fmt, duration, best_audio_bytes)
        direct_https = 0 if "m3u8" in protocol else 1

        key = (height_int, target_ext, codec_badge, is_hdr)
        existing = buckets.get(key)

        # Prefer direct HTTPS DASH over HLS m3u8, then higher fps, higher bitrate, or muxed
        score = (direct_https, fps or 0, tbr or 0.0, 0 if needs_merge else 1)
        if existing is not None and score <= existing[0]:
            continue

        buckets[key] = (
            score,
            VideoFormatOption(
                format_id=str(fmt["format_id"]),
                quality=f"{height_int}p",
                height=height_int,
                fps=fps,
                ext=target_ext,
                vcodec=vcodec,
                acodec=acodec if not needs_merge else "aac",
                codec_badge=codec_badge,
                is_hdr=is_hdr,
                filesize_mb=size_mb,
                needs_merge=needs_merge,
                recommended=False,
                tbr=tbr,
            ),
        )

    # Sort descending by resolution, preferring MP4 H.264 first at each resolution
    def _sort_key(opt: VideoFormatOption) -> tuple[int, int, int, int, float]:
        mp4_pref = 1 if opt.ext == "mp4" else 0
        h264_pref = 1 if opt.codec_badge == "H.264" else 0
        return (opt.height, mp4_pref, h264_pref, opt.fps or 0, opt.tbr or 0.0)

    cleaned = sorted((entry[1] for entry in buckets.values()), key=_sort_key, reverse=True)

    # Mark a recommended default (1080p-class MP4 H.264 if available, else best <=1080p MP4)
    rec_set = False
    for opt in cleaned:
        if 1000 <= opt.height <= 1080 and opt.ext == "mp4" and opt.codec_badge == "H.264":
            opt.recommended = True
            rec_set = True
            break
    if not rec_set:
        for opt in cleaned:
            if opt.height <= 1080 and opt.ext == "mp4":
                opt.recommended = True
                rec_set = True
                break
    if not rec_set:
        for opt in cleaned:
            if opt.ext == "mp4":
                opt.recommended = True
                rec_set = True
                break
    if not rec_set and cleaned:
        cleaned[0].recommended = True

    return cleaned


def build_audio_options(duration: int | None) -> list[AudioFormatOption]:
    """Provide consistent MP3 (128/192/320) and M4A/Opus audio extraction choices."""

    def est(kbps: int) -> float | None:
        if not duration:
            return None
        return round(((kbps * 1000.0 / 8.0) * float(duration)) / (1024 * 1024), 1)

    return [
        AudioFormatOption(
            id="mp3-320",
            label="MP3 320 kbps",
            codec="MP3",
            bitrate_kbps=320,
            ext="mp3",
            filesize_mb=est(320),
        ),
        AudioFormatOption(
            id="mp3-192",
            label="MP3 192 kbps",
            codec="MP3",
            bitrate_kbps=192,
            ext="mp3",
            filesize_mb=est(192),
        ),
        AudioFormatOption(
            id="mp3-128",
            label="MP3 128 kbps",
            codec="MP3",
            bitrate_kbps=128,
            ext="mp3",
            filesize_mb=est(128),
        ),
        AudioFormatOption(
            id="m4a",
            label="M4A (AAC Best)",
            codec="AAC",
            bitrate_kbps=256,
            ext="m4a",
            filesize_mb=est(192),
        ),
        AudioFormatOption(
            id="opus",
            label="Opus (Best)",
            codec="Opus",
            bitrate_kbps=160,
            ext="opus",
            filesize_mb=est(160),
        ),
    ]


def _extract_subtitles(info: dict[str, Any]) -> list[SubtitleOption]:
    seen: dict[str, SubtitleOption] = {}
    for lang, tracks in (info.get("subtitles") or {}).items():
        if lang == "live_chat":
            continue
        name = tracks[0].get("name") if tracks and isinstance(tracks, list) else lang
        seen[lang] = SubtitleOption(lang=lang, name=str(name or lang), is_auto=False)

    for lang, tracks in (info.get("automatic_captions") or {}).items():
        if lang in seen or lang == "live_chat":
            continue
        # Only expose common clean languages for auto-captions so list stays readable
        if lang in ("en", "en-orig", "es", "fr", "de", "pt", "hi", "ja", "ko", "zh-Hans"):
            name = tracks[0].get("name") if tracks and isinstance(tracks, list) else lang
            seen[lang] = SubtitleOption(lang=lang, name=f"{name or lang} (auto)", is_auto=True)

    # Put English first
    items = list(seen.values())
    items.sort(key=lambda s: (0 if s.lang.startswith("en") else 1, 1 if s.is_auto else 0, s.lang))
    return items[:25]


def _pick_thumbnail(data: dict[str, Any]) -> str | None:
    if data.get("thumbnail"):
        return str(data["thumbnail"])
    thumbs = data.get("thumbnails") or []
    if thumbs:
        return str(thumbs[-1].get("url") or "")
    return None


def _extract_with_yt_fallback(opts: dict[str, Any], url: str, *, download: bool) -> dict[str, Any] | None:
    """
    Run yt-dlp extract_info; on YouTube failures caused by cloud IP bot checks
    or cookie/TV-client reload errors, retry with compatible fallback player clients.
    """
    try:
        with _open_ytdlp(opts) as ydl:
            return ydl.extract_info(url, download=download)
    except Exception as exc:
        lower = str(exc).lower()
        is_yt = "youtu" in url.lower()
        if not is_yt:
            raise

        has_cookies = _active_cookies_path() is not None
        if not has_cookies and ("not a bot" in lower or "sign in" in lower or "cookies" in lower):
            for clients in (["mweb", "web_safari", "web"], ["android_vr", "tv_simply", "ios"]):
                fallback_opts = dict(opts)
                fallback_opts["extractor_args"] = {"youtube": {"player_client": clients}}
                try:
                    with _open_ytdlp(fallback_opts) as ydl:
                        return ydl.extract_info(url, download=download)
                except Exception:
                    continue

        if has_cookies and (
            "reloaded" in lower
            or "no video formats" in lower
            or "sign in" in lower
            or "not a bot" in lower
            or "requested format" in lower
            or "cookies" in lower
        ):
            # 1) Try web_safari/web/mweb with cookies (fixes TV-client reload errors)
            fallback_opts = dict(opts)
            fallback_opts["extractor_args"] = {
                "youtube": {"player_client": ["mweb", "web_safari", "web"]}
            }
            try:
                with _open_ytdlp(fallback_opts) as ydl:
                    return ydl.extract_info(url, download=download)
            except Exception:
                # 2) If cookies rotated/expired, retry without cookies using PO-Token clients & mobile fallbacks
                no_cookie_opts = {k: v for k, v in opts.items() if k != "cookiefile"}
                for clients in (None, ["mweb", "web_safari", "web"], ["android_vr", "tv_simply", "ios"]):
                    attempt_opts = dict(no_cookie_opts)
                    if clients is not None:
                        attempt_opts["extractor_args"] = {"youtube": {"player_client": clients}}
                    try:
                        with _open_ytdlp(attempt_opts) as ydl:
                            return ydl.extract_info(url, download=download)
                    except Exception:
                        continue

        raise


def _extract_info_sync(url: str, platform: PlatformType) -> InfoResponse:
    """
    Synchronously extract metadata without downloading media.
    Uses extract_flat='in_playlist' for YouTube playlists so large playlists load quickly,
    and full extraction for single videos and Instagram carousels/stories.
    """
    opts = _base_ytdlp_opts()
    opts["skip_download"] = True

    is_yt_playlist = platform == "youtube" and _is_youtube_playlist_url(url)
    if is_yt_playlist:
        # Flat extraction avoids fetching formats for dozens of videos upfront
        opts["extract_flat"] = "in_playlist"
        opts["playlistend"] = 50
    else:
        # For single YouTube links with ?v=...&list=..., only extract the single video
        if platform == "youtube":
            opts["noplaylist"] = True

    info = _extract_with_yt_fallback(opts, url, download=False)

    if not info:
        raise RuntimeError("No media information returned.")

    info_type = info.get("_type")

    # YouTube playlist response
    if platform == "youtube" and info_type == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        items: list[MediaItem] = []
        for idx, entry in enumerate(entries, start=1):
            entry_id = str(entry.get("id") or idx)
            entry_url = entry.get("webpage_url") or entry.get("url") or ""
            if entry_url and not entry_url.startswith("http"):
                entry_url = f"https://www.youtube.com/watch?v={entry_id}"
            items.append(
                MediaItem(
                    id=entry_id,
                    index=idx,
                    title=str(entry.get("title") or f"Video {idx}"),
                    thumbnail=_pick_thumbnail(entry),
                    duration=int(entry["duration"]) if entry.get("duration") else None,
                    uploader=entry.get("uploader") or entry.get("channel") or info.get("uploader"),
                    url=entry_url,
                    media_type="video",
                )
            )
        return InfoResponse(
            url=url,
            platform=platform,
            kind="playlist",
            title=str(info.get("title") or "YouTube Playlist"),
            thumbnail=_pick_thumbnail(info) or (items[0].thumbnail if items else None),
            duration=None,
            uploader=info.get("uploader") or info.get("channel"),
            items=items,
            item_count=len(items),
        )

    # Instagram carousel or stories response
    if platform == "instagram" and info_type == "playlist":
        is_story = "/stories/" in url.lower()
        entries = [e for e in (info.get("entries") or []) if e]
        items = []
        for idx, entry in enumerate(entries, start=1):
            entry_formats = clean_video_formats(entry)
            is_video = bool(entry_formats) or (entry.get("vcodec") not in (None, "none"))
            dur = int(entry["duration"]) if entry.get("duration") else None
            preview = _pick_thumbnail(entry) or entry.get("url")
            items.append(
                MediaItem(
                    id=str(entry.get("id") or f"item-{idx}"),
                    index=idx,
                    title=str(entry.get("title") or f"{info.get('title') or 'Instagram'} ({idx})"),
                    thumbnail=preview,
                    duration=dur,
                    uploader=entry.get("uploader") or info.get("uploader"),
                    url=str(entry.get("webpage_url") or url),
                    media_type="video" if is_video else "image",
                    preview_url=str(entry.get("url") or preview or ""),
                    video_formats=entry_formats,
                    audio_formats=build_audio_options(dur) if is_video else [],
                )
            )
        return InfoResponse(
            url=url,
            platform=platform,
            kind="story" if is_story else "carousel",
            title=str(info.get("title") or "Instagram Post"),
            thumbnail=_pick_thumbnail(info) or (items[0].thumbnail if items else None),
            duration=None,
            uploader=info.get("uploader") or info.get("channel"),
            items=items,
            item_count=len(items),
        )

    # Single video (YouTube or single Instagram reel/post)
    duration = int(info["duration"]) if info.get("duration") else None
    video_formats = clean_video_formats(info)
    # Fallback option for single Instagram posts where formats list might be minimal
    if not video_formats and info.get("url"):
        height = int(info.get("height") or 720)
        video_formats = [
            VideoFormatOption(
                format_id="best",
                quality=f"{height}p",
                height=height,
                fps=int(round(float(info["fps"]))) if info.get("fps") else None,
                ext="mp4",
                codec_badge="H.264",
                needs_merge=False,
                recommended=True,
            )
        ]

    return InfoResponse(
        url=info.get("webpage_url") or url,
        platform=platform,
        kind="story" if (platform == "instagram" and "/stories/" in url.lower()) else "single",
        title=str(info.get("title") or "Untitled Video"),
        thumbnail=_pick_thumbnail(info),
        duration=duration,
        uploader=info.get("uploader") or info.get("channel") or info.get("uploader_id"),
        video_formats=video_formats,
        audio_formats=build_audio_options(duration),
        subtitles=_extract_subtitles(info),
        item_count=1,
    )


async def extract_media_info(url: str, platform: PlatformType) -> InfoResponse:
    return await asyncio.to_thread(_extract_info_sync, url, platform)


def _trim_with_ffmpeg(
    input_path: Path,
    output_dir: Path,
    start_sec: float | None,
    end_sec: float | None,
    is_audio: bool,
) -> Path:
    """
    Trim downloaded media using ffmpeg.
    Attempts fast stream copy first (-c copy); falls back to re-encoding if copy fails.
    """
    if start_sec is not None and end_sec is not None and end_sec <= start_sec:
        raise ValueError("End time must be greater than start time.")

    trimmed_path = output_dir / f"trimmed_{input_path.name}"
    time_args: list[str] = []
    if start_sec is not None:
        time_args.extend(["-ss", format_seconds_hhmmss(start_sec)])
    if end_sec is not None:
        time_args.extend(["-to", format_seconds_hhmmss(end_sec)])

    ffmpeg_bin = _resolve_ffmpeg_path() or "ffmpeg"

    # Attempt 1: stream copy (fast, lossless, minimal RAM)
    cmd_copy = [ffmpeg_bin, "-y", "-threads", "1", *time_args, "-i", str(input_path), "-c", "copy", str(trimmed_path)]
    proc = subprocess.run(cmd_copy, capture_output=True, text=True)
    if proc.returncode == 0 and trimmed_path.is_file() and trimmed_path.stat().st_size > 0:
        input_path.unlink(missing_ok=True)
        return trimmed_path

    # Attempt 2: low-memory single-thread re-encode for frame-accurate trim
    if is_audio:
        codec_args = ["-threads", "1", "-vn"]
    else:
        codec_args = [
            "-threads",
            "1",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "zerolatency",
            "-crf",
            "21",
            "-c:a",
            "aac",
        ]
    cmd_reencode = [ffmpeg_bin, "-y", *time_args, "-i", str(input_path), *codec_args, str(trimmed_path)]
    proc2 = subprocess.run(cmd_reencode, capture_output=True, text=True)
    if proc2.returncode == 0 and trimmed_path.is_file() and trimmed_path.stat().st_size > 0:
        input_path.unlink(missing_ok=True)
        return trimmed_path

    raise RuntimeError(f"ffmpeg trim failed: {proc2.stderr[-300:]}")


def _find_downloaded_file(job_dir: Path, exclude_exts: tuple[str, ...] = (".part", ".ytdl", ".temp")) -> Path:
    candidates = [
        p
        for p in job_dir.iterdir()
        if p.is_file() and not any(p.name.endswith(ext) for ext in exclude_exts)
    ]
    if not candidates:
        raise RuntimeError("Download finished but no output file was produced.")
    # Return largest file (in case thumbnail or metadata files exist alongside)
    candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
    return candidates[0]


def _download_thumbnail_sync(
    url: str, job_dir: Path, item_index: int | None = None
) -> tuple[Path, str, str]:
    opts = _base_ytdlp_opts()
    opts["skip_download"] = True
    if item_index is not None:
        opts["noplaylist"] = False
        opts["playlist_items"] = str(item_index)
    else:
        opts["noplaylist"] = True

    info = _extract_with_yt_fallback(opts, url, download=False)

    meta = info or {}
    if meta.get("_type") == "playlist" and meta.get("entries"):
        entries = [e for e in meta["entries"] if e]
        if entries:
            meta = entries[0]

    # For image-only carousel slides, prefer direct image URL if present
    thumb_url = None
    if item_index is not None and meta.get("vcodec") in (None, "none") and meta.get("url"):
        thumb_url = str(meta["url"])
    if not thumb_url:
        thumb_url = _pick_thumbnail(meta)
    if not thumb_url:
        raise RuntimeError("No thumbnail available for this URL.")
    title = str(meta.get("title") or "thumbnail")

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(thumb_url)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        ext = "jpg"
        if "png" in content_type:
            ext = "png"
        elif "webp" in content_type:
            ext = "webp"
        out_path = job_dir / f"{sanitize_filename(title)}.{ext}"
        out_path.write_bytes(resp.content)
        return out_path, title, ext


def _download_subtitle_sync(url: str, job_dir: Path, lang: str) -> tuple[Path, str, str]:
    opts = _base_ytdlp_opts()
    opts.update(
        {
            "skip_download": True,
            "noplaylist": True,
            # Write both creator subtitles and auto-generated captions, converted to SRT via ffmpeg
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": [lang or "en"],
            "subtitlesformat": "srt/best",
            "postprocessors": [
                {
                    "key": "FFmpegSubtitlesConvertor",
                    "format": "srt",
                }
            ],
            "outtmpl": str(job_dir / "%(title).80s.%(ext)s"),
        }
    )
    with _open_ytdlp(opts) as ydl:
        info = ydl.extract_info(url, download=True)

    srt_files = list(job_dir.glob("*.srt"))
    if not srt_files:
        # Fallback to any downloaded subtitle file (vtt/ttml)
        all_files = [p for p in job_dir.iterdir() if p.is_file()]
        if not all_files:
            raise RuntimeError(f"No subtitles available for language '{lang}'.")
        sub_path = all_files[0]
    else:
        sub_path = srt_files[0]

    title = str((info or {}).get("title") or "subtitles")
    return sub_path, title, sub_path.suffix.lstrip(".") or "srt"


def download_media_sync(
    *,
    url: str,
    platform: PlatformType,
    job_dir: Path,
    mode: str,
    format_id: str | None,
    audio_option: str | None,
    ext: str | None,
    start_sec: float | None,
    end_sec: float | None,
    subtitle_lang: str | None,
    item_index: int | None,
    progress_callback: Callable[[dict[str, Any]], None],
    quality_label: str | None = None,
) -> tuple[Path, str, str, str | None]:
    """
    Execute yt-dlp download with retries & fallback format selection.
    Returns (file_path, media_title, output_ext, thumbnail_url).
    """
    job_dir.mkdir(parents=True, exist_ok=True)

    if mode == "thumbnail":
        out_path, title, out_ext = _download_thumbnail_sync(url, job_dir, item_index=item_index)
        return out_path, title, out_ext, None

    if mode == "subtitle":
        out_path, title, out_ext = _download_subtitle_sync(url, job_dir, subtitle_lang or "en")
        return out_path, title, out_ext, None

    def _hook(d: dict[str, Any]) -> None:
        if settings.max_download_mb > 0 and d.get("status") == "downloading":
            limit_bytes = settings.max_download_mb * 1024 * 1024
            total = int(d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
            downloaded = int(d.get("downloaded_bytes") or 0)
            if total > limit_bytes or downloaded > limit_bytes:
                raise RuntimeError(
                    f"File exceeds this server's {settings.max_download_mb} MB memory limit. "
                    "Try 1080p/720p or trim a shorter clip."
                )
        progress_callback(d)

    outtmpl = str(job_dir / "media_%(autonumber)s.%(ext)s")

    # Build format attempt list for retry fallback
    if mode == "audio":
        audio_choice = audio_option or "mp3-320"
        codec = "mp3"
        bitrate = "320"
        if audio_choice == "mp3-192":
            codec, bitrate = "mp3", "192"
        elif audio_choice == "mp3-128":
            codec, bitrate = "mp3", "128"
        elif audio_choice == "m4a":
            codec, bitrate = "m4a", "0"
        elif audio_choice == "opus":
            codec, bitrate = "opus", "0"

        format_attempts = [
            "bestaudio/best",
            "best",
        ]
        postprocessors = [
            {
                # Extract audio track and transcode to requested codec via ffmpeg
                "key": "FFmpegExtractAudio",
                "preferredcodec": codec,
                "preferredquality": bitrate,
            }
        ]
        merge_format = None
    else:
        target_ext = "webm" if (ext or "").lower() == "webm" else "mp4"
        if format_id and format_id != "best":
            if target_ext == "mp4":
                # Prefer AAC/M4A audio when merging into MP4 for maximum device compatibility
                primary = f"{format_id}+bestaudio[ext=m4a]/{format_id}+bestaudio/{format_id}"
                fallback1 = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
            else:
                primary = f"{format_id}+bestaudio[ext=webm]/{format_id}+bestaudio/{format_id}"
                fallback1 = "bestvideo+bestaudio/best"
            format_attempts = [primary, fallback1, "bestvideo+bestaudio/best"]
        else:
            max_h: int | None = None
            if quality_label and quality_label.lower().endswith("p"):
                digits = quality_label[:-1].strip()
                if digits.isdigit():
                    max_h = int(digits)

            if max_h:
                format_attempts = [
                    f"bestvideo[height<={max_h}][ext=mp4]+bestaudio[ext=m4a]/best[height<={max_h}][ext=mp4]/bestvideo[height<={max_h}]+bestaudio/best[height<={max_h}]",
                    "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "bestvideo+bestaudio/best",
                ]
            else:
                format_attempts = [
                    "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "bestvideo+bestaudio/best",
                ]
        postprocessors = []
        merge_format = target_ext

    last_err: Exception | None = None
    info: dict[str, Any] | None = None

    for fmt_expr in format_attempts:
        # Clean partial files between format fallback retries
        for stale in job_dir.iterdir():
            if stale.is_file():
                stale.unlink(missing_ok=True)

        opts = _base_ytdlp_opts()
        opts.update(
            {
                "format": fmt_expr,
                "outtmpl": outtmpl,
                "progress_hooks": [_hook],
                # Ensure single videos don't trigger full playlist downloads
                "noplaylist": item_index is None,
            }
        )
        if item_index is not None:
            # Select a specific slide from an Instagram carousel
            opts["playlist_items"] = str(item_index)
            opts["noplaylist"] = False
        if merge_format:
            # Remux/merge video-only + audio-only into target container using ffmpeg
            opts["merge_output_format"] = merge_format
        if postprocessors:
            opts["postprocessors"] = postprocessors

        try:
            info = _extract_with_yt_fallback(opts, url, download=True)
            break
        except Exception as exc:
            if "exceeds this server's" in str(exc).lower():
                raise
            last_err = exc
            logger.warning("Format attempt '%s' failed; trying fallback if available.", fmt_expr)
            continue

    if info is None and last_err is not None:
        raise last_err

    downloaded = _find_downloaded_file(job_dir)

    if start_sec is not None or end_sec is not None:
        downloaded = _trim_with_ffmpeg(
            downloaded,
            job_dir,
            start_sec=start_sec,
            end_sec=end_sec,
            is_audio=(mode == "audio"),
        )

    # Resolve title & thumbnail (handle playlist item wrapper when item_index was used)
    meta = info or {}
    if meta.get("_type") == "playlist" and meta.get("entries"):
        entries = [e for e in meta["entries"] if e]
        if entries:
            meta = entries[0]

    title = str(meta.get("title") or "gramtube_download")
    thumb = _pick_thumbnail(meta)
    out_ext = downloaded.suffix.lstrip(".").lower() or ("mp3" if mode == "audio" else "mp4")
    return downloaded, title, out_ext, thumb


def download_carousel_zip_sync(
    *,
    url: str,
    job_dir: Path,
    item_indices: list[int] | None,
    title_hint: str | None,
    progress_callback: Callable[[dict[str, Any]], None],
) -> tuple[Path, str, str, str | None]:
    """Download all (or selected) items from an Instagram carousel and bundle into a ZIP."""
    job_dir.mkdir(parents=True, exist_ok=True)
    items_dir = job_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)

    opts = _base_ytdlp_opts()
    opts.update(
        {
            "format": "bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
            "outtmpl": str(items_dir / "%(autonumber)02d_%(title).50s.%(ext)s"),
            "progress_hooks": [progress_callback],
            "noplaylist": False,
        }
    )
    if item_indices:
        opts["playlist_items"] = ",".join(str(i) for i in item_indices)

    with _open_ytdlp(opts) as ydl:
        info = ydl.extract_info(url, download=True)

    # Also save any image-only slides that yt-dlp might skip if carousel mixes video + photo
    entries = [e for e in ((info or {}).get("entries") or []) if e]
    if entries:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            for idx, entry in enumerate(entries, start=1):
                if item_indices and idx not in item_indices:
                    continue
                if entry.get("vcodec") in (None, "none") and entry.get("url"):
                    img_url = str(entry["url"])
                    try:
                        r = client.get(img_url)
                        if r.status_code == 200:
                            ext = "jpg"
                            if "png" in r.headers.get("content-type", ""):
                                ext = "png"
                            img_path = items_dir / f"{idx:02d}_image.{ext}"
                            if not any(p.name.startswith(f"{idx:02d}_") for p in items_dir.iterdir()):
                                img_path.write_bytes(r.content)
                    except Exception:
                        pass

    files = sorted([p for p in items_dir.iterdir() if p.is_file()])
    if not files:
        raise RuntimeError("No carousel items could be downloaded.")

    title = title_hint or str((info or {}).get("title") or "instagram_carousel")
    zip_path = job_dir / f"{sanitize_filename(title)}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, arcname=f.name)

    return zip_path, title, "zip", _pick_thumbnail(info or {})


def upgrade_ytdlp_pip() -> str:
    """Upgrade yt-dlp using pip in the current Python environment and return the new version."""
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp[default]"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"pip upgrade failed: {proc.stderr[-300:]}")

    # Query fresh version in a new subprocess because yt_dlp is already imported in memory
    ver_proc = subprocess.run(
        [sys.executable, "-c", "import yt_dlp; print(yt_dlp.version.__version__)"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return ver_proc.stdout.strip() or get_ytdlp_version()
