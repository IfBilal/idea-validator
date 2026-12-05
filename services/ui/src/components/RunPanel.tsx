import { agentLabel, failureText, toolLabel } from "@/lib/runLabels";
import type { RunPhase, RunState, Spend } from "@/lib/runState";
import type { StreamStatus } from "@/lib/sse";

/** Consecutive steps of the same agent are one line with a count ("Coordinating the run x16"). */
function stepGroups(steps: RunState["steps"]): Array<{ key: string; agent: string; status: string; count: number }> {
  const out: Array<{ key: string; agent: string; status: string; count: number }> = [];
  for (const s of steps) {
    const last = out[out.length - 1];
    if (last && last.agent === s.agent) {
      last.count += 1;
      last.status = s.status === "done" && last.status === "done" ? "done" : "running";
    } else {
      out.push({ key: s.stepId, agent: s.agent, status: s.status, count: 1 });
    }
  }
  return out;
}

const PHASE_LABEL: Record<RunPhase, string> = {
  starting: "Starting",
  running: "Running",
  waiting_answer: "Waiting for your answer",
  waiting_approval: "Waiting for your approval",
  done: "Done",
  failed: "Failed",
  stopped: "Stopped (budget reached)",
};

const money = (n: number | undefined) => (n === undefined ? "—" : `$${n.toFixed(3)}`);

function SpendMeter({ spent, budget }: { spent?: Partial<Spend>; budget?: Partial<Spend> }) {
  const used = spent?.cost_usd;
  const cap = budget?.cost_usd;
  // no cap known: show the spend alone, no dash and no bar that would mean nothing
  if (!cap) return used === undefined ? null : <p aria-label="Spend" className="text-sm">{money(used)} spent</p>;
  const ratio = used !== undefined ? used / cap : 0;
  const warn = ratio >= 0.8;
  return (
    <div aria-label="Spend" className="space-y-1">
      <p className="text-sm">
        <span className={warn ? "font-semibold text-amber-700 dark:text-amber-400" : ""}>
          {money(used)} / {money(cap)}
        </span>
        <span className="text-[var(--muted)]">
          {" "}
          · {spent?.tokens ?? 0} tokens · {spent?.pages ?? 0} pages
        </span>
      </p>
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(100, Math.round(ratio * 100))}
        aria-label="Budget used"
        className="h-2 overflow-hidden rounded bg-[var(--border-input)]"
      >
        <div
          className={warn ? "h-full bg-amber-500" : "h-full bg-[var(--accent)]"}
          style={{ width: `${Math.min(100, ratio * 100)}%` }}
        />
      </div>
    </div>
  );
}

/** `collapseWhenDone`: once the run is done the steps fold into a one-line summary that opens on demand. */
export function RunPanel({ state, status, collapseWhenDone = false }: { state: RunState; status: StreamStatus; collapseWhenDone?: boolean }) {
  const reconnecting = status === "reconnecting";
  if (collapseWhenDone && state.phase === "done") {
    const minutes = state.startedAt && state.endedAt ? Math.max(1, Math.round((Date.parse(state.endedAt) - Date.parse(state.startedAt)) / 60000)) : undefined;
    const steps = state.spent?.steps ?? state.steps.length;
    return (
      <details aria-label="Live run" className="rounded-lg border border-[var(--border)] p-3">
        <summary className="cursor-pointer text-sm font-medium">
          Run finished{minutes !== undefined ? ` in ${minutes} min` : ""}, {steps} step{steps === 1 ? "" : "s"}
        </summary>
        <div className="mt-3">
          <RunPanel state={state} status={status} />
        </div>
      </details>
    );
  }
  return (
    <section aria-label="Live run" className="space-y-4 rounded-lg border border-[var(--border)] p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div role="status" aria-live="polite">
          <h2 className="text-lg font-semibold">{PHASE_LABEL[state.phase]}</h2>
        </div>
        <span className="text-xs text-[var(--muted)]">
          {state.kind ? `${state.kind} run` : ""}
          {reconnecting ? " · reconnecting…" : ""}
        </span>
      </header>
      {state.currentAgent && (
        <p role="status" aria-live="polite">
          Now: <strong>{agentLabel(state.currentAgent)}</strong>
          {state.round ? ` (round ${state.round})` : ""}
        </p>
      )}
      <p className="text-sm text-[var(--muted)]">This usually takes a few minutes.</p>
      <SpendMeter spent={state.spent} budget={state.budget} />
      {state.steps.length > 0 && (
        <ol aria-label="Steps" aria-live="off" className="space-y-1 text-sm">
          {stepGroups(state.steps).map((g) => (
            <li key={g.key} className="flex gap-2">
              <span aria-hidden>{g.status === "done" ? "✔" : "…"}</span>
              <span>
                {agentLabel(g.agent)}
                {g.count > 1 ? ` ×${g.count}` : ""}
                <span className="sr-only">{g.status === "done" ? " finished" : " in progress"}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
      {state.toolCalls.length > 0 && (
        <div>
          <h3 className="text-sm font-medium">Tool calls</h3>
          <ul aria-label="Tool calls" className="max-h-48 space-y-1 overflow-auto text-xs">
            {state.toolCalls.slice(-20).map((c) => (
              <li key={c.seq} className="flex flex-wrap gap-2">
                <span title={c.tool}>{toolLabel(c.tool, c.agent)}</span>
                <span className="text-[var(--muted)]">{c.summary}</span>
                {c.latencyMs !== undefined && <span>{c.latencyMs} ms</span>}
                {c.cacheHit && <span className="rounded border border-[var(--border)] px-1">cache</span>}
                {c.error && <span className="rounded border border-red-500 px-1 text-red-700 dark:text-red-300">error</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {(state.phase === "failed" || state.phase === "stopped") && (
        <p role="alert">{failureText(state.reason, state.phase)}</p>
      )}
    </section>
  );
}
