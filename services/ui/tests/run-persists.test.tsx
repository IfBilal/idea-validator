import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { loadActiveRun, saveActiveRun } from "@/lib/activeRun";
import { makeRouter } from "@/router";

// A run keeps going on the server when the student visits another page; coming back must show it again.
const API = "http://gw.test";
const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterAll(() => server.close());
beforeEach(() => {
  window.__APP_CONFIG__ = { API_BASE_URL: API };
  window.sessionStorage.clear();
  resetAuthForTests();
  setSession("tok", 3600);
  server.use(
    http.get(`${API}/runs/run_d1`, () => HttpResponse.json({ run_id: "run_d1", kind: "discover", state: "running" })),
    http.get(`${API}/runs/run_d1/events`, () => new HttpResponse("", { headers: { "Content-Type": "text/event-stream" } })),
    http.get(`${API}/runs/run_v1/events`, () => new HttpResponse("", { headers: { "Content-Type": "text/event-stream" } })),
    http.get(`${API}/health`, () => HttpResponse.json({ status: "ok" })),
    http.get(`${API}/profile`, () => HttpResponse.json({ error: { code: "not_found", message: "none" } }, { status: 404 })),
  );
});
afterEach(() => {
  server.resetHandlers();
  clearSession();
});

function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("a run survives leaving its page", () => {
  it("Discover shows the stored run again, not an empty form", async () => {
    saveActiveRun("discover", { runId: "run_d1" });
    renderAt("/discover");
    expect(await screen.findByRole("heading", { name: "Discovering ideas" })).toBeInTheDocument();
    expect(screen.queryByLabelText(/niche/i)).not.toBeInTheDocument();
  });

  it("Validate shows the stored run again, not an empty form", async () => {
    saveActiveRun("validate", { runId: "run_v1", ideaId: "i1", version: 1 });
    renderAt("/validate");
    expect(await screen.findByRole("heading", { name: "Validating your idea" })).toBeInTheDocument();
  });

  it("the menu marks a run that is still going", async () => {
    saveActiveRun("discover", { runId: "run_d1" });
    renderAt("/ideas");
    const link = await screen.findByRole("link", { name: /discover/i });
    expect(await screen.findAllByText("in progress")).not.toHaveLength(0);
    expect(link).toBeInTheDocument();
  });

  it("a Discover prefill shows its form, not the finished validation from earlier", async () => {
    saveActiveRun("validate", { runId: "run_old", ideaId: "i0", version: 1 });
    server.use(http.get(`${API}/runs/run_old`, () => HttpResponse.json({ run_id: "run_old", kind: "validate", state: "succeeded" })));
    renderAt("/validate?title=Notion%20exporter&idea=Export%20pages%20to%20Markdown%20cleanly.");
    expect(await screen.findByLabelText("Title")).toHaveValue("Notion exporter");
    expect(loadActiveRun("validate")).toBeUndefined();
  });

  it("another page says the run is still going and links back to it", async () => {
    saveActiveRun("discover", { runId: "run_d1" });
    renderAt("/ideas");
    expect(await screen.findByText(/Your discover run is still going/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "go back to it" })).toHaveAttribute("href", "/discover");
  });

  it("signing out forgets the run", async () => {
    saveActiveRun("discover", { runId: "run_d1" });
    clearSession();
    expect(loadActiveRun("discover")).toBeUndefined();
  });
});

describe("a challenge keeps its place on the card", () => {
  it("is restored from the tab session for the same idea version", async () => {
    saveActiveRun("action:idea1:1", { runId: "run_c1", meta: { kind: "challenge", runId: "run_c1", claimText: "students never review" } });
    server.use(
      http.get(`${API}/ideas/idea1/versions/1`, async () => {
        const card = (await import("./fixtures/m11_go.json")).default;
        return HttpResponse.json({ idea_id: "idea1", version: 1, card });
      }),
      http.get(`${API}/runs/run_c1/events`, () => new HttpResponse("", { headers: { "Content-Type": "text/event-stream" } })),
    );
    renderAt("/ideas/idea1?v=1");
    expect(await screen.findByText(/Challenging: “students never review”/)).toBeInTheDocument();
  });
});

describe("an expired session keeps the run, a log out forgets it", () => {
  it("keeps the remembered run when the session expires", () => {
    saveActiveRun("discover", { runId: "run_d1" });
    clearSession({ keepRuns: true });
    expect(loadActiveRun("discover")?.runId).toBe("run_d1");
  });
  it("tells the login page why, even after a reload", async () => {
    const { markSessionExpired, sessionExpired } = await import("@/lib/auth");
    markSessionExpired();
    expect(window.sessionStorage.getItem("iv.expired")).toBe("1");
    expect(sessionExpired()).toBe(true);
  });
});

describe("remembered runs belong to the account that started them", () => {
  const jwt = (sub: string) => `h.${btoa(JSON.stringify({ sub })).replace(/=/g, "")}.s`;
  it("keeps them for the same account and drops them for another", () => {
    setSession(jwt("user_a"), 3600);
    saveActiveRun("discover", { runId: "run_d1" });
    clearSession({ keepRuns: true });
    setSession(jwt("user_a"), 3600);
    expect(loadActiveRun("discover")?.runId).toBe("run_d1");
    clearSession({ keepRuns: true });
    setSession(jwt("user_b"), 3600);
    expect(loadActiveRun("discover")).toBeUndefined();
  });
  it("drops them when the account cannot be told", () => {
    saveActiveRun("discover", { runId: "run_d1" });
    setSession("not-a-jwt", 3600);
    expect(loadActiveRun("discover")).toBeUndefined();
  });
});
