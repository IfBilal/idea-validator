import { Check, Minus, Printer, X } from "lucide-react";
import { isMissingProfile, NO_PROFILE_TEXT } from "@/lib/runLabels";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { fmtConfidence, ICON_STROKE } from "@/lib/utils";
import {
  DIMENSIONS,
  CAUSE_TEXT,
  DIMENSION_LABEL,
  GATES,
  NEXT_STEP,
  GATE_LABEL,
  gateMeaning,
  plainText,
  sentence,
  evidenceLabel,
  MISSING_TEXT,
  hoursAdvice,
  hoursGap,
  abstainBadge,
  markdownSummary,
  takeaway,
  parseCard,
  safeHref,
  type Claim,
  type Dimension,
  type PartialCard,
  type SettledCard,
  type SuggestedChange,
} from "@/lib/verdict";

/**
 * Renders a verdict card exactly as received. Numbers are shown unrounded (M11 already rounds),
 * gates are shown verbatim in their three states, and the explanation comes from M11's `reasons`:
 * the UI never decides which gate blocked, what the thresholds are, or what the verdict is.
 */
const BADGE: Record<string, string> = {
  GO: "border-[var(--go)] text-[var(--go)]",
  PIVOT: "border-[var(--pivot)] text-[var(--pivot)]",
  "NO-GO": "border-[var(--nogo)] text-[var(--nogo)]",
  INSUFFICIENT_EVIDENCE: "border-[var(--insufficient)] text-[var(--insufficient)]",
};

function EvidenceLinks({ ids, card }: { ids: string[]; card: SettledCard }) {
  return (
    <span className="inline-flex flex-wrap items-start gap-2">
      {ids.map((id, i) => {
        const item = card.evidence[id];
        const href = safeHref(item?.url);
        const quote = item?.quote ?? item?.text;
        const label = evidenceLabel(item, i);
        return (
          <span key={`${i}-${id}`} className="inline-flex flex-wrap items-center gap-1">
            {href ? (
              <a href={href} target="_blank" rel="noopener noreferrer" className="rounded-md border border-[var(--border)] bg-[var(--panel-2)] px-2 text-xs underline">
                {label}↗
              </a>
            ) : (
              <span className="rounded-md border border-[var(--border)] bg-[var(--panel-2)] px-2 text-xs">{label}</span>
            )}
            {quote && (
              <details className="text-xs">
                <summary className="cursor-pointer">Quote</summary>
                <blockquote className="max-w-prose text-[var(--muted)]">{quote}</blockquote>
              </details>
            )}
          </span>
        );
      })}
    </span>
  );
}

function ClaimRow({ claim, card, onChallenge }: { claim: Claim; card: SettledCard; onChallenge?: (claim: Claim) => void }) {
  return (
    <li className="space-y-1">
      <p className={claim.removed ? "text-[var(--muted)] line-through" : ""}>{claim.text}</p>
      <div className="flex flex-wrap items-center gap-2">
        <EvidenceLinks ids={claim.evidence_ids} card={card} />
        {claim.evidence_ids.length === 0 && (
          <span role="note" className="text-xs text-[var(--pivot)]">
            No evidence attached to this claim
          </span>
        )}
        {claim.supported === false && !claim.removed && <span className="text-xs">Not supported by its evidence</span>}
        {claim.removed && <span className="text-xs">Removed: its reason was not backed by the cited text</span>}
        {onChallenge && claim.claim_id && !claim.removed && (
          <Button variant="outline" className="min-h-6 px-2 py-0.5 text-xs" onClick={() => onChallenge(claim)}>
            Challenge
          </Button>
        )}
      </div>
    </li>
  );
}

/** First quote that stands behind a scored dimension, from its supporting claim or its evidence. */
function quoteFor(card: SettledCard, d: Dimension): string | undefined {
  const claim = card.claims.find((c) => c.dimension === d && !c.removed);
  const facts = (claim as { facts?: Array<{ quote?: unknown }> } | undefined)?.facts;
  const fact = facts?.find((f) => typeof f.quote === "string" && f.quote.length > 0)?.quote;
  if (typeof fact === "string") return fact;
  const id = claim?.evidence_ids[0] ?? card.scores.find((x) => x.dimension === d)?.evidence_ids[0];
  const item = id ? card.evidence[id] : undefined;
  return item?.quote ?? item?.text ?? undefined;
}

