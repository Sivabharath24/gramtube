from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .job_manager import job_manager
from .routers import download, history, info, settings as settings_router
from .ytdlp_service import get_ytdlp_version

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    await init_db()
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
