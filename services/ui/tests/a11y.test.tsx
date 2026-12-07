import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { RunPanel } from "@/components/RunPanel";
import { VerdictCard } from "@/components/VerdictCard";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { initialRunState } from "@/lib/runState";
import { ValidatePage } from "@/routes/validate";
import { makeRouter } from "@/router";
import go from "./fixtures/m11_go.json";
import insufficient from "./fixtures/m11_insufficient_risk_abstained.json";
import nogo from "./fixtures/m11_nogo_gate_feasibility.json";
import pivot from "./fixtures/m11_pivot_risk_unscored.json";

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

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  const view = render(
    <QueryClientProvider client={client()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { router, ...view };
}

describe("1: the live run panel is announced", () => {
  it("phase and current agent are polite status regions; the steps list is not live", () => {
    render(
      <RunPanel
        state={{ ...initialRunState, phase: "running", currentAgent: "scorer", steps: [{ stepId: "a", agent: "scorer", status: "running", round: undefined }] }}
        status="live"
      />,
    );
    const phase = screen.getByRole("heading", { name: "Running" }).closest("[role=status]");
    expect(phase).toHaveAttribute("aria-live", "polite");
    expect(screen.getByText(/Now:/).closest("p")).toHaveAttribute("role", "status");
    expect(screen.getByRole("list", { name: "Steps" })).toHaveAttribute("aria-live", "off");
    expect(screen.getByText(/^This usually takes a few minutes\./)).toBeInTheDocument();
  });
});

describe("2 and 4: titles, focus and the skip link", () => {
  it("the title follows the route heading and focus moves to main after navigation", async () => {
    setSession("tok", 3600);
    server.use(http.get(`${API}/profile`, () => HttpResponse.json({ detail: "none" }, { status: 404 })));
    const { router } = renderAt("/");
    await waitFor(() => expect(document.title).toBe("Overview - Idea Validator"));
    await act(() => router.navigate({ to: "/profile" }));
    await waitFor(() => expect(document.title).toBe("Your profile - Idea Validator"));
    expect(screen.getByRole("main")).toHaveFocus();
  });

  it("the skip link is the first tabbable element and targets main", async () => {
    renderAt("/");
    const link = await screen.findByRole("link", { name: "Skip to content" });
    await userEvent.setup().tab();
    expect(link).toHaveFocus();
    expect(link).toHaveAttribute("href", "#main-content");
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");
  });
});

describe("3: focus lands on the first invalid field", () => {
  it("login", async () => {
    renderAt("/login");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Log in" }));
    await waitFor(() => expect(screen.getByLabelText("Email")).toHaveFocus());
  });

  it("validate", async () => {
    setSession("tok", 3600);
    renderAt("/validate");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Validate" }));
    await waitFor(() => expect(screen.getByLabelText("Title")).toHaveFocus());
  });

  it("profile", async () => {
    setSession("tok", 3600);
    server.use(http.get(`${API}/profile`, () => HttpResponse.json({ detail: "none" }, { status: 404 })));
    renderAt("/profile");
    const user = userEvent.setup();
    const hours = await screen.findByLabelText("Hours per week");
    await user.clear(hours);
    await user.type(hours, "x");
    await user.click(screen.getByRole("button", { name: /save/i }));
    await waitFor(() => expect(document.querySelector("[aria-invalid=true]")).toHaveFocus());
  });
});

describe("5: the draft idea survives a remount", () => {
  it("restores the text from sessionStorage and works when storage throws", async () => {
    const user = userEvent.setup();
    const first = render(<QueryClientProvider client={client()}><ValidatePage /></QueryClientProvider>);
    await user.type(screen.getByLabelText("Your idea"), "A tool for students");
    first.unmount();
    render(<QueryClientProvider client={client()}><ValidatePage /></QueryClientProvider>);
    expect(screen.getByLabelText("Your idea")).toHaveValue("A tool for students");
  });

  it("does not break when storage is unavailable", async () => {
    const broken = () => {
      throw new Error("blocked");
    };
    const get = window.sessionStorage.getItem;
    const set = window.sessionStorage.setItem;
    Storage.prototype.getItem = broken;
    Storage.prototype.setItem = broken;
    try {
      render(<QueryClientProvider client={client()}><ValidatePage /></QueryClientProvider>);
      await userEvent.setup().type(screen.getByLabelText("Your idea"), "abc");
      expect(screen.getByLabelText("Your idea")).toHaveValue("abc");
    } finally {
      Storage.prototype.getItem = get;
      Storage.prototype.setItem = set;
    }
  });
});

describe("8: student-facing wording", () => {
  const cards: [string, unknown][] = [
    ["go", go],
    ["insufficient", insufficient],
    ["nogo gate", nogo],
    ["pivot unscored", pivot],
    ["partial with codes", { verdict: null, partial: true, needs_input: [], stop_reason: "budget_exhausted", error: "scoring_failed" }],
    ["partial with unknown code", { verdict: null, partial: true, needs_input: [], stop_reason: "weird_new_code" }],
  ];
  it.each(cards)("%s shows no snake_case code and no 'abstained'", (_name, raw) => {
    const { container } = render(<VerdictCard raw={raw} />);
    const text = container.textContent ?? "";
    expect(text).not.toMatch(/\b[a-z]+_[a-z]+\b/);
    expect(text).not.toMatch(/abstained/); // the engine's lower-case code; the uppercase ABSTAINED badge is deliberate
  });

  it("explains the gates and says 'Not enough evidence to score'", () => {
    render(<VerdictCard raw={pivot} />);
    expect(screen.getByRole("heading", { name: "Must-pass checks" })).toBeInTheDocument();
    expect(screen.getAllByText("Not enough evidence to score").length).toBeGreaterThan(0);
  });

  it("a missing idea page does not say 'check what you entered'", async () => {
    setSession("tok", 3600);
    server.use(http.get(`${API}/ideas/*`, () => HttpResponse.json({ error: { code: "VALIDATION_ERROR", message: "bad id" } }, { status: 422 })));
    renderAt("/ideas/not-a-real-id?v=1");
    expect(await screen.findByText(/could not find that page/i)).toBeInTheDocument();
    expect(screen.queryByText(/check what you entered/i)).toBeNull();
  });
});

describe("drafts and the session", () => {
  it("clearSession removes a typed draft so the next user does not see it", async () => {
    const { clearSession } = await import("../src/lib/auth");
    window.sessionStorage.setItem("iv.draft.idea", "a private idea");
    clearSession();
    expect(window.sessionStorage.getItem("iv.draft.idea")).toBeNull();
  });
});
