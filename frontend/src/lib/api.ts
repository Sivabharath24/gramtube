import type {
  AppSettingsPayload,
  BatchInfoItem,
  DownloadRequestPayload,
  HistoryEntry,
  InfoResponse,
  JobStatusResponse,
} from "./types";

const API_URL_STORAGE_KEY = "gramtube-api-url";

export function getStoredApiUrlOverride(): string {
  if (typeof window === "undefined") return "";
  return (window.localStorage.getItem(API_URL_STORAGE_KEY) || "").trim().replace(/\/$/, "");
}

export function setStoredApiUrlOverride(url: string): void {
  if (typeof window === "undefined") return;
  const cleaned = url.trim().replace(/\/$/, "");
  if (cleaned) window.localStorage.setItem(API_URL_STORAGE_KEY, cleaned);
  else window.localStorage.removeItem(API_URL_STORAGE_KEY);
}

function resolveApiBase(): string {
  const override = getStoredApiUrlOverride();
  if (override) return override;

  const rawApiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (rawApiUrl !== undefined && rawApiUrl.trim() !== "") {
    return rawApiUrl.trim().replace(/\/$/, "");
  }
  if (typeof window !== "undefined") {
    const { hostname, port, protocol } = window.location;
    if ((hostname === "localhost" || hostname === "127.0.0.1") && port === "3000") {
      return `${protocol}//${hostname}:8000`;
    }
    if (rawApiUrl !== undefined) {
      return "";
    }
    // Use same-origin (/api/*) when served behind proxy, tunnel, or Caddy
    return "";
  }
  return "http://localhost:8000";
}

export function getApiBase(): string {
  return resolveApiBase();
}

const ADMIN_TOKEN_KEY = "gramtube-admin-token";

export function getStoredAdminToken(): string {
  if (typeof window === "undefined") return "";
  return window.sessionStorage.getItem(ADMIN_TOKEN_KEY) || "";
}

export function setStoredAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  const trimmed = token.trim();
  if (trimmed) window.sessionStorage.setItem(ADMIN_TOKEN_KEY, trimmed);
  else window.sessionStorage.removeItem(ADMIN_TOKEN_KEY);
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredAdminToken();
  const res = await fetch(`${getApiBase()}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { "X-Admin-Token": token } : {}),
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

export async function fetchMediaInfo(url: string): Promise<InfoResponse> {
  return apiFetch<InfoResponse>("/api/info", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export async function fetchBatchMediaInfo(urls: string[]): Promise<{ results: BatchInfoItem[] }> {
  return apiFetch<{ results: BatchInfoItem[] }>("/api/info/batch", {
    method: "POST",
    body: JSON.stringify({ urls }),
  });
}

export async function startDownloadJob(
  payload: DownloadRequestPayload
): Promise<{ job_id: string; status: string; queue_position: number }> {
  return apiFetch("/api/download", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function startZipDownloadJob(
  url: string,
  itemIndices?: number[],
  title?: string
): Promise<{ job_id: string; status: string; queue_position: number }> {
  return apiFetch("/api/download/zip", {
    method: "POST",
    body: JSON.stringify({ url, item_indices: itemIndices, title }),
  });
}

export async function startBatchDownloadJobs(
  items: DownloadRequestPayload[]
): Promise<Array<{ job_id: string; status: string; queue_position: number }>> {
  return apiFetch("/api/download/batch", {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}

export async function getJobProgress(jobId: string): Promise<JobStatusResponse> {
  return apiFetch<JobStatusResponse>(`/api/progress/${encodeURIComponent(jobId)}?stream=0`);
}

export function subscribeJobProgress(
  jobId: string,
  onUpdate: (status: JobStatusResponse) => void,
  onError?: () => void
): () => void {
  const es = new EventSource(`${getApiBase()}/api/progress/${encodeURIComponent(jobId)}?stream=1`);

  es.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data) as JobStatusResponse;
      onUpdate(data);
      if (data.status === "completed" || data.status === "failed") {
        es.close();
      }
    } catch {
      // ignore malformed event
    }
  };

  es.onerror = () => {
    es.close();
    onError?.();
  };

  return () => es.close();
}

export function getDownloadFileUrl(jobId: string): string {
  return `${getApiBase()}/api/file/${encodeURIComponent(jobId)}`;
}

export async function fetchSettings(): Promise<AppSettingsPayload> {
  return apiFetch<AppSettingsPayload>("/api/settings");
}

export async function verifyAdminToken(token: string): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>("/api/settings/verify-admin", {
    method: "POST",
    headers: { "X-Admin-Token": token.trim() },
  });
}

export async function saveSettings(payload: {
  default_quality: string;
  filename_template: string;
}): Promise<AppSettingsPayload> {
  return apiFetch<AppSettingsPayload>("/api/settings", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function uploadCookiesFile(
  file: File
): Promise<{ ok: boolean; cookies_configured: boolean; cookies_updated_at: string }> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch("/api/settings/cookies", {
    method: "POST",
    body: form,
  });
}

export async function deleteCookiesFile(): Promise<{ ok: boolean; cookies_configured: boolean }> {
  return apiFetch("/api/settings/cookies", { method: "DELETE" });
}

export async function upgradeYtdlp(): Promise<{ status: string; version: string }> {
  return apiFetch("/api/settings/update-ytdlp", { method: "POST" });
}

export async function fetchHistory(): Promise<HistoryEntry[]> {
  return apiFetch<HistoryEntry[]>("/api/history");
}

export async function deleteHistoryItem(id: number): Promise<{ ok: boolean }> {
  return apiFetch(`/api/history/${id}`, { method: "DELETE" });
}

export async function clearAllHistory(): Promise<{ ok: boolean }> {
  return apiFetch("/api/history", { method: "DELETE" });
}
