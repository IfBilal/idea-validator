import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { shownVerdict, parseDiscoverResult, type DiscoverItem } from "@/lib/discover";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { makeRouter } from "@/router";
import go from "./fixtures/m11_go.json";

const API = "http://gw.test";
const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterAll(() => server.close());
beforeEach(() => {
  window.__APP_CONFIG__ = { API_BASE_URL: API };
  window.sessionStorage.clear();
  resetAuthForTests();
  setSession("tok", 3600);
});
afterEach(() => {
  server.resetHandlers();
  clearSession();
});

const frame = (seq: number, type: string, payload: object = {}) =>
  `event: ${type}\nid: ${seq}\ndata: ${JSON.stringify({ run_id: "rd1", seq, ts: "2026-01-01T00:00:00Z", type, payload })}\n\n`;
const sse = (...f: string[]) => new HttpResponse(f.join(""), { headers: { "Content-Type": "text/event-stream" } });

function renderDiscover() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ["/discover"] }));
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const item = (over: Record<string, unknown> = {}) => ({
  idea_id: "i1",
  version: 1,
  title: "Idea one",
  summary: "A summary.",
  niche: "devtools",
  verdict: "GO",
  stability: "STABLE",
  score: 72.5,
  confidence: 0.8,
  reason: "score 72.50 >= T_go",
  gap_evidence_ids: ["card_1a2b3c00#c0"],
  partial: false,
  needs_input: [],
  ...over,
});

const RESULT = {
  ideas: [
    item(),
    item({ idea_id: "i2", title: "Idea two", verdict: "PIVOT", score: 61.25, stability: "BORDERLINE" }),
    item({ idea_id: "i3", title: "Idea three", verdict: "INSUFFICIENT_EVIDENCE", score: 80, confidence: 0.39 }),
    item({ idea_id: "i4", title: "Idea four", verdict: null, partial: true, score: null, stability: null, needs_input: ["estimated_effort_hours"], reason: null, note: "not validated: token budget" }),
  ],
  dropped: [
    { idea_id: "d1", title: "Yet another todo app", round: 2, reason: "fatal_objection", defeated_by_evidence_ids: ["card_aaaaaaaa#c1"] },
    { idea_id: "d2", title: "Chat with PDFs", round: 1, reason: "no_gap_evidence", defeated_by_evidence_ids: [] },
  ],
  rounds: 2,
  notes: ["gaps for niche X unavailable"],
  degraded: false,
  partial: false,
};

function mockRun(result: unknown, events: string[] = [frame(1, "run_started", {}), frame(2, "run_completed", {})]) {
  server.use(
    http.post(`${API}/discover`, () => HttpResponse.json({ run_id: "rd1" }, { status: 202 })),
    http.get(`${API}/runs/rd1/events`, () => sse(...events)),
    http.get(`${API}/runs/rd1`, () => HttpResponse.json({ state: "succeeded", result })),
  );
}

