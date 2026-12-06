import { useQueryClient } from "@tanstack/react-query";
import { Link, Outlet, useRouter, useRouterState } from "@tanstack/react-router";
import { BookOpen, Command, Menu, Moon, Sun } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm";
import { Modal } from "@/components/ui/modal";
import { clearSession, useIsAuthenticated } from "@/lib/auth";
import { loadConfig } from "@/lib/config";
import { useTheme } from "@/lib/theme";
import { CommandPalette, type PaletteAction } from "./CommandPalette";
import { ErrorBoundary } from "./ErrorBoundary";
import { Logo } from "./Logo";
import { Methodology } from "./Methodology";
import { ScrollChrome } from "./ScrollChrome";

const NAV = [
  { to: "/validate", label: "Validate" },
  { to: "/discover", label: "Discover" },
  { to: "/ideas", label: "My ideas" },
  { to: "/history", label: "History" },
  { to: "/compare", label: "Compare" },
  { to: "/profile", label: "Profile" },
] as const;

/** Reads the gateway's /health once a minute: a plain dot and word, never a promise about the models. */
function useEngineStatus(): "checking" | "online" | "offline" {
  const [status, setStatus] = useState<"checking" | "online" | "offline">("checking");
  useEffect(() => {
    let alive = true;
    const base = (() => {
      try {
        return loadConfig().API_BASE_URL;
      } catch {
        return "/api";
      }
    })();
    const ping = async () => {
      try {
        const r = await fetch(`${base}/health`, { cache: "no-store" });
        if (alive) setStatus(r.ok ? "online" : "offline");
      } catch {
        if (alive) setStatus("offline");
      }
    };
    void ping();
    const t = window.setInterval(ping, 60_000);
    return () => {
      alive = false;
      window.clearInterval(t);
    };
  }, []);
  return status;
}

