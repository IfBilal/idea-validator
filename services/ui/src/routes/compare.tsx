import { Skeleton } from "@/components/ui/skeleton";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { ArrowLeftRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { VerdictBadge } from "@/components/VerdictBadge";
import { ICON_STROKE } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Alert, Field, Select } from "@/components/ui/form";
import { errorMessage } from "@/lib/errors";
import { fmtConfidence } from "@/lib/utils";
import { listIdeas, listVersions, loadComparison, parseRef, type Side } from "@/lib/history";
import { DIMENSIONS, DIMENSION_LABEL, GATES, GATE_LABEL } from "@/lib/verdict";
import { verdictText } from "@/routes/history";

type Cell = string | null; // null: the gateway has no value
const GATE_TEXT: Record<string, string> = { pass: "pass", fail: "fail", not_evaluated: "not evaluated" };

function Row({ label, a, b }: { label: string; a: Cell; b: Cell }) {
  const differs = a !== b;
  const show = (v: Cell, none: string) => (v === null ? <span className="text-[var(--muted)]">{none}</span> : v);
  const none = label === "Overall score" ? "No score" : label === "Verdict" ? "No verdict yet" : label.endsWith("gate") ? "Unavailable" : "Not scored";
  return (
    <tr className={differs ? "bg-[var(--border)]/30" : undefined}>
      <th scope="row" className="py-2 pr-4 text-left font-medium">{label}</th>
      <td className="py-2 pr-4">{show(a, none)}</td>
      <td className="py-2 pr-4">{show(b, none)}</td>
      <td className="py-2 font-semibold">{differs ? "differs" : ""}</td>
    </tr>
  );
}

const conf = (v: number | null | undefined): Cell => (v === null || v === undefined ? null : fmtConfidence(v));
const num = (v: number | null | undefined): Cell => (v === null || v === undefined ? null : String(v));

/** One idea at a glance: title, verdict in words, score and confidence exactly as stored. */
function IdeaTile({ side, label }: { side: Side; label: string }) {
  return (
    <div className="tile span-6 space-y-2" aria-label={`${label} idea`}>
      <p className="tile-label">{label}</p>
      <h2 className="text-lg font-semibold tracking-tight">
        {side.title} <span className="mono text-sm font-normal text-[var(--muted)]">v{side.version}</span>
      </h2>
      <div className="flex flex-wrap items-center gap-3">
        <span className="verdict-reveal inline-block">
          <VerdictBadge verdict={side.verdict} />
        </span>
        {side.score !== null && side.verdict !== "INSUFFICIENT_EVIDENCE" && (
          <span className="text-sm">
            Score <strong className="mono">{String(side.score)}</strong> / 100
          </span>
        )}
        {side.confidence !== null && (
          <span className="text-sm">
            Confidence <strong className="mono">{fmtConfidence(side.confidence)}</strong>
          </span>
        )}
      </div>
    </div>
  );
}

