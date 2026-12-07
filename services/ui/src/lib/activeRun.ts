import { useSyncExternalStore } from "react";

/**
 * The run each page is working on, kept for the tab session so leaving a page (Discover, Validate) does not lose it:
 * the run itself lives on the server, this remembers which one to show again. Cleared on sign-out (see auth.ts).
 */
export const RUN_KEY_PREFIX = "iv.run.";
/** "discover", "validate", or `action:<idea>:<version>` for a challenge or what-if on a stored card. */
export type RunKind = string;
export interface ActiveRun {
  runId: string;
  ideaId?: string;
  version?: number;
  meta?: Record<string, unknown>; // what the page needs to describe the run (e.g. the challenged claim)
}

const listeners = new Set<() => void>();
const memory = new Map<RunKind, string>(); // used when sessionStorage is blocked

function read(kind: RunKind): string | null {
  try {
    return window.sessionStorage.getItem(RUN_KEY_PREFIX + kind);
  } catch {
    return memory.get(kind) ?? null;
  }
}

function parse(raw: string | null): ActiveRun | undefined {
  if (!raw) return undefined;
  try {
    const v: unknown = JSON.parse(raw);
    if (typeof v === "object" && v !== null && typeof (v as ActiveRun).runId === "string") return v as ActiveRun;
  } catch {
    /* corrupt entry: treat as none */
  }
  return undefined;
}

export const loadActiveRun = (kind: RunKind): ActiveRun | undefined => parse(read(kind));

function write(kind: RunKind, raw: string | null): void {
  try {
    if (raw === null) window.sessionStorage.removeItem(RUN_KEY_PREFIX + kind);
    else window.sessionStorage.setItem(RUN_KEY_PREFIX + kind, raw);
  } catch {
    if (raw === null) memory.delete(kind);
    else memory.set(kind, raw);
  }
  listeners.forEach((l) => l());
}

export const saveActiveRun = (kind: RunKind, run: ActiveRun): void => write(kind, JSON.stringify(run));
export const clearActiveRun = (kind: RunKind): void => write(kind, null);

/** Called when the session ends: the next person on this tab must not see the last person's run. */
export function dropActiveRuns(): void {
  memory.clear();
  try {
    for (const key of Object.keys(window.sessionStorage)) {
      if (key.startsWith(RUN_KEY_PREFIX)) window.sessionStorage.removeItem(key);
    }
  } catch {
    /* storage unavailable: nothing was kept */
  }
  listeners.forEach((l) => l());
}

/** The stored string is the snapshot, so the hook re-renders only when the run changes. */
export function useActiveRun(kind: RunKind): ActiveRun | undefined {
  const raw = useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => read(kind),
    () => null,
  );
  return parse(raw);
}
