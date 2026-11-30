import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { ResultActions } from "@/components/ResultActions";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { makeRouter } from "@/router";
import pivot from "./fixtures/m11_pivot_with_what_if.json";
import traceFixture from "./fixtures/trace_tree.json";

// NFR-15 for the two pages the other keyboard tests do not reach: the actions under a verdict card (idea page:
// challenge, what-if, custom change) and the trace page. Same checks as keyboard_screens.test.tsx.

const API = "http://gw.test";
const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "bypass" }));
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

const FOCUSABLE = "a[href], button, input, select, textarea, summary, [tabindex]";
const EV = "card_1a2b3c00#c0";
const card = {
  ...(pivot as Record<string, unknown>),
  claims: [{ claim_id: "cl_competition", text: "Two tools already export Notion pages.", evidence_ids: [EV], dimension: "competition" }],
  evidence: { [EV]: { url: "https://news.ycombinator.com/item?id=1", quote: "a quote" } },
  changes: [{ change_id: "ch1", text: "Narrow to students who use Obsidian.", target_dimension: "competition" }],
};

function nameOf(el: HTMLElement): string {
  const labelled = (el as HTMLInputElement).labels?.[0]?.textContent;
  return (el.getAttribute("aria-label") ?? labelled ?? el.textContent ?? "").trim();
}

async function expectKeyboardReachable(container: HTMLElement, label: string) {
  const all = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE));
  expect(all.length, `${label}: no controls found`).toBeGreaterThan(0);
  for (const el of all) {
    const tabindex = el.getAttribute("tabindex");
    expect(tabindex === null || Number(tabindex) <= 0, `${label}: positive tabindex on <${el.tagName.toLowerCase()}>`).toBe(true);
    expect(nameOf(el), `${label}: <${el.tagName.toLowerCase()}> has no accessible name`).not.toBe("");
  }
  const user = userEvent.setup();
  const expected = all.filter((el) => !el.hasAttribute("disabled") && el.getAttribute("tabindex") !== "-1");
  const seen = new Set<Element>();
  for (let i = 0; i < expected.length + 12 && seen.size < expected.length; i += 1) {
    await user.tab();
    if (container.contains(document.activeElement)) seen.add(document.activeElement as Element);
  }
  for (const el of expected) expect(seen.has(el), `${label}: "${nameOf(el)}" never got focus`).toBe(true);
}

describe("actions under a verdict card (idea page)", () => {
  it("every control has a name and Tab reaches all of them", async () => {
    const { container } = render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <ResultActions ideaId="idea1" version={1} raw={card} />
      </QueryClientProvider>,
    );
    await expectKeyboardReachable(container, "actions");
  });

  it("Challenge and Try this change start from the keyboard", async () => {
    const posted: string[] = [];
    server.use(
      http.post(`${API}/ideas/idea1/challenge`, () => {
        posted.push("challenge");
        return HttpResponse.json({ detail: "x" }, { status: 422 });
      }),
      http.post(`${API}/ideas/idea1/whatif`, () => {
        posted.push("whatif");
        return HttpResponse.json({ detail: "x" }, { status: 422 });
      }),
    );
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <ResultActions ideaId="idea1" version={1} raw={card} />
      </QueryClientProvider>,
    );
    screen.getByRole("button", { name: "Challenge" }).focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(posted).toContain("challenge"));
    screen.getByRole("button", { name: /try this change/i }).focus();
    await user.keyboard(" ");
    await waitFor(() => expect(posted).toContain("whatif"));
  });
});

describe("trace page", () => {
  it("every control has a name and Tab reaches all of them", async () => {
    server.use(http.get(`${API}/runs/run_abc/trace`, () => HttpResponse.json(traceFixture)));
    const router = makeRouter(createMemoryHistory({ initialEntries: ["/runs/run_abc/trace"] }));
    const { container } = render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    await screen.findByRole("region", { name: /run totals/i });
    await expectKeyboardReachable(container, "trace");
  });
});
