"use client";

import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import type { DownloadRequestPayload, InfoResponse } from "@/lib/types";
import { Barcode } from "./Barcode";
import { formatReceiptDuration } from "./ResultCard";

interface PlaylistListProps {
  info: InfoResponse;
  defaultQuality?: string;
  onStartBatchDownload: (items: DownloadRequestPayload[]) => void;
}

export function PlaylistList({
  info,
  defaultQuality = "1080p",
  onStartBatchDownload,
}: PlaylistListProps) {
  const prefersReduced = useReducedMotion();
  const [selectedIds, setSelectedIds] = useState<Set<string>>(
    () => new Set(info.items.map((i) => i.id))
  );
  const [mode, setMode] = useState<"video" | "audio">("video");

  const allSelected = selectedIds.size === info.items.length && info.items.length > 0;

  const toggleAll = () => {
    if (allSelected) setSelectedIds(new Set());
    else setSelectedIds(new Set(info.items.map((i) => i.id)));
  };

  const toggleOne = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleDownloadSelected = () => {
    const selected = info.items.filter((i) => selectedIds.has(i.id));
    if (!selected.length) return;
    const payloads: DownloadRequestPayload[] = selected.map((item) => ({
      url: item.url,
      mode,
      format_id: mode === "video" ? "best" : undefined,
      audio_option: mode === "audio" ? "mp3-320" : undefined,
      quality_label: mode === "audio" ? "MP3 320 kbps" : defaultQuality,
      ext: mode === "audio" ? "mp3" : "mp4",
      title_override: item.title,
    }));
    onStartBatchDownload(payloads);
  };

  return (
    <motion.section
      initial={prefersReduced ? { opacity: 1 } : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="border-t border-dashed border-[var(--border)] pt-5 text-xs"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-[10px] uppercase tracking-[0.14em] text-[var(--muted)]">
          YOUTUBE PLAYLIST · {info.item_count} ITEMS
        </span>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-[11px]">
            <button
              type="button"
              onClick={() => setMode("video")}
              className={`cursor-pointer ${
                mode === "video" ? "font-semibold underline underline-offset-4" : "text-[var(--muted)]"
              }`}
            >
              mp4
            </button>
            <span className="text-[var(--muted)]">/</span>
            <button
              type="button"
              onClick={() => setMode("audio")}
              className={`cursor-pointer ${
                mode === "audio" ? "font-semibold underline underline-offset-4" : "text-[var(--muted)]"
              }`}
            >
              mp3
            </button>
          </div>

          <button
            type="button"
            disabled={selectedIds.size === 0}
            onClick={handleDownloadSelected}
            className="rounded-[2px] bg-[var(--accent)] px-2.5 py-1 text-[11px] font-medium text-[var(--accent-ink)] disabled:opacity-40 cursor-pointer"
          >
            print ({selectedIds.size})
          </button>
        </div>
      </div>

      <h2 className="mt-2 text-sm font-semibold text-[var(--ink)]">{info.title}</h2>
      {info.uploader && (
        <p className="mt-0.5 text-[11px] text-[var(--muted)]">UPLOADER: {info.uploader}</p>
      )}

      <div className="mt-3 flex items-center justify-between border-t border-dashed border-[var(--border)] py-2 text-[11px]">
        <button
          type="button"
          onClick={toggleAll}
          className="text-[var(--ink)] hover:underline underline-offset-4 cursor-pointer"
        >
          {allSelected ? "[x] deselect all" : "[ ] select all"}
        </button>
        <span className="text-[var(--muted)] tabular-nums">
          {selectedIds.size}/{info.items.length} selected
        </span>
      </div>

      <div className="max-h-[380px] divide-y divide-dotted divide-[var(--border)] overflow-y-auto border-y border-dashed border-[var(--border)]">
        {info.items.map((item) => {
          const checked = selectedIds.has(item.id);
          return (
            <label
              key={`${item.id}-${item.index}`}
              className="flex cursor-pointer items-baseline gap-2 py-2 px-1 transition-colors hover:bg-[var(--highlight)]"
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => toggleOne(item.id)}
                className="sr-only"
              />
              <span className="shrink-0 text-[var(--ink)]">{checked ? "[x]" : "[ ]"}</span>
              <span className="shrink-0 text-[var(--muted)] tabular-nums">
                {String(item.index).padStart(2, "0")}
              </span>
              <span className="min-w-0 truncate text-[var(--ink)]">{item.title}</span>
              <span className="flex-1 min-w-2 border-b border-dotted border-[var(--border)] translate-y-[-2px]" />
              <span className="shrink-0 text-[var(--muted)] tabular-nums">
                {formatReceiptDuration(item.duration)}
              </span>
            </label>
          );
        })}
      </div>

      <Barcode value={info.url} />
    </motion.section>
  );
}
