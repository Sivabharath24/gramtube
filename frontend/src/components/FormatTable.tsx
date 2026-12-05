"use client";

import { useEffect, useMemo, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import type { AudioFormatOption, VideoFormatOption } from "@/lib/types";

function formatFileSizeText(mb: number | null): string {
  if (!mb || mb <= 0) return "--";
  if (mb >= 1000) return `${(mb / 1024).toFixed(2)} GB`;
  return `${mb.toFixed(1)} MB`;
}

function AnimatedSize({ mb }: { mb: number | null }) {
  const prefersReduced = useReducedMotion();
  const [displayMb, setDisplayMb] = useState<number | null>(prefersReduced ? mb : 0);

  useEffect(() => {
    if (!mb || prefersReduced) {
      setDisplayMb(mb);
      return;
    }
    let raf = 0;
    const start = performance.now();
    const dur = 420;

    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplayMb(mb * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
      else setDisplayMb(mb);
    };

    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [mb, prefersReduced]);

  return <span className="tabular-nums">{formatFileSizeText(displayMb)}</span>;
}

interface VideoTableProps {
  formats: VideoFormatOption[];
  defaultQuality?: string;
  onDownload: (fmt: VideoFormatOption) => void;
}

interface ResolutionGroup {
  quality: string;
  height: number;
  variants: VideoFormatOption[];
  isPick: boolean;
}

const lineVariants = {
  hidden: { opacity: 0, y: 6 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.16, ease: "easeOut" as const } },
};

export function VideoFormatTable({ formats, defaultQuality, onDownload }: VideoTableProps) {
  const groups = useMemo<ResolutionGroup[]>(() => {
    const map = new Map<string, VideoFormatOption[]>();
    for (const fmt of formats) {
      const list = map.get(fmt.quality);
      if (list) list.push(fmt);
      else map.set(fmt.quality, [fmt]);
    }
    return Array.from(map.entries())
      .map(([quality, variants]) => {
        const isPick = variants.some(
          (v) => v.recommended || (defaultQuality && v.quality === defaultQuality && v.ext === "mp4")
        );
        return {
          quality,
          height: variants[0]?.height || 0,
          variants,
          isPick,
        };
      })
      .sort((a, b) => b.height - a.height);
  }, [formats, defaultQuality]);

  const [selectedByQuality, setSelectedByQuality] = useState<Record<string, number>>({});

  if (!formats.length) {
    return (
      <p className="py-4 text-xs text-[var(--muted)]">
        no video lines on this slip.
      </p>
    );
  }

  return (
    <div className="space-y-1.5 pt-2 text-xs">
      {groups.map((group) => {
        const defaultIdx = Math.max(
          0,
          group.variants.findIndex(
            (v) => v.recommended || (defaultQuality && v.quality === defaultQuality && v.ext === "mp4")
          )
        );
        const rawIdx = selectedByQuality[group.quality] ?? defaultIdx;
        const activeIdx = rawIdx < group.variants.length ? rawIdx : 0;
        const active = group.variants[activeIdx] || group.variants[0];

        return (
          <motion.div
            key={group.quality}
            variants={lineVariants}
            className="group relative -mx-1.5 px-1.5 py-1.5 rounded-[2px] transition-colors hover:bg-[var(--highlight)]"
          >
            {/* Primary receipt line with dotted leader */}
            <div className="flex items-baseline gap-2 min-w-0">
              <span className="font-semibold text-[var(--ink)] shrink-0">
                {group.quality}
              </span>
              <span className="text-[var(--muted)] shrink-0">
                {active.codec_badge || "VID"}
              </span>
              {active.fps ? (
                <span className="text-[var(--muted)] shrink-0 hidden sm:inline">
                  {active.fps}fps
                </span>
              ) : null}
              <span className="uppercase text-[var(--muted)] shrink-0">
                {active.ext}
              </span>
              {active.is_hdr && (
                <span className="text-[10px] uppercase text-[var(--ink)] shrink-0">
                  HDR
                </span>
              )}
              {group.isPick && (
                <span className="text-[11px] font-semibold text-[var(--accent)] shrink-0">
                  ★ pick
                </span>
              )}

              {/* Dotted leader */}
              <span
                aria-hidden="true"
                className="flex-1 min-w-3 border-b border-dotted border-[var(--border)] translate-y-[-2px]"
              />

              <span className="shrink-0 text-[var(--ink)]">
                <AnimatedSize mb={active.filesize_mb} />
              </span>

              <button
                type="button"
                onClick={() => onDownload(active)}
                className="shrink-0 rounded-[2px] border border-[var(--ink)] px-1.5 py-0.5 text-[11px] text-[var(--ink)] transition-colors hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
              >
                [get]
              </button>
            </div>

            {/* Compact codec toggles when a resolution has >1 codec/container */}
            {group.variants.length > 1 && (
              <div className="mt-1 flex flex-wrap items-center gap-2 pl-1 text-[10px] text-[var(--muted)]">
                <span>codec:</span>
                {group.variants.map((variant, idx) => {
                  const selected = idx === activeIdx;
                  return (
                    <button
                      key={`${variant.format_id}-${variant.ext}-${variant.codec_badge}-${idx}`}
                      type="button"
                      onClick={() =>
                        setSelectedByQuality((prev) => ({
                          ...prev,
                          [group.quality]: idx,
                        }))
                      }
                      className={`cursor-pointer transition-colors ${
                        selected
                          ? "text-[var(--ink)] underline underline-offset-2 font-semibold"
                          : "hover:text-[var(--ink)]"
                      }`}
                    >
                      {variant.codec_badge || "VID"}/{variant.ext.toUpperCase()}
                      {variant.is_hdr ? " HDR" : ""}
                    </button>
                  );
                })}
              </div>
            )}
          </motion.div>
        );
      })}
    </div>
  );
}

interface AudioTableProps {
  formats: AudioFormatOption[];
  onDownload: (fmt: AudioFormatOption) => void;
}

export function AudioFormatTable({ formats, onDownload }: AudioTableProps) {
  return (
    <div className="space-y-1.5 pt-2 text-xs">
      {formats.map((fmt) => (
        <motion.div
          key={fmt.id}
          variants={lineVariants}
          className="group -mx-1.5 flex items-baseline gap-2 px-1.5 py-1.5 rounded-[2px] transition-colors hover:bg-[var(--highlight)]"
        >
          <span className="font-semibold text-[var(--ink)] shrink-0">{fmt.label}</span>
          <span className="uppercase text-[var(--muted)] shrink-0">{fmt.ext}</span>
          {fmt.id === "mp3-320" && (
            <span className="text-[11px] font-semibold text-[var(--accent)] shrink-0">
              ★ pick
            </span>
          )}
          <span
            aria-hidden="true"
            className="flex-1 min-w-3 border-b border-dotted border-[var(--border)] translate-y-[-2px]"
          />
          <span className="shrink-0 text-[var(--ink)]">
            <AnimatedSize mb={fmt.filesize_mb} />
          </span>
          <button
            type="button"
            onClick={() => onDownload(fmt)}
            className="shrink-0 rounded-[2px] border border-[var(--ink)] px-1.5 py-0.5 text-[11px] text-[var(--ink)] transition-colors hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
          >
            [get]
          </button>
        </motion.div>
      ))}
    </div>
  );
}
