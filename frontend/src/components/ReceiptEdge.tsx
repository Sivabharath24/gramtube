export function ReceiptEdge({ position }: { position: "top" | "bottom" }) {
  // Crisp repeating sawtooth/zigzag paper edge matching --paper and --bg
  return (
    <div
      aria-hidden="true"
      className={`h-3 w-full overflow-hidden ${position === "bottom" ? "rotate-180" : ""}`}
    >
      <svg
        viewBox="0 0 640 12"
        preserveAspectRatio="none"
        className="block h-full w-full fill-[var(--paper)]"
      >
        <path
          d={
            Array.from({ length: 40 })
              .map((_, i) => {
                const x1 = i * 16;
                const xMid = x1 + 8;
                const x2 = x1 + 16;
                return `${i === 0 ? "M" : "L"}${x1} 12 L${xMid} 0 L${x2} 12`;
              })
              .join(" ") + " L640 12 L0 12 Z"
          }
        />
      </svg>
    </div>
  );
}
