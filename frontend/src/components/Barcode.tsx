function hashSeed(input: string): number {
  let h = 2166136261;
  for (let i = 0; i < input.length; i++) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function Barcode({ value }: { value: string }) {
  const seed = hashSeed(value || "gramtube");
  const bars: Array<{ x: number; w: number }> = [];
  let cursor = 0;
  let state = seed;

  while (cursor < 220) {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    const width = (state % 3) + 1;
    const gap = ((state >>> 4) % 3) + 1;
    bars.push({ x: cursor, w: width });
    cursor += width + gap;
  }

  const codeDigits = String(seed).padStart(10, "0").slice(0, 10);

  return (
    <div className="flex flex-col items-center gap-1.5 pt-5 text-center">
      <svg
        viewBox="0 0 220 34"
        className="h-8 w-48 fill-[var(--ink)] opacity-85"
        aria-hidden="true"
      >
        {bars.map((b, idx) => (
          <rect key={idx} x={b.x} y={0} width={b.w} height={34} />
        ))}
      </svg>
      <span className="text-[10px] tracking-[0.26em] text-[var(--muted)] tabular-nums">
        *{codeDigits}*
      </span>
      <p className="pt-1 text-[11px] lowercase tracking-[0.06em] text-[var(--muted)]">
        thank you, come again.
      </p>
    </div>
  );
}
