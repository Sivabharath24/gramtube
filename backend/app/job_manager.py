from __future__ import annotations

import asyncio
import logging
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .config import settings
from .db import add_history_entry, get_app_settings
from .errors import map_ytdlp_error, sanitize_log_message
from .models import JobState, JobStatusResponse, PlatformType
from .validators import apply_filename_template
from .ytdlp_service import download_carousel_zip_sync, download_media_sync

logger = logging.getLogger("gramtube.jobs")


def _format_speed(bps: float | None) -> str | None:
    if not bps or bps <= 0:
        return None
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    return f"{bps / 1024:.0f} KB/s"


def _format_eta(seconds: float | int | None) -> str | None:
    if seconds is None or seconds < 0:
        return None
    secs = int(seconds)
    if secs < 60:
        return f"{secs}s"
    mins, rem = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {rem:02d}s"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h {mins:02d}m"


@dataclass
class DownloadJob:
    job_id: str
    url: str
    platform: PlatformType
    mode: str
    quality: str
    format_id: str | None = None
    audio_option: str | None = None
    ext: str | None = None
    start_sec: float | None = None
    end_sec: float | None = None
    subtitle_lang: str | None = None
    item_index: int | None = None
    title_override: str | None = None
    is_zip: bool = False
    zip_item_indices: list[int] | None = None

    status: JobState = "queued"
    percent: float = 0.0
    speed: str | None = None
    eta: str | None = None
    filename: str | None = None
    filesize: int | None = None
    file_path: Path | None = None
    error: str | None = None
    title: str | None = None
    created_at: float = field(default_factory=time.time)
    completed_at: float | None = None
    subscribers: set[asyncio.Queue[JobStatusResponse]] = field(default_factory=set)

    @property
    def job_dir(self) -> Path:
        return settings.temp_dir / self.job_id


