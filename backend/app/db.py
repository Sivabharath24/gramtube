from __future__ import annotations

import aiosqlite
from pathlib import Path
from .config import settings
from .models import AppSettingsPayload, HistoryEntry


DEFAULT_QUALITY = "1080p"
DEFAULT_TEMPLATE = "{title} - {quality}"


async def init_db(db_path: Path | None = None) -> None:
    path = db_path or settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS download_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                platform TEXT NOT NULL,
                title TEXT NOT NULL,
                thumbnail TEXT,
                quality TEXT NOT NULL,
                mode TEXT NOT NULL,
                ext TEXT NOT NULL,
                filesize INTEGER,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await db.commit()


async def get_app_settings(ytdlp_version: str | None = None) -> AppSettingsPayload:
    async with aiosqlite.connect(settings.db_path) as db:
        cursor = await db.execute("SELECT key, value FROM app_settings")
        rows = await cursor.fetchall()
    data = {k: v for k, v in rows}
    render_secret = Path("/etc/secrets/cookies.txt")
    cookies_exists = (
        (settings.cookies_path.is_file() and settings.cookies_path.stat().st_size > 0)
        or (render_secret.is_file() and render_secret.stat().st_size > 0)
    )
    return AppSettingsPayload(
        default_quality=data.get("default_quality", DEFAULT_QUALITY),
        filename_template=data.get("filename_template", DEFAULT_TEMPLATE),
        cookies_configured=cookies_exists,
        cookies_updated_at=data.get("cookies_updated_at") if cookies_exists else None,
        ytdlp_version=ytdlp_version,
        admin_required=bool(settings.admin_token.strip()),
    )


async def set_app_setting(key: str, value: str) -> None:
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await db.commit()


async def delete_app_setting(key: str) -> None:
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute("DELETE FROM app_settings WHERE key = ?", (key,))
        await db.commit()


async def add_history_entry(
    *,
    url: str,
    platform: str,
    title: str,
    thumbnail: str | None,
    quality: str,
    mode: str,
    ext: str,
    filesize: int | None,
) -> int:
    async with aiosqlite.connect(settings.db_path) as db:
        cursor = await db.execute(
            """
            INSERT INTO download_history (url, platform, title, thumbnail, quality, mode, ext, filesize)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (url, platform, title, thumbnail, quality, mode, ext, filesize),
        )
        await db.commit()
        return int(cursor.lastrowid or 0)


async def list_history(limit: int = 100) -> list[HistoryEntry]:
    async with aiosqlite.connect(settings.db_path) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT id, url, platform, title, thumbnail, quality, mode, ext, filesize, created_at
            FROM download_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
    return [HistoryEntry(**dict(row)) for row in rows]


async def delete_history_entry(entry_id: int) -> bool:
    async with aiosqlite.connect(settings.db_path) as db:
        cursor = await db.execute("DELETE FROM download_history WHERE id = ?", (entry_id,))
        await db.commit()
        return cursor.rowcount > 0


async def clear_history() -> None:
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute("DELETE FROM download_history")
        await db.commit()
