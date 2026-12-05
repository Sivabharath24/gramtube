export type PlatformType = "youtube" | "instagram";
export type MediaKind = "single" | "carousel" | "playlist" | "story";
export type JobState = "queued" | "downloading" | "processing" | "completed" | "failed";

export interface VideoFormatOption {
  format_id: string;
  quality: string;
  height: number;
  fps: number | null;
  ext: string;
  vcodec: string | null;
  acodec: string | null;
  codec_badge: string | null;
  is_hdr: boolean;
  filesize_mb: number | null;
  needs_merge: boolean;
  recommended: boolean;
}

export interface AudioFormatOption {
  id: string;
  label: string;
  codec: string;
  bitrate_kbps: number | null;
  ext: string;
  filesize_mb: number | null;
}

export interface SubtitleOption {
  lang: string;
  name: string;
  is_auto: boolean;
}

export interface MediaItem {
  id: string;
  index: number;
  title: string;
  thumbnail: string | null;
  duration: number | null;
  uploader: string | null;
  url: string;
  media_type: "video" | "image";
  preview_url: string | null;
  video_formats: VideoFormatOption[];
  audio_formats: AudioFormatOption[];
}

export interface InfoResponse {
  url: string;
  platform: PlatformType;
  kind: MediaKind;
  title: string;
  thumbnail: string | null;
  duration: number | null;
  uploader: string | null;
  video_formats: VideoFormatOption[];
  audio_formats: AudioFormatOption[];
  subtitles: SubtitleOption[];
  items: MediaItem[];
  item_count: number;
}

export interface DownloadRequestPayload {
  url: string;
  mode: "video" | "audio" | "thumbnail" | "subtitle";
  format_id?: string | null;
  audio_option?: string | null;
  quality_label?: string | null;
  ext?: string | null;
  start_time?: string | null;
  end_time?: string | null;
  subtitle_lang?: string | null;
  item_index?: number | null;
  title_override?: string | null;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobState;
  percent: number;
  speed: string | null;
  eta: string | null;
  queue_position: number;
  filename: string | null;
  filesize: number | null;
  error: string | null;
  title: string | null;
  platform: PlatformType | null;
  quality: string | null;
  mode: string | null;
}

export interface AppSettingsPayload {
  default_quality: string;
  filename_template: string;
  cookies_configured: boolean;
  cookies_updated_at: string | null;
  ytdlp_version: string | null;
  admin_required?: boolean;
}

export interface HistoryEntry {
  id: number;
  url: string;
  platform: string;
  title: string;
  thumbnail: string | null;
  quality: string;
  mode: string;
  ext: string;
  filesize: number | null;
  created_at: string;
}

export interface BatchInfoItem {
  url: string;
  ok: boolean;
  info?: InfoResponse;
  error?: string;
}
