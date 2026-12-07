import { verdictText } from "@/routes/history";

export const TONE: Record<string, string> = {
  GO: "border-[var(--go)] text-[var(--go)]",
  PIVOT: "border-[var(--pivot)] text-[var(--pivot)]",
  "NO-GO": "border-[var(--nogo)] text-[var(--nogo)]",
  INSUFFICIENT_EVIDENCE: "border-[var(--insufficient)] text-[var(--insufficient)]",
};

/** A verdict written out in words (never colour alone), or "No verdict yet". */
export function VerdictBadge({ verdict, small = false }: { verdict: string | null; small?: boolean }) {
  if (verdict === null) return <span className="mono text-xs text-[var(--muted)]">No verdict yet</span>;
  return (
    <span className={`mono rounded-md border ${small ? "px-1.5 text-[11px]" : "px-2 py-0.5 text-xs"} font-bold ${TONE[verdict] ?? ""}`}>
      {verdictText(verdict)}
    </span>
  );
}
