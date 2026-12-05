"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "./Logo";
import { useTheme } from "./ThemeProvider";

export function Navbar() {
  const pathname = usePathname();
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="border-b border-dashed border-[var(--border)] pb-3.5">
      <div className="flex items-baseline justify-between gap-4">
        <Logo />

        <nav className="flex flex-wrap items-baseline justify-end gap-x-5 gap-y-1 text-xs lowercase text-[var(--muted)]">
          <Link
            href="/"
            className={`transition-colors hover:text-[var(--ink)] ${
              pathname === "/" ? "text-[var(--ink)] underline underline-offset-4" : ""
            }`}
          >
            print
          </Link>
          <Link
            href="/history"
            className={`transition-colors hover:text-[var(--ink)] ${
              pathname === "/history" ? "text-[var(--ink)] underline underline-offset-4" : ""
            }`}
          >
            history
          </Link>
          <Link
            href="/settings"
            className={`transition-colors hover:text-[var(--ink)] ${
              pathname === "/settings" ? "text-[var(--ink)] underline underline-offset-4" : ""
            }`}
          >
            settings
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle light or dark mode"
            className="text-left transition-colors hover:text-[var(--ink)] cursor-pointer"
          >
            {theme === "light" ? "light / dark" : "dark / light"}
          </button>
        </nav>
      </div>
    </header>
  );
}