/** Six mirrored bars: the left idea grows left, the right idea grows right. A missing score is a dashed track, never a zero. */
function VersusBars({ a, b }: { a: Side; b: Side }) {
  const bar = (v: number | null | undefined, side: "left" | "right") =>
    v === null || v === undefined ? (
      <span className="block h-2 rounded-md border border-dashed border-[var(--border-input)]" aria-hidden />
    ) : (
      <span className={`flex h-2 overflow-hidden rounded-md bg-[var(--panel-2)] ${side === "left" ? "justify-end" : ""}`} aria-hidden>
        <span
          className="bar-fill block h-full bg-[var(--accent)]"
          style={{ width: `${(v / 5) * 100}%`, transformOrigin: side === "left" ? "right center" : "left center" }}
        />
      </span>
    );
  const val = (v: number | null | undefined) => (v === null || v === undefined ? <span className="text-[var(--muted)]">not scored</span> : <strong className="mono">{String(v)}</strong>);
  return (
    <div className="tile span-12" aria-label="Dimension bars">
      <p className="tile-label mb-3">Dimension by dimension (0 to 5)</p>
      <ul className="space-y-3">
        {DIMENSIONS.map((d) => (
          <li key={d} className="grid grid-cols-[1fr_9rem_1fr] items-center gap-3 text-xs">
            <span className="flex items-center justify-end gap-2">
              {val(a.scores[d])}
              <span className="block w-24 sm:w-40">{bar(a.scores[d], "left")}</span>
            </span>
            <span className="text-center font-medium">{DIMENSION_LABEL[d]}</span>
            <span className="flex items-center gap-2">
              <span className="block w-24 sm:w-40">{bar(b.scores[d], "right")}</span>
              {val(b.scores[d])}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CompareTable({ a, b }: { a: Side; b: Side }) {
  const extra = [...new Set([...Object.keys(a.scores), ...Object.keys(b.scores)])].filter((d) => !(DIMENSIONS as readonly string[]).includes(d));
  const dims = [...DIMENSIONS, ...extra.sort()];
  const verdict = (s: Side): Cell => (s.verdict === null ? null : `${verdictText(s.verdict)}${s.stability ? ` (${s.stability})` : ""}`);
  const gate = (s: Side, g: string): Cell => (s.gates === null ? null : (GATE_TEXT[s.gates[g] ?? ""] ?? s.gates[g] ?? null));
  return (
    <table aria-label="Comparison" className="w-full text-sm">
      <thead>
        <tr className="text-left">
          <th scope="col" className="pb-2">Measure</th>
          <th scope="col" className="pb-2">{a.title} (v{a.version})</th>
          <th scope="col" className="pb-2">{b.title} (v{b.version})</th>
          <th scope="col" className="pb-2">Difference</th>
        </tr>
      </thead>
      <tbody>
        <Row label="Verdict" a={verdict(a)} b={verdict(b)} />
        <Row label="Overall score" a={num(a.score)} b={num(b.score)} />
        <Row label="Confidence" a={conf(a.confidence)} b={conf(b.confidence)} />
        {dims.map((d) => (
          <Row key={d} label={(DIMENSION_LABEL as Record<string, string>)[d] ?? d.replace(/_/g, " ")} a={num(a.scores[d])} b={num(b.scores[d])} />
        ))}
        {GATES.map((g) => (
          <Row key={g} label={`${GATE_LABEL[g]} gate`} a={gate(a, g)} b={gate(b, g)} />
        ))}
      </tbody>
    </table>
  );
}

function Result({ a, b }: { a: string; b: string }) {
  const ra = parseRef(a);
  const rb = parseRef(b);
  const query = useQuery({
    queryKey: ["compare", a, b],
    queryFn: () => loadComparison(ra!, rb!),
    enabled: ra !== null && rb !== null,
  });
  if (ra === null || rb === null) return <Alert>This comparison link is not valid. Pick the two ideas again.</Alert>;
  if (query.isPending) return <Skeleton lines={6} label="Loading the comparison" />;
  if (query.isError) return <Alert>{errorMessage(query.error)}</Alert>;
  const [first, second] = query.data;
  return (
    <div className="bento stagger">
      <IdeaTile side={first} label="First" />
      <IdeaTile side={second} label="Second" />
      <VersusBars a={first} b={second} />
      <details className="tile span-12" open>
        <summary className="tile-label cursor-pointer">Full detail: every measure and gate</summary>
        <div className="mt-3 overflow-x-auto">
          <CompareTable a={first} b={second} />
        </div>
      </details>
    </div>
  );
}

/** Picks one idea and one version ("" = latest) and reports "<id>" or "<id>:<version>" ("" while unpicked). */
function SidePicker({ name, value, onChange }: { name: string; value: string; onChange: (v: string) => void }) {
  const [id = "", version = ""] = value.split(":");
  const ideas = useQuery({ queryKey: ["ideas-picker"], queryFn: () => listIdeas(null, 50) });
  const versions = useQuery({ queryKey: ["versions", id], queryFn: () => listVersions(id), enabled: id !== "" });
  const items = ideas.data?.items ?? [];
  const sameTitle = (t: string) => items.filter((i) => i.title === t).length > 1; // tell identical titles apart by date
  const join = (i: string, v: string) => (i === "" ? "" : v === "" ? i : `${i}:${v}`);
  return (
    <div className="grid gap-3">
      <Field label={`${name} idea`} error={ideas.isError ? errorMessage(ideas.error) : undefined}>
        {({ id: fid, describedBy }) => (
          <Select id={fid} aria-describedby={describedBy} value={id} onChange={(e) => onChange(join(e.target.value, ""))}>
            <option value="">Choose an idea</option>
            {items.map((i) => (
              <option key={i.idea_id} value={i.idea_id}>
                {i.title}
                {sameTitle(i.title) ? ` (${i.updated_at.slice(0, 10)} ${i.updated_at.slice(11, 16)})` : ""}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label={`${name} version`} error={versions.isError ? errorMessage(versions.error) : undefined}>
        {({ id: fid, describedBy }) => (
          <Select id={fid} aria-describedby={describedBy} value={version} disabled={id === ""} onChange={(e) => onChange(join(id, e.target.value))}>
            <option value="">Latest</option>
            {versions.data?.map((v) => (
              <option key={v.version} value={String(v.version)}>Version {v.version}</option>
            ))}
          </Select>
        )}
      </Field>
    </div>
  );
}

export function ComparePage({ a = "", b = "" }: { a?: string; b?: string }) {
  const navigate = useNavigate();
  const [left, setLeft] = useState(a);
  const [right, setRight] = useState(b);
  const [error, setError] = useState<string>();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (left === "" || right === "") return setError("Choose both ideas to compare.");
    if (left === right) return setError("Choose two different ideas or two different versions.");
    setError(undefined);
    void navigate({ to: "/compare", search: { a: left, b: right } });
  }

  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight">Compare</h1>
      <form onSubmit={submit} noValidate className="tile max-w-4xl space-y-4">
        <div className="grid gap-4 md:grid-cols-[1fr_auto_1fr] md:items-end">
          <SidePicker name="First" value={left} onChange={setLeft} />
          <Button
            type="button"
            variant="outline"
            className="min-h-11 min-w-11 px-2"
            aria-label="Swap the two ideas"
            onClick={() => {
              setLeft(right);
              setRight(left);
            }}
          >
            <ArrowLeftRight size={16} strokeWidth={ICON_STROKE} aria-hidden />
          </Button>
          <SidePicker name="Second" value={right} onChange={setRight} />
        </div>
        {error && <Alert>{error}</Alert>}
        <Button type="submit">Compare</Button>
      </form>
      {a !== "" && b !== "" && <Result a={a} b={b} />}
    </section>
  );
}
