import {
  Link,
  Outlet,
  createRootRoute,
  createRoute,
  createRouter,
  redirect,
  useRouter,
  type RouterHistory,
} from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { clearSession, getToken, safeRedirect, useIsAuthenticated } from "@/lib/auth";
import { LoginPage, RegisterPage } from "@/routes/auth";
import { ComparePage } from "@/routes/compare";
import { DiscoverPage } from "@/routes/discover";
import { HistoryPage, VersionsPage } from "@/routes/history";
import { IdeaPage } from "@/routes/idea";
import { ProfilePage } from "@/routes/profile";
import { TracePage } from "@/routes/trace";
import { ValidatePage } from "@/routes/validate";

function Shell() {
  const authed = useIsAuthenticated();
  const router = useRouter();
  return (
    <div className="mx-auto max-w-5xl px-4">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border)] py-4">
        <Link to="/" className="text-lg font-semibold">
          Idea Validator
        </Link>
        <nav aria-label="Main" className="flex flex-wrap items-center gap-4 text-sm text-[var(--muted)]">
          {authed ? (
            <>
              <Link to="/validate">Validate</Link>
              <Link to="/discover">Discover</Link>
              <Link to="/ideas">My ideas</Link>
              <Link to="/history">History</Link>
              <Link to="/compare" search={{}}>Compare</Link>
              <Link to="/profile">Profile</Link>
              <button
                type="button"
                className="underline"
                onClick={() => {
                  clearSession();
                  router.history.push("/login");
                }}
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" search={{}}>Log in</Link>
              <Link to="/register">Create account</Link>
            </>
          )}
        </nav>
      </header>
      <main className="py-8">
        <Outlet />
      </main>
      <footer className="border-t border-[var(--border)] py-4 text-xs text-[var(--muted)]">
        Decision support, not a prediction of success.
      </footer>
    </div>
  );
}

function Home() {
  const authed = useIsAuthenticated();
  return (
    <section className="space-y-4">
      <h1 className="text-3xl font-bold">Should you build it?</h1>
      <p className="max-w-prose text-[var(--muted)]">
        Validate an idea against real evidence, or let the system discover ideas that fit your skills and
        time. Every verdict comes from a deterministic engine and every claim links to its sources.
      </p>
      <div className="flex gap-3">
        {authed ? (
          <>
            <Button asChild>
              <Link to="/validate">Validate an idea</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/discover">Discover ideas</Link>
            </Button>
          </>
        ) : (
          <>
            <Button asChild>
              <Link to="/register">Get started</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/login" search={{}}>Log in</Link>
            </Button>
          </>
        )}
      </div>
    </section>
  );
}

function NotFound() {
  return (
    <section className="space-y-2">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link to="/" className="underline">
        Back to the start
      </Link>
    </section>
  );
}

const rootRoute = createRootRoute({ component: Shell, notFoundComponent: NotFound });

/** Screens that need a session send anonymous visitors to /login and bring them back afterwards. */
function requireAuth({ location }: { location: { href: string } }) {
  if (getToken() === null) {
    throw redirect({ to: "/login", search: { redirect: location.href } });
  }
}

/** A logged-in user has no business on the login or register page. */
function redirectIfAuthed() {
  if (getToken() !== null) throw redirect({ to: "/profile" });
}

const protectedRoute = <P extends string>(path: P, component: () => React.JSX.Element) =>
  createRoute({ getParentRoute: () => rootRoute, path, component, beforeLoad: requireAuth });

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/login",
  validateSearch: (search: Record<string, unknown>): { redirect?: string } =>
    typeof search.redirect === "string" ? { redirect: safeRedirect(search.redirect) } : {},
  beforeLoad: redirectIfAuthed,
  component: function Login() {
    const { redirect: target } = loginRoute.useSearch();
    return <LoginPage redirectTo={target} />;
  },
});

const ideaRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/ideas/$ideaId",
  beforeLoad: requireAuth,
  // no ?v: the list of versions; ?v=N: that version's verdict card
  validateSearch: (search: Record<string, unknown>): { v?: number } => {
    const v = Number(search.v);
    return Number.isInteger(v) && v >= 1 ? { v } : {};
  },
  component: function Idea() {
    const { ideaId } = ideaRoute.useParams();
    const { v } = ideaRoute.useSearch();
    return v === undefined ? <VersionsPage ideaId={ideaId} /> : <IdeaPage ideaId={ideaId} version={v} />;
  },
});

const validateRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/validate",
  beforeLoad: requireAuth,
  // a Discover idea links here with its title and summary: text only, cut to what the form accepts
  validateSearch: (search: Record<string, unknown>): { title?: string; idea?: string } => ({
    ...(typeof search.title === "string" && search.title.trim() ? { title: search.title.slice(0, 200) } : {}),
    ...(typeof search.idea === "string" && search.idea.trim() ? { idea: search.idea.slice(0, 4000) } : {}),
  }),
  component: function Validate() {
    return <ValidatePage prefill={validateRoute.useSearch()} />;
  },
});

const compareRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/compare",
  beforeLoad: requireAuth,
  validateSearch: (search: Record<string, unknown>): { a?: string; b?: string } => ({
    ...(typeof search.a === "string" ? { a: search.a } : {}),
    ...(typeof search.b === "string" ? { b: search.b } : {}),
  }),
  component: function Compare() {
    const { a, b } = compareRoute.useSearch();
    return <ComparePage key={`${a}|${b}`} a={a} b={b} />;
  },
});

const traceRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/runs/$runId/trace",
  beforeLoad: requireAuth,
  component: function Trace() {
    return <TracePage runId={traceRoute.useParams().runId} />;
  },
});

export const routeTree =rootRoute.addChildren([
  createRoute({ getParentRoute: () => rootRoute, path: "/", component: Home }),
  loginRoute,
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/register",
    beforeLoad: redirectIfAuthed,
    component: RegisterPage,
  }),
  protectedRoute("/profile", ProfilePage),
  validateRoute,
  protectedRoute("/discover", DiscoverPage),
  ideaRoute,
  protectedRoute("/history", () => <HistoryPage />),
  compareRoute,
  traceRoute,
  protectedRoute("/ideas", () => <HistoryPage title="My ideas" />),
]);
export function makeRouter(history?: RouterHistory) {
  return createRouter({ routeTree, history });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof makeRouter>;
  }
}
