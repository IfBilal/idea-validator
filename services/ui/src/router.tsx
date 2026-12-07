import { Link, createRootRoute, createRoute, createRouter, redirect, type RouterHistory } from "@tanstack/react-router";
import { Shell } from "@/components/shell/Shell";
import { getToken, safeRedirect } from "@/lib/auth";
import { Home } from "@/routes/home";
import { LoginPage, RegisterPage } from "@/routes/auth";
import { ComparePage } from "@/routes/compare";
import { DiscoverPage } from "@/routes/discover";
import { HistoryPage, VersionsPage } from "@/routes/history";
import { IdeaPage } from "@/routes/idea";
import { ProfilePage } from "@/routes/profile";
import { TracePage } from "@/routes/trace";
import { ValidatePage } from "@/routes/validate";

function NotFound() {
  return (
    <section className="panel mx-auto max-w-md space-y-3 p-6">
      <p className="mono text-xs text-[var(--muted)]">404</p>
      <h1 className="text-2xl font-semibold tracking-tight">Page not found</h1>
      <p className="text-sm text-[var(--muted)]">There is nothing at this address. Press Ctrl+K to search pages and saved ideas.</p>
      <Link to="/" className="underline">
        Back to the overview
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
  protectedRoute("/ideas", () => <HistoryPage title="Your ideas" />),
]);
export function makeRouter(history?: RouterHistory) {
  return createRouter({ routeTree, history });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof makeRouter>;
  }
}
