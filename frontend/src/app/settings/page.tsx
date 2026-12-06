"use client";

import { useEffect, useRef, useState } from "react";
import {
  deleteCookiesFile,
  fetchSettings,
  getApiBase,
  getStoredAdminToken,
  getStoredApiUrlOverride,
  saveSettings,
  setStoredAdminToken,
  setStoredApiUrlOverride,
  upgradeYtdlp,
  uploadCookiesFile,
  verifyAdminToken,
} from "@/lib/api";
import type { AppSettingsPayload } from "@/lib/types";

const QUALITY_OPTIONS = ["2160p", "1440p", "1080p", "720p", "480p", "360p"];

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettingsPayload | null>(null);
  const [defaultQuality, setDefaultQuality] = useState("1080p");
  const [filenameTemplate, setFilenameTemplate] = useState("{title} - {quality}");
  const [adminToken, setAdminToken] = useState("");
  const [adminUnlocked, setAdminUnlocked] = useState(false);
  const [apiUrlOverride, setApiUrlOverride] = useState("");
  const [saving, setSaving] = useState(false);
  const [updatingYtdlp, setUpdatingYtdlp] = useState(false);
  const [uploadingCookies, setUploadingCookies] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setApiUrlOverride(getStoredApiUrlOverride());
    const existing = getStoredAdminToken();
    if (existing) {
      setAdminToken(existing);
      verifyAdminToken(existing)
        .then(() => setAdminUnlocked(true))
        .catch(() => {
          setStoredAdminToken("");
          setAdminToken("");
          setAdminUnlocked(false);
        });
    }
    fetchSettings()
      .then((data) => {
        setSettings(data);
        setDefaultQuality(data.default_quality);
        setFilenameTemplate(data.filename_template);
      })
      .catch((err) =>
        setNotice(err instanceof Error ? err.message.toLowerCase() : "could not load settings.")
      );
  }, []);

  const canManageServer = !settings?.admin_required || adminUnlocked;

  const handleUnlockAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    try {
      await verifyAdminToken(adminToken);
      setStoredAdminToken(adminToken);
      setAdminUnlocked(true);
      setNotice("admin token verified for this session.");
    } catch (err) {
      setAdminUnlocked(false);
      setNotice(err instanceof Error ? err.message.toLowerCase() : "invalid admin token.");
    }
  };

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const updated = await saveSettings({
        default_quality: defaultQuality,
        filename_template: filenameTemplate,
      });
      setSettings(updated);
      setNotice("preferences saved.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message.toLowerCase() : "failed to save.");
    } finally {
      setSaving(false);
    }
  };

  const handleCookiesUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploadingCookies(true);
    setNotice(null);
    try {
      const res = await uploadCookiesFile(file);
      setSettings((prev) =>
        prev
          ? {
              ...prev,
              cookies_configured: res.cookies_configured,
              cookies_updated_at: res.cookies_updated_at,
            }
          : prev
      );
      setNotice("cookies.txt saved on server.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message.toLowerCase() : "cookie upload failed.");
    } finally {
      setUploadingCookies(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteCookies = async () => {
    setNotice(null);
    try {
      await deleteCookiesFile();
      setSettings((prev) =>
        prev ? { ...prev, cookies_configured: false, cookies_updated_at: null } : prev
      );
      setNotice("cookies.txt removed.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message.toLowerCase() : "could not remove cookies.");
    }
  };

  const handleUpdateYtdlp = async () => {
    setUpdatingYtdlp(true);
    setNotice(null);
    try {
      const res = await upgradeYtdlp();
      setSettings((prev) => (prev ? { ...prev, ytdlp_version: res.version } : prev));
      setNotice(`yt-dlp updated to ${res.version}.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message.toLowerCase() : "yt-dlp upgrade failed.");
    } finally {
      setUpdatingYtdlp(false);
    }
  };

  return (
    <div className="space-y-6 text-xs">
      <div>
        <p className="text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
          CONFIG SLIP
        </p>
        <p className="mt-1 text-sm text-[var(--ink)]">settings.</p>
      </div>

      {notice && (
        <div className="border border-dashed border-[var(--ink)] p-2.5 text-xs text-[var(--ink)]">
          [OK] {notice}
        </div>
      )}

      {settings?.admin_required && (
        <form
          onSubmit={handleUnlockAdmin}
          className="space-y-3 border-t border-dashed border-[var(--border)] pt-5"
        >
          <div className="flex items-baseline justify-between gap-2">
            <span className="text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
              00. ADMIN ACCESS
            </span>
            <span className="text-[11px] text-[var(--ink)]">
              {adminUnlocked ? "[unlocked]" : "[locked]"}
            </span>
          </div>
          <div className="flex items-center gap-2 border-b border-dashed border-[var(--border)] pb-2">
            <input
              type="password"
              value={adminToken}
              onChange={(e) => setAdminToken(e.target.value)}
              placeholder="enter GRAMTUBE_ADMIN_TOKEN"
              className="w-full bg-transparent py-1 text-xs text-[var(--ink)] focus:outline-none"
            />
            <button
              type="submit"
              className="shrink-0 rounded-[2px] bg-[var(--accent)] px-3 py-1 text-[11px] font-medium text-[var(--accent-ink)] cursor-pointer"
            >
              unlock
            </button>
          </div>
        </form>
      )}

      {/* Cookies */}
      <section className="space-y-3 border-t border-dashed border-[var(--border)] pt-5">
        <div className="flex items-baseline justify-between gap-2">
          <span className="text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
            01. COOKIES.TXT
          </span>
          <span className="text-[11px] text-[var(--ink)]">
            {settings?.cookies_configured ? "[configured]" : "[none]"}
          </span>
        </div>

        <p className="leading-relaxed text-[var(--muted)]">
          needed for instagram stories or age-gated youtube links. stored on the server, never logged or returned.
        </p>

        {canManageServer ? (
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,text/plain"
              onChange={(e) => handleCookiesUpload(e.target.files?.[0])}
              className="hidden"
            />
            <button
              type="button"
              disabled={uploadingCookies}
              onClick={() => fileInputRef.current?.click()}
              className="rounded-[2px] bg-[var(--accent)] px-3 py-1.5 text-[11px] font-medium text-[var(--accent-ink)] hover:opacity-90 disabled:opacity-45 cursor-pointer"
            >
              {uploadingCookies
                ? "uploading..."
                : settings?.cookies_configured
                ? "replace cookies.txt"
                : "upload cookies.txt"}
            </button>

            {settings?.cookies_configured && (
              <button
                type="button"
                onClick={handleDeleteCookies}
                className="text-[11px] text-[var(--muted)] underline underline-offset-4 hover:text-[var(--ink)] cursor-pointer"
              >
                remove
              </button>
            )}
          </div>
        ) : (
          <p className="text-[11px] text-[var(--muted)]">[admin only — unlock above to manage]</p>
        )}
      </section>

      {/* Preferences */}
      <form
        onSubmit={handleSavePrefs}
        className="space-y-4 border-t border-dashed border-[var(--border)] pt-5"
      >
        <span className="block text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
          02. DEFAULTS
        </span>

        <div className="space-y-3">
          <label className="flex items-baseline justify-between gap-4">
            <span className="text-[var(--muted)]">preferred quality</span>
            <select
              value={defaultQuality}
              disabled={!canManageServer}
              onChange={(e) => setDefaultQuality(e.target.value)}
              className="border-b border-dashed border-[var(--border)] bg-[var(--paper)] py-1 text-right text-xs text-[var(--ink)] focus:border-[var(--ink)] focus:outline-none disabled:opacity-60"
            >
              {QUALITY_OPTIONS.map((q) => (
                <option key={q} value={q}>
                  {q}
                </option>
              ))}
            </select>
          </label>

          <label className="block space-y-1">
            <span className="block text-[var(--muted)]">filename template</span>
            <input
              type="text"
              value={filenameTemplate}
              disabled={!canManageServer}
              onChange={(e) => setFilenameTemplate(e.target.value)}
              placeholder="{title} - {quality}"
              className="w-full border-b border-dashed border-[var(--border)] bg-transparent py-1 text-xs text-[var(--ink)] focus:border-[var(--ink)] focus:outline-none disabled:opacity-60"
            />
            <span className="block text-[10px] text-[var(--muted)]">
              tokens: {"{title}"} {"{quality}"} {"{platform}"}
            </span>
          </label>
        </div>

        {canManageServer && (
          <button
            type="submit"
            disabled={saving}
            className="rounded-[2px] border border-[var(--ink)] px-3 py-1.5 text-[11px] text-[var(--ink)] hover:bg-[var(--ink)] hover:text-[var(--paper)] transition-colors cursor-pointer"
          >
            {saving ? "saving..." : "[save preferences]"}
          </button>
        )}
      </form>

      {/* Engine */}
      <section className="flex flex-wrap items-baseline justify-between gap-3 border-t border-dashed border-[var(--border)] pt-5">
        <div className="space-y-1">
          <span className="block text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
            03. ENGINE
          </span>
          <p className="text-[var(--ink)] tabular-nums">
            yt-dlp {settings?.ytdlp_version || "..."}
          </p>
        </div>

        {canManageServer && (
          <button
            type="button"
            disabled={updatingYtdlp}
            onClick={handleUpdateYtdlp}
            className="rounded-[2px] bg-[var(--accent)] px-3 py-1.5 text-[11px] font-medium text-[var(--accent-ink)] hover:opacity-90 disabled:opacity-45 cursor-pointer"
          >
            {updatingYtdlp ? "updating..." : "update yt-dlp"}
          </button>
        )}
      </section>

      {/* Backend API Endpoint Override (handy on GitHub Pages) */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setStoredApiUrlOverride(apiUrlOverride);
          setNotice("backend url saved. reloading...");
          window.location.reload();
        }}
        className="space-y-3 border-t border-dashed border-[var(--border)] pt-5"
      >
        <span className="block text-[10px] uppercase tracking-[0.16em] text-[var(--muted)]">
          04. BACKEND API URL (OPTIONAL OVERRIDE)
        </span>
        <p className="text-[var(--muted)]">
          current: <span className="text-[var(--ink)]">{getApiBase() || "same-origin (/api)"}</span>
        </p>
        <div className="flex items-center gap-2 border-b border-dashed border-[var(--border)] pb-2">
          <input
            type="url"
            value={apiUrlOverride}
            onChange={(e) => setApiUrlOverride(e.target.value)}
            placeholder="https://your-space.hf.space"
            className="w-full bg-transparent py-1 text-xs text-[var(--ink)] focus:outline-none"
          />
          <button
            type="submit"
            className="shrink-0 rounded-[2px] border border-[var(--ink)] px-2.5 py-1 text-[11px] text-[var(--ink)] hover:bg-[var(--ink)] hover:text-[var(--paper)] cursor-pointer"
          >
            [apply]
          </button>
        </div>
      </form>
    </div>
  );
}
