export function SkeletonCard() {
  return (
    <div className="space-y-4 border-t border-dashed border-[var(--border)] pt-5 text-xs">
      <div className="flex items-center justify-between text-[var(--muted)]">
        <span className="uppercase tracking-[0.14em]">printing receipt...</span>
        <span className="block-cursor" aria-hidden="true" />
      </div>

      <div className="flex gap-4">
        <div className="h-16 w-24 shrink-0 border border-dashed border-[var(--border)] bg-[var(--highlight)] animate-pulse" />
        <div className="flex-1 space-y-2 py-1">
          <div className="h-3.5 w-3/4 bg-[var(--highlight)] animate-pulse" />
          <div className="h-3 w-1/2 bg-[var(--highlight)] animate-pulse" />
        </div>
      </div>

      <div className="border-t border-dashed border-[var(--border)] pt-3 space-y-2.5">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="flex items-center gap-2">
            <div className="h-3 w-24 bg-[var(--highlight)] animate-pulse" />
            <div className="flex-1 border-b border-dotted border-[var(--border)]" />
            <div className="h-3 w-14 bg-[var(--highlight)] animate-pulse" />
          </div>
        ))}
      </div>
    </div>
  );
}
