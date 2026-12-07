import { Skeleton } from "@/components/ui/skeleton";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApprovalDialog, QuestionCard } from "@/components/Prompts";
import { RunPanel } from "@/components/RunPanel";
import { ResultActions } from "@/components/ResultActions";
import { VerdictCard } from "@/components/VerdictCard";
import { Button } from "@/components/ui/button";
import { Alert, Field, Input } from "@/components/ui/form";
import { focusFirstInvalid, readDraft, writeDraft } from "@/lib/focus";
import { ApiError } from "@/lib/api";
import { getProfile, getRunResult, getRunState, startValidate, TERMINAL_RUN_STATES } from "@/lib/endpoints";
import { errorMessage } from "@/lib/errors";
import { isTerminal } from "@/lib/runState";
import { useRun } from "@/lib/useRun";
import { clearActiveRun, saveActiveRun, useActiveRun } from "@/lib/activeRun";

const MAX_IDEA = 4000;
// the evidence base is mostly developer tools, so the examples are too: they are ideas it can actually say something about
const EXAMPLES = [
  {
    title: "Highlight to flashcards",
    idea: "A browser extension that turns the text a student highlights on a web page into spaced-repetition flashcards, because students lose their highlights and never review them.",
  },
  {
    title: "Android test flake finder",
    idea: "A Gradle plugin that reruns failing Android instrumented tests and reports which ones are flaky, so teams stop ignoring red builds.",
  },
];
const DRAFT_KEY = "iv.draft.idea"; // the idea text only; a Discover prefill wins over a stored draft

