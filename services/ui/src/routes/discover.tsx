import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useRef, useState, type FormEvent } from "react";
import { RunPanel } from "@/components/RunPanel";
import { Button } from "@/components/ui/button";
import { Alert, Field, Input } from "@/components/ui/form";
import { Skeleton } from "@/components/ui/skeleton";
import { DROP_REASON, parseDiscoverResult, type DiscoverIdea, type DiscoverResult } from "@/lib/discover";
import { getRunResult, startDiscover } from "@/lib/endpoints";
import { errorMessage } from "@/lib/errors";
import { failureText } from "@/lib/runLabels";
import { fmtConfidence } from "@/lib/utils";
import { isTerminal, type RunState } from "@/lib/runState";
import { useRun } from "@/lib/useRun";
import { clearActiveRun, loadActiveRun, saveActiveRun } from "@/lib/activeRun";

const DEFAULT_COUNT = 5;
// Niches that have at least one gap in the current evidence base (read from the analyst on 2026-12-06: 34 gaps in 14 niches,
// all developer topics). A niche with no gap returns no ideas, which is why education finds nothing.
const SUGGESTED_NICHES = ["agent", "android", "api", "flutter", "database", "node", "react"];
const TONE: Record<string, string> = {
  GO: "border-[var(--go)] text-[var(--go)]",
  PIVOT: "border-[var(--pivot)] text-[var(--pivot)]",
  "NO-GO": "border-[var(--nogo)] text-[var(--nogo)]",
  INSUFFICIENT_EVIDENCE: "border-[var(--insufficient)] text-[var(--insufficient)]",
};

export function DiscoverPage() {
  const [niche, setNiche] = useState("");
  const [count, setCount] = useState(String(DEFAULT_COUNT));
  const [countError, setCountError] = useState<string>();
  const key = useRef<string>(crypto.randomUUID()); // one key per submitted form: a retry starts one run
  const [runId, setRunId] = useState<string | undefined>(() => loadActiveRun("discover")?.runId); // survives leaving the page
  const lastCount = useRef(DEFAULT_COUNT);
  const start = useMutation({
    mutationFn: (n: number) => startDiscover({ niche: niche.trim() === "" ? null : niche.trim(), count: n, deep_search: false }, key.current),
    onSuccess: (r) => {
      saveActiveRun("discover", { runId: r.run_id });
      setRunId(r.run_id);
    },
  });

  function retry() {
    key.current = crypto.randomUUID(); // a retry is a new request: the old key would return the failed run
    start.mutate(lastCount.current);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const text = count.trim();
    const n = /^\d+$/.test(text) ? Number(text) : Number.NaN;
    if (!Number.isInteger(n) || n < 1 || n > 10) {
      setCountError("Enter a whole number from 1 to 10");
      return;
    }
    setCountError(undefined);
    lastCount.current = n;
    start.mutate(n);
  }

  if (runId) {
    return <RunView key={runId} runId={runId} onNew={() => { clearActiveRun("discover"); start.reset(); setRunId(undefined); }} onRetry={retry} retrying={start.isPending} retryError={start.isError ? errorMessage(start.error) : undefined} />;
  }

  return (
    <section className="panel max-w-2xl space-y-4 p-6">
      <h1 className="text-2xl font-semibold tracking-tight">Discover ideas</h1>
      <p className="text-sm text-[var(--muted)]">
        We look for gaps in real evidence, propose ideas that fit your profile, and let a skeptic challenge each one.
      </p>
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Niche (optional)" hint="For example devtools. Our sources are mostly about developer tools, so other niches may find no gaps. Leave empty to use your interests.">
          {({ id, describedBy }) => (
            <Input id={id} aria-describedby={describedBy} value={niche} maxLength={200} onChange={(e) => setNiche(e.target.value)} />
          )}
        </Field>
        <div className="flex flex-wrap items-center gap-2 text-xs" aria-label="Suggested topics">
          <span className="text-[var(--muted)]">Topics with gaps today:</span>
          {SUGGESTED_NICHES.map((n) => (
            <button
              key={n}
              type="button"
              aria-pressed={niche === n}
              className={`mono rounded-md border px-2 py-1 ${niche === n ? "border-[var(--accent)] bg-[var(--panel-2)]" : "border-[var(--border)]"}`}
              onClick={() => setNiche(n)}
            >
              {n}
            </button>
          ))}
        </div>
        <Field label="How many ideas (1 to 10)" error={countError}>
          {({ id, describedBy, invalid }) => (
            <Input
              id={id}
              inputMode="numeric"
              aria-describedby={describedBy}
              aria-invalid={invalid}
              value={count}
              onChange={(e) => {
                setCount(e.target.value);
                setCountError(undefined);
              }}
              className="w-24"
            />
          )}
        </Field>
        {start.isError && <Alert>{errorMessage(start.error)}</Alert>}
        <Button type="submit" disabled={start.isPending}>
          {start.isPending ? "Starting…" : "Discover"}
        </Button>
      </form>
    </section>
  );
}

