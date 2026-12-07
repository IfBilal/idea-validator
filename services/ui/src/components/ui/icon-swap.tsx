import type { ReactNode } from "react";

/** Two icons in one cell; the inactive one blurs and shrinks away while the active one resolves, so a swap reads as a morph. */
export function IconSwap({ on, a, b }: { on: boolean; a: ReactNode; b: ReactNode }) {
  return (
    <span className="icon-swap" aria-hidden>
      <span data-on={on}>{a}</span>
      <span data-on={!on}>{b}</span>
    </span>
  );
}