describe("discover form", () => {
  it("sends null niche, the count and deep_search, with an idempotency key", async () => {
    let body: unknown;
    let key: string | null = null;
    server.use(
      http.post(`${API}/discover`, async ({ request }) => {
        body = await request.json();
        key = request.headers.get("Idempotency-Key");
        return HttpResponse.json({ run_id: "rd1" }, { status: 202 });
      }),
      http.get(`${API}/runs/rd1/events`, () => sse(frame(1, "run_started", {}))),
    );
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    await waitFor(() => expect(body).toEqual({ niche: null, count: 5, deep_search: false }));
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
  });

  it("sends a trimmed niche and the deep-search choice", async () => {
    let body: unknown;
    server.use(
      http.post(`${API}/discover`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ run_id: "rd1" }, { status: 202 });
      }),
      http.get(`${API}/runs/rd1/events`, () => sse(frame(1, "run_started", {}))),
    );
    renderDiscover();
    await userEvent.type(await screen.findByLabelText(/niche/i), "  devtools ");
    const count = screen.getByLabelText("How many ideas");
    await userEvent.clear(count);
    await userEvent.type(count, "3");
    await userEvent.click(screen.getByRole("checkbox", { name: /search deeper/i }));
    await userEvent.click(screen.getByRole("button", { name: "Discover" }));
    await waitFor(() => expect(body).toEqual({ niche: "devtools", count: 3, deep_search: true }));
  });

  it.each(["0", "11", "abc", "2.5", ""])("rejects a count of %j without calling the gateway", async (value) => {
    let calls = 0;
    server.use(http.post(`${API}/discover`, () => ((calls += 1), HttpResponse.json({ run_id: "x" }, { status: 202 }))));
    renderDiscover();
    const count = await screen.findByLabelText("How many ideas");
    await userEvent.clear(count);
    if (value) await userEvent.type(count, value);
    await userEvent.click(screen.getByRole("button", { name: "Discover" }));
    expect(await screen.findByText("Choose a whole number from 1 to 10")).toBeInTheDocument();
    expect(calls).toBe(0);
  });

  it("rejects a niche over 80 characters", async () => {
    renderDiscover();
    await userEvent.click(await screen.findByLabelText(/niche/i));
    await userEvent.paste("n".repeat(81));
    await userEvent.click(screen.getByRole("button", { name: "Discover" }));
    expect(await screen.findByText("At most 80 characters")).toBeInTheDocument();
  });

  it("shows a plain message when the gateway refuses", async () => {
    server.use(
      http.post(`${API}/discover`, () =>
        HttpResponse.json({ error: { code: "RATE_LIMITED", message: "slow" } }, { status: 429, headers: { "Retry-After": "12" } }),
      ),
    );
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("wait 12 seconds");
  });
});

