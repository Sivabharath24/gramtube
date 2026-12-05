"use client";

import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { getDownloadFileUrl, getJobProgress, subscribeJobProgress } from "@/lib/api";
import type { JobStatusResponse } from "@/lib/types";

interface JobProgressBarProps {
  job: JobStatusResponse;
  onUpdate: (next: JobStatusResponse) => void;
  onDismiss?: (jobId: string) => void;
}

function formatBytes(bytes: number | null): string {
  if (!bytes) return "";
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

const BLOCK_TOTAL = 16;

export function JobProgressBar({ job, onUpdate, onDismiss }: JobProgressBarProps) {
  const activeRef = useRef(true);
  const prefersReduced = useReducedMotion();
  const targetPct = Math.min(100, Math.max(0, job.percent || 0));
  const [displayPct, setDisplayPct] = useState(targetPct);

  useEffect(() => {
    if (prefersReduced) {
      setDisplayPct(targetPct);
      return;
    }
    let raf = 0;
    const step = () => {
      setDisplayPct((prev) => {
        const diff = targetPct - prev;
        if (Math.abs(diff) < 0.25) return targetPct;
        return prev + diff * 0.22;
      });
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [targetPct, prefersReduced]);

  useEffect(() => {
    activeRef.current = true;
    if (job.status === "completed" || job.status === "failed") {
      return;
    }

    let fallbackTimer: ReturnType<typeof setInterval> | null = null;

    const stopSse = subscribeJobProgress(
      job.job_id,
      (status) => {
        if (activeRef.current) onUpdate(status);
      },
      () => {
        if (!fallbackTimer && activeRef.current) {
          fallbackTimer = setInterval(async () => {
            try {
              const latest = await getJobProgress(job.job_id);
              if (activeRef.current) onUpdate(latest);
              if (latest.status === "completed" || latest.status === "failed") {
                if (fallbackTimer) clearInterval(fallbackTimer);
              }
            } catch {
              // ignore transient poll error
            }
          }, 1000);
        }
      }
    );

    return () => {
      activeRef.current = false;
      stopSse();
      if (fallbackTimer) clearInterval(fallbackTimer);
    };
  }, [job.job_id, job.status, onUpdate]);

  const pct = job.status === "completed" ? 100 : displayPct;
  const filledBlocks = Math.round((pct / 100) * BLOCK_TOTAL);
  const emptyBlocks = Math.max(0, BLOCK_TOTAL - filledBlocks);

  return (
    <motion.div
      initial={prefersReduced ? { opacity: 1 } : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      className="relative border border-dashed border-[var(--border)] bg-[var(--paper)] p-3.5 text-xs"
    >
      {/* Top line: filename + quality + dismiss */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate font-semibold text-[var(--ink)]">
            {job.filename || job.title || "preparing slip..."}
          </p>
          <p className="mt-0.5 text-[10px] uppercase tracking-[0.12em] text-[var(--muted)]">
            {job.quality || job.mode || "EXPORT"}
            {job.filesize ? ` · ${formatBytes(job.filesize)}` : ""}
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {/* Rotated outlined PAID stamp on completion */}
          {job.status === "completed" && (
            <motion.span
              initial={prefersReduced ? { scale: 1, rotate: -6 } : { scale: 1.9, rotate: -14, opacity: 0 }}
              animate={{ scale: 1, rotate: -6, opacity: 1 }}
              transition={{ type: "spring", stiffness: 460, damping: 18 }}
              className="inline-block rounded-[2px] border-2 border-[var(--accent)] px-2 py-0.5 text-[11px] font-bold uppercase tracking-[0.2em] text-[var(--accent)] select-none"
            >
              PAID
            </motion.span>
          )}

          {onDismiss && (
            <button
              type="button"
              onClick={() => onDismiss(job.job_id)}
              aria-label="Dismiss job"
              className="px-1 text-[11px] text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer"
            >
              [x]
            </button>
          )}
        </div>
      </div>

      {/* Text-based block character progress bar */}
      {job.status !== "failed" ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 tabular-nums">
            <span className="tracking-tight">
              <span className="text-[var(--muted)]">[</span>
              <span className="text-[var(--accent)]">{"█".repeat(filledBlocks)}</span>
              <span className="text-[var(--muted)]">{"░".repeat(emptyBlocks)}</span>
              <span className="text-[var(--muted)]">]</span>
            </span>
            <span className="font-semibold text-[var(--ink)]">{Math.round(pct)}%</span>
            {job.status === "queued" && (
              <span className="text-[var(--muted)]">
                queued{job.queue_position > 0 ? ` #${job.queue_position}` : ""}
              </span>
            )}
            {job.status === "downloading" && (
              <>
                {job.speed && <span className="text-[var(--muted)]">{job.speed}</span>}
                {job.eta && <span className="text-[var(--muted)]">ETA {job.eta}</span>}
              </>
            )}
            {job.status === "processing" && (
              <span className="text-[var(--muted)]">muxing...</span>
            )}
          </div>

          {job.status === "completed" && (
            <a
              href={getDownloadFileUrl(job.job_id)}
              download={job.filename || undefined}
              className="rounded-[2px] bg-[var(--accent)] px-3 py-1 text-[11px] font-medium text-[var(--accent-ink)] hover:opacity-90 transition-opacity"
            >
              save file
            </a>
          )}
        </div>
      ) : (
        <p className="mt-2.5 text-[11px] text-[var(--ink)]">
          [ERR] {job.error || "couldn't finish that slip."}
        </p>
      )}
    </motion.div>
  );
}