export function ValidatePage({
  prefill,
}: { prefill?: { title?: string; idea?: string } } = {}) {
  const [title, setTitle] = useState(prefill?.title ?? "");
  const [idea, setIdea] = useState(() => prefill?.idea ?? readDraft(DRAFT_KEY));
  const [errors, setErrors] = useState<{ title?: string; idea?: string }>({});
  const key = useRef<string>(crypto.randomUUID()); // one key per submitted form: a retry starts one run
  // a validation needs the student's profile; without one the run fails in its first step (seen live on 2026-12-06)
  const profile = useQuery({
    queryKey: ["profile"],
    queryFn: getProfile,
    retry: false,
  });
  const noProfile =
    profile.isError &&
    profile.error instanceof ApiError &&
    profile.error.status === 404;
  const start = useMutation({
    mutationFn: () =>
      startValidate(
        { title: title.trim(), idea_text: idea.trim(), idea_id: null },
        key.current,
      ),
    onSuccess: (r) => {
      key.current = crypto.randomUUID(); // the next submitted form is a new request
      saveActiveRun("validate", { runId: r.run_id, ideaId: r.idea_id, version: r.version });
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const next: typeof errors = {};
    if (title.trim() === "") next.title = "Give your idea a short title";
    else if (title.trim().length > 200) next.title = "At most 200 characters";
    if (idea.trim().length < 10)
      next.idea = "Describe the idea in at least a sentence";
    else if (idea.trim().length > MAX_IDEA)
      next.idea = `At most ${MAX_IDEA} characters`;
    setErrors(next);
    if (Object.keys(next).length === 0) start.mutate();
    else focusFirstInvalid();
  }

  const active = useActiveRun("validate"); // the run stays put when the user visits another page and comes back
  // "Validate this idea" from Discover brings a prefill: a finished run from earlier must not hide the form it asked for
  const hasPrefill = !!(prefill?.title || prefill?.idea);
  const earlier = useQuery({
    queryKey: ["run-state", active?.runId],
    queryFn: () => getRunState(active!.runId),
    enabled: hasPrefill && !!active,
    retry: false,
  });
  useEffect(() => {
    if (hasPrefill && active && earlier.data && TERMINAL_RUN_STATES.has(earlier.data)) clearActiveRun("validate");
  }, [hasPrefill, active, earlier.data]);
  if (hasPrefill && active && earlier.isPending) return null; // wait for the state: no flash of the old result
  if (active) {
    writeDraft(DRAFT_KEY, ""); // submitted: the draft is spent
    return (
      <RunView
        key={active.runId}
        runId={active.runId}
        ideaId={active.ideaId ?? ""}
        version={active.version ?? 1}
        onNew={() => {
          clearActiveRun("validate");
          start.reset();
        }}
      />
    );
  }

  return (
    <section className="panel max-w-2xl space-y-4 p-6">
      <h1 className="text-2xl font-semibold tracking-tight">
        Validate an idea
      </h1>
      {noProfile && (
        <Alert tone="info">
          You have not saved a profile yet. Your skills and hours decide whether
          an idea fits you, so{" "}
          <Link to="/profile" className="underline">
            save your profile first
          </Link>
          , then come back.
        </Alert>
      )}
      {profile.data && (
        <p className="panel-2 p-3 text-sm" aria-label="Your build budget">
          Your budget is{" "}
          <strong className="mono">
            {profile.data.hours_per_week *
              profile.data.weeks_available *
              profile.data.team_size}{" "}
            h
          </strong>{" "}
          <span className="mono text-xs text-[var(--muted)]">
            ({profile.data.hours_per_week} h/week x{" "}
            {profile.data.weeks_available} weeks x {profile.data.team_size})
          </span>
          . An idea estimated above that fails the hours check before any
          scoring.{" "}
          <Link to="/profile" className="underline">
            Edit profile
          </Link>
        </p>
      )}
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Title" error={errors.title}>
          {({ id, describedBy, invalid }) => (
            <Input
              id={id}
              aria-describedby={describedBy}
              aria-invalid={invalid}
              value={title}
              maxLength={200}
              onChange={(e) => setTitle(e.target.value)}
            />
          )}
        </Field>
        <Field
          label="Your idea"
          hint={`${idea.length} / ${MAX_IDEA}`}
          error={errors.idea}
        >
          {({ id, describedBy, invalid }) => (
            <textarea
              id={id}
              rows={6}
              aria-describedby={describedBy}
              aria-invalid={invalid}
              value={idea}
              onChange={(e) => {
                setIdea(e.target.value);
                writeDraft(DRAFT_KEY, e.target.value);
              }}
              className="w-full rounded-md border border-[var(--border-input)] bg-[var(--panel)] px-3 py-2 text-sm aria-[invalid=true]:border-[var(--nogo)]"
            />
          )}
        </Field>
        <div
          className="flex flex-wrap items-center gap-2 text-xs"
          aria-label="Examples"
        >
          <span className="text-[var(--muted)]">Try an example:</span>
          {EXAMPLES.map((ex) => (
            <button
              key={ex.title}
              type="button"
              className="mono rounded-md border border-[var(--border)] px-2 py-1 hover:bg-[var(--panel-2)]"
              onClick={() => {
                setTitle(ex.title);
                setIdea(ex.idea);
                writeDraft(DRAFT_KEY, ex.idea);
              }}
            >
              {ex.title}
            </button>
          ))}
        </div>
        <p className="text-xs text-[var(--muted)]">
          A validation takes a few minutes with the hosted free tier and up to
          about 15 when the fine-tuned model scores on this machine's CPU.
        </p>
        {start.isError && <Alert>{errorMessage(start.error)}</Alert>}
        <Button type="submit" disabled={start.isPending || noProfile}>
          {start.isPending ? "Starting…" : "Validate"}
        </Button>
      </form>
    </section>
  );
}

function RunView({
  runId,
  ideaId,
  version,
  onNew,
}: {
  runId: string;
  ideaId: string;
  version: number;
  onNew: () => void;
}) {
  const { state, status } = useRun(runId);
  return (
    <section className="max-w-5xl space-y-4">
      <h1 className="text-2xl font-semibold">Validating your idea</h1>
      <div className="max-w-2xl space-y-4">
        <RunPanel state={state} status={status} collapseWhenDone />
        {state.phase === "waiting_answer" && state.question && (
          <QuestionCard
            key={state.question.questionId}
            runId={runId}
            question={state.question}
          />
        )}
        {state.phase === "waiting_approval" && state.approval && (
          <ApprovalDialog
            key={state.approval.approvalId}
            runId={runId}
            approval={state.approval}
          />
        )}
      </div>
      {isTerminal(state.phase) && (
        <FinalResult
          runId={runId}
          ideaId={ideaId}
          version={version}
          streamed={state.verdictCard}
          reason={state.reason}
        />
      )}
      {isTerminal(state.phase) && (
        <Link
          to="/runs/$runId/trace"
          params={{ runId }}
          className="text-sm underline"
        >
          View trace
        </Link>
      )}
      {isTerminal(state.phase) && (
        <div>
          <Button variant="outline" onClick={onNew}>
            Validate another idea
          </Button>
        </div>
      )}
    </section>
  );
}

/**
 * The verdict event carries a settled card; a partial card (no verdict) only arrives in the run result.
 * Failed and stopped runs show it too. If the stored result is unavailable, a failed or stopped run
 * shows a no-verdict card built from the stop reason (never a verdict).
 */
function FinalResult({
  runId,
  ideaId,
  version,
  streamed,
  reason,
}: {
  runId: string;
  ideaId: string;
  version: number;
  streamed: unknown;
  reason?: string;
}) {
  const result = useQuery({
    queryKey: ["run-result", runId],
    queryFn: () => getRunResult(runId),
    enabled: streamed === undefined,
  });
  if (streamed !== undefined)
    return <ResultActions ideaId={ideaId} version={version} raw={streamed} />;
  if (result.isPending)
    return <Skeleton lines={5} label="Loading your result" />;
  const unavailable =
    result.isError || result.data === null || result.data === undefined;
  if (unavailable && reason !== undefined) {
    return (
      <VerdictCard
        raw={{
          verdict: null,
          partial: true,
          needs_input: [],
          stop_reason: reason,
        }}
      />
    );
  }
  if (result.isError) return <Alert>{errorMessage(result.error)}</Alert>;
  if (unavailable) return <Alert>No result was produced for this run.</Alert>;
  return <ResultActions ideaId={ideaId} version={version} raw={result.data} />;
}
