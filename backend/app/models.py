from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


PlatformType = Literal["youtube", "instagram"]
MediaKind = Literal["single", "carousel", "playlist", "story"]
JobState = Literal["queued", "downloading", "processing", "completed", "failed"]


class InfoRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)


class BatchInfoRequest(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=25)


class VideoFormatOption(BaseModel):
    format_id: str
    quality: str  # e.g. "2160p", "1080p", "720p"
    height: int
    fps: int | None = None
    ext: str  # "mp4" or "webm"
    vcodec: str | None = None
    acodec: str | None = None
    codec_badge: str | None = None  # "H.264", "VP9", "AV1"
    is_hdr: bool = False
    filesize_mb: float | None = None
    needs_merge: bool = True
    recommended: bool = False
    tbr: float | None = None


class AudioFormatOption(BaseModel):
    id: str  # e.g. "mp3-320", "mp3-192", "mp3-128", "m4a", "opus"
    label: str
    codec: str
    bitrate_kbps: int | None = None
    ext: str
    filesize_mb: float | None = None


class SubtitleOption(BaseModel):
    lang: str
    name: str
    is_auto: bool = False


class MediaItem(BaseModel):
    id: str
    index: int
    title: str
    thumbnail: str | None = None
    duration: int | None = None
    uploader: str | None = None
    url: str
    media_type: Literal["video", "image"] = "video"
    preview_url: str | None = None
    video_formats: list[VideoFormatOption] = Field(default_factory=list)
    audio_formats: list[AudioFormatOption] = Field(default_factory=list)


class InfoResponse(BaseModel):
    url: str
    platform: PlatformType
    kind: MediaKind = "single"
    title: str
    thumbnail: str | None = None
    duration: int | None = None
    uploader: str | None = None
    video_formats: list[VideoFormatOption] = Field(default_factory=list)
    audio_formats: list[AudioFormatOption] = Field(default_factory=list)
    subtitles: list[SubtitleOption] = Field(default_factory=list)
    items: list[MediaItem] = Field(default_factory=list)
    item_count: int = 1


class DownloadRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    mode: Literal["video", "audio", "thumbnail", "subtitle"] = "video"
    format_id: str | None = None
    audio_option: str | None = None
    quality_label: str | None = None
    ext: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    subtitle_lang: str | None = "en"
    item_index: int | None = None
    title_override: str | None = None


class ZipDownloadRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    item_indices: list[int] | None = None
    title: str | None = None


class BatchDownloadRequest(BaseModel):
    items: list[DownloadRequest] = Field(..., min_length=1, max_length=25)


class JobCreateResponse(BaseModel):
    job_id: str
    status: JobState = "queued"
    queue_position: int = 0


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobState
    percent: float = 0.0
    speed: str | None = None
    eta: str | None = None
    queue_position: int = 0
    filename: str | None = None
    filesize: int | None = None
    error: str | None = None
    title: str | None = None
    platform: PlatformType | None = None
    quality: str | None = None
    mode: str | None = None


class AppSettingsPayload(BaseModel):
    default_quality: str = "1080p"
    filename_template: str = "{title} - {quality}"
    cookies_configured: bool = False
    cookies_updated_at: str | None = None
    ytdlp_version: str | None = None
    admin_required: bool = False


class AppSettingsUpdate(BaseModel):
    default_quality: str = Field(default="1080p", max_length=32)
    filename_template: str = Field(default="{title} - {quality}", min_length=1, max_length=120)


class HistoryEntry(BaseModel):
    id: int
    url: str
    platform: str
    title: str
    thumbnail: str | None = None
    quality: str
    mode: str
    ext: str
    filesize: int | None = None
    created_at: str