function RunView({ runId, onNew, onRetry, retrying, retryError }: { runId: string; onNew: () => void; onRetry: () => void; retrying: boolean; retryError?: string }) {
  const { state, status } = useRun(runId);
  const didNotFinish = state.phase === "failed" || state.phase === "stopped";
  return (
    <section className="max-w-5xl space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight">Discovering ideas</h1>
      <RunPanel state={state} status={status} />
      {didNotFinish && (
        <div className="space-y-2">
          {retryError && <Alert>{retryError}</Alert>}
          <Button onClick={onRetry} disabled={retrying}>
            {retrying ? "Starting…" : "Retry"}
          </Button>
        </div>
      )}
      {isTerminal(state.phase) ? <FinalResult runId={runId} state={state} /> : <Streaming state={state} />}
      {isTerminal(state.phase) && (
        <Button variant="outline" onClick={onNew}>
          {didNotFinish ? "Start over with another topic" : "Discover again"}
        </Button>
      )}
    </section>
  );
}

function Streaming({ state }: { state: RunState }) {
  return (
    <div className="space-y-3">
      {state.partials.length > 0 && (
        <p role="status" className="text-sm text-[var(--muted)]">
          {state.partials.length} idea{state.partials.length === 1 ? "" : "s"} finished so far. The ranked list appears when the run ends.
        </p>
      )}
      <DroppedList items={state.dropped.map((d) => ({ title: d.title, round: d.round ?? null, defeated_by_evidence_ids: [] }))} />
    </div>
  );
}

function FinalResult({ runId, state }: { runId: string; state: RunState }) {
  // the result is stored a moment after the "completed" event: look again a few times before giving up
  const [tries, setTries] = useState(0);
  const query = useQuery({
    queryKey: ["run-result", runId],
    queryFn: () => {
      setTries((n) => n + 1);
      return getRunResult(runId);
    },
    refetchInterval: (q) => (q.state.data == null && state.phase === "done" && tries < 8 ? 1500 : false),
  });
  if (query.isPending) return <Skeleton lines={4} label="Loading your ideas" />;
  const streamedDropped = state.dropped.map((d) => ({ title: d.title, round: d.round ?? null, defeated_by_evidence_ids: [] as string[] }));
  if (query.isError) return <Alert>{errorMessage(query.error)}</Alert>;
  if ((query.data === null || query.data === undefined) && state.phase === "done" && tries < 8) return <Skeleton lines={4} label="Loading your ideas" />;
  if (query.data === null || query.data === undefined) {
    return (
      <div className="space-y-3">
        <Alert>{state.phase === "done" ? "No result was produced for this run." : "No ideas were produced."}</Alert>
        <DroppedList items={streamedDropped} />
      </div>
    );
  }
  const result = parseDiscoverResult(query.data);
  if (result === null) return <Alert>The result could not be displayed. Please run the discovery again.</Alert>;
  const raw = query.data as { error?: unknown; stop_reason?: unknown };
  const reason = typeof raw.error === "string" ? raw.error : typeof raw.stop_reason === "string" ? raw.stop_reason : undefined;
  // the run's own stored error says why it stopped (a 429 from the model tier reads as quota, not as "try again")
  const cause = reason !== undefined && state.phase !== "done" ? failureText(reason, state.phase === "stopped" ? "stopped" : "failed") : undefined;
  return <ResultView result={result} stopped={state.phase !== "done"} cause={cause} />;
}

