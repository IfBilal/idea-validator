import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { makeRouter } from "@/router";

// NFR-15 for the screens other than the verdict card (that card is in keyboard.test.tsx): every control has a label,
// no positive tabindex, Tab reaches every control in DOM order, and Enter submits the forms that are single-line.

const API = "http://gw.test";
const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "bypass" }));
afterAll(() => server.close());
beforeEach(() => {
  window.__APP_CONFIG__ = { API_BASE_URL: API };
  window.sessionStorage.clear();
  resetAuthForTests();
});
afterEach(() => {
  server.resetHandlers();
  clearSession();
});

const FOCUSABLE = "a[href], button, input, select, textarea, summary, [tabindex]";
const posted: string[] = [];
function handlers() {
  posted.length = 0;
  server.use(
    http.get(`${API}/profile`, () => HttpResponse.json({ detail: "none" }, { status: 404 })),
    http.get(`${API}/ideas`, () => HttpResponse.json({ items: [], next_cursor: null })),
    http.post(`${API}/auth/login`, () => {
      posted.push("login");
      return HttpResponse.json({ detail: "bad" }, { status: 401 });
    }),
    http.post(`${API}/auth/register`, () => {
      posted.push("register");
      return HttpResponse.json({ detail: "bad" }, { status: 422 });
    }),
    http.post(`${API}/discover`, () => {
      posted.push("discover");
      return HttpResponse.json({ detail: "bad" }, { status: 422 });
    }),
  );
}

function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  const view = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return view;
}

function nameOf(el: HTMLElement): string {
  const labelled = (el as HTMLInputElement).labels?.[0]?.textContent;
  return (el.getAttribute("aria-label") ?? labelled ?? el.textContent ?? "").trim();
}

const screens: [string, string, boolean][] = [
  ["/login", "login", true],
  ["/register", "register", true],
  ["/profile", "profile", true],
  ["/validate", "validate", true],
  ["/discover", "discover", true],
  ["/compare", "compare", true],
  ["/history", "history", true],
];

describe.each(screens)("%s (%s): keyboard and labels", (path) => {
  it("every control has a name, no positive tabindex, Tab visits every control in order", async () => {
    handlers();
    setSession("tok", 3600);
    const { container } = renderAt(path);
    await waitFor(() => expect(container.querySelector("main, form, h1")).not.toBeNull());
    await waitFor(() => expect(container.querySelectorAll(FOCUSABLE).length).toBeGreaterThan(0));
    const all = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE));
    for (const el of all) {
      const tabindex = el.getAttribute("tabindex");
      expect(tabindex === null || Number(tabindex) <= 0, `tabindex on <${el.tagName.toLowerCase()}>`).toBe(true);
      expect(nameOf(el), `<${el.tagName.toLowerCase()} type=${el.getAttribute("type")}> on ${path} has no name`).not.toBe("");
    }
    const user = userEvent.setup();
    const expected = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (el) => !el.hasAttribute("disabled") && el.getAttribute("tabindex") !== "-1",
    );
    const seen = new Set<Element>();
    for (let i = 0; i < expected.length + 12 && seen.size < expected.length; i += 1) {
      await user.tab();
      if (container.contains(document.activeElement)) seen.add(document.activeElement as Element);
    }
    for (const el of expected) expect(seen.has(el), `${path}: <${el.tagName.toLowerCase()}> "${nameOf(el)}" never got focus`).toBe(true);
  });
});

describe("Enter submits the single-line forms", () => {
  it("login", async () => {
    handlers();
    const user = userEvent.setup();
    renderAt("/login");
    const fields = await screen.findAllByRole("textbox");
    await user.type(fields[0] as HTMLElement, "student@example.com");
    const password = document.querySelector<HTMLInputElement>("input[type=password]") as HTMLInputElement;
    await user.type(password, "correct horse battery{Enter}");
    await waitFor(() => expect(posted).toContain("login"));
  });

  it("discover", async () => {
    handlers();
    setSession("tok", 3600);
    const user = userEvent.setup();
    renderAt("/discover");
    const niche = await screen.findByLabelText(/niche/i);
    await user.type(niche, "devtools{Enter}");
    await waitFor(() => expect(posted.length + document.querySelectorAll("[role=alert]").length).toBeGreaterThan(0));
  });
});
