import { Link } from "@tanstack/react-router";
import { lazy, Suspense } from "react";
import { Button } from "@/components/ui/button";
import { Workspace } from "@/components/Workspace";
import { useIsAuthenticated } from "@/lib/auth";

const Topology = lazy(() => import("@/components/topology/Topology").then((m) => ({ default: m.Topology })));

/** The overview: what the system does in plain words, one primary action, and the pipeline made inspectable. */
export function Home() {
  const authed = useIsAuthenticated();
  return (
    <div className="space-y-8">
      {authed ? <Workspace /> : <Hero />}
      <section className="space-y-3" aria-label="How a verdict is made">
        <h2 className="text-sm font-semibold">How a verdict is made</h2>
        <Suspense fallback={<div className="skeleton h-[320px]" aria-label="Loading pipeline view" role="status" />}>
          <Topology />
        </Suspense>
      </section>
    </div>
  );
}

function Hero() {
  return (
    <section className="max-w-3xl space-y-4">
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Check a project idea against public evidence before you build it.</h1>
      <p className="max-w-prose text-[var(--muted)]">
        Models read cited passages and propose scores. A fixed program, with no model in it, turns the scores into GO, PIVOT, NO-GO or NOT ENOUGH EVIDENCE, and tells you what it could not score and why.
      </p>
      <div className="flex flex-wrap items-center gap-4">
        <Button asChild>
          <Link to="/register">Create an account</Link>
        </Button>
        <Link to="/login" search={{}} className="text-sm text-[var(--muted)] underline">
          Log in
        </Link>
      </div>
    </section>
  );
}