const FILTERS = [
  ["all", "All"],
  ["GO", "GO"],
  ["PIVOT", "PIVOT"],
  ["NO-GO", "NO-GO"],
  ["INSUFFICIENT_EVIDENCE", "Not enough evidence"],
] as const;

/** Ideas with a real verdict come before ideas with none; M3's order is kept inside each group (the UI ranks nothing itself). */
function decidedFirst(ideas: DiscoverIdea[]): DiscoverIdea[] {
  const group = (i: DiscoverIdea) => (i.verdict === "GO" || i.verdict === "PIVOT" || i.verdict === "NO-GO" ? 0 : 1);
  return ideas.map((idea, index) => ({ idea, index })).sort((a, b) => group(a.idea) - group(b.idea) || a.index - b.index).map((x) => x.idea);
}

function ResultView({ result, stopped, cause }: { result: DiscoverResult; stopped: boolean; cause?: string }) {
  const unvalidated = result.ideas.some((i) => i.verdict == null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number][0]>("all");
  const ordered = decidedFirst(result.ideas);
  const shown = filter === "all" ? ordered : ordered.filter((i) => i.verdict === filter);
  return (
    <div className="space-y-4">
      {(result.partial === true || stopped) && result.ideas.length > 0 && (
        <Alert tone="info">The results are partial: the run did not finish everything it planned.</Alert>
      )}
      {unvalidated && <Alert tone="info">Some ideas are not fully validated yet and have no verdict.</Alert>}
      {result.ideas.length === 0 ? (
        <div className="space-y-1">
          {/* niche advice only when the run succeeded: a failed or stopped run says nothing about the niche */}
          <p>{cause ?? (stopped || result.partial === true ? "No ideas were produced." : "No ideas this time. Try one of the suggested niches: our sources have gaps only for developer topics.")}</p>
          {result.notes.length > 0 && (
            <ul aria-label="Why there are no ideas" className="list-disc pl-5 text-sm text-[var(--muted)]">
              {result.notes.map((n, i) => (
                <li key={`${i}-${n}`}>{n}</li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <>
          {result.ideas.length > 1 && (
            <div role="group" aria-label="Filter by verdict" className="flex flex-wrap gap-1">
              {FILTERS.map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={filter === value}
                  onClick={() => setFilter(value)}
                  className={`mono rounded-md border px-2 py-1 text-xs ${filter === value ? "border-[var(--accent)] bg-[var(--panel-2)]" : "border-[var(--border)] text-[var(--muted)]"}`}
                >
                  {label}
                </button>
              ))}
            </div>
          )}
          <ol aria-label="Ranked ideas" className="stagger space-y-3">
            {shown.map((idea) => (
              <IdeaItem key={`${idea.idea_id}-${idea.version}`} idea={idea} />
            ))}
          </ol>
          {shown.length === 0 && <p className="text-sm text-[var(--muted)]">No idea has this verdict. Choose All to see every idea.</p>}
        </>
      )}
      <DroppedList items={result.dropped} />
    </div>
  );
}

function IdeaItem({ idea }: { idea: DiscoverIdea }) {
  const validated = idea.verdict != null;
  return (
    <li className="panel space-y-2 p-4">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-lg font-semibold tracking-tight">{idea.title}</h3>
        {idea.niche && <span className="mono text-xs text-[var(--muted)]">{idea.niche}</span>}
        {idea.gap_evidence_ids.length > 0 && (
          <span className="mono rounded-md border border-[var(--border)] px-2 text-xs text-[var(--muted)]" title="Evidence items for the gap this idea is built on">
            {idea.gap_evidence_ids.length === 1 ? "1 source for the gap" : `${idea.gap_evidence_ids.length} sources for the gap`}
          </span>
        )}
      </div>
      {idea.summary && <p>{idea.summary}</p>}
      {validated ? (
        <p className="flex flex-wrap items-center gap-3 text-sm">
          <span className={`mono rounded-md border-2 px-2 py-0.5 font-bold ${TONE[idea.verdict ?? ""] ?? ""}`}>{idea.verdict === "INSUFFICIENT_EVIDENCE" ? "NOT ENOUGH EVIDENCE" : idea.verdict}</span>
          {idea.stability && idea.verdict !== "INSUFFICIENT_EVIDENCE" && <span className="mono rounded-md border border-[var(--border)] px-2 py-0.5 text-xs">{idea.stability}</span>}
          {/* a score next to "not enough evidence" reads like a result: the card hides it, so does the list */}
          {idea.score != null && idea.verdict !== "INSUFFICIENT_EVIDENCE" && (
            <span>
              Score <strong className="mono">{String(idea.score)}</strong> / 100
            </span>
          )}
          {idea.confidence != null && (
            <span>
              Confidence <strong className="mono">{fmtConfidence(idea.confidence)}</strong>
            </span>
          )}
        </p>
      ) : (
        <p className="text-sm text-[var(--muted)]">
          Not validated yet: no verdict.
          {idea.needs_input.length > 0 ? ` Needs: ${idea.needs_input.map((n) => n.replace(/_/g, " ")).join(", ")}.` : ""}
        </p>
      )}
      {idea.reason && <p className="text-sm text-[var(--muted)]">{idea.reason}</p>}
      <div className="flex flex-wrap gap-4">
      <Link
        to="/validate"
        search={{ title: idea.title, ...(idea.summary ? { idea: idea.summary } : {}) }}
        className="text-sm underline"
        aria-label={`Validate this idea: ${idea.title}`}
      >
        Validate this idea
      </Link>
      {SAVED_IDEA_ID.test(idea.idea_id) && (
        <Link to="/ideas/$ideaId" params={{ ideaId: idea.idea_id }} search={{ v: idea.version }} className="text-sm underline" aria-label={`Open card: ${idea.title}`}>
          Open card
        </Link>
      )}
      </div>
    </li>
  );
}

// A Discover idea is only a proposal (an idea_ref): it has a card page only if it was saved as an idea (a UUID).
// Linking an unsaved one made the gateway answer "request failed validation" (found in the live UI).
const SAVED_IDEA_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function DroppedList({ items }: { items: { title: string; round?: number | null; reason?: string | null; defeated_by_evidence_ids: string[] }[] }) {
  if (items.length === 0) return null;
  return (
    <details className="panel p-4" open>
      <summary className="cursor-pointer font-medium">Dropped by the skeptic ({items.length})</summary>
      <ul aria-label="Dropped ideas" className="mt-2 space-y-2 text-sm">
        {items.map((d, i) => (
          <li key={`${i}-${d.title}`}>
            <span className="font-medium">{d.title}</span>
            {d.round != null && <span className="text-[var(--muted)]"> (round {d.round})</span>}
            {d.reason && <span> — {DROP_REASON[d.reason] ?? d.reason.replace(/_/g, " ")}</span>}
            {d.defeated_by_evidence_ids.length > 0 && (
              <span className="text-[var(--muted)]"> · {d.defeated_by_evidence_ids.length} evidence item{d.defeated_by_evidence_ids.length === 1 ? "" : "s"}</span>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}
