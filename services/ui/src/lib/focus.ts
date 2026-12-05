/** After a failed submit, move focus to the first field marked invalid (after React has rendered the errors). */
export function focusFirstInvalid(): void {
  requestAnimationFrame(() => document.querySelector<HTMLElement>("[aria-invalid=true]")?.focus());
}

/** Draft text kept for the tab's lifetime only; every storage call may throw (private mode, blocked storage). */
export function readDraft(key: string): string {
  try {
    return window.sessionStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

export function writeDraft(key: string, value: string): void {
  try {
    if (value === "") window.sessionStorage.removeItem(key);
    else window.sessionStorage.setItem(key, value);
  } catch {
    /* storage unavailable: the draft just is not kept */
  }
}

/** Scroll a panel into the middle of the view (no animation when the user asks for less motion) and optionally focus it. */
export function bringIntoView(el: HTMLElement | null, focus = false): void {
  if (!el) return;
  const reduce = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView?.({ block: "center", behavior: reduce ? "auto" : "smooth" });
  if (focus) el.focus({ preventScroll: true });
}
