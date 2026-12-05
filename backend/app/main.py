from __future__ import annotations

import base64
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db, set_app_setting
from .job_manager import job_manager
from .routers import download, history, info, settings as settings_router
from .ytdlp_service import get_ytdlp_version

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def _hydrate_cookies_from_env() -> None:
    """Write GRAMTUBE_COOKIES_B64 to cookies_path at startup so cookies survive ephemeral restarts."""
    raw_b64 = settings.cookies_b64.strip()
    if not raw_b64:
        return
    try:
        decoded = base64.b64decode(raw_b64).decode("utf-8")
        if decoded.strip():
            settings.data_dir.mkdir(parents=True, exist_ok=True)
            settings.cookies_path.write_text(decoded, encoding="utf-8")
    except Exception:
        logging.getLogger("gramtube").warning("Invalid GRAMTUBE_COOKIES_B64 value ignored.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    _hydrate_cookies_from_env()
    await init_db()
    if settings.cookies_path.is_file() and settings.cookies_path.stat().st_size > 0:
        await set_app_setting("cookies_updated_at", "env")
    await job_manager.start()
    try:
        yield
    finally:
        await job_manager.stop()


app = FastAPI(
    title="Gramtube API",
    version="1.0.0",
    description="Clean, fast, ad-free YouTube & Instagram downloader backend powered by yt-dlp and ffmpeg.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(info.router)
app.include_router(download.router)
app.include_router(settings_router.router)
app.include_router(history.router)


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "ytdlp_version": get_ytdlp_version(),
    }