export function Shell() {
  const authed = useIsAuthenticated();
  const router = useRouter();
  const queryClient = useQueryClient();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const { theme, toggle } = useTheme();
  const status = useEngineStatus();
  const mainRef = useRef<HTMLElement>(null);
  const first = useRef(true);
  const [palette, setPalette] = useState(false);
  const [method, setMethod] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [confirmLogout, setConfirmLogout] = useState(false);

  useEffect(() => {
    // pages render their <h1> after loading data, so keep the title in step with it
    const main = mainRef.current;
    const setTitle = () => {
      const h1 = main?.querySelector("h1")?.textContent?.trim();
      // the overview's heading is a full sentence: its tab title is the short name
      document.title = pathname === "/" ? "Overview - Idea Validator" : h1 ? `${h1} - Idea Validator` : "Idea Validator";
    };
    setTitle();
    const observer = new MutationObserver(setTitle);
    if (main) observer.observe(main, { childList: true, subtree: true, characterData: true });
    return () => observer.disconnect();
  }, [pathname]);

  useEffect(() => {
    // move focus to the new page, but not on the first load (that would skip the skip link)
    if (first.current) first.current = false;
    else mainRef.current?.focus();
  }, [pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((p) => !p);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const logout = () => {
    setConfirmLogout(false);
    clearSession();
    queryClient.clear(); // the next account in this tab must not see this one's cached ideas, profile or history
    router.history.push("/login");
  };

  const actions = useMemo<PaletteAction[]>(() => {
    const go = (to: string) => () => router.history.push(to);
    const pages: PaletteAction[] = authed
      ? NAV.map((n) => ({ id: `go-${n.to}`, label: n.label, hint: "Page", run: go(n.to) }))
      : [
          { id: "go-login", label: "Log in", hint: "Page", run: go("/login") },
          { id: "go-register", label: "Create account", hint: "Page", run: go("/register") },
        ];
    return [
      { id: "go-home", label: "Overview", hint: "Page", run: go("/") },
      ...pages,
      { id: "act-theme", label: theme === "dark" ? "Switch to light theme" : "Switch to dark theme", hint: "Action", run: toggle },
      { id: "act-method", label: "How the verdict is decided", hint: "Reference", run: () => setMethod(true) },
      ...(authed ? [{ id: "act-logout", label: "Log out", hint: "Action", run: () => setConfirmLogout(true) }] : []),
    ];
  }, [authed, router, theme, toggle]);

  const link = (to: string, label: string, extra = "") => (
    <Link
      key={to}
      to={to}
      search={to === "/compare" || to === "/login" ? ({} as never) : undefined}
      className={`rounded-md px-2.5 py-1.5 text-sm text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--fg)] ${extra}`}
      activeProps={{ className: "bg-[var(--panel-2)] !text-[var(--fg)]", "aria-current": "page" }}
    >
      {label}
    </Link>
  );

  const items = authed ? NAV.map((n) => link(n.to, n.label)) : [link("/login", "Log in"), link("/register", "Create account")];
  const dot = status === "online" ? "bg-[var(--go)]" : status === "offline" ? "bg-[var(--nogo)]" : "bg-[var(--muted)]";

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-4">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-md focus:bg-[var(--accent)] focus:px-3 focus:py-2 focus:text-[var(--accent-fg)]"
      >
        Skip to content
      </a>
      <ScrollChrome />
      <header className="app-header sticky top-0 z-30 -mx-4 flex items-center justify-between gap-3 whitespace-nowrap border-b border-[var(--border)] bg-[var(--bg)]/95 px-4 py-2.5 backdrop-blur-sm">
        <div className="flex items-center gap-4">
          <Link to="/" className="flex items-center gap-2 text-sm font-semibold tracking-tight">
            <Logo />
            Idea Validator
          </Link>
          <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
            {items}
          </nav>
        </div>
        <div className="flex items-center gap-1">
          <span className="mono hidden items-center gap-1.5 pr-2 text-xs text-[var(--muted)] xl:flex" role="status" aria-label={`Engine ${status}`}>
            <span className={`size-1.5 rounded-sm ${dot}`} aria-hidden /> {status === "checking" ? "checking" : `engine ${status}`}
          </span>
          <Button variant="ghost" className="min-h-9 px-2" onClick={() => setPalette(true)} aria-label="Search (Ctrl+K)">
            <Command size={16} strokeWidth={1.5} aria-hidden />
            <kbd className="hidden text-xs xl:inline">Ctrl K</kbd>
          </Button>
          <Button variant="ghost" className="min-h-9 px-2" onClick={() => setMethod(true)} aria-label="How the verdict is decided">
            <BookOpen size={16} strokeWidth={1.5} aria-hidden />
          </Button>
          <Button variant="ghost" className="min-h-9 px-2" onClick={toggle} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
            {theme === "dark" ? <Sun size={16} strokeWidth={1.5} aria-hidden /> : <Moon size={16} strokeWidth={1.5} aria-hidden />}
          </Button>
          {authed && (
            <Button variant="ghost" className="hidden min-h-9 lg:inline-flex" onClick={() => setConfirmLogout(true)}>
              Log out
            </Button>
          )}
          <Button variant="ghost" className="min-h-9 px-2 lg:hidden" onClick={() => setDrawer(true)} aria-label="Open menu">
            <Menu size={18} strokeWidth={1.5} aria-hidden />
          </Button>
        </div>
      </header>
      <main id="main-content" ref={mainRef} tabIndex={-1} className="py-8 focus:outline-none">
        <ErrorBoundary key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      <footer className="app-footer flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] py-4 text-xs text-[var(--muted)]">
        <span>Decision support, not a prediction of success.</span>
        <button type="button" className="underline" onClick={() => setMethod(true)}>
          How the verdict is decided
        </button>
      </footer>

      <Modal open={drawer} onClose={() => setDrawer(false)} title="Menu" placement="left">
        <nav aria-label="Menu" className="flex flex-col gap-1 p-3" onClick={() => setDrawer(false)}>
          {authed ? NAV.map((n) => link(n.to, n.label, "!py-3")) : [link("/login", "Log in", "!py-3"), link("/register", "Create account", "!py-3")]}
          {authed && (
            <button type="button" className="rounded-md px-2.5 py-3 text-left text-sm text-[var(--muted)] hover:bg-[var(--panel-2)]" onClick={() => setConfirmLogout(true)}>
              Log out
            </button>
          )}
        </nav>
      </Modal>
      <CommandPalette open={palette} onClose={() => setPalette(false)} actions={actions} />
      <Methodology open={method} onClose={() => setMethod(false)} />
      <ConfirmDialog
        open={confirmLogout}
        title="Log out?"
        body="You will need to log in again. Saved ideas and verdicts stay on the server; an unsent draft of an idea is cleared."
        confirmLabel="Log out"
        onConfirm={logout}
        onCancel={() => setConfirmLogout(false)}
      />
    </div>
  );
}
