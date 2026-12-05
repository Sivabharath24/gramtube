import Link from "next/link";

export function Logo() {
  return (
    <Link
      href="/"
      className="font-wordmark text-xl font-bold tracking-tight lowercase text-[var(--ink)] select-none hover:opacity-80 transition-opacity"
    >
      gramtube
    </Link>
  );
}
