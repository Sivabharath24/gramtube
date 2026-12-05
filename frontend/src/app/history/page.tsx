"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { clearAllHistory, deleteHistoryItem, fetchHistory } from "@/lib/api";
import type { HistoryEntry } from "@/lib/types";

function formatSize(bytes: number | null): string {
  if (!bytes) return "--";
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

export default function HistoryPage() {
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchHistory()
      .then((data) => setEntries(data))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: number) => {
    setError(null);
    try {
      await deleteHistoryItem(id);
      setEntries((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message.toLowerCase() : "could not delete.");
    }
  };

  const handleClear = async () => {
    setError(null);
    try {
      await clearAllHistory();
      setEntries([]);
    } catch (err) {
      setError(err instanceof Error ? err.message.toLowerCase() : "could not clear history.");
    }
  };

  return (
    <div className="space-y-6 text-xs">
      {error && (
        <div className="border border-dashed border-[var(--ink)] p-2.5 text-xs text-[var(--ink)]">
          [ERR] {error} (unlock in settings)
        </div>
      )}
      <div className="flex items-baseline justify-between gap-3">
        <div>
          <p className="text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
            RECEIPT SPIKE ({entries.length})
          </p>
          <p className="mt-1 text-sm text-[var(--ink)]">past prints.</p>
        </div>

        {entries.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            className="text-[11px] text-[var(--muted)] underline underline-offset-4 hover:text-[var(--ink)] cursor-pointer"
          >
            clear all
          </button>
        )}
      </div>

      {loading ? (
        <div className="space-y-2 border-t border-dashed border-[var(--border)] pt-4">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-14 border border-dashed border-[var(--border)] bg-[var(--highlight)] animate-pulse" />
          ))}
        </div>
      ) : entries.length === 0 ? (
        <div className="space-y-3 border-t border-dashed border-[var(--border)] pt-5">
          <p className="text-[var(--muted)]">nothing printed yet.</p>
          <Link
            href="/"
            className="inline-block rounded-[2px] bg-[var(--accent)] px-3 py-1.5 text-[11px] font-medium text-[var(--accent-ink)]"
          >
            print one
          </Link>
        </div>
      ) : (
        /* Stacked spike of old slips that fan out slightly on hover */
        <div className="group/spike pt-2 pb-4">
          {entries.map((entry, idx) => {
            const tilt = idx % 2 === 0 ? -0.6 : 0.6;
            return (
              <article
                key={entry.id}
                style={{
                  transform: `rotate(${tilt}deg)`,
                }}
                className={`relative border border-dashed border-[var(--border)] bg-[var(--paper)] p-3.5 transition-all duration-200 hover:!my-2 hover:!rotate-0 hover:border-[var(--ink)] hover:z-20 ${
                  idx > 0
                    ? "-mt-3 group-hover/spike:mt-2"
                    : ""
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.14em] text-[var(--muted)] tabular-nums">
                      <span>#{String(entries.length - idx).padStart(3, "0")}</span>
                      <span>·</span>
                      <span>{entry.platform}</span>
                      <span>·</span>
                      <span>{entry.quality}</span>
                    </div>

                    <h2 className="truncate font-semibold text-[var(--ink)]">
                      {entry.title}
                    </h2>

                    <div className="flex items-baseline gap-2 text-[11px] text-[var(--muted)]">
                      <span className="uppercase">{entry.ext}</span>
                      <span className="flex-1 border-b border-dotted border-[var(--border)] translate-y-[-2px]" />
                      <span className="tabular-nums">{formatSize(entry.filesize)}</span>
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-2 pt-0.5">
                    <Link
                      href={`/?url=${encodeURIComponent(entry.url)}`}
                      className="rounded-[2px] border border-[var(--ink)] px-2 py-0.5 text-[11px] text-[var(--ink)] hover:bg-[var(--ink)] hover:text-[var(--paper)] transition-colors"
                    >
                      [reprint]
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleDelete(entry.id)}
                      aria-label="Delete history entry"
                      className="px-1 text-[11px] text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer"
                    >
                      [x]
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
