import { z } from "zod";

/**
 * The UI only renders what M11 and M3 produced: it never computes, rounds, ranks or edits a verdict.
 * The settled-card schema is derived from schemas/verdict.schema.json (the public M11 Verdict) plus the
 * extras M3 adds to a validate result (claims, evidence, notes, cache_hit, challenge_log, ...).
 * Anything contradictory fails closed (see `parseCard`).
 */
export const VERDICTS = ["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"] as const;
export type VerdictLabel = (typeof VERDICTS)[number];

export const DIMENSIONS = [
  "demand_pain",
  "competition",
  "differentiation",
  "feasibility",
  "risk",
  "learning",
] as const;
export type Dimension = (typeof DIMENSIONS)[number];

export const DIMENSION_LABEL: Record<Dimension, string> = {
  demand_pain: "Demand & pain",
  competition: "Competition",
  differentiation: "Differentiation",
  feasibility: "Feasibility",
  risk: "Risk",
  learning: "Learning value",
};

export const GATES = ["evidence", "feasibility", "risk", "duplicate"] as const;
const SNAKE = /\b[a-z]+(?:_[a-z]+)+\b/g;
const CODE_TEXT: Record<string, string> = {
  not_evaluated: "not checked yet",
  scoring_failed: "the scoring step failed, which says nothing about your idea",
  no_evidence: "no evidence was found",
  budget_exhausted: "the run reached its budget",
  token_budget: "the run reached its budget",
  claim_removed: "the evidence did not support the claim",
  feasibility_gate: "Feasibility",
  demand_pain: "demand and pain",
};
/** Turns machine codes (snake_case) in a stop reason or error into plain words; unknown codes become a generic phrase. */
export function plainText(text: string): string {
  return text
    .replace(/abstained \(no evidence\)/gi, "not enough evidence to score")
    .replace(/between T_no and T_go/g, "between the NO-GO and GO thresholds")
    .replace(/this text was refused by the input check/gi, "this text did not pass the input check, so please reword it")
    .replace(/weakest dimension: (\w+)/gi, (_m, d: string) => `weakest dimension: ${DIMENSION_LABEL[d as Dimension]?.toLowerCase() ?? d}`)
    .replace(SNAKE, (code) => CODE_TEXT[code] ?? "an internal problem");
}

