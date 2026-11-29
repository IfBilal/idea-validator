import { z } from "zod";
import { VERDICTS, type VerdictLabel } from "./verdict";

/** Discover result (docs/harness/05): ranked ideas (server order is kept) and the ideas the Skeptic dropped. */
const Item = z
  .object({
    idea_id: z.string(),
    version: z.number().int().default(1),
    title: z.string(),
    summary: z.string().nullable().optional(),
    niche: z.string().nullable().optional(),
    verdict: z.string().nullable(),
    stability: z.string().nullable().optional(),
    score: z.number().nullable().optional(),
    confidence: z.number().nullable().optional(),
    reason: z.string().nullable().optional(),
    gap_evidence_ids: z.array(z.string()).default([]),
    partial: z.boolean().default(false),
    needs_input: z.array(z.string()).default([]),
    note: z.string().nullable().optional(),
  })
  .passthrough();

const Dropped = z
  .object({
    idea_id: z.string().optional(),
    title: z.string(),
    round: z.number().int().nullable().optional(),
    reason: z.string().nullable().optional(),
    defeated_by_evidence_ids: z.array(z.string()).default([]),
  })
  .passthrough();

const DiscoverResult = z
  .object({
    ideas: z.array(Item),
    dropped: z.array(Dropped).default([]),
    rounds: z.number().int().nullable().optional(),
    notes: z.array(z.string()).default([]),
    degraded: z.boolean().nullable().optional(),
    partial: z.boolean().nullable().optional(),
    stop_reason: z.string().nullable().optional(),
    error: z.string().nullable().optional(),
  })
  .passthrough();

export type DiscoverItem = z.infer<typeof Item>;
export type DroppedIdea = z.infer<typeof Dropped>;
export type DiscoverCard = z.infer<typeof DiscoverResult>;

export const parseDiscoverResult = (raw: unknown): DiscoverCard | null => {
  const parsed = DiscoverResult.safeParse(raw);
  return parsed.success ? parsed.data : null;
};

/**
 * The verdict an idea may be shown with, or null. Fail closed: a partial item, a missing or unknown
 * label, or a GO/PIVOT without a score and stability is shown as "no verdict".
 */
export function shownVerdict(item: DiscoverItem): VerdictLabel | null {
  if (item.partial || item.verdict === null) return null;
  const label = (VERDICTS as readonly string[]).includes(item.verdict) ? (item.verdict as VerdictLabel) : null;
  if (label === null) return null;
  if ((label === "GO" || label === "PIVOT") && (item.score == null || !item.stability)) return null;
  return label;
}

export const DROP_REASON: Record<string, string> = {
  fatal_objection: "A fatal objection backed by evidence",
  multiple_objections: "Several objections backed by evidence",
  no_gap_evidence: "No evidence that the gap is real",
};
