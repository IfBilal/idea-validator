import { ArrowUp } from "lucide-react";
import { useEffect, useState } from "react";

/** A 2 px hairline at the top that fills as the page scrolls, and a back-to-top button on long pages. */
export function ScrollChrome() {
  const [ratio, setRatio] = useState(0);
  const [far, setFar] = useState(false);
  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      setRatio(max > 0 ? Math.min(1, window.scrollY / max) : 0);
      setFar(window.scrollY > 600);
    };
    const onScroll = () => {
      if (!frame) frame = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);
  return (
    <>
      <div aria-hidden data-no-print className="fixed inset-x-0 top-0 z-40 h-0.5 bg-transparent">
        <div className="h-full bg-[var(--accent)]" style={{ width: `${ratio * 100}%` }} />
      </div>
      {far && (
        <button
          type="button"
          aria-label="Back to top"
          data-no-print
          onClick={() => window.scrollTo({ top: 0 })}
          className="fixed bottom-4 right-4 z-40 inline-flex size-10 items-center justify-center rounded-md border border-[var(--border-input)] bg-[var(--panel)] text-[var(--fg)] hover:bg-[var(--panel-2)]"
        >
          <ArrowUp size={16} strokeWidth={1.5} aria-hidden />
        </button>
      )}
    </>
  );
}
