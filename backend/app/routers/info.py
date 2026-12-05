from __future__ import annotations

import asyncio
from fastapi import APIRouter, HTTPException, Request

from ..config import settings
from ..errors import map_ytdlp_error
from ..models import BatchInfoRequest, InfoRequest, InfoResponse
from ..rate_limit import InMemoryRateLimiter, get_client_ip
from ..validators import validate_media_url
from ..ytdlp_service import extract_media_info

router = APIRouter(prefix="/api", tags=["info"])
rate_limiter = InMemoryRateLimiter(
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
)


@router.post("/info", response_model=InfoResponse)
async def fetch_info(payload: InfoRequest, request: Request) -> InfoResponse:
    await rate_limiter.check(get_client_ip(request))
    url, platform = validate_media_url(payload.url)
    try:
        return await extract_media_info(url, platform)
    except HTTPException:
        raise
    except Exception as exc:
        status_code, message = map_ytdlp_error(exc)
        raise HTTPException(status_code=status_code, detail=message)


@router.post("/info/batch")
async def fetch_batch_info(payload: BatchInfoRequest, request: Request) -> dict[str, list[dict]]:
    await rate_limiter.check(get_client_ip(request))
    cleaned_urls: list[tuple[str, str]] = []
    errors: list[dict] = []

    for raw in payload.urls:
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            url, platform = validate_media_url(stripped)
            cleaned_urls.append((url, platform))
        except HTTPException as exc:
            errors.append({"url": stripped, "ok": False, "error": exc.detail})

    async def _fetch_one(u: str, p: str) -> dict:
        try:
            info = await extract_media_info(u, p)  # type: ignore[arg-type]
            return {"url": u, "ok": True, "info": info.model_dump()}
        except Exception as exc:
            _, msg = map_ytdlp_error(exc)
            return {"url": u, "ok": False, "error": msg}

    fetched = await asyncio.gather(*[_fetch_one(u, p) for u, p in cleaned_urls])
    return {"results": [*fetched, *errors]}