describe("discover run and results", () => {
  it("shows progress as ideas are validated and skeptic drops", async () => {
    mockRun(RESULT, [
      frame(1, "run_started", { kind: "discover" }),
      frame(2, "partial_result", { idea_id: "i1", verdict: "GO", score: 72.5 }),
      frame(3, "idea_dropped", { title: "Yet another todo app", round: 2 }),
    ]);
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    expect(await screen.findByText("1 of 5 ideas validated so far…")).toBeInTheDocument();
    expect(screen.getByText("1 idea(s) dropped by the skeptic so far.")).toBeInTheDocument();
  });

  it("lists ideas in the server's order with verdicts, exact scores and gap evidence", async () => {
    mockRun(RESULT);
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    const list = await screen.findByRole("list", { name: "Ideas" });
    const titles = within(list).getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(titles).toEqual(["Idea one", "Idea two", "Idea three", "Idea four"]);
    const one = within(list).getByRole("listitem", { name: "Idea one" });
    expect(within(one).getByText("GO")).toBeInTheDocument();
    expect(within(one).getByText("Score 72.5 / 100")).toBeInTheDocument();
    expect(within(one).getByText("STABLE")).toBeInTheDocument();
    expect(within(one).getByText("card_1a2b3c00#c0")).toBeInTheDocument();
    expect(within(list).getByRole("listitem", { name: "Idea two" })).toHaveTextContent("Score 61.25 / 100");
  });

  it("hides the score of a not-enough-evidence idea and never gives a partial idea a verdict", async () => {
    mockRun(RESULT);
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    const three = await screen.findByRole("listitem", { name: "Idea three" });
    expect(within(three).getByText("NOT ENOUGH EVIDENCE")).toBeInTheDocument();
    expect(three).not.toHaveTextContent("Score");
    expect(three).not.toHaveTextContent("80");
    const four = screen.getByRole("listitem", { name: "Idea four" });
    expect(within(four).getByText("Needs your input")).toBeInTheDocument();
    expect(four).toHaveTextContent("estimated effort hours");
    expect(four).not.toHaveTextContent(/\b(GO|PIVOT|NO-GO)\b/);
    expect(four).not.toHaveTextContent("Score");
  });

  it("lists the dropped ideas with readable reasons", async () => {
    mockRun(RESULT);
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    const summary = await screen.findByText(/dropped by the skeptic \(2\)/i);
    await userEvent.click(summary);
    expect(screen.getByText("Yet another todo app")).toBeInTheDocument();
    expect(screen.getByText(/A fatal objection backed by evidence/)).toBeInTheDocument();
    expect(screen.getByText(/No evidence that the gap is real/)).toBeInTheDocument();
    expect(screen.getByText("card_aaaaaaaa#c1")).toBeInTheDocument();
  });

  it("explains an empty result and a stopped run", async () => {
    mockRun({ ideas: [], dropped: [], notes: [], partial: true, stop_reason: "token budget" }, [
      frame(1, "run_started", {}),
      frame(2, "budget_stopped", { reason: "token budget" }),
    ]);
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    expect(await screen.findByText(/No ideas survived this time/)).toBeInTheDocument();
    expect(screen.getAllByRole("alert").some((a) => /stopped early: token budget/.test(a.textContent ?? ""))).toBe(true);
  });

  it("an unreadable result is an error, not an empty list", async () => {
    mockRun({ nope: true });
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    expect(await screen.findByText(/results could not be displayed/i)).toBeInTheDocument();
  });

  it("loads the stored card on demand and renders it with the verdict card", async () => {
    mockRun(RESULT);
    server.use(http.get(`${API}/ideas/i1/versions/1`, () => HttpResponse.json({ idea_id: "i1", version: 1, card: go })));
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    const one = await screen.findByRole("listitem", { name: "Idea one" });
    await userEvent.click(within(one).getByRole("button", { name: "Show details" }));
    expect(await within(one).findByRole("region", { name: "Verdict" })).toBeInTheDocument();
    await userEvent.click(within(one).getByRole("button", { name: "Hide details" }));
    expect(within(one).queryByRole("region", { name: "Verdict" })).not.toBeInTheDocument();
  });

  it("says so when an idea has no stored result", async () => {
    mockRun(RESULT);
    server.use(http.get(`${API}/ideas/i4/versions/1`, () => HttpResponse.json({ idea_id: "i4", version: 1, card: null })));
    renderDiscover();
    await userEvent.click(await screen.findByRole("button", { name: "Discover" }));
    const four = await screen.findByRole("listitem", { name: "Idea four" });
    await userEvent.click(within(four).getByRole("button", { name: "Show details" }));
    expect(await within(four).findByText(/no stored result yet/i)).toBeInTheDocument();
  });
});

describe("shownVerdict fails closed", () => {
  const base = item() as unknown as DiscoverItem;
  it.each([
    ["GO with score and stability", {}, "GO"],
    ["a partial item", { partial: true }, null],
    ["a null verdict", { verdict: null }, null],
    ["an unknown label", { verdict: "MAYBE" }, null],
    ["GO without a score", { score: null }, null],
    ["PIVOT without stability", { verdict: "PIVOT", stability: null }, null],
    ["NO-GO without a score is allowed (gate failure)", { verdict: "NO-GO", score: null, stability: null }, "NO-GO"],
    ["INSUFFICIENT_EVIDENCE", { verdict: "INSUFFICIENT_EVIDENCE" }, "INSUFFICIENT_EVIDENCE"],
  ])("%s", (_name, over, expected) => {
    expect(shownVerdict({ ...base, ...over } as DiscoverItem)).toBe(expected);
  });

  it("parseDiscoverResult rejects non-results", () => {
    expect(parseDiscoverResult(null)).toBeNull();
    expect(parseDiscoverResult({ ideas: "x" })).toBeNull();
    expect(parseDiscoverResult({ ideas: [] })?.dropped).toEqual([]);
  });
});
