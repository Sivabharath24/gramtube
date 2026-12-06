import asyncio
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.db import init_db
from app.job_manager import job_manager
from app.main import app
from app.models import InfoResponse, MediaItem, VideoFormatOption


@pytest_asyncio.fixture
async def client(tmp_path: Path):
    settings.temp_dir = tmp_path / "tmp"
    settings.data_dir = tmp_path / "data"
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    await init_db()
    await job_manager.start()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await job_manager.stop()


@pytest.mark.asyncio
async def test_health_and_validation(client: AsyncClient):
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    bad = await client.post("/api/info", json={"url": "https://example.com/video"})
    assert bad.status_code == 400
    assert "only supports" in bad.json()["detail"].lower()


@pytest.mark.asyncio
async def test_info_and_download_flow_mocked(client: AsyncClient, monkeypatch):
    async def fake_extract(url: str, platform: str):
        return InfoResponse(
            url=url,
            platform="youtube",
            kind="single",
            title="Sample Test Video",
            duration=60,
            uploader="Test Channel",
            video_formats=[
                VideoFormatOption(
                    format_id="137",
                    quality="1080p",
                    height=1080,
                    fps=30,
                    ext="mp4",
                    codec_badge="H.264",
                    recommended=True,
                )
            ],
        )

    def fake_download(**kwargs):
        job_dir: Path = kwargs["job_dir"]
        job_dir.mkdir(parents=True, exist_ok=True)
        out = job_dir / "sample.mp4"
        out.write_bytes(b"fake-mp4-bytes")
        kwargs["progress_callback"]({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100})
        kwargs["progress_callback"]({"status": "finished"})
        return out, "Sample Test Video", "mp4", None

    monkeypatch.setattr("app.routers.info.extract_media_info", fake_extract)
    monkeypatch.setattr("app.job_manager.download_media_sync", fake_download)

    info_res = await client.post("/api/info", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert info_res.status_code == 200
    assert info_res.json()["title"] == "Sample Test Video"

    dl_res = await client.post(
        "/api/download",
        json={
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "mode": "video",
            "format_id": "137",
            "quality_label": "1080p",
            "ext": "mp4",
        },
    )
    assert dl_res.status_code == 200
    job_id = dl_res.json()["job_id"]

    status_data = None
    for _ in range(30):
        prog = await client.get(f"/api/progress/{job_id}?stream=0")
        status_data = prog.json()
        if status_data["status"] == "completed":
            break
        await asyncio.sleep(0.05)

    assert status_data is not None
    assert status_data["status"] == "completed"
    assert status_data["filename"] == "Sample Test Video - 1080p.mp4"

    file_res = await client.get(f"/api/file/{job_id}")
    assert file_res.status_code == 200
    assert file_res.content == b"fake-mp4-bytes"

    hist_res = await client.get("/api/history")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1
    entry_id = hist_res.json()[0]["id"]

    del_hist = await client.delete(f"/api/history/{entry_id}")
    assert del_hist.status_code == 200


@pytest.mark.asyncio
async def test_instagram_carousel_and_zip(client: AsyncClient, monkeypatch):
    async def fake_extract(url: str, platform: str):
        return InfoResponse(
            url=url,
            platform="instagram",
            kind="carousel",
            title="IG Trip Carousel",
            item_count=2,
            items=[
                MediaItem(id="1", index=1, title="Slide 1", url=url, media_type="image"),
                MediaItem(id="2", index=2, title="Slide 2", url=url, media_type="video"),
            ],
        )

    def fake_zip(**kwargs):
        job_dir: Path = kwargs["job_dir"]
        job_dir.mkdir(parents=True, exist_ok=True)
        out = job_dir / "carousel.zip"
        out.write_bytes(b"PK\x03\x04fakezip")
        return out, "IG Trip Carousel", "zip", None

    monkeypatch.setattr("app.routers.info.extract_media_info", fake_extract)
    monkeypatch.setattr("app.job_manager.download_carousel_zip_sync", fake_zip)

    info_res = await client.post("/api/info", json={"url": "https://www.instagram.com/p/CxTest123/"})
    assert info_res.status_code == 200
    assert info_res.json()["kind"] == "carousel"
    assert info_res.json()["item_count"] == 2

    zip_res = await client.post(
        "/api/download/zip",
        json={"url": "https://www.instagram.com/p/CxTest123/", "title": "IG Trip Carousel"},
    )
    assert zip_res.status_code == 200
    job_id = zip_res.json()["job_id"]

    status_data = None
    for _ in range(30):
        prog = await client.get(f"/api/progress/{job_id}?stream=0")
        status_data = prog.json()
        if status_data["status"] == "completed":
            break
        await asyncio.sleep(0.05)

    assert status_data is not None
    assert status_data["status"] == "completed"
    assert status_data["filename"].endswith(".zip")


@pytest.mark.asyncio
async def test_settings_and_cookies_never_exposed(client: AsyncClient):
    res = await client.post(
        "/api/settings/cookies",
        files={"file": ("cookies.txt", b"# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tFALSE\t0\tSID\tsecret\n")},
    )
    assert res.status_code == 200
    assert res.json()["cookies_configured"] is True

    get_res = await client.get("/api/settings")
    assert get_res.status_code == 200
    assert "secret" not in get_res.text
    assert get_res.json()["cookies_configured"] is True

    upd_res = await client.put(
        "/api/settings",
        json={"default_quality": "720p", "filename_template": "{platform}_{title}_{quality}"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["default_quality"] == "720p"

    del_res = await client.delete("/api/settings/cookies")
    assert del_res.status_code == 200
    assert del_res.json()["cookies_configured"] is False


@pytest.mark.asyncio
async def test_trim_validation_rejects_inverted_range(client: AsyncClient):
    res = await client.post(
        "/api/download",
        json={
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "mode": "video",
            "start_time": "02:00",
            "end_time": "01:00",
        },
    )
    assert res.status_code == 400
    assert "greater than" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_batch_info_and_cleanup_expired(client: AsyncClient, monkeypatch, tmp_path: Path):
    async def fake_extract(url: str, platform: str):
        return InfoResponse(
            url=url,
            platform=platform,  # type: ignore[arg-type]
            kind="single",
            title="Batch Item",
            duration=30,
        )

    monkeypatch.setattr("app.routers.info.extract_media_info", fake_extract)

    res = await client.post(
        "/api/info/batch",
        json={
            "urls": [
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "https://vimeo.com/123456",
            ]
        },
    )
    assert res.status_code == 200
    results = res.json()["results"]
    assert len(results) == 2
    ok_items = [r for r in results if r["ok"]]
    err_items = [r for r in results if not r["ok"]]
    assert len(ok_items) == 1
    assert len(err_items) == 1

    # Verify expired temp directory cleanup
    stale_dir = settings.temp_dir / "orphan_job"
    stale_dir.mkdir(parents=True, exist_ok=True)
    (stale_dir / "file.mp4").write_bytes(b"123")
    import os, time

    old_ts = time.time() - (settings.temp_file_ttl_seconds + 120)
    os.utime(stale_dir, (old_ts, old_ts))
    removed = job_manager.cleanup_expired()
    assert removed >= 1
    assert not stale_dir.exists()


@pytest.mark.asyncio
async def test_admin_token_protects_settings_and_history_privacy(client: AsyncClient, monkeypatch):
    prev = settings.admin_token
    settings.admin_token = "super-secret-admin-key"
    try:
        s_get = await client.get("/api/settings")
        assert s_get.status_code == 200
        assert s_get.json()["admin_required"] is True
        assert "super-secret-admin-key" not in s_get.text

        unauth_hist = await client.get("/api/history")
        assert unauth_hist.status_code == 401

        unauth = await client.put(
            "/api/settings",
            json={"default_quality": "720p", "filename_template": "{title} - {quality}"},
        )
        assert unauth.status_code == 401

        unauth_del = await client.delete("/api/history")
        assert unauth_del.status_code == 401

        # Public download completes without writing visitor URLs into shared server history
        def fake_download(**kwargs):
            job_dir: Path = kwargs["job_dir"]
            job_dir.mkdir(parents=True, exist_ok=True)
            out = job_dir / "private.mp4"
            out.write_bytes(b"private-bytes")
            return out, "Private Video", "mp4", None

        monkeypatch.setattr("app.job_manager.download_media_sync", fake_download)
        dl_res = await client.post(
            "/api/download",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "mode": "video"},
        )
        assert dl_res.status_code == 200
        job_id = dl_res.json()["job_id"]
        assert len(job_id) == 32
        for _ in range(30):
            prog = await client.get(f"/api/progress/{job_id}?stream=0")
            if prog.json()["status"] == "completed":
                break
            await asyncio.sleep(0.05)

        auth_hist = await client.get("/api/history", headers={"X-Admin-Token": "super-secret-admin-key"})
        assert auth_hist.status_code == 200
        assert auth_hist.json() == []

        auth = await client.put(
            "/api/settings",
            json={"default_quality": "720p", "filename_template": "{title} - {quality}"},
            headers={"X-Admin-Token": "super-secret-admin-key"},
        )
        assert auth.status_code == 200

        auth_del = await client.delete(
            "/api/history",
            headers={"X-Admin-Token": "super-secret-admin-key"},
        )
        assert auth_del.status_code == 200
    finally:
        settings.admin_token = prev


@pytest.mark.asyncio
async def test_cookies_file_never_mutated_by_ytdlp_calls(tmp_path: Path):
    from app.ytdlp_service import _open_ytdlp

    cookie_file = tmp_path / "master_cookies.txt"
    original = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tFALSE\t0\tSID\tkeep-me\n"
    cookie_file.write_text(original, encoding="utf-8")

    with _open_ytdlp({"quiet": True, "cookiefile": str(cookie_file)}) as ydl:
        # Simulate yt-dlp clearing its cookiejar before exit/save_cookies
        ydl.cookiejar.clear()

    assert cookie_file.read_text(encoding="utf-8") == original


def test_proxy_setting_and_log_redaction():
    from app.errors import map_ytdlp_error, sanitize_log_message
    from app.ytdlp_service import _base_ytdlp_opts

    prev_proxy = settings.proxy_url
    settings.proxy_url = "http://alice:supersecret@proxy.example.com:8080"
    try:
        opts = _base_ytdlp_opts()
        assert opts["proxy"] == "http://alice:supersecret@proxy.example.com:8080"
        sanitized = sanitize_log_message("Proxy connect failed: http://alice:supersecret@proxy.example.com:8080")
        assert "supersecret" not in sanitized
        assert "[REDACTED]@proxy.example.com:8080" in sanitized
    finally:
        settings.proxy_url = prev_proxy

    code, msg = map_ytdlp_error(RuntimeError("File exceeds this server's 1500 MB memory limit."))
    assert code == 413
    assert "1500 MB" in msg

