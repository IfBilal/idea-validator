import { useSyncExternalStore } from "react";
import { reportUnauthorized, setTokenProvider } from "./api";
import { dropActiveRuns } from "./activeRun";

/**
 * The access token lives in memory and in sessionStorage (cleared when the tab closes, never in
 * localStorage). The strict CSP (script-src 'self') is the XSS mitigation; tokens expire after an hour
 * and are dropped client-side the moment they do. There is no refresh token (the gateway has none).
 */
const KEY = "iv.session";

interface Session {
  token: string;
  expiresAt: number; // epoch ms
}

function readStored(): Session | null {
  try {
    const raw = window.sessionStorage.getItem(KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      typeof (parsed as Session).token === "string" &&
      typeof (parsed as Session).expiresAt === "number"
    ) {
      return parsed as Session;
    }
  } catch {
    // storage blocked or corrupt: behave as logged out
  }
  return null;
}

function writeStored(session: Session | null): void {
  try {
    if (session) window.sessionStorage.setItem(KEY, JSON.stringify(session));
    else window.sessionStorage.removeItem(KEY);
  } catch {
    // storage blocked: the in-memory session still works for this page load
  }
}

let current: Session | null = readStored();
let expiredNotice = false;
const EXPIRED_KEY = "iv.expired"; // survives a page reload, so the login page can still say why

/** True when the last sign-out was the clock or the server, not the user: the login page then says why. */
export function sessionExpired(): boolean {
  if (expiredNotice) return true;
  try {
    return window.sessionStorage.getItem(EXPIRED_KEY) === "1";
  } catch {
    return false;
  }
}

/** The server refused our token: same as an expiry for the person looking at the screen. */
export function markSessionExpired(): void {
  expiredNotice = true;
  try {
    window.sessionStorage.setItem(EXPIRED_KEY, "1");
  } catch {
    /* storage blocked: the in-memory flag still works until reload */
  }
}
const listeners = new Set<() => void>();

function emit(): void {
  listeners.forEach((l) => l());
}

export function getToken(): string | null {
  if (current && current.expiresAt <= Date.now()) {
    markSessionExpired();
    endSession(true); // torn down like a log out (token, drafts, cached data), but a running run is remembered
    queueMicrotask(emit);
  }
  return current?.token ?? null;
}

const OWNER_KEY = "iv.runowner";

/** The user id inside the access token (only to tell two accounts apart; the gateway is what trusts the token). */
function subjectOf(token: string): string | null {
  try {
    const payload = JSON.parse(atob((token.split(".")[1] ?? "").replace(/-/g, "+").replace(/_/g, "/"))) as { sub?: unknown };
    return typeof payload.sub === "string" ? payload.sub : null;
  } catch {
    return null;
  }
}

/** Remembered runs belong to whoever started them: a different account (or an unknown one) starts clean. */
function dropRunsOfOtherUser(token: string): void {
  const sub = subjectOf(token);
  try {
    if (window.sessionStorage.getItem(OWNER_KEY) !== sub || sub === null) dropActiveRuns();
    if (sub !== null) window.sessionStorage.setItem(OWNER_KEY, sub);
  } catch {
    dropActiveRuns();
  }
}

export function setSession(token: string, expiresInSeconds: number): void {
  dropRunsOfOtherUser(token);
  current = { token, expiresAt: Date.now() + expiresInSeconds * 1000 };
  writeStored(current);
  expiredNotice = false;
  try {
    window.sessionStorage.removeItem(EXPIRED_KEY);
  } catch {
    /* nothing was kept */
  }
  scheduleExpiry();
  emit();
}

let expiryTimer: ReturnType<typeof setTimeout> | undefined;
/** The hour can run out while the person watches a run and no request is made: say so when it does. */
function scheduleExpiry(): void {
  clearTimeout(expiryTimer);
  if (!current) return;
  expiryTimer = setTimeout(() => reportUnauthorized(), Math.max(0, current.expiresAt - Date.now()) + 500);
}

/** Drafts typed by the previous user must not outlive the session (shared computer, next sign-in). */
function dropDrafts(): void {
  try {
    for (const key of Object.keys(window.sessionStorage)) {
      if (key.startsWith("iv.draft.")) window.sessionStorage.removeItem(key);
    }
  } catch {
    /* storage unavailable: nothing was kept */
  }
}

let sessionEnded: (() => void) | null = null;

/** The app registers what must be forgotten when a session ends (the query cache), so no path can skip it. */
export function setSessionEndedHandler(handler: (() => void) | null): void {
  sessionEnded = handler;
}

/**
 * `keepRuns`: an expired session keeps the remembered runs (they are still running on the server and the same
 * person logs back in); a log out forgets them like drafts, so the next person on this tab sees nothing.
 */
function endSession(keepRuns = false): void {
  current = null;
  writeStored(null);
  dropDrafts();
  if (!keepRuns) dropActiveRuns();
  sessionEnded?.();
}

export function clearSession(opts: { keepRuns?: boolean } = {}): void {
  endSession(opts.keepRuns);
  emit();
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useIsAuthenticated(): boolean {
  return useSyncExternalStore(subscribe, () => getToken() !== null);
}

/** Test helper: forget in-memory state and re-read storage. */
export function resetAuthForTests(): void {
  current = readStored();
  listeners.clear();
}

setTokenProvider(getToken);
scheduleExpiry();

/** Only same-site absolute paths are allowed as a post-login destination (no open redirect). */
export function safeRedirect(target: unknown): string {
  if (typeof target !== "string") return "/";
  if (!target.startsWith("/") || target.startsWith("//") || target.includes("\\")) return "/";
  if ([...target].some((c) => c.charCodeAt(0) < 32)) return "/"; // control characters
  return target;
}
