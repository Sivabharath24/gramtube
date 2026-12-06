"""
Sync fresh YouTube & Instagram browser cookies from this Windows/macOS/Linux PC
to your live Gramtube backend (and optionally update GRAMTUBE_COOKIES_B64 on Render).

Usage examples:
  python scripts/sync_cookies.py --browser chrome --admin-token YOUR_ADMIN_TOKEN
  python scripts/sync_cookies.py --file cookies.txt --admin-token YOUR_ADMIN_TOKEN

Optional env vars (to avoid typing flags each time):
  GRAMTUBE_API_URL        (default: https://gramtube-api.onrender.com)
  GRAMTUBE_ADMIN_TOKEN    (required to upload to /api/settings/cookies)
  RENDER_API_KEY          (optional: also persists GRAMTUBE_COOKIES_B64 on Render)
  RENDER_SERVICE_ID       (optional: Render Web Service ID, e.g. srv-...)
"""
from __future__ import annotations

import argparse
import base64
import os
import tempfile
from pathlib import Path

import httpx


TARGET_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "google.com",
    "googlevideo.com",
    "instagram.com",
)


def extract_filtered_netscape_cookies(browser: str) -> str:
    from yt_dlp.cookies import YoutubeDLCookieJar, extract_cookies_from_browser

    src_jar = extract_cookies_from_browser(browser)
    out_jar = YoutubeDLCookieJar()
    for cookie in src_jar:
        domain = (cookie.domain or "").lstrip(".").lower()
        if any(domain == d or domain.endswith(f".{d}") for d in TARGET_DOMAINS):
            out_jar.set_cookie(cookie)

    with tempfile.NamedTemporaryFile(mode="w+", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp_path = Path(tmp.name)
    try:
        out_jar.save(str(tmp_path), ignore_discard=True, ignore_expires=True)
        return tmp_path.read_text(encoding="utf-8")
    finally:
        tmp_path.unlink(missing_ok=True)


def upload_to_gramtube(api_url: str, admin_token: str, cookies_text: str) -> None:
    url = f"{api_url.rstrip('/')}/api/settings/cookies"
    resp = httpx.post(
        url,
        headers={"X-Admin-Token": admin_token},
        files={"file": ("cookies.txt", cookies_text.encode("utf-8"), "text/plain")},
        timeout=60.0,
    )
    resp.raise_for_status()
    print(f"[OK] Uploaded live cookies to {url}: {resp.json()}")


def persist_render_env(render_api_key: str, service_id: str, cookies_text: str) -> None:
    b64 = base64.b64encode(cookies_text.encode("utf-8")).decode("ascii")
    url = f"https://api.render.com/v1/services/{service_id}/env-vars/GRAMTUBE_COOKIES_B64"
    resp = httpx.put(
        url,
        headers={
            "Authorization": f"Bearer {render_api_key}",
            "Content-Type": "application/json",
        },
        json={"value": b64},
        timeout=30.0,
    )
    resp.raise_for_status()
    print(f"[OK] Persisted GRAMTUBE_COOKIES_B64 in Render service {service_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync local browser cookies to Gramtube.")
    parser.add_argument("--browser", default="chrome", help="Browser name (chrome, edge, firefox, brave)")
    parser.add_argument("--file", type=Path, help="Optional existing cookies.txt instead of reading browser")
    parser.add_argument(
        "--api-url",
        default=os.environ.get("GRAMTUBE_API_URL", "https://gramtube-api.onrender.com"),
    )
    parser.add_argument("--admin-token", default=os.environ.get("GRAMTUBE_ADMIN_TOKEN", ""))
    parser.add_argument("--render-api-key", default=os.environ.get("RENDER_API_KEY", ""))
    parser.add_argument("--render-service-id", default=os.environ.get("RENDER_SERVICE_ID", ""))
    args = parser.parse_args()

    if not args.admin_token:
        raise SystemExit("Missing admin token. Pass --admin-token or set GRAMTUBE_ADMIN_TOKEN.")

    if args.file:
        cookies_text = args.file.read_text(encoding="utf-8")
    else:
        cookies_text = extract_filtered_netscape_cookies(args.browser)

    if not cookies_text.strip():
        raise SystemExit("No YouTube/Instagram cookies found to sync.")

    upload_to_gramtube(args.api_url, args.admin_token, cookies_text)
    if args.render_api_key and args.render_service_id:
        persist_render_env(args.render_api_key, args.render_service_id, cookies_text)


if __name__ == "__main__":
    main()
