from __future__ import annotations

import asyncio
import json
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from ..config import settings
from ..job_manager import DownloadJob, job_manager, new_job_id
from ..models import (
    BatchDownloadRequest,
    DownloadRequest,
    JobCreateResponse,
    JobStatusResponse,
    ZipDownloadRequest,
)
from ..rate_limit import InMemoryRateLimiter, get_client_ip
from ..validators import parse_timestamp_seconds, validate_media_url

router = APIRouter(prefix="/api", tags=["download"])
rate_limiter = InMemoryRateLimiter(
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
)


def _build_job(req: DownloadRequest) -> DownloadJob:
    url, platform = validate_media_url(req.url)
    start_sec = parse_timestamp_seconds(req.start_time)
    end_sec = parse_timestamp_seconds(req.end_time)
    if start_sec is not None and end_sec is not None and end_sec <= start_sec:
        raise HTTPException(status_code=400, detail="End time must be greater than start time.")

    quality = req.quality_label
    if not quality:
        if req.mode == "audio":
            quality = (req.audio_option or "mp3-320").upper()
        elif req.mode == "thumbnail":
            quality = "thumbnail"
        elif req.mode == "subtitle":
            quality = f"SRT ({req.subtitle_lang or 'en'})"
        else:
            quality = "best"

    return DownloadJob(
        job_id=new_job_id(),
        url=url,
        platform=platform,
        mode=req.mode,
        quality=quality,
        format_id=req.format_id,
        audio_option=req.audio_option,
        ext=req.ext,
        start_sec=start_sec,
        end_sec=end_sec,
        subtitle_lang=req.subtitle_lang,
        item_index=req.item_index,
        title_override=req.title_override,
    )


@router.post("/download", response_model=JobCreateResponse)
async def start_download(payload: DownloadRequest, request: Request) -> JobCreateResponse:
    await rate_limiter.check(get_client_ip(request))
    job = _build_job(payload)
    status = await job_manager.enqueue(job)
    return JobCreateResponse(
        job_id=status.job_id,
        status=status.status,
        queue_position=status.queue_position,
    )


@router.post("/download/zip", response_model=JobCreateResponse)
async def start_zip_download(payload: ZipDownloadRequest, request: Request) -> JobCreateResponse:
    await rate_limiter.check(get_client_ip(request))
    url, platform = validate_media_url(payload.url)
    if platform != "instagram":
        raise HTTPException(status_code=400, detail="ZIP bundle download is supported for Instagram carousels.")

    job = DownloadJob(
        job_id=new_job_id(),
        url=url,
        platform=platform,
        mode="carousel_zip",
        quality="All (ZIP)",
        title_override=payload.title,
        is_zip=True,
        zip_item_indices=payload.item_indices,
    )
    status = await job_manager.enqueue(job)
    return JobCreateResponse(
        job_id=status.job_id,
        status=status.status,
        queue_position=status.queue_position,
    )


@router.post("/download/batch", response_model=list[JobCreateResponse])
async def start_batch_download(payload: BatchDownloadRequest, request: Request) -> list[JobCreateResponse]:
    await rate_limiter.check(get_client_ip(request))
    responses: list[JobCreateResponse] = []
    for item in payload.items:
        job = _build_job(item)
        status = await job_manager.enqueue(job)
        responses.append(
            JobCreateResponse(
                job_id=status.job_id,
                status=status.status,
                queue_position=status.queue_position,
            )
        )
    return responses


@router.get("/progress/{job_id}")
async def get_progress(job_id: str, request: Request):
    """
    Supports both JSON polling (Accept: application/json or ?stream=0)
    and Server-Sent Events (Accept: text/event-stream or ?stream=1).
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Download job not found or expired.")

    accept = request.headers.get("accept", "")
    stream_param = request.query_params.get("stream")
    wants_sse = stream_param == "1" or ("text/event-stream" in accept and stream_param != "0")

    if not wants_sse:
        return job_manager.to_status(job)

    queue = job_manager.subscribe(job_id)
    if queue is None:
        raise HTTPException(status_code=404, detail="Download job not found or expired.")

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    update: JobStatusResponse = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(update.model_dump())}\n\n"
                    if update.status in ("completed", "failed"):
                        break
                except asyncio.TimeoutError:
                    # Keep SSE connection alive through proxies
                    yield ": heartbeat\n\n"
        finally:
            job_manager.unsubscribe(job_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/file/{job_id}")
async def download_file(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Download job not found or expired.")
    if job.status != "completed" or not job.file_path or not job.file_path.is_file():
        raise HTTPException(status_code=409, detail="File is not ready for download yet.")

    return FileResponse(
        path=job.file_path,
        filename=job.filename or job.file_path.name,
        media_type="application/octet-stream",
    )
