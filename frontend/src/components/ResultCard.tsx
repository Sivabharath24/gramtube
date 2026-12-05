"use client";

import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import type {
  AudioFormatOption,
  DownloadRequestPayload,
  InfoResponse,
  VideoFormatOption,
} from "@/lib/types";
import { Barcode } from "./Barcode";
import { AudioFormatTable, VideoFormatTable } from "./FormatTable";

interface ResultCardProps {
  info: InfoResponse;
  defaultQuality?: string;
  onStartDownload: (payload: DownloadRequestPayload) => void;
}

export function formatReceiptDuration(seconds: number | null): string {
  if (!seconds || seconds <= 0) return "--:--";
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  if (hrs > 0) {
    return `${String(hrs).padStart(2, "0")}:${String(mins).padStart(2, "0")}:${String(secs).padStart(
      2,
      "0"
    )}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

const receiptContainer = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.04,
    },
  },
};

const receiptLine = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.18, ease: "easeOut" as const } },
};

export function ResultCard({ info, defaultQuality, onStartDownload }: ResultCardProps) {
  const prefersReduced = useReducedMotion();
  const [tab, setTab] = useState<"video" | "audio">("video");
  const [showTrim, setShowTrim] = useState(false);
  const [showSubs, setShowSubs] = useState(false);
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");
  const [selectedSubLang, setSelectedSubLang] = useState(info.subtitles[0]?.lang || "en");

  const handleVideoDownload = (fmt: VideoFormatOption) => {
    onStartDownload({
      url: info.url,
      mode: "video",
      format_id: fmt.format_id,
      quality_label: fmt.quality,
      ext: fmt.ext,
      start_time: showTrim && startTime.trim() ? startTime.trim() : null,
      end_time: showTrim && endTime.trim() ? endTime.trim() : null,
      title_override: info.title,
    });
  };

  const handleAudioDownload = (fmt: AudioFormatOption) => {
    onStartDownload({
      url: info.url,
      mode: "audio",
      audio_option: fmt.id,
      quality_label: fmt.label,
      ext: fmt.ext,
      start_time: showTrim && startTime.trim() ? startTime.trim() : null,
      end_time: showTrim && endTime.trim() ? endTime.trim() : null,
      title_override: info.title,
    });
  };

  return (
    <motion.section
      variants={receiptContainer}
      initial={prefersReduced ? "visible" : "hidden"}
      animate="visible"
      className="border-t border-dashed border-[var(--border)] pt-5 text-xs"
    >
      {/* Top Receipt Header: Halftone B&W thumbnail (color on hover) + Metadata */}
      <motion.div variants={receiptLine} className="flex flex-col gap-4 sm:flex-row sm:items-start">
        {info.thumbnail && (
          <div className="group relative h-24 w-40 shrink-0 overflow-hidden rounded-[2px] border border-[var(--border)] bg-[var(--bg)]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={info.thumbnail}
              alt={info.title}
              referrerPolicy="no-referrer"
              className="h-full w-full object-cover grayscale contrast-150 brightness-95 transition-all duration-300 group-hover:grayscale-0 group-hover:contrast-100 group-hover:brightness-100"
            />
            <div
              aria-hidden="true"
              className="halftone-dots pointer-events-none absolute inset-0 opacity-75 transition-opacity duration-300 group-hover:opacity-0"
            />
          </div>
        )}

        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] uppercase tracking-[0.14em] text-[var(--muted)]">
            <span>
              SOURCE: {info.platform}
              {info.kind === "story" ? " / STORY" : ""}
            </span>
            <span className="tabular-nums">
              DURATION {formatReceiptDuration(info.duration)}
            </span>
          </div>

          <h2 className="text-sm font-semibold leading-snug text-[var(--ink)]">
            {info.title}
          </h2>

          {info.uploader && (
            <p className="text-[11px] text-[var(--muted)]">
              UPLOADER: {info.uploader}
            </p>
          )}
        </div>
      </motion.div>

      {/* Dashed Divider + Sliding Underline video / audio Toggle */}
      <motion.div
        variants={receiptLine}
        className="mt-5 flex items-center justify-between border-y border-dashed border-[var(--border)] py-2.5"
      >
        <div className="flex items-center gap-5 text-xs lowercase">
          {(
            [
              { id: "video", label: "video" },
              { id: "audio", label: "audio" },
            ] as const
          ).map((item) => {
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`relative pb-1 transition-colors cursor-pointer ${
                  active ? "font-semibold text-[var(--ink)]" : "text-[var(--muted)] hover:text-[var(--ink)]"
                }`}
              >
                {item.label}
                {active && (
                  <motion.span
                    layoutId="receipt-mode-underline"
                    transition={{ type: "spring", stiffness: 500, damping: 35 }}
                    className="absolute inset-x-0 bottom-0 h-[1.5px] bg-[var(--ink)]"
                  />
                )}
              </button>
            );
          })}
        </div>

        <span className="text-[10px] uppercase tracking-[0.14em] text-[var(--muted)]">
          QTY / SIZE
        </span>
      </motion.div>

      {/* Receipt Quality Line Items */}
      <div className="py-1">
        {tab === "video" ? (
          <VideoFormatTable
            formats={info.video_formats}
            defaultQuality={defaultQuality}
            onDownload={handleVideoDownload}
          />
        ) : (
          <AudioFormatTable
            formats={info.audio_formats}
            onDownload={handleAudioDownload}
          />
        )}
      </div>

      {/* Extras: Small checkbox-style lines */}
      <motion.div
        variants={receiptLine}
        className="mt-3 space-y-2 border-t border-dashed border-[var(--border)] pt-3.5 text-xs"
      >
        <div className="text-[10px] uppercase tracking-[0.14em] text-[var(--muted)]">
          EXTRAS
        </div>

        {/* [ ] trim clip */}
        <div>
          <button
            type="button"
            onClick={() => setShowTrim((v) => !v)}
            className="text-left text-[var(--ink)] hover:underline underline-offset-4 cursor-pointer"
          >
            {showTrim ? "[x]" : "[ ]"} trim clip
          </button>

          {showTrim && (
            <div className="mt-2 flex flex-wrap items-center gap-4 pl-5 text-[11px]">
              <label className="flex items-center gap-1.5 text-[var(--muted)]">
                <span>start:</span>
                <input
                  type="text"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  placeholder="00:15"
                  className="w-20 border-b border-dashed border-[var(--border)] bg-transparent py-0.5 text-xs text-[var(--ink)] focus:border-[var(--ink)] focus:outline-none"
                />
              </label>
              <label className="flex items-center gap-1.5 text-[var(--muted)]">
                <span>end:</span>
                <input
                  type="text"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  placeholder="01:30"
                  className="w-20 border-b border-dashed border-[var(--border)] bg-transparent py-0.5 text-xs text-[var(--ink)] focus:border-[var(--ink)] focus:outline-none"
                />
              </label>
            </div>
          )}
        </div>

        {/* [ ] thumbnail */}
        {info.thumbnail && (
          <div className="flex items-baseline gap-2">
            <button
              type="button"
              onClick={() =>
                onStartDownload({
                  url: info.url,
                  mode: "thumbnail",
                  quality_label: "thumbnail",
                  title_override: info.title,
                })
              }
              className="text-left text-[var(--ink)] hover:underline underline-offset-4 cursor-pointer"
            >
              [ ] thumbnail
            </button>
            <span className="flex-1 border-b border-dotted border-[var(--border)] translate-y-[-2px]" />
            <button
              type="button"
              onClick={() =>
                onStartDownload({
                  url: info.url,
                  mode: "thumbnail",
                  quality_label: "thumbnail",
                  title_override: info.title,
                })
              }
              className="rounded-[2px] border border-[var(--ink)] px-1.5 py-0.5 text-[11px] hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
            >
              [get]
            </button>
          </div>
        )}

        {/* [ ] subtitles (SRT) */}
        {info.subtitles.length > 0 && (
          <div>
            <button
              type="button"
              onClick={() => setShowSubs((v) => !v)}
              className="text-left text-[var(--ink)] hover:underline underline-offset-4 cursor-pointer"
            >
              {showSubs ? "[x]" : "[ ]"} subtitles (SRT)
            </button>

            {showSubs && (
              <div className="mt-2 flex flex-wrap items-center gap-3 pl-5 text-[11px]">
                <select
                  value={selectedSubLang}
                  onChange={(e) => setSelectedSubLang(e.target.value)}
                  aria-label="Subtitle language"
                  className="border-b border-dashed border-[var(--border)] bg-[var(--paper)] py-0.5 pr-2 text-xs text-[var(--ink)] focus:outline-none"
                >
                  {info.subtitles.map((sub) => (
                    <option key={sub.lang} value={sub.lang}>
                      {sub.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() =>
                    onStartDownload({
                      url: info.url,
                      mode: "subtitle",
                      subtitle_lang: selectedSubLang,
                      quality_label: `SRT (${selectedSubLang})`,
                      title_override: info.title,
                    })
                  }
                  className="rounded-[2px] border border-[var(--ink)] px-1.5 py-0.5 text-[11px] hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
                >
                  [get]
                </button>
              </div>
            )}
          </div>
        )}
      </motion.div>

      {/* Receipt Barcode Footer */}
      <motion.div variants={receiptLine} className="mt-5 border-t border-dashed border-[var(--border)]">
        <Barcode value={info.url} />
      </motion.div>
    </motion.section>
  );
}
