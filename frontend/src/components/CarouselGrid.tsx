"use client";

import { motion, useReducedMotion } from "framer-motion";
import type { DownloadRequestPayload, InfoResponse, MediaItem } from "@/lib/types";
import { Barcode } from "./Barcode";
import { formatReceiptDuration } from "./ResultCard";

interface CarouselGridProps {
  info: InfoResponse;
  onStartDownload: (payload: DownloadRequestPayload) => void;
  onDownloadZip: (url: string, title?: string) => void;
}

export function CarouselGrid({ info, onStartDownload, onDownloadZip }: CarouselGridProps) {
  const prefersReduced = useReducedMotion();

  const handleItemDownload = (item: MediaItem, mode: "video" | "audio" | "thumbnail") => {
    const bestVideo = item.video_formats[0];
    onStartDownload({
      url: info.url,
      mode: item.media_type === "image" ? "thumbnail" : mode,
      format_id: bestVideo?.format_id || "best",
      audio_option: mode === "audio" ? "mp3-320" : undefined,
      quality_label:
        item.media_type === "image"
          ? `slide ${item.index}`
          : mode === "audio"
          ? "MP3 320 kbps"
          : bestVideo?.quality || "best",
      ext: bestVideo?.ext || "mp4",
      item_index: item.index,
      title_override: `${info.title} (${item.index})`,
    });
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
          INSTAGRAM {info.kind === "story" ? "STORY" : "CAROUSEL"} · {info.item_count} ITEMS
        </span>
        <button
          type="button"
          onClick={() => onDownloadZip(info.url, info.title)}
          className="rounded-[2px] bg-[var(--accent)] px-2.5 py-1 text-[11px] font-medium text-[var(--accent-ink)] hover:opacity-90 cursor-pointer"
        >
          download all as zip
        </button>
      </div>

      <h2 className="mt-2 text-sm font-semibold text-[var(--ink)]">{info.title}</h2>
      {info.uploader && (
        <p className="mt-0.5 text-[11px] text-[var(--muted)]">UPLOADER: {info.uploader}</p>
      )}

      <div className="mt-4 divide-y divide-dashed divide-[var(--border)] border-y border-dashed border-[var(--border)]">
        {info.items.map((item) => (
          <div
            key={`${item.id}-${item.index}`}
            className="group flex items-center gap-3 py-2.5 transition-colors hover:bg-[var(--highlight)]"
          >
            {item.thumbnail && (
              <div className="relative h-14 w-14 shrink-0 overflow-hidden rounded-[2px] border border-[var(--border)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={item.thumbnail}
                  alt={item.title}
                  referrerPolicy="no-referrer"
                  className="h-full w-full object-cover grayscale contrast-150 transition-all duration-200 group-hover:grayscale-0 group-hover:contrast-100"
                />
              </div>
            )}

            <div className="flex min-w-0 flex-1 items-baseline gap-2">
              <span className="font-semibold text-[var(--ink)] shrink-0">
                #{String(item.index).padStart(2, "0")}
              </span>
              <span className="uppercase text-[var(--muted)] shrink-0">
                {item.media_type}
              </span>
              {item.video_formats[0]?.quality && (
                <span className="text-[var(--muted)] shrink-0">
                  {item.video_formats[0].quality}
                </span>
              )}
              {item.duration ? (
                <span className="text-[var(--muted)] shrink-0 tabular-nums">
                  {formatReceiptDuration(item.duration)}
                </span>
              ) : null}
              <span className="flex-1 min-w-2 border-b border-dotted border-[var(--border)] translate-y-[-2px]" />
            </div>

            <div className="flex shrink-0 items-center gap-1.5">
              {item.media_type === "video" && (
                <button
                  type="button"
                  onClick={() => handleItemDownload(item, "audio")}
                  className="rounded-[2px] border border-[var(--border)] px-1.5 py-0.5 text-[10px] text-[var(--muted)] hover:border-[var(--ink)] hover:text-[var(--ink)] cursor-pointer"
                >
                  [mp3]
                </button>
              )}
              <button
                type="button"
                onClick={() => handleItemDownload(item, "video")}
                className="rounded-[2px] border border-[var(--ink)] px-1.5 py-0.5 text-[11px] hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
              >
                [get]
              </button>
            </div>
          </div>
        ))}
      </div>

      <Barcode value={info.url} />
    </motion.section>
  );
}
