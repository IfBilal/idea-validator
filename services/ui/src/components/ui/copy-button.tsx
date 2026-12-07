import { Check, Copy } from "lucide-react";
import { IconSwap } from "@/components/ui/icon-swap";
import { ICON_STROKE } from "@/lib/utils";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";

/** Copies text to the clipboard and says so for 1.6 s. Clipboard access can be refused: then it says that instead. */
export function CopyButton({ text, label, className }: { text: string; label: string; className?: string }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("done");
    } catch {
      setState("failed");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setState("idle"), 1600);
  }
  return (
    <Button variant="outline" className={`min-h-8 px-2 py-1 text-xs ${className ?? ""}`} onClick={copy} aria-label={label}>
      <IconSwap on={state === "done"} a={<Check size={14} strokeWidth={ICON_STROKE} />} b={<Copy size={14} strokeWidth={ICON_STROKE} />} />
      <span aria-live="polite">{state === "done" ? "Copied" : state === "failed" ? "Copy failed" : label}</span>
    </Button>
  );
}
