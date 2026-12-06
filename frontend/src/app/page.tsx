"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  fetchBatchMediaInfo,
  fetchMediaInfo,
  fetchSettings,
  getApiBase,
  startBatchDownloadJobs,
  startDownloadJob,
  startZipDownloadJob,
} from "@/lib/api";
import { recordLocalHistory } from "@/lib/localHistory";
import type {
  BatchInfoItem,
  DownloadRequestPayload,
  InfoResponse,
  JobStatusResponse,
} from "@/lib/types";
import { CarouselGrid } from "@/components/CarouselGrid";
import { JobProgressBar } from "@/components/JobProgressBar";
import { PlaylistList } from "@/components/PlaylistList";
import { ResultCard } from "@/components/ResultCard";
import { SkeletonCard } from "@/components/SkeletonCard";

function formatReceiptError(raw: string): string {
  const lower = raw.toLowerCase();
  if (lower.includes("cookies") || lower.includes("login") || lower.includes("age verification")) {
    return "this one needs cookies. add them in settings.";
  }
  if (lower.includes("private")) {
    return "this one is private.";
  }
  if (lower.includes("region") || lower.includes("country")) {
    return "blocked in this region.";
  }
  if (lower.includes("only supports") || lower.includes("unsupported")) {
    return "couldn't read that link.";
  }
  return raw.toLowerCase();
}

