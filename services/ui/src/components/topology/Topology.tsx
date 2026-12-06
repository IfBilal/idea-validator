import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { SAMPLE_DIMENSIONS, STAGES, sampleScore, type Dim } from "./data";
import type { SceneHandle } from "./scene";
import { TopologyFallback } from "./TopologyFallback";

function canUseWebGL(): boolean {
  try {
    const c = document.createElement("canvas");
    return typeof WebGLRenderingContext !== "undefined" && !!(c.getContext("webgl2") ?? c.getContext("webgl"));
  } catch {
    return false;
  }
}
const reducedMotion = () => typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Signal-to-verdict pipeline: sources, the six scored dimensions, the deterministic verdict core.
 * WebGL (Three.js, loaded on demand) when available and motion is allowed; otherwise a static SVG with the same controls.
 */
export function Topology() {
  const [stage, setStage] = useState(0);
  const [selected, setSelected] = useState<Dim | null>("competition");
  const [scrub, setScrub] = useState(0);
  const [mode, setMode] = useState<"webgl" | "static">(() => (!reducedMotion() && canUseWebGL() ? "webgl" : "static"));
  const canvas = useRef<HTMLCanvasElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const scene = useRef<SceneHandle | null>(null);

  useEffect(() => {
    if (mode !== "webgl" || !canvas.current || !wrap.current) return;
    let cancelled = false;
    let observer: IntersectionObserver | undefined;
    let onVisibility: (() => void) | undefined;
    void import("three").then((THREE) =>
      import("./scene").then(({ createScene }) => {
        if (cancelled || !canvas.current || !wrap.current) return;
        let handle: SceneHandle;
        try {
          handle = createScene(THREE, canvas.current, (d) => setSelected(d));
        } catch {
          setMode("static"); // the context could not be created: use the static diagram
          return;
        }
        scene.current = handle;
        handle.setStage(0, true);
        handle.setSelected("competition");
        handle.renderOnce(); // no blank frame while the loop starts
        let visible = true;
        const sync = () => handle.setRunning(visible && !document.hidden);
        observer = new IntersectionObserver((entries) => {
          visible = entries.some((e) => e.isIntersecting);
          sync();
        });
        observer.observe(wrap.current);
        onVisibility = sync;
        document.addEventListener("visibilitychange", sync);
        sync();
      }),
    );
    return () => {
      cancelled = true;
      observer?.disconnect();
      if (onVisibility) document.removeEventListener("visibilitychange", onVisibility);
      scene.current?.dispose();
      scene.current = null;
    };
  }, [mode]);

  useEffect(() => scene.current?.setStage(stage), [stage]);
  useEffect(() => scene.current?.setSelected(selected), [selected]);
  useEffect(() => scene.current?.setScrub(scrub), [scrub]);

  const dim = SAMPLE_DIMENSIONS.find((d) => d.id === selected);
  const s = STAGES[stage]!;

  return (
    <section aria-label="Signal to verdict pipeline" className="panel grid overflow-hidden lg:grid-cols-[1.6fr_1fr]">
      <div ref={wrap} className="relative min-h-[280px] border-b border-[var(--border)] bg-[var(--bg)] lg:border-b-0 lg:border-r">
        {mode === "webgl" ? (
          <canvas ref={canvas} aria-label="Interactive 3D pipeline: evidence sources, six scoring nodes, verdict core" role="img" className="block h-full min-h-[280px] w-full" />
        ) : (
          <div className="h-full min-h-[280px] p-3">
            <TopologyFallback selected={selected} onSelect={setSelected} />
          </div>
        )}
        <div className="mono pointer-events-none absolute bottom-2 left-3 text-[11px] text-[var(--muted)]">sample run · portfolio goal · engine m11@v2</div>
      </div>
      <div className="flex flex-col gap-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">{s.title}</h2>
          <div className="flex gap-1">
            <Button variant="outline" className="min-h-8 px-2 py-1" aria-label="Previous stage" disabled={stage === 0} onClick={() => setStage((v) => v - 1)}>
              <ChevronLeft size={14} strokeWidth={1.5} aria-hidden />
            </Button>
            <Button variant="outline" className="min-h-8 px-2 py-1" aria-label="Next stage" disabled={stage === STAGES.length - 1} onClick={() => setStage((v) => v + 1)}>
              <ChevronRight size={14} strokeWidth={1.5} aria-hidden />
            </Button>
          </div>
        </div>
        <p className="text-sm text-[var(--muted)]">{s.body}</p>
        <label className="text-xs text-[var(--muted)]">
          Scrub the stages
          <input
            type="range"
            min={0}
            max={STAGES.length - 1}
            step={1}
            value={stage}
            aria-valuetext={s.title}
            onChange={(e) => {
              setStage(Number(e.target.value));
              setScrub((v) => v + 0.2);
            }}
            className="mt-1 block w-full accent-[var(--accent)]"
          />
        </label>
        {stage === 1 && (
          <div role="group" aria-label="Dimensions" className="flex flex-wrap gap-1">
            {SAMPLE_DIMENSIONS.map((d) => (
              <button
                key={d.id}
                type="button"
                aria-pressed={selected === d.id}
                onClick={() => setSelected(d.id)}
                className={`mono rounded-md border px-2 py-1 text-xs ${selected === d.id ? "border-[var(--accent)] bg-[var(--panel-2)]" : "border-[var(--border)]"}`}
              >
                {d.label}
                <span className="ml-1 text-[var(--muted)]">{d.score === null ? "abstained" : d.score}</span>
              </button>
            ))}
          </div>
        )}
        {stage === 1 && dim && (
          <div className="panel-2 space-y-1 p-3 text-xs" aria-live="polite">
            {dim.score === null ? (
              <p>
                <strong>{dim.label}: abstained.</strong> No passage in the sources bore on it, so the engine has no score for it and does not invent one.
              </p>
            ) : (
              <>
                <p className="mono text-[var(--muted)]">
                  {dim.source} · weight {dim.weight}
                </p>
                <blockquote className="text-[var(--fg)]">&ldquo;{dim.quote}&rdquo;</blockquote>
                <p className="mono">
                  score {dim.score} / 5
                </p>
              </>
            )}
          </div>
        )}
        {stage === 2 && (
          <div className="panel-2 space-y-1 p-3 text-xs">
            <p className="mono">
              4 of 6 scored · weights 15, 25, 10, 20 renormalised to 100 → score {sampleScore()} / 100
            </p>
            <p className="text-[var(--muted)]">GO needs 70 and all five required dimensions scored. 50 to 70 is PIVOT; here demand and differentiation are unscored, so the engine answers PIVOT and names the weakest dimension (learning value).</p>
            <p className="mono text-[var(--pivot)]">verdict: PIVOT · 14 stability runs · 0 flips</p>
          </div>
        )}
        {stage === 0 && (
          <ul className="mono space-y-1 text-xs text-[var(--muted)]">
            <li>github · 1,007 cards</li>
            <li>hacker news · 1,039 cards</li>
            <li>stack exchange · 790 cards</li>
            <li>policy pages · 14 (risk queries only)</li>
          </ul>
        )}
      </div>
    </section>
  );
}
