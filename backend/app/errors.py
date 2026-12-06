from __future__ import annotations

import re


_SENSITIVE_COOKIE_RE = re.compile(r"(cookie|sessionid|csrf|authorization)[^\n]*", re.IGNORECASE)
_SENSITIVE_PROXY_AUTH_RE = re.compile(r"(https?|socks5h?)://([^:@\s]+):([^@\s]+)@", re.IGNORECASE)


def sanitize_log_message(message: str) -> str:
    """Ensure cookie contents, headers, or proxy credentials are never leaked into logs or responses."""
    cleaned = _SENSITIVE_PROXY_AUTH_RE.sub(r"\1://[REDACTED]@", message)
    return _SENSITIVE_COOKIE_RE.sub("[REDACTED]", cleaned)


def map_ytdlp_error(exc: Exception) -> tuple[int, str]:
    """
    Convert raw yt-dlp / extractor exceptions into clean, user-friendly messages.
    Never exposes raw stack traces or cookie details.
    """
    raw = str(exc)
    lower = raw.lower()

    if "exceeds this server's" in lower or "memory limit" in lower:
        return 413, raw

    if "private video" in lower or "this video is private" in lower or "is private" in lower:
        return 403, "This video is private and cannot be downloaded."

    if any(
        token in lower
        for token in (
            "sign in to confirm your age",
            "sign in to confirm you're not a bot",
            "login required",
            "requested content is not available",
            "instagram sent an empty media response",
            "need to log in",
            "authentication",
            "cookies",
            "restricted profile",
        )
    ):
        return (
            401,
            "Login or age verification required. Upload a valid cookies.txt file in Settings to access this content.",
        )

    if any(
        token in lower
        for token in (
            "not available in your country",
            "geo-restricted",
            "geo restricted",
            "blocked it in your country",
            "region",
        )
    ):
        return 451, "This video is blocked or unavailable in the server's region."

    if any(
        token in lower
        for token in (
            "video unavailable",
            "has been removed",
            "deleted",
            "account associated with this video has been terminated",
            "does not exist",
            "404",
        )
    ):
        return 404, "This content was removed or does not exist."

    if any(token in lower for token in ("429", "too many requests", "rate-limit", "rate limit")):
        return 429, "Rate limited by the source platform. Please try again in a few moments."

    if any(token in lower for token in ("unsupported url", "no video formats found", "unable to extract")):
        return 400, "Unsupported link or no downloadable media found at this URL."

    if "ffmpeg" in lower:
        return 500, "Media processing failed while merging or converting streams with ffmpeg."

    return 422, "Could not fetch media details from this link. Please check the URL or try updating yt-dlp in Settings."