function HomeContent() {
  const searchParams = useSearchParams();
  const [batchMode, setBatchMode] = useState(false);
  const [urlInput, setUrlInput] = useState("");
  const [batchInput, setBatchInput] = useState("");
  const [inputFocused, setInputFocused] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<InfoResponse | null>(null);
  const [batchResults, setBatchResults] = useState<BatchInfoItem[]>([]);
  const [jobs, setJobs] = useState<JobStatusResponse[]>([]);
  const [defaultQuality, setDefaultQuality] = useState("1080p");
  const jobMetaRef = useRef<Map<string, { url: string; platform: "youtube" | "instagram" }>>(new Map());
  const recordedJobsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    // Pre-warm backend (wakes free-tier Render instance while user pastes a link)
    fetch(`${getApiBase()}/api/health`).catch(() => {});
    fetchSettings()
      .then((s) => setDefaultQuality(s.default_quality || "1080p"))
      .catch(() => {});
  }, []);

  const handleFetchSingle = useCallback(async (targetUrl: string) => {
    const trimmed = targetUrl.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setInfo(null);
    setBatchResults([]);
    try {
      const data = await fetchMediaInfo(trimmed);
      setInfo(data);
    } catch (err) {
      const raw = err instanceof Error ? err.message : "couldn't read that link.";
      setError(formatReceiptError(raw));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const prefill = searchParams.get("url");
    if (prefill) {
      setBatchMode(false);
      setUrlInput(prefill);
      handleFetchSingle(prefill);
    }
  }, [searchParams, handleFetchSingle]);

  const handleFetchBatch = async () => {
    const urls = batchInput
      .split(/\r?\n/)
      .map((u) => u.trim())
      .filter(Boolean);
    if (!urls.length) return;
    setLoading(true);
    setError(null);
    setInfo(null);
    setBatchResults([]);
    try {
      const data = await fetchBatchMediaInfo(urls);
      setBatchResults(data.results || []);
    } catch (err) {
      const raw = err instanceof Error ? err.message : "couldn't read those links.";
      setError(formatReceiptError(raw));
    } finally {
      setLoading(false);
    }
  };

  const handlePaste = async () => {
    try {
      const clip = await navigator.clipboard.readText();
      if (clip) {
        if (batchMode) {
          setBatchInput((prev) => (prev ? `${prev}\n${clip.trim()}` : clip.trim()));
        } else {
          setUrlInput(clip.trim());
        }
      }
    } catch {
      setError("clipboard blocked. paste with ctrl+v / cmd+v.");
    }
  };

  const enqueueJob = (jobId: string, title: string, quality: string, mode: string) => {
    setJobs((prev) => [
      {
        job_id: jobId,
        status: "queued",
        percent: 0,
        speed: null,
        eta: null,
        queue_position: 0,
        filename: null,
        filesize: null,
        error: null,
        title,
        platform: null,
        quality,
        mode,
      },
      ...prev,
    ]);
  };

  const inferPlatform = (url: string): "youtube" | "instagram" =>
    url.toLowerCase().includes("instagram") ? "instagram" : "youtube";

  const handleStartDownload = async (payload: DownloadRequestPayload) => {
    setError(null);
    try {
      const res = await startDownloadJob(payload);
      jobMetaRef.current.set(res.job_id, {
        url: payload.url,
        platform: inferPlatform(payload.url),
      });
      enqueueJob(
        res.job_id,
        payload.title_override || "preparing slip...",
        payload.quality_label || payload.mode,
        payload.mode
      );
    } catch (err) {
      setError(formatReceiptError(err instanceof Error ? err.message : "couldn't start download."));
    }
  };

  const handleDownloadZip = async (url: string, title?: string) => {
    setError(null);
    try {
      const res = await startZipDownloadJob(url, undefined, title);
      jobMetaRef.current.set(res.job_id, {
        url,
        platform: "instagram",
      });
      enqueueJob(res.job_id, title || "instagram carousel", "all (zip)", "carousel_zip");
    } catch (err) {
      setError(formatReceiptError(err instanceof Error ? err.message : "couldn't start zip."));
    }
  };

  const handleBatchDownload = async (items: DownloadRequestPayload[]) => {
    setError(null);
    try {
      const created = await startBatchDownloadJobs(items);
      created.forEach((job, idx) => {
        const item = items[idx];
        if (item?.url) {
          jobMetaRef.current.set(job.job_id, {
            url: item.url,
            platform: inferPlatform(item.url),
          });
        }
        enqueueJob(
          job.job_id,
          item?.title_override || "queued slip",
          item?.quality_label || item?.mode || "best",
          item?.mode || "video"
        );
      });
    } catch (err) {
      setError(formatReceiptError(err instanceof Error ? err.message : "couldn't queue batch."));
    }
  };

  const handleJobUpdate = useCallback((next: JobStatusResponse) => {
    setJobs((prev) => prev.map((j) => (j.job_id === next.job_id ? next : j)));
    if (next.status === "completed" && !recordedJobsRef.current.has(next.job_id)) {
      recordedJobsRef.current.add(next.job_id);
      const meta = jobMetaRef.current.get(next.job_id);
      const dotIdx = next.filename ? next.filename.lastIndexOf(".") : -1;
      const ext = dotIdx > -1 && next.filename ? next.filename.slice(dotIdx + 1).toLowerCase() : "mp4";
      recordLocalHistory({
        url: meta?.url || "",
        platform: next.platform || meta?.platform || "youtube",
        title: next.title || next.filename || "media",
        thumbnail: null,
        quality: next.quality || next.mode || "best",
        mode: next.mode || "video",
        ext,
        filesize: next.filesize,
      });
    }
  }, []);

  const handleDismissJob = (jobId: string) => {
    setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
  };

  return (
    <div className="space-y-6">
      {/* Minimal Receipt Prompt & Dashed Input */}
      <section className="space-y-3">
        <p className="text-sm text-[var(--ink)]">paste a link.</p>

        {!batchMode ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleFetchSingle(urlInput);
            }}
            className="space-y-2.5"
          >
            <div className="relative flex items-center gap-2 border-b border-dashed border-[var(--border)] pb-2 focus-within:border-[var(--ink)]">
              {/* Blinking block cursor when empty and unfocused */}
              {!urlInput && !inputFocused && (
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute left-0 top-1/2 -translate-y-1/2 block-cursor"
                />
              )}

              <input
                type="url"
                value={urlInput}
                onFocus={() => setInputFocused(true)}
                onBlur={() => setInputFocused(false)}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="youtube or instagram url"
                aria-label="Paste a YouTube or Instagram link"
                className={`w-full bg-transparent py-1 text-sm text-[var(--ink)] placeholder:text-[var(--muted)]/60 focus:outline-none ${
                  !urlInput && !inputFocused ? "pl-3.5" : ""
                }`}
              />

              <button
                type="button"
                onClick={handlePaste}
                className="shrink-0 text-xs lowercase text-[var(--muted)] underline underline-offset-4 hover:text-[var(--ink)] cursor-pointer"
              >
                paste
              </button>

              <button
                type="submit"
                disabled={loading || !urlInput.trim()}
                className="shrink-0 rounded-[2px] bg-[var(--accent)] px-3.5 py-1.5 text-xs font-medium lowercase text-[var(--accent-ink)] transition-opacity hover:opacity-90 disabled:opacity-45 cursor-pointer"
              >
                {loading ? "printing..." : "print"}
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-2.5">
            <textarea
              rows={4}
              value={batchInput}
              onChange={(e) => setBatchInput(e.target.value)}
              placeholder={"paste multiple links, one per line...\nhttps://www.youtube.com/watch?v=...\nhttps://www.instagram.com/reel/..."}
              className="w-full resize-y border border-dashed border-[var(--border)] bg-transparent p-2.5 text-xs leading-relaxed text-[var(--ink)] placeholder:text-[var(--muted)]/60 focus:border-[var(--ink)] focus:outline-none"
            />
            <div className="flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={handlePaste}
                className="text-xs lowercase text-[var(--muted)] underline underline-offset-4 hover:text-[var(--ink)] cursor-pointer"
              >
                paste
              </button>
              <button
                type="button"
                disabled={loading || !batchInput.trim()}
                onClick={handleFetchBatch}
                className="rounded-[2px] bg-[var(--accent)] px-3.5 py-1.5 text-xs font-medium lowercase text-[var(--accent-ink)] transition-opacity hover:opacity-90 disabled:opacity-45 cursor-pointer"
              >
                {loading ? "printing..." : "print all"}
              </button>
            </div>
          </div>
        )}

        {/* Small batch toggle under input */}
        <div className="flex items-center justify-between text-[11px] text-[var(--muted)]">
          <button
            type="button"
            onClick={() => setBatchMode((v) => !v)}
            className="hover:text-[var(--ink)] cursor-pointer"
          >
            {batchMode ? "[x] batch" : "[ ] batch"}
          </button>
          <span className="uppercase tracking-[0.12em]">YT · IG</span>
        </div>
      </section>

      {/* Error line */}
      {error && (
        <div className="border border-dashed border-[var(--ink)] p-3 text-xs text-[var(--ink)]">
          [ERR] {error}
        </div>
      )}

      {/* Active Download Slips */}
      {jobs.length > 0 && (
        <section className="space-y-3 border-t border-dashed border-[var(--border)] pt-5">
          <p className="text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
            PRINT QUEUE ({jobs.length})
          </p>
          <div className="space-y-2.5">
            {jobs.map((job) => (
              <JobProgressBar
                key={job.job_id}
                job={job}
                onUpdate={handleJobUpdate}
                onDismiss={handleDismissJob}
              />
            ))}
          </div>
        </section>
      )}

      {/* Printing Skeleton */}
      {loading && <SkeletonCard />}

      {/* Receipt Result */}
      {!loading && info && (
        <>
          {info.kind === "playlist" ? (
            <PlaylistList
              info={info}
              defaultQuality={defaultQuality}
              onStartBatchDownload={handleBatchDownload}
            />
          ) : info.kind === "carousel" || (info.platform === "instagram" && info.items.length > 1) ? (
            <CarouselGrid
              info={info}
              onStartDownload={handleStartDownload}
              onDownloadZip={handleDownloadZip}
            />
          ) : (
            <ResultCard
              info={info}
              defaultQuality={defaultQuality}
              onStartDownload={handleStartDownload}
            />
          )}
        </>
      )}

      {/* Batch Results */}
      {!loading && batchResults.length > 0 && (
        <section className="space-y-6 border-t border-dashed border-[var(--border)] pt-5">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="uppercase tracking-[0.14em] text-[var(--muted)]">
              BATCH ({batchResults.filter((r) => r.ok).length}/{batchResults.length} READY)
            </span>
            {batchResults.some((r) => r.ok && r.info) && (
              <button
                type="button"
                onClick={() => {
                  const payloads: DownloadRequestPayload[] = batchResults
                    .filter((r) => r.ok && r.info)
                    .map((r) => {
                      const item = r.info!;
                      const match =
                        item.video_formats.find(
                          (f) => f.quality === defaultQuality && f.ext === "mp4"
                        ) || item.video_formats[0];
                      return {
                        url: item.url,
                        mode: "video",
                        format_id: match?.format_id || "best",
                        quality_label: match?.quality || defaultQuality,
                        ext: match?.ext || "mp4",
                        title_override: item.title,
                      };
                    });
                  handleBatchDownload(payloads);
                }}
                className="rounded-[2px] bg-[var(--accent)] px-2.5 py-1 text-[11px] font-medium text-[var(--accent-ink)] cursor-pointer"
              >
                get all ({defaultQuality})
              </button>
            )}
          </div>

          <div className="space-y-8">
            {batchResults.map((entry, idx) =>
              entry.ok && entry.info ? (
                <ResultCard
                  key={`${entry.url}-${idx}`}
                  info={entry.info}
                  defaultQuality={defaultQuality}
                  onStartDownload={handleStartDownload}
                />
              ) : (
                <div
                  key={`${entry.url}-${idx}`}
                  className="border border-dashed border-[var(--border)] p-3 text-xs"
                >
                  <p className="truncate text-[var(--muted)]">{entry.url}</p>
                  <p className="mt-1">[ERR] {formatReceiptError(entry.error || "couldn't read that link.")}</p>
                </div>
              )
            )}
          </div>
        </section>
      )}

      {/* Dry Minimal Empty State */}
      {!loading && !info && batchResults.length === 0 && jobs.length === 0 && !error && (
        <p className="border-t border-dashed border-[var(--border)] pt-5 text-xs text-[var(--muted)]">
          nothing printed yet.
        </p>
      )}
    </div>
  );
}

export default function HomePage() {
  return (
    <Suspense fallback={<SkeletonCard />}>
      <HomeContent />
    </Suspense>
  );
}
