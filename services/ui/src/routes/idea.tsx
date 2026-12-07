import { Skeleton } from "@/components/ui/skeleton";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Alert } from "@/components/ui/form";
import { ResultActions } from "@/components/ResultActions";
import { getIdeaVersion } from "@/lib/endpoints";
import { errorMessage } from "@/lib/errors";

/**
 * The gateway returns a stored version as `{idea_id, version, title, text, verdict, ..., card}`; `card` is the
 * verdict card (null until validated). A bare card (no `card` key) is accepted too.
 */
export function cardOf(raw: unknown): unknown {
  if (
    typeof raw === "object" &&
    raw !== null &&
    !Array.isArray(raw) &&
    "card" in raw
  ) {
    return (raw as { card: unknown }).card;
  }
  return raw;
}

export function IdeaPage({
  ideaId,
  version,
}: {
  ideaId: string;
  version: number;
}) {
  const query = useQuery({
    queryKey: ["idea-version", ideaId, version],
    queryFn: () => getIdeaVersion(ideaId, version),
  });
  const card = query.data === undefined ? undefined : cardOf(query.data);
  const runId = (card as { run_id?: unknown } | null | undefined)?.run_id;
  return (
    <section className="max-w-5xl space-y-4">
      <h1 className="text-2xl font-semibold">
        Idea card{" "}
        <span className="text-base font-normal text-[var(--muted)]">
          v{version}
        </span>
      </h1>
      {query.isPending && <Skeleton lines={5} label="Loading the card" />}
      {query.isError && (
        <Alert>{errorMessage(query.error, { lookup: true })}</Alert>
      )}
      {query.isSuccess &&
        (card === null || card === undefined ? (
          <Alert tone="info">
            No verdict card is stored for this version yet.
          </Alert>
        ) : (
          <ResultActions
            key={`${ideaId}-${version}`}
            ideaId={ideaId}
            version={version}
            raw={card}
          />
        ))}
      <div className="flex flex-wrap gap-4 text-sm">
        {typeof runId === "string" && runId !== "" && (
          <Link to="/runs/$runId/trace" params={{ runId }} className="underline">
            View trace: how this was decided
          </Link>
        )}
        <Link to="/history" className="underline">
          Back to history
        </Link>
      </div>
    </section>
  );
}
