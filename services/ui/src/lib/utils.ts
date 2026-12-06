import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/** A confidence in [0, 1]: at most three decimals, exactly as received otherwise. Three, not two:
 * 0.495 must not read 0.50 (an INSUFFICIENT card below 0.5, see tests/verdictcard.test.tsx). */
export function fmtConfidence(value: number): string {
  const rounded = Number(value.toFixed(3));
  // Rounding must not cross a line the engine draws: below 0.5 abstains, and 1 is certainty.
  if (value < 0.5 && rounded >= 0.5) return "0.499";
  if (value < 1 && rounded >= 1) return "0.999";
  return String(rounded);
}

/** One stroke weight for every lucide icon (DESIGN.md). */
export const ICON_STROKE = 1.5;