/** Plain text with a capital first letter, for a line the student reads on its own. */
export function sentence(text: string): string {
  const t = plainText(text);
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/** A readable name for an evidence chip: the card name, else platform and domain of the link, else "Source n". */
export function evidenceLabel(item: Record<string, unknown> | undefined, index: number): string {
  const text = (v: unknown) => (typeof v === "string" && v.trim() !== "" ? v.trim() : undefined);
  const name = text(item?.card_name) ?? text(item?.title);
  if (name) return name;
  let domain: string | undefined;
  try {
    domain = new URL(String(item?.url)).hostname.replace(/^www\./, "");
  } catch {
    domain = undefined;
  }
  return [text(item?.platform), domain].filter(Boolean).join(" · ") || `Source ${index + 1}`;
}

export const GATE_LABEL: Record<string, string> = {
  evidence: "Evidence",
  feasibility: "Feasibility",
  risk: "Risk",
  duplicate: "Duplicate",
};
/**
 * What a gate result says, in words that claim only what was checked (issue #353). The risk gate
 * fails only when the analyst flags a blocker, so a pass is "no automatic blocker was detected", never
 * "no risk": when the risk dimension has no score the line also says risk itself was not assessed.
 */
export function gateMeaning(gate: string, state: GateStateValue, riskScored: boolean): string {
  if (state === "not_evaluated") return "not checked for this card";
  const pass = state === "pass";
  switch (gate) {
    case "evidence":
      return pass
        ? "enough different sources were found (this counts sources, not whether they support the idea)"
        : "too few different sources were found";
    case "feasibility":
      return pass
        ? "the estimated effort fits your hours (an estimate from the wording of the idea, not a plan)"
        : "the estimated effort is more than your hours (an estimate from the wording of the idea)";
    case "risk":
      return pass
        ? riskScored
          ? "no automatic blocker was detected"
          : "no automatic blocker was detected; risk itself was not assessed"
        : "a legal, safety or platform blocker was flagged";
    case "duplicate":
      return pass
        ? "no copy of your idea was detected among the cards we hold"
        : "a copy of your idea was found among the cards we hold";
    default:
      return pass ? "passed" : "failed";
  }
}
const GateState = z.enum(["pass", "fail", "not_evaluated"]);
export type GateStateValue = z.infer<typeof GateState>;

const DimensionScore = z
  .object({
    dimension: z.string(),
    score: z.number().nullable(),
    confidence: z.number().nullable().optional(),
    evidence_ids: z.array(z.string()).default([]),
    reason: z.string().nullable().optional(),
    abstained: z.boolean().nullable().optional(),
    adjusted_by_challenge: z.number().nullable().optional(),
  })
  .passthrough();
export type DimensionScore = z.infer<typeof DimensionScore>;

const Claim = z
  .object({
    claim_id: z.string().optional(),
    text: z.string(),
    evidence_ids: z.array(z.string()).default([]),
    dimension: z.string().optional(),
    supported: z.boolean().nullable().optional(),
    removed: z.boolean().nullable().optional(),
  })
  .passthrough();
export type Claim = z.infer<typeof Claim>;

const EvidenceItem = z
  .object({
    url: z.string().nullable().optional(),
    title: z.string().nullable().optional(),
    quote: z.string().nullable().optional(),
    text: z.string().nullable().optional(),
    card_name: z.string().nullable().optional(),
    platform: z.string().nullable().optional(),
  })
  .passthrough();

// retrieved but not cited (M3 `related`): shown as "what we found", never counted as evidence
const RelatedItem = z
  .object({
    card_name: z.string().nullable().optional(),
    platform: z.string().nullable().optional(),
    month: z.string().nullable().optional(),
    quote: z.string().nullable().optional(),
    url: z.string().nullable().optional(),
  })
  .passthrough();
export type RelatedItem = z.infer<typeof RelatedItem>;

const WhatWouldMakeGo = z
  .object({
    change: z.string().nullable().optional(),
    dimension: z.string().nullable().optional(),
    from: z.number().nullable().optional(),
    to: z.number().nullable().optional(),
    new_score: z.number().nullable().optional(),
    new_verdict: z.string(),
    stable: z.boolean().nullable().optional(),
  })
  .passthrough();

const SuggestedChange = z
  .object({
    change_id: z.string(),
    text: z.string(),
    target_dimension: z.string().nullable().optional(),
    rationale: z.string().nullable().optional(),
    from: z.number().nullable().optional(),
    to: z.number().nullable().optional(),
    new_verdict: z.string().nullable().optional(),
  })
  .passthrough();
export type SuggestedChange = z.infer<typeof SuggestedChange>;

const Settled = z
  .object({
    idea_id: z.string().optional(),
    version: z.number().int().optional(),
    run_id: z.string().optional(),
    verdict: z.enum(VERDICTS),
    partial: z.boolean().nullable().optional(),
    stability: z.enum(["STABLE", "BORDERLINE"]).nullable().optional(),
    score: z.number().nullable(),
    confidence: z.number().nullable(),
    gates: z.object({ evidence: GateState, feasibility: GateState, risk: GateState, duplicate: GateState }),
    weights: z.record(z.string(), z.number()).default({}),
    thresholds: z.object({ T_go: z.number(), T_no: z.number(), floor: z.number() }),
    scores: z.array(DimensionScore).default([]),
    weakest_dimension: z.string().nullable().optional(),
    what_would_make_go: z.array(WhatWouldMakeGo).default([]),
    sensitivity: z
      .object({
        runs: z.number(),
        flipped: z.number(),
        flips: z.array(z.record(z.string(), z.unknown())).nullable().optional(),
        note: z.string().nullable().optional(),
      })
      .nullable()
      .optional(),
    reasons: z.array(z.string()).nullable().optional(),
    // why each unscored dimension has no number: no_evidence, claim_removed or scoring_failed
    abstention_causes: z
      .record(z.string(), z.object({ cause: z.string(), detail: z.string() }))
      .nullable()
      .optional(),
    missing: z.array(z.string()).nullable().optional(),
    versions: z.record(z.string(), z.string()).nullable().optional(),
    // M3 additions to a validate result
    changes: z.array(SuggestedChange).default([]),
    claims: z.array(Claim).default([]),
    evidence: z.record(z.string(), EvidenceItem).default({}),
    related: z.array(RelatedItem).nullable().optional(),
    notes: z.array(z.string()).default([]),
    cache_hit: z.boolean().nullable().optional(),
  })
  .passthrough()
  .superRefine((card, ctx) => {
    const fail = (message: string) => ctx.addIssue({ code: "custom", message });
    const failed = Object.values(card.gates).some((g) => g === "fail");
    if (card.verdict === "GO" || card.verdict === "PIVOT") {
      if (!card.stability) fail(`${card.verdict} without stability`);
      if (card.score === null) fail(`${card.verdict} without a score`);
    }
    if (card.verdict === "GO" && failed) fail("GO with a failed gate");
    // NO-GO comes from a failed gate or from a score below the threshold: it needs one of the two
    if (card.verdict === "NO-GO" && !failed && card.score === null) fail("NO-GO with neither a failed gate nor a score");
    if (card.partial === true) fail("a verdict together with partial: true");
  });

const Partial = z
  .object({
    verdict: z.null(),
    partial: z.literal(true),
    idea_id: z.string().optional(),
    version: z.number().int().optional(),
    needs_input: z.array(z.string()).default([]),
    missing: z.array(z.string()).nullable().optional(),
    stop_reason: z.string().nullable().optional(),
    error: z.string().nullable().optional(),
    degraded: z.boolean().nullable().optional(),
    notes: z.array(z.string()).default([]),
    // none of the M11-derived fields may be present on a card without a verdict
    score: z.null().optional(),
    confidence: z.null().optional(),
    stability: z.null().optional(),
  })
  .passthrough();

export type SettledCard = z.infer<typeof Settled>;
export type PartialCard = z.infer<typeof Partial>;
export type ParsedCard =
  | { kind: "settled"; card: SettledCard }
  | { kind: "partial"; card: PartialCard }
  | { kind: "invalid" };

/**
 * Fail closed. Only a clearly valid settled card is a verdict, and only an explicit
 * `{verdict: null, partial: true}` is a "no verdict" card. Everything else (missing verdict, a verdict
 * together with partial, a score without a verdict, contradictory fields, garbage) is `invalid`
 * and shows an error, never a verdict.
 */
export function parseCard(raw: unknown): ParsedCard {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return { kind: "invalid" };
  const verdict = (raw as { verdict?: unknown }).verdict;
  if (verdict === null) {
    const p = Partial.safeParse(raw);
    return p.success ? { kind: "partial", card: p.data } : { kind: "invalid" };
  }
  const s = Settled.safeParse(raw);
  return s.success ? { kind: "settled", card: s.data } : { kind: "invalid" };
}

/** Evidence links open the source only if it is a plain http(s) URL (no javascript:, data:, ...). */
export function safeHref(url: string | null | undefined): string | undefined {
  if (!url) return undefined;
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : undefined;
  } catch {
    return undefined;
  }
}

