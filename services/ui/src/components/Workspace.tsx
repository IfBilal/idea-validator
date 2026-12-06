import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowRight, BarChart3, Clock, Compass, Gauge, ListChecks } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { VerdictBadge } from "@/components/VerdictBadge";
import { ApiError } from "@/lib/api";
import { getProfile } from "@/lib/endpoints";
import { listIdeas } from "@/lib/history";
import { ICON_STROKE } from "@/lib/utils";

const GOAL: Record<string, string> = { startup: "Startup", portfolio: "Portfolio piece", course_project: "Course project" };
const COMPUTE: Record<string, string> = { laptop: "Laptop only", free_gpu: "Free GPU", paid: "Paid compute" };
const MIX: Array<[string, string, string]> = [
  ["GO", "GO", "var(--go)"],
  ["PIVOT", "PIVOT", "var(--pivot)"],
  ["NO-GO", "NO-GO", "var(--nogo)"],
  ["INSUFFICIENT_EVIDENCE", "Not enough evidence", "var(--insufficient)"],
];
// bolder stroke beside semibold headings: a thin icon next to bold text looks sloppy
const ICON_BOLD = 2;

/** The signed-in overview as a bento grid: what you can spend, what you have checked, the next action. Real data only. */
export function Workspace() {
  const profile = useQuery({ queryKey: ["profile"], queryFn: getProfile, retry: false });
  const ideas = useQuery({ queryKey: ["workspace-ideas"], queryFn: () => listIdeas(null, 20) });
  const noProfile = profile.isError && profile.error instanceof ApiError && profile.error.status === 404;
  const p = profile.data;
  const hours = p ? p.hours_per_week * p.weeks_available * p.team_size : null;
  const items = ideas.data?.items ?? [];
  const counts = new Map<string, number>();
  for (const i of items) if (i.latest_verdict) counts.set(i.latest_verdict, (counts.get(i.latest_verdict) ?? 0) + 1);
  const decided = [...counts.values()].reduce((a, b) => a + b, 0);

  return (
    <div className="bento stagger">
      <section className="tile span-7 space-y-4">
        <div className="space-y-1">
          <p className="tile-label">Workspace</p>
          <h1 className="text-2xl font-semibold tracking-tight">Check an idea before you build it</h1>
          <p className="max-w-prose text-sm text-[var(--muted)]">
            Describe a project. The system searches public evidence, scores six dimensions with quotes, and a fixed program gives the verdict. What it cannot score, it says so.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <Button asChild className="min-h-11 px-5">
            <Link to="/validate">
              Validate an idea <ArrowRight size={16} strokeWidth={ICON_STROKE} aria-hidden />
            </Link>
          </Button>
          <Link to="/discover" className="press inline-flex min-h-11 items-center gap-1.5 text-sm text-[var(--muted)] underline">
            <Compass size={14} strokeWidth={ICON_STROKE} aria-hidden /> or find ideas from gaps in the data
          </Link>
        </div>
        {noProfile && (
          <p role="note" className="tile-quiet rounded-md border border-[var(--border)] p-3 text-sm">
            You have not saved a profile yet. Your hours and skills decide whether an idea fits you.{" "}
            <Link to="/profile" className="underline">
              Save your profile first
            </Link>
            .
          </p>
        )}
      </section>

      <section className="tile span-5 space-y-3" aria-label="Your budget">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <Gauge size={16} strokeWidth={ICON_BOLD} aria-hidden /> Your build budget
        </h2>
        {profile.isPending && <Skeleton lines={3} label="Loading your profile" />}
        {p && hours !== null && (
          <>
            <p className="mono text-4xl leading-none">
              {hours} <span className="text-base text-[var(--muted)]">hours</span>
            </p>
            <p className="mono text-xs text-[var(--muted)]">
              {p.hours_per_week} h/week x {p.weeks_available} weeks x {p.team_size} {p.team_size === 1 ? "person" : "people"}
            </p>
            <dl className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <dt className="tile-label">Goal</dt>
                <dd>{GOAL[p.goal] ?? p.goal}</dd>
              </div>
              <div>
                <dt className="tile-label">Compute</dt>
                <dd>{COMPUTE[p.compute] ?? p.compute}</dd>
              </div>
            </dl>
            <p className="text-xs text-[var(--muted)]">An idea the checker estimates above this fails the hours check before any scoring.</p>
            <Link to="/profile" className="press inline-flex min-h-8 items-center text-xs underline">
              Edit profile
            </Link>
          </>
        )}
        {noProfile && <p className="text-sm text-[var(--muted)]">No profile yet, so no budget to check ideas against.</p>}
      </section>

      <section className="tile span-4 space-y-3" aria-label="Your verdicts">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <BarChart3 size={16} strokeWidth={ICON_BOLD} aria-hidden /> Your verdicts
        </h2>
        {ideas.isPending && <Skeleton lines={4} label="Loading your verdicts" />}
        {ideas.isSuccess && decided === 0 && <p className="text-sm text-[var(--muted)]">No verdicts yet. Each idea you validate is counted here.</p>}
        {decided > 0 && (
          <ul className="space-y-2">
            {MIX.map(([key, label, color]) => {
              const n = counts.get(key) ?? 0;
              return (
                <li key={key} className="space-y-1">
                  <div className="flex items-baseline justify-between text-xs">
                    <span>{label}</span>
                    <span className="mono">{n}</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-md bg-[var(--panel-2)]" aria-hidden>
                    <div className="bar-fill h-full" style={{ width: `${(n / decided) * 100}%`, background: color }} />
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section className="tile span-8" aria-label="Recent ideas">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-semibold">
            <ListChecks size={16} strokeWidth={ICON_BOLD} aria-hidden /> Recent ideas
          </h2>
          <Link to="/ideas" className="press inline-flex min-h-8 items-center text-xs underline">
            All ideas
          </Link>
        </div>
        {ideas.isPending && <Skeleton lines={3} label="Loading your ideas" />}
        {ideas.isSuccess && items.length === 0 && (
          <p className="text-sm text-[var(--muted)]">Nothing checked yet. Your first validation will appear here with its verdict.</p>
        )}
        {items.length > 0 && (
          <ul className="divide-y divide-[var(--border)]">
            {items.slice(0, 5).map((i) => (
              <li key={i.idea_id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
                <Link to="/ideas/$ideaId" params={{ ideaId: i.idea_id }} search={{ v: i.latest_version }} className="min-h-8 min-w-0 flex-1 truncate py-1 text-sm font-medium hover:underline">
                  {i.title}
                </Link>
                <span className="flex items-center gap-3">
                  <span className="mono hidden items-center gap-1 text-xs text-[var(--muted)] sm:flex">
                    <Clock size={12} strokeWidth={ICON_STROKE} aria-hidden /> v{i.latest_version} {i.updated_at.slice(0, 10)}
                  </span>
                  <VerdictBadge verdict={i.latest_verdict} small />
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