/** V4: how many of the six dimensions have a score, and the quote behind each one that does. */
function ScoreSummary({ card }: { card: SettledCard }) {
  const scored = DIMENSIONS.filter((d) => card.scores.find((s) => s.dimension === d)?.score != null);
  const seen = new Set<string>(); // one source quote often backs several dimensions: show it once
  return (
    <div className="tile span-12">
      <h3 className="mb-1 font-medium">{scored.length} of 6 dimensions scored</h3>
      {scored.length > 0 && (
        <ul aria-label="Scored dimensions" className="space-y-1 text-sm">
          {scored.map((d) => {
            const quote = quoteFor(card, d);
            const repeated = quote !== undefined && seen.has(quote);
            if (quote) seen.add(quote);
            return (
              <li key={d}>
                <strong>{DIMENSION_LABEL[d]}</strong> <span className="mono">{String(card.scores.find((s) => s.dimension === d)?.score)} / 5</span>
                {quote && !repeated && <blockquote className="max-w-prose text-[var(--muted)]">&ldquo;{quote}&rdquo;</blockquote>}
                {repeated && <p className="text-xs text-[var(--muted)]">Backed by the same quote as above.</p>}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

/** V2: fixed advice per dimension without a score and the cause of the gap. */
function NextSteps({ card }: { card: SettledCard }) {
  const open = DIMENSIONS.filter((d) => card.scores.find((s) => s.dimension === d)?.score == null);
  if (open.length === 0) return null;
  return (
    <div className="tile span-12">
      <h3 className="mb-1 font-medium">What to do next</h3>
      <ul aria-label="What to do next" className="space-y-2 text-sm">
        {open.map((d) => {
          const cause = card.abstention_causes?.[d]?.cause ?? "no_evidence";
          return (
            <li key={d}>
              <strong>{DIMENSION_LABEL[d]}.</strong>{" "}
              <span title={abstainBadge(cause).detail} className="mono rounded-md border border-[var(--border-input)] px-2 text-[10px] tracking-wide text-[var(--muted)]">
                {abstainBadge(cause).label}
              </span>{" "}
              {CAUSE_TEXT[cause] ?? CAUSE_TEXT.no_evidence}
              {cause !== "scoring_failed" && <> {NEXT_STEP[d]}</>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** V3: a NO-GO because the project does not fit the hours, with both ways out the engine computed. */
function HoursGap({ card }: { card: SettledCard }) {
  const gap = card.gates.feasibility === "fail" ? hoursGap(card) : undefined;
  if (!gap) return null;
  return (
    <div className="tile span-12">
      <h3 className="mb-1 font-medium">Why it does not fit your hours</h3>
      <p className="text-sm">
        It needs about {gap.needed} h and you have {gap.available} h: a gap of {gap.gap} h.
        {gap.raise || gap.cut ? " Ways out: " : ""}
        {gap.raise}
        {gap.raise && gap.cut ? ", or " : ""}
        {gap.cut}.{" "}
        <span className="text-[var(--muted)]">
          Hours come from your profile: change them there and validate again. To try a smaller scope, describe the cut
          under &ldquo;Try your own change&rdquo;.
        </span>
      </p>
    </div>
  );
}

/** V1: passages the search found that no score cites. Not evidence; shown so the student can look. */
function Related({ card }: { card: SettledCard }) {
  const items = card.related ?? [];
  if (items.length === 0) return null;
  const groups = new Map<string, typeof items>();
  for (const it of items) {
    const key = it.platform || "other";
    groups.set(key, [...(groups.get(key) ?? []), it]);
  }
  return (
    <div className="tile span-12">
      <h3 className="mb-1 font-medium">What we found</h3>
      <p className="text-xs text-[var(--muted)]">
        Related items we found. Not all of them were judged relevant to your idea, and none of them is counted as evidence.
      </p>
      {[...groups.entries()].map(([platform, list]) => (
        <div key={platform} className="mt-2">
          <h4 className="text-sm font-medium">{platform}</h4>
          <ul aria-label={`Related items from ${platform}`} className="space-y-1 text-sm">
            {list.map((it, i) => {
              const href = safeHref(it.url);
              const name = it.card_name || "Untitled item";
              return (
                <li key={`${platform}-${i}`}>
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer" className="underline">
                      {name}↗
                    </a>
                  ) : (
                    <span>{name}</span>
                  )}
                  {it.month && <span className="text-xs text-[var(--muted)]"> · {it.month}</span>}
                  {it.quote && <blockquote className="max-w-prose text-[var(--muted)]">{it.quote}</blockquote>}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}

function PartialView({ card }: { card: PartialCard }) {
  // Rendering rule (docs/harness/05): a card without a verdict never shows GO / PIVOT / NO-GO or a score.
  const needsInput = card.needs_input.length > 0;
  const missing = card.missing ?? [];
  return (
    <section aria-label="Result" className="panel space-y-3 p-5">
      <h2 className="text-lg font-semibold">{needsInput ? "Needs your input" : "No verdict this time"}</h2>
      {needsInput && (
        <>
          <p>We will not guess. Please provide:</p>
          <ul className="list-disc pl-5">
            {card.needs_input.map((n, i) => (
              <li key={`${i}-${n}`}>{MISSING_TEXT(n)}</li>
            ))}
          </ul>
        </>
      )}
      {(card.stop_reason || card.error || !needsInput) && (
        <p>
          {needsInput ? "The run also stopped early." : "The run stopped before a verdict could be given."}
          {card.stop_reason ? ` Reason: ${plainText(card.stop_reason)}.` : ""}
          {card.error ? (isMissingProfile(card.error) ? ` ${NO_PROFILE_TEXT}` : ` Problem: ${plainText(card.error)}.`) : ""}
        </p>
      )}
      {missing.length > 0 && (
        <ul aria-label="What was missing" className="list-disc pl-5 text-sm text-[var(--muted)]">
          {missing.map((m, i) => (
            <li key={`${i}-${m}`}>{m}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Gates({ card }: { card: SettledCard }) {
  const riskScored = card.scores.some((s) => s.dimension === "risk" && s.score !== null);
  return (
    <div className="tile span-12">
      <h3 className="mb-1 font-medium">Must-pass checks</h3>
      <ul aria-label="Must-pass checks" className="space-y-1 text-sm">
        {GATES.map((gate) => {
          const state = card.gates[gate];
          return (
            <li key={gate} aria-label={`${GATE_LABEL[gate]}: ${state.replace("_", " ")}`}>
              <span aria-hidden className="mr-1 inline-block align-text-bottom">{state === "pass" ? <Check size={14} strokeWidth={ICON_STROKE} /> : state === "fail" ? <X size={14} strokeWidth={ICON_STROKE} /> : <Minus size={14} strokeWidth={ICON_STROKE} />}</span> {GATE_LABEL[gate]}
              <span className="text-[var(--muted)]"> ({state === "not_evaluated" ? "not evaluated" : state}): {gateMeaning(gate, state, riskScored)}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Dimensions({ card, onChallenge }: { card: SettledCard; onChallenge?: (claim: Claim) => void }) {
  const byDimension = new Map(card.scores.map((s) => [s.dimension, s]));
  const known = new Set<string>(DIMENSIONS);
  const other = card.claims.filter((c) => !c.dimension || !known.has(c.dimension));
  return (
    <div className="tile span-12">
      <h3 className="mb-2 font-medium">Six dimensions</h3>
      <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {DIMENSIONS.map((d: Dimension) => {
          const s = byDimension.get(d);
          const claims = card.claims.filter((c) => c.dimension === d);
          const weight = card.weights[d];
          return (
            <li key={d} className="tile-quiet space-y-1 rounded-md border border-[var(--border)] p-3" aria-label={DIMENSION_LABEL[d]}>
              <div className="flex flex-wrap items-center gap-3">
                <span className="w-40 font-medium">{DIMENSION_LABEL[d]}</span>
                {!s || s.score === null ? (
                  <span className="flex flex-wrap items-center gap-2 text-[var(--muted)]">
                    <span>Not enough evidence to score</span>
                    <span
                      title={abstainBadge(card.abstention_causes?.[d]?.cause).detail}
                      className="mono rounded-md border border-[var(--border-input)] px-2 py-0 text-[10px] tracking-wide"
                    >
                      {abstainBadge(card.abstention_causes?.[d]?.cause).label}
                    </span>
                  </span>
                ) : (
                  <>
                    <span className="mono">{String(s.score)} / 5</span>
                    <div role="img" aria-label={`${s.score} out of 5`} className="h-2 w-28 overflow-hidden rounded-md bg-[var(--panel-2)]">
                      <div className="bar-fill h-full bg-[var(--accent)]" style={{ width: `${(s.score / 5) * 100}%` }} />
                    </div>
                  </>
                )}
                {s?.confidence !== null && s?.confidence !== undefined && (
                  <span className="text-xs text-[var(--muted)]">confidence {fmtConfidence(s.confidence)}</span>
                )}
                {weight !== undefined && <span className="text-xs text-[var(--muted)]">weight {String(weight)}</span>}
                {s?.adjusted_by_challenge ? (
                  <span className="text-xs">({String(s.adjusted_by_challenge)} after challenge)</span>
                ) : null}
              </div>
              {claims.length > 0 && (
                <ul className="space-y-1 pl-4 text-sm">
                  {claims.map((c, i) => (
                    <ClaimRow key={`${d}-${i}-${c.claim_id ?? ""}`} claim={c} card={card} onChallenge={onChallenge} />
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
      {other.length > 0 && (
        <div className="mt-3">
          <h4 className="text-sm font-medium">Other claims</h4>
          <ul className="space-y-1 pl-4 text-sm">
            {other.map((c, i) => (
              <ClaimRow key={`other-${i}-${c.claim_id ?? ""}`} claim={c} card={card} onChallenge={onChallenge} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function VerdictCard({
  raw,
  onChallenge,
  onApplyChange,
}: {
  raw: unknown;
  onChallenge?: (claim: Claim) => void;
  /** Called with a concrete suggested change (M8 text for one of M11's deltas); shown only when not GO. */
  onApplyChange?: (change: SuggestedChange) => void;
}) {
  const parsed = parseCard(raw);
  if (parsed.kind === "invalid") {
    return (
      <p role="alert" className="panel border-[var(--nogo)] p-4">
        The result could not be displayed. Please run the validation again.
      </p>
    );
  }
  if (parsed.kind === "partial") return <PartialView card={parsed.card} />;

  const card = parsed.card;
  const insufficient = card.verdict === "INSUFFICIENT_EVIDENCE";
  const causes = Object.values(card.abstention_causes ?? {});
  const gateFailed = Object.values(card.gates).some((g) => g === "fail");
  // an outage is not a verdict about the idea, unless a gate already failed on its own merits
  const outage =
    causes.length > 0 && causes.every((c) => c.cause === "scoring_failed") && !gateFailed;
  const reasons = card.reasons ?? [];
  const missing = card.missing ?? [];
  return (
    <section aria-label="Verdict" className="bento stagger">
      <header className="tile span-12 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <span className={`verdict-reveal mono inline-block rounded-md border-2 px-3 py-1 text-lg font-bold tracking-wide ${BADGE[card.verdict] ?? ""}`}>
            {insufficient ? "NOT ENOUGH EVIDENCE" : card.verdict}
          </span>
          {!insufficient && card.stability && (
            <span className="mono rounded-md border border-[var(--border)] px-2 py-0.5 text-xs">{card.stability}</span>
          )}
          {!insufficient && card.score !== null && (
            <span>
              Score <strong className="mono">{String(card.score)}</strong> / 100
            </span>
          )}
          {card.confidence !== null && (
            <span>
              Confidence <strong className="mono">{fmtConfidence(card.confidence)}</strong>
            </span>
          )}
          {card.version !== undefined && <span className="text-sm text-[var(--muted)]">v{card.version}</span>}
          {card.cache_hit && <span className="text-xs text-[var(--muted)]">cached</span>}
        </div>
        <p className="text-sm text-[var(--muted)]">Decision support, not a prediction of success.</p>
        <p className="panel-2 p-3 text-sm" aria-label="In one line">
          {takeaway(card)}
        </p>
        <div className="no-print flex flex-wrap items-center gap-2 pt-1">
          <CopyButton text={markdownSummary(card)} label="Copy summary" />
          {card.run_id && <CopyButton text={card.run_id} label="Copy run ID" />}
          <Button variant="outline" className="min-h-8 px-2 py-1 text-xs" onClick={() => window.print()}>
            <Printer size={14} strokeWidth={ICON_STROKE} aria-hidden /> Print report
          </Button>
        </div>
      </header>

      {(reasons.length > 0 || missing.length > 0 || insufficient) && (
        <div className="tile span-12 space-y-3">
        {insufficient && outage && (
          <p className="font-medium">
            The scoring model was unavailable. This is not a verdict about your idea: run it again
            later.
          </p>
        )}
        {insufficient && !outage && <p className="font-medium">We don&apos;t guess when the evidence is thin.</p>}
        {reasons.length > 0 && (
          <ul aria-label="Why" className="list-disc pl-5 text-sm">
            {reasons.map((r, i) => (
              <li key={`${i}-${r}`}>{sentence(r)}</li>
            ))}
          </ul>
        )}
        {missing.length > 0 && (
          <div>
            <h3 className="mb-1 font-medium">What was missing</h3>
            <ul aria-label="What was missing" className="list-disc pl-5">
              {missing.map((m, i) => (
                <li key={`${i}-${m}`}>{sentence(m)}</li>
              ))}
            </ul>
          </div>
        )}
        {insufficient && !outage && (
          <p className="text-sm text-[var(--muted)]">
            {card.gates.evidence === "pass"
              ? "Enough different sources were found, so a deeper search was not offered: the gap is in how closely they match your idea. Add concrete detail (who it is for, what exactly it does) and validate again."
              : "A deeper search is offered while the run is still going. You can also add more details to the idea and validate again."}
          </p>
        )}
        </div>
      )}

      <HoursGap card={card} />
      <ScoreSummary card={card} />
      <NextSteps card={card} />

      <Gates card={card} />

      {!insufficient && (
        <>
          <Dimensions card={card} onChallenge={onChallenge} />

          <div className="tile span-6">
            <h3 className="mb-1 font-medium">How it was decided</h3>
            <p className="text-sm text-[var(--muted)]">
              Thresholds from the engine: GO at {String(card.thresholds.T_go)}, NO-GO below {String(card.thresholds.T_no)}, minimum
              dimension score {String(card.thresholds.floor)}.
              {card.weakest_dimension ? ` Weakest dimension: ${DIMENSION_LABEL[card.weakest_dimension as Dimension] ?? card.weakest_dimension}.` : ""}
            </p>
          </div>

          {card.sensitivity && (
            <div className="tile span-6">
              <h3 className="mb-1 font-medium">Stability</h3>
              <p className="text-sm">
                {card.sensitivity.flipped} of {card.sensitivity.runs} checks change the verdict.
              </p>
              {card.sensitivity.note && <p className="text-xs text-[var(--muted)]">{card.sensitivity.note}</p>}
              {(card.sensitivity.flips ?? []).length > 0 && (
                <ul className="list-disc pl-5 text-sm text-[var(--muted)]">
                  {(card.sensitivity.flips ?? []).map((f, i) => (
                    <li key={`${i}-${String(f.change)}`}>
                      {String(f.change)} → {String(f.verdict)} ({String(f.score)})
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {card.verdict !== "GO" && card.changes.length > 0 && (
            <div className="tile span-6">
              <h3 className="mb-1 font-medium">Suggested changes</h3>
              <ul className="space-y-2 text-sm">
                {card.changes.map((c, i) => (
                  <li key={`${i}-${c.change_id}`} className="space-y-1">
                    <p>{c.text}</p>
                    {c.rationale && <p className="text-xs text-[var(--muted)]">{c.rationale}</p>}
                    {onApplyChange && (
                      <Button variant="outline" className="min-h-6 px-2 py-0.5 text-xs" onClick={() => onApplyChange(c)}>
                        Try this change
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {card.verdict !== "GO" && card.what_would_make_go.length > 0 && (
            <div className="tile span-6">
              <h3 className="mb-1 font-medium">What would make this GO?</h3>
              <ul className="space-y-1 text-sm">
                {card.what_would_make_go.map((w, i) => {
                  const hours = w.dimension === "feasibility_gate" && typeof w.from === "number" && typeof w.to === "number";
                  return (
                    <li key={`${i}-${w.dimension ?? ""}-${w.to ?? ""}`} className="space-y-1">
                      {hours ? (
                        <span>{hoursAdvice(Number(w.from), Number(w.to), typeof w.alt === "string" ? w.alt : "")}</span>
                      ) : (
                        <>
                          {w.change && <span>{w.change}. </span>}
                          {w.dimension && (
                            <span>
                              {DIMENSION_LABEL[w.dimension as Dimension] ?? plainText(w.dimension)}
                              {w.from !== null && w.from !== undefined && w.to !== null && w.to !== undefined
                                ? ` ${String(w.from)} → ${String(w.to)}`
                                : ""}
                              {w.new_score !== null && w.new_score !== undefined ? ` gives ${String(w.new_score)}` : ""}
                            </span>
                          )}
                          <span>
                            {" "}
                            ({w.new_verdict === "re-evaluate" ? "worked out again" : w.new_verdict}
                            {w.stable === true ? ", stable" : w.stable === false ? ", borderline" : ""})
                          </span>
                        </>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </>
      )}

      <Related card={card} />

      {card.notes.length > 0 && (
        <ul aria-label="Notes" className="tile tile-quiet span-12 list-disc pl-8 text-xs text-[var(--muted)]">
          {card.notes.map((n, i) => (
            <li key={`${i}-${n}`}>{sentence(n)}</li>
          ))}
        </ul>
      )}
      {card.versions && (
        <p className="span-12 text-xs text-[var(--muted)]">
          Scoring version: engine {card.versions.engine ?? "?"} · rubrics {card.versions.rubrics ?? "?"} · weights {card.versions.profile_weights ?? "?"}
        </p>
      )}
    </section>
  );
}
