import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { ApprovalDialog, QuestionCard } from "@/components/Prompts";
import { RunPanel } from "@/components/RunPanel";
import { Button } from "@/components/ui/button";
import { Alert, Field, Input } from "@/components/ui/form";
import { VerdictCard } from "@/components/VerdictCard";
import { DROP_REASON, parseDiscoverResult, shownVerdict, type DiscoverItem } from "@/lib/discover";
import { getIdeaCard, getRunResult, startDiscover } from "@/lib/endpoints";
import { errorMessage } from "@/lib/errors";
import { isTerminal } from "@/lib/runState";
import { useRun } from "@/lib/useRun";

const BADGE: Record<string, string> = {
  GO: "border-green-600 text-green-700 dark:text-green-300",
  PIVOT: "border-amber-500 text-amber-700 dark:text-amber-300",
  "NO-GO": "border-red-600 text-red-700 dark:text-red-300",
  INSUFFICIENT_EVIDENCE: "border-[var(--border)] text-[var(--muted)]",
};

export function DiscoverPage() {
  const [niche, setNiche] = useState("");
  const [count, setCount] = useState("5");
  const [deep, setDeep] = useState(false);
  const [errors, setErrors] = useState<{ niche?: string; count?: string }>({});
  const key = useRef<string>(crypto.randomUUID());
  const start = useMutation({
    mutationFn: () => startDiscover({ niche: niche.trim() === "" ? null : niche.trim(), count: Number(count), deep_search: deep }, key.current),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const next: typeof errors = {};
    if (niche.trim().length > 80) next.niche = "At most 80 characters";
    if (/[\r\n]/.test(niche)) next.niche = "Use a single line";
    if (!/^\d+$/.test(count.trim()) || Number(count) < 1 || Number(count) > 10) next.count = "Choose a whole number from 1 to 10";
    setErrors(next);
    if (Object.keys(next).length === 0) start.mutate();
  }

  if (start.data) return <DiscoverRun runId={start.data.run_id} wanted={Number(count)} />;

  return (
    <section className="max-w-xl space-y-4">
      <h1 className="text-2xl font-semibold">Discover ideas</h1>
      <p className="text-sm text-[var(--muted)]">
        We look for real gaps in what people complain about, propose ideas that fit your profile, and let a skeptic try to knock them down
        before they are validated.
      </p>
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Niche (optional)" hint="For example devtools or education. Leave empty to let us choose." error={errors.niche}>
          {({ id, describedBy, invalid }) => (
            <Input id={id} aria-describedby={describedBy} aria-invalid={invalid} value={niche} maxLength={200} onChange={(e) => setNiche(e.target.value)} />
          )}
        </Field>
        <Field label="How many ideas" hint="1 to 10." error={errors.count}>
          {({ id, describedBy, invalid }) => (
            <Input id={id} inputMode="numeric" aria-describedby={describedBy} aria-invalid={invalid} value={count} onChange={(e) => setCount(e.target.value)} />
          )}
        </Field>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={deep} onChange={(e) => setDeep(e.target.checked)} className="mt-1" />
          <span>
            Search deeper for evidence
            <span className="block text-xs text-[var(--muted)]">Fetches more pages and costs more. You will be asked to approve before anything extra is spent.</span>
          </span>
        </label>
        {start.isError && <Alert>{errorMessage(start.error)}</Alert>}
        <Button type="submit" disabled={start.isPending}>
          {start.isPending ? "Starting…" : "Discover"}
        </Button>
      </form>
    </section>
  );
}

function DiscoverRun({ runId, wanted }: { runId: string; wanted: number }) {
  const { state, status } = useRun(runId);
  const done = isTerminal(state.phase);
  const result = useQuery({ queryKey: ["discover-result", runId], queryFn: () => getRunResult(runId), enabled: done });
  return (
    <section className="max-w-3xl space-y-4">
      <h1 className="text-2xl font-semibold">Discovering ideas</h1>
      <RunPanel state={state} status={status} />
      {!done && state.partials.length > 0 && (
        <p role="status" className="text-sm">
          {state.partials.length} of {wanted} ideas validated so far…
        </p>
      )}
      {!done && state.dropped.length > 0 && <p className="text-sm text-[var(--muted)]">{state.dropped.length} idea(s) dropped by the skeptic so far.</p>}
      {state.phase === "waiting_answer" && state.question && <QuestionCard key={state.question.questionId} runId={runId} question={state.question} />}
      {state.phase === "waiting_approval" && state.approval && <ApprovalDialog key={state.approval.approvalId} runId={runId} approval={state.approval} />}
      {done && result.isPending && <p role="status">Loading your results…</p>}
      {done && result.isError && <Alert>{errorMessage(result.error)}</Alert>}
      {done && result.isSuccess && <Results raw={result.data} reason={state.reason} />}
    </section>
  );
}

function Results({ raw, reason }: { raw: unknown; reason?: string }) {
  const card = parseDiscoverResult(raw);
  if (!card) return <Alert>The results could not be displayed. Please run Discover again.</Alert>;
  return (
    <div className="space-y-4">
      {(card.partial || reason) && (
        <p role="alert">
          The run stopped early{card.stop_reason ? `: ${card.stop_reason}` : reason ? `: ${reason}` : ""}. Ideas below may not be fully validated.
        </p>
      )}
      {card.ideas.length === 0 ? (
        <p role="status">No ideas survived this time. Try a different niche or let us choose one.</p>
      ) : (
        <ol aria-label="Ideas" className="space-y-3">
          {card.ideas.map((item) => (
            <IdeaCard key={`${item.idea_id}-${item.version}`} item={item} />
          ))}
        </ol>
      )}
      {card.dropped.length > 0 && (
        <details className="rounded-lg border border-[var(--border)] p-3">
          <summary className="cursor-pointer font-medium">Dropped by the skeptic ({card.dropped.length})</summary>
          <ul className="mt-2 space-y-2 text-sm">
            {card.dropped.map((d, i) => (
              <li key={`${i}-${d.idea_id ?? d.title}`}>
                <strong>{d.title}</strong>
                <span className="text-[var(--muted)]">
                  {d.round != null ? ` · round ${d.round}` : ""}
                  {d.reason ? ` · ${DROP_REASON[d.reason] ?? d.reason}` : ""}
                </span>
                {d.defeated_by_evidence_ids.length > 0 && (
                  <span className="block text-xs">Evidence: {d.defeated_by_evidence_ids.map((e, j) => <code key={`${j}-${e}`} className="mr-1">{e}</code>)}</span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      {card.notes.length > 0 && (
        <ul aria-label="Notes" className="list-disc pl-5 text-xs text-[var(--muted)]">
          {card.notes.map((n, i) => (
            <li key={`${i}-${n}`}>{n}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function IdeaCard({ item }: { item: DiscoverItem }) {
  const [open, setOpen] = useState(false);
  const verdict = shownVerdict(item);
  const insufficient = verdict === "INSUFFICIENT_EVIDENCE";
  const details = useQuery({ queryKey: ["idea-card", item.idea_id, item.version], queryFn: () => getIdeaCard(item.idea_id, item.version), enabled: open });
  return (
    <li className="space-y-2 rounded-lg border border-[var(--border)] p-4" aria-label={item.title}>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">{item.title}</h2>
        {verdict ? (
          <span className={`rounded border-2 px-2 py-0.5 text-sm font-bold ${BADGE[verdict] ?? ""}`}>{insufficient ? "NOT ENOUGH EVIDENCE" : verdict}</span>
        ) : (
          <span className="rounded border border-[var(--border)] px-2 py-0.5 text-sm text-[var(--muted)]">
            {item.needs_input.length > 0 ? "Needs your input" : "No verdict yet"}
          </span>
        )}
        {verdict && !insufficient && item.stability && <span className="text-xs">{item.stability}</span>}
        {verdict && !insufficient && item.score != null && <span className="text-sm">Score {String(item.score)} / 100</span>}
        {verdict && item.confidence != null && <span className="text-xs text-[var(--muted)]">confidence {String(item.confidence)}</span>}
      </div>
      {item.niche && <p className="text-xs text-[var(--muted)]">{item.niche}</p>}
      {item.summary && <p className="text-sm">{item.summary}</p>}
      {item.reason && <p className="text-sm text-[var(--muted)]">{item.reason}</p>}
      {item.needs_input.length > 0 && <p className="text-sm">Needs: {item.needs_input.map((n) => n.replace(/_/g, " ")).join(", ")}</p>}
      {item.note && <p className="text-xs text-[var(--muted)]">{item.note}</p>}
      {item.gap_evidence_ids.length > 0 && (
        <p className="text-xs">
          Gap evidence: {item.gap_evidence_ids.map((e, i) => <code key={`${i}-${e}`} className="mr-1">{e}</code>)}
        </p>
      )}
      <Button variant="outline" className="px-2 py-0.5 text-xs" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {open ? "Hide details" : "Show details"}
      </Button>
      {open && details.isPending && <p role="status">Loading…</p>}
      {open && details.isError && <Alert>{errorMessage(details.error)}</Alert>}
      {open && details.isSuccess && (details.data === null ? <p>This idea has no stored result yet.</p> : <VerdictCard raw={details.data} />)}
    </li>
  );
}
