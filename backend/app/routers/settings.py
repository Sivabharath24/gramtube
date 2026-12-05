from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..config import settings
from ..db import delete_app_setting, get_app_settings, set_app_setting
from ..models import AppSettingsPayload, AppSettingsUpdate
from ..security import require_admin
from ..ytdlp_service import get_ytdlp_version, upgrade_ytdlp_pip

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=AppSettingsPayload)
async def read_settings() -> AppSettingsPayload:
    return await get_app_settings(ytdlp_version=get_ytdlp_version())


@router.post("/verify-admin")
async def verify_admin(_: None = Depends(require_admin)) -> dict[str, bool]:
    return {"ok": True}


@router.put("", response_model=AppSettingsPayload)
async def update_settings(
    payload: AppSettingsUpdate,
    _: None = Depends(require_admin),
) -> AppSettingsPayload:
    await set_app_setting("default_quality", payload.default_quality.strip() or "1080p")
    await set_app_setting("filename_template", payload.filename_template.strip() or "{title} - {quality}")
    return await get_app_settings(ytdlp_version=get_ytdlp_version())


@router.post("/cookies")
async def upload_cookies(
    file: UploadFile = File(...),
    _: None = Depends(require_admin),
) -> dict[str, object]:
    """
    Store Netscape-format cookies.txt locally for yt-dlp authentication.
    Contents are never logged or returned by any endpoint.
    """
    raw_bytes = await file.read(2 * 1024 * 1024 + 1)
    if len(raw_bytes) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Cookies file is too large (max 2 MB).")
    if not raw_bytes.strip():
        raise HTTPException(status_code=400, detail="Uploaded cookies file is empty.")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Cookies file must be valid UTF-8 text (Netscape format).")

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.cookies_path.write_text(text, encoding="utf-8")
    now_iso = datetime.now(timezone.utc).isoformat()
    await set_app_setting("cookies_updated_at", now_iso)
    return {"ok": True, "cookies_configured": True, "cookies_updated_at": now_iso}


@router.delete("/cookies")
async def remove_cookies(_: None = Depends(require_admin)) -> dict[str, object]:
    if settings.cookies_path.exists():
        settings.cookies_path.unlink()
    await delete_app_setting("cookies_updated_at")
    return {"ok": True, "cookies_configured": False}


@router.post("/update-ytdlp")
async def update_ytdlp(_: None = Depends(require_admin)) -> dict[str, str]:
    try:
        new_version = await asyncio.to_thread(upgrade_ytdlp_pip)
        return {"status": "updated", "version": new_version}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to update yt-dlp: {exc}")