export const MISSING_TEXT = (m: string): string => m.replace(/_/g, " ");

/** What a student can do about a dimension that has no score. Fixed text: no model, no score. */
export const NEXT_STEP: Record<Dimension, string> = {
  demand_pain: "Ask 5 people in your target group about the problem and write down what they use today.",
  competition: "Search for 3 tools that do the same job and write down what each one does.",
  differentiation: "Write the one difference between your idea and the closest tool you found.",
  feasibility: "Build the riskiest technical part first and time it.",
  risk: "Read the terms of each platform you depend on and list any personal data you would store.",
  learning: "Name 2 skills you want to learn from this project.",
};

export const CAUSE_TEXT: Record<string, string> = {
  no_evidence: "We found nothing in our sources that bears on this.",
  claim_removed: "Evidence was found but did not support the score.",
  scoring_failed: "The scoring model failed (limit or outage), not your idea. Run it again later.",
};

/** The most hours per week a profile accepts. */
export const MAX_HOURS_PER_WEEK = 80;

/** The hours delta in words. A what-if cannot change profile hours, and more than the profile takes is no way out. */
export function hoursAdvice(from: number, to: number, alt: string): string {
  const cut = alt.replace(/^or /, "");
  if (to > MAX_HOURS_PER_WEEK) return `More hours will not close the gap (it would take ${to} a week)${cut ? `: ${cut}` : ""}.`;
  return `Raise your hours per week from ${from} to ${to} in your profile and validate again${cut ? `, or ${cut}` : ""}.`;
}

/** The hours gap of a failed feasibility gate, read from the engine's reason line and its delta. */
export function hoursGap(card: {
  reasons?: string[] | null;
  what_would_make_go: Array<Record<string, unknown>>;
}): { needed: number; available: number; gap: number; raise?: string; cut?: string } | undefined {
  for (const r of card.reasons ?? []) {
    const m = /needs ~(\d+(?:\.\d+)?) h, available (\d+(?:\.\d+)?) h \(gap (\d+(?:\.\d+)?) h\)/.exec(r);
    if (!m) continue;
    const gate = card.what_would_make_go.find((w) => w.dimension === "feasibility_gate");
    const raise =
      gate && typeof gate.from === "number" && typeof gate.to === "number" && gate.to <= MAX_HOURS_PER_WEEK
        ? `raise your hours per week from ${gate.from} to ${gate.to}`
        : undefined;
    const cut = typeof gate?.alt === "string" ? gate.alt.replace(/^or /, "") : undefined;
    return { needed: Number(m[1]), available: Number(m[2]), gap: Number(m[3]), raise, cut };
  }
  return undefined;
}