class JobManager:
    """Async download queue with bounded worker concurrency and 30-minute temp cleanup."""

    def __init__(self) -> None:
        self._jobs: dict[str, DownloadJob] = {}
        self._pending_order: list[str] = []
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._workers: list[asyncio.Task[None]] = []
        self._cleanup_task: asyncio.Task[None] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        settings.temp_dir.mkdir(parents=True, exist_ok=True)
        self._loop = asyncio.get_running_loop()
        # Recreate queue per event loop lifecycle so restarts/tests bind cleanly
        self._queue = asyncio.Queue()
        self._pending_order.clear()
        self._workers.clear()
        for idx in range(settings.max_concurrent_downloads):
            worker = asyncio.create_task(self._worker_loop(idx), name=f"gramtube-worker-{idx}")
            self._workers.append(worker)
        self._cleanup_task = asyncio.create_task(self._cleanup_loop(), name="gramtube-cleanup")

    async def stop(self) -> None:
        for task in self._workers:
            task.cancel()
        if self._cleanup_task:
            self._cleanup_task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        if self._cleanup_task:
            await asyncio.gather(self._cleanup_task, return_exceptions=True)
        self._workers.clear()

    def _queue_position(self, job_id: str) -> int:
        try:
            return self._pending_order.index(job_id) + 1
        except ValueError:
            return 0

    def to_status(self, job: DownloadJob) -> JobStatusResponse:
        return JobStatusResponse(
            job_id=job.job_id,
            status=job.status,
            percent=round(job.percent, 1),
            speed=job.speed,
            eta=job.eta,
            queue_position=self._queue_position(job.job_id) if job.status == "queued" else 0,
            filename=job.filename,
            filesize=job.filesize,
            error=job.error,
            title=job.title,
            platform=job.platform,
            quality=job.quality,
            mode=job.mode,
        )

    def _notify(self, job: DownloadJob) -> None:
        payload = self.to_status(job)
        for q in list(job.subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    async def enqueue(self, job: DownloadJob) -> JobStatusResponse:
        self._jobs[job.job_id] = job
        self._pending_order.append(job.job_id)
        await self._queue.put(job.job_id)
        return self.to_status(job)

    def get_job(self, job_id: str) -> DownloadJob | None:
        return self._jobs.get(job_id)

    def subscribe(self, job_id: str) -> asyncio.Queue[JobStatusResponse] | None:
        job = self._jobs.get(job_id)
        if not job:
            return None
        q: asyncio.Queue[JobStatusResponse] = asyncio.Queue(maxsize=64)
        job.subscribers.add(q)
        q.put_nowait(self.to_status(job))
        return q

    def unsubscribe(self, job_id: str, q: asyncio.Queue[JobStatusResponse]) -> None:
        job = self._jobs.get(job_id)
        if job:
            job.subscribers.discard(q)

    async def _worker_loop(self, worker_idx: int) -> None:
        while True:
            job_id = await self._queue.get()
            job = self._jobs.get(job_id)
            if job is None:
                self._queue.task_done()
                continue
            if job_id in self._pending_order:
                self._pending_order.remove(job_id)
            try:
                await self._run_job(job)
            except Exception as exc:
                logger.exception("Unexpected error in worker %s: %s", worker_idx, sanitize_log_message(str(exc)))
            finally:
                self._queue.task_done()

    async def _run_job(self, job: DownloadJob) -> None:
        job.status = "downloading"
        job.percent = 0.0
        self._notify(job)

        def on_progress(d: dict[str, Any]) -> None:
            if not self._loop:
                return
            status = d.get("status")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 100.0) if total > 0 else job.percent
                spd = _format_speed(d.get("speed"))
                eta = _format_eta(d.get("eta"))

                def _apply() -> None:
                    job.status = "downloading"
                    job.percent = min(99.0, max(0.0, pct))
                    job.speed = spd
                    job.eta = eta
                    self._notify(job)

                self._loop.call_soon_threadsafe(_apply)
            elif status == "finished":
                def _finish_dl() -> None:
                    job.status = "processing"
                    job.percent = 99.0
                    job.speed = None
                    job.eta = "0s"
                    self._notify(job)

                self._loop.call_soon_threadsafe(_finish_dl)

        try:
            if job.is_zip:
                out_path, title, out_ext, thumb = await asyncio.to_thread(
                    download_carousel_zip_sync,
                    url=job.url,
                    job_dir=job.job_dir,
                    item_indices=job.zip_item_indices,
                    title_hint=job.title_override,
                    progress_callback=on_progress,
                )
            else:
                out_path, title, out_ext, thumb = await asyncio.to_thread(
                    download_media_sync,
                    url=job.url,
                    platform=job.platform,
                    job_dir=job.job_dir,
                    mode=job.mode,
                    format_id=job.format_id,
                    audio_option=job.audio_option,
                    ext=job.ext,
                    start_sec=job.start_sec,
                    end_sec=job.end_sec,
                    subtitle_lang=job.subtitle_lang,
                    item_index=job.item_index,
                    progress_callback=on_progress,
                    quality_label=job.quality,
                )

            app_cfg = await get_app_settings()
            final_title = job.title_override or title
            download_name = apply_filename_template(
                app_cfg.filename_template,
                title=final_title,
                quality=job.quality,
                platform=job.platform,
                ext=out_ext,
            )

            job.title = final_title
            job.file_path = out_path
            job.filename = download_name
            job.filesize = out_path.stat().st_size if out_path.is_file() else None
            job.percent = 100.0
            job.speed = None
            job.eta = None
            job.status = "completed"
            job.completed_at = time.time()
            self._notify(job)

            # Public deployments (GRAMTUBE_ADMIN_TOKEN set) keep zero server-side download logs
            # so visitor activity stays strictly private to their own browser.
            if not settings.admin_token.strip():
                await add_history_entry(
                    url=job.url,
                    platform=job.platform,
                    title=final_title,
                    thumbnail=thumb,
                    quality=job.quality,
                    mode=job.mode,
                    ext=out_ext,
                    filesize=job.filesize,
                )
        except Exception as exc:
            _, friendly = map_ytdlp_error(exc)
            logger.warning("Job %s failed: %s", job.job_id, sanitize_log_message(str(exc)))
            job.status = "failed"
            job.error = friendly
            job.speed = None
            job.eta = None
            job.completed_at = time.time()
            self._notify(job)

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(settings.cleanup_interval_seconds)
            self.cleanup_expired()

    def cleanup_expired(self) -> int:
        now = time.time()
        ttl = settings.temp_file_ttl_seconds
        removed = 0

        # Remove expired tracked jobs
        for job_id, job in list(self._jobs.items()):
            ref_time = job.completed_at or job.created_at
            if job.status in ("completed", "failed") and (now - ref_time) > ttl:
                shutil.rmtree(job.job_dir, ignore_errors=True)
                self._jobs.pop(job_id, None)
                removed += 1

        # Remove any orphan directories in TEMP_DIR older than TTL
        if settings.temp_dir.is_dir():
            for child in settings.temp_dir.iterdir():
                if child.is_dir() and child.name not in self._jobs:
                    try:
                        age = now - child.stat().st_mtime
                        if age > ttl:
                            shutil.rmtree(child, ignore_errors=True)
                            removed += 1
                    except OSError:
                        pass
        return removed


job_manager = JobManager()


def new_job_id() -> str:
    return uuid.uuid4().hex
