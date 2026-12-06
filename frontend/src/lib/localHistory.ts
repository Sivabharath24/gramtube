import type { HistoryEntry } from "./types";

const LOCAL_HISTORY_KEY = "gramtube-private-history";
const MAX_LOCAL_HISTORY = 100;

export function getLocalHistory(): HistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(LOCAL_HISTORY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as HistoryEntry[]) : [];
  } catch {
    return [];
  }
}

function saveLocalHistory(entries: HistoryEntry[]): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      LOCAL_HISTORY_KEY,
      JSON.stringify(entries.slice(0, MAX_LOCAL_HISTORY))
    );
  } catch {
    // ignore storage quota errors
  }
}

export function recordLocalHistory(
  entry: Omit<HistoryEntry, "id" | "created_at">
): HistoryEntry[] {
  const current = getLocalHistory();
  const nextId =
    current.reduce((maxId, item) => (item.id > maxId ? item.id : maxId), 0) + 1;
  const created: HistoryEntry = {
    ...entry,
    id: nextId,
    created_at: new Date().toISOString(),
  };
  const updated = [created, ...current].slice(0, MAX_LOCAL_HISTORY);
  saveLocalHistory(updated);
  return updated;
}

export function removeLocalHistoryItem(id: number): HistoryEntry[] {
  const updated = getLocalHistory().filter((item) => item.id !== id);
  saveLocalHistory(updated);
  return updated;
}

export function clearLocalHistory(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(LOCAL_HISTORY_KEY);
}
