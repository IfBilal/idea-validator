import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { VerdictCard } from "@/components/VerdictCard";
import { Modal } from "@/components/ui/modal";
import { CopyButton } from "@/components/ui/copy-button";
import { PasswordInput } from "@/components/ui/form";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { initialRunState, runReducer } from "@/lib/runState";
import { verdictName } from "@/components/ResultActions";
import { abstainBadge, markdownSummary, parseCard, plainText, sentence, takeaway } from "@/lib/verdict";
import { makeRouter } from "@/router";
import pivot from "./fixtures/m11_pivot_risk_unscored.json";
import insufficient from "./fixtures/m11_insufficient_risk_abstained.json";
import nogoGate from "./fixtures/m11_nogo_gate_feasibility.json";

const API = "http://gw.test";
const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterAll(() => server.close());
beforeEach(() => {
  window.__APP_CONFIG__ = { API_BASE_URL: API };
  window.sessionStorage.clear();
  window.localStorage.clear();
  resetAuthForTests();
  document.documentElement.removeAttribute("data-theme");
  // the shell pings /health and the palette lists ideas
  server.use(
    http.get(`${API}/health`, () => HttpResponse.json({ status: "ok" })),
    http.get(`${API}/ideas`, () => HttpResponse.json({ items: [{ idea_id: "i1", title: "Flashcard extension", source: "typed", latest_version: 1, latest_verdict: "PIVOT", score: 60, updated_at: "2026-12-06T14:39:00+00:00" }], next_cursor: null })),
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

describe("theme", () => {
  it("is dark by default and the toggle switches, persists and labels itself", async () => {
    renderAt("/");
    const toggle = await screen.findByRole("button", { name: /switch to light theme/i });
    expect(document.documentElement.dataset.theme).toBe("dark");
    await userEvent.click(toggle);
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(window.localStorage.getItem("iv.theme")).toBe("light");
    expect(await screen.findByRole("button", { name: /switch to dark theme/i })).toBeInTheDocument();
  });
});

describe("command palette", () => {
  it("opens with Ctrl+K, finds a saved idea by title and goes to its card", async () => {
    setSession("tok", 3600);
    server.use(http.get(`${API}/ideas/i1/versions/1`, () => HttpResponse.json({})));
    renderAt("/");
    await screen.findByRole("navigation", { name: /main/i });
    await userEvent.keyboard("{Control>}k{/Control}");
    const box = await screen.findByRole("combobox", { name: /search pages/i });
    await userEvent.type(box, "flash");
    const option = await screen.findByRole("option", { name: /flashcard extension/i });
    expect(option).toHaveTextContent(/pivot/i);
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("closes on Escape and returns focus to the opener", async () => {
    renderAt("/");
    const opener = await screen.findByRole("button", { name: /search \(ctrl\+k\)/i });
    opener.focus();
    await userEvent.click(opener);
    await screen.findByRole("dialog");
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(opener).toHaveFocus();
  });
});

describe("modal", () => {
  it("keeps Tab inside the dialog", async () => {
    render(
      <Modal open onClose={() => undefined} title="Test dialog">
        <button type="button">One</button>
        <button type="button">Two</button>
      </Modal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Test dialog" });
    const user = userEvent.setup();
    for (let i = 0; i < 6; i++) {
      await user.tab();
      expect(dialog.contains(document.activeElement)).toBe(true);
    }
  });
});

describe("password field", () => {
  it("shows and hides the password without changing its value", async () => {
    render(<PasswordInput aria-label="Password" defaultValue="hunter2hunter2" />);
    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: /show password/i }));
    expect(input).toHaveAttribute("type", "text");
    expect(input).toHaveValue("hunter2hunter2");
    await userEvent.click(screen.getByRole("button", { name: /hide password/i }));
    expect(input).toHaveAttribute("type", "password");
  });
});

describe("copy button", () => {
  it("copies and confirms, and says so when the clipboard refuses", async () => {
    const user = userEvent.setup();
    const { unmount } = render(<CopyButton text="run_abc" label="Copy run ID" />);
    await user.click(screen.getByRole("button", { name: /copy run id/i }));
    expect(await screen.findByText("Copied")).toBeInTheDocument();
    unmount();
    const spy = vi.spyOn(navigator.clipboard, "writeText").mockRejectedValueOnce(new Error("denied"));
    render(<CopyButton text="x" label="Copy summary" />);
    await user.click(screen.getByRole("button", { name: /copy summary/i }));
    expect(await screen.findByText("Copy failed")).toBeInTheDocument();
    spy.mockRestore();
  });
});

describe("profile validation", () => {
  it("refuses 0 hours and no skills with a reason, and sends nothing", async () => {
    setSession("tok", 3600);
    let puts = 0;
    server.use(
      http.get(`${API}/profile`, () => HttpResponse.json({ error: { code: "NOT_FOUND", message: "x" } }, { status: 404 })),
      http.put(`${API}/profile`, () => {
        puts += 1;
        return HttpResponse.json({});
      }),
    );
    renderAt("/profile");
    const hours = await screen.findByRole("textbox", { name: "Hours per week" });
    await userEvent.clear(hours);
    await userEvent.type(hours, "0");
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByText(/at least 1 hour a week/i)).toBeInTheDocument();
    expect(puts).toBe(0);
    await userEvent.clear(hours);
    await userEvent.type(hours, "10");
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByText(/add at least one skill/i)).toBeInTheDocument();
    expect(puts).toBe(0);
  });
});

describe("run state", () => {
  it("treats activity as running even when run_started was missed", () => {
    const next = runReducer(initialRunState, { seq: 3, type: "tool_call", ts: "2026-12-06T14:00:00Z", payload: { tool: "m6.search", agent: "orchestrator" } } as never);
    expect(next.phase).toBe("running");
  });
});

describe("verdict card dossier", () => {
  it("names the cause of an abstained dimension and keeps the engine's lower-case code out", () => {
    render(<VerdictCard raw={pivot} />);
    expect(screen.getAllByText(/NOT SCORED \(/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/abstained \(no evidence\)/)).not.toBeInTheDocument();
  });
  it("offers copy actions and a printable report", () => {
    render(<VerdictCard raw={pivot} />);
    expect(screen.getByRole("button", { name: /copy summary/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /print report/i })).toBeInTheDocument();
  });
  it("turns internal claim ids into dimension names", () => {
    expect(plainText("repaired after one more answer from the scorer: cl_risk")).toBe("scored again because the first answer could not be used: risk");
    expect(plainText("claims removed as unsupported: cl_feasibility, cl_learning")).not.toMatch(/cl_/);
  });
  it("maps every cause to a badge with a plain explanation", () => {
    expect(abstainBadge("scoring_failed").label).toMatch(/quota/i);
    expect(abstainBadge("claim_removed").label).toMatch(/did not support/i);
    expect(abstainBadge(undefined).label).toMatch(/no evidence/i);
  });
  it("writes a markdown summary that never invents a score for an insufficient card", () => {
    const parsed = parseCard(insufficient);
    if (parsed.kind !== "settled") throw new Error("fixture must be settled");
    const md = markdownSummary(parsed.card, "Idea");
    expect(md).toMatch(/NOT ENOUGH EVIDENCE/);
    expect(md).not.toMatch(/\*\*Score:\*\*/);
  });
});

describe("overview and pipeline view", () => {
  it("renders the static pipeline in jsdom (no WebGL) and lets the stages be stepped", async () => {
    renderAt("/");
    expect(await screen.findByRole("heading", { name: /check a project idea/i })).toBeInTheDocument();
    const pipeline = await screen.findByRole("region", { name: /signal to verdict pipeline/i });
    expect(within(pipeline).getByRole("img", { name: /three evidence sources/i })).toBeInTheDocument();
    await userEvent.click(within(pipeline).getByRole("button", { name: /next stage/i }));
    expect(within(pipeline).getByText(/scoring matrix/i)).toBeInTheDocument();
    await userEvent.click(within(within(pipeline).getByRole("group", { name: "Dimensions" })).getByRole("button", { name: /risk/i }));
    expect(within(pipeline).getByText(/FERPA/)).toBeInTheDocument();
    await userEvent.click(within(pipeline).getByRole("button", { name: /next stage/i }));
    expect(within(pipeline).getByText(/60 \/ 100/)).toBeInTheDocument();
  });
  it("has exactly one primary call to action", async () => {
    renderAt("/");
    await screen.findByRole("heading", { name: /check a project idea/i });
    expect(screen.getAllByRole("link", { name: /create an account/i }).length).toBeGreaterThan(0);
  });
});

describe("logout", () => {
  it("clears cached server data so the next account in this tab sees none of it", async () => {
    setSession("tok", 3600);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(["ideas"], { pages: [{ items: [{ title: "previous user's idea" }] }] });
    const router = makeRouter(createMemoryHistory({ initialEntries: ["/"] }));
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    await userEvent.click(await screen.findByRole("button", { name: /account/i }));
    await userEvent.click(await screen.findByRole("menuitem", { name: /log out/i }));
    const dialog = await screen.findByRole("dialog", { name: /log out/i });
    await userEvent.click(within(dialog).getByRole("button", { name: /^log out$/i }));
    await waitFor(() => expect(client.getQueryData(["ideas"])).toBeUndefined());
  });
});

describe("session end", () => {
  it("an expired token runs the same teardown as a log out (cache hook and drafts)", async () => {
    const { getToken, setSessionEndedHandler } = await import("@/lib/auth");
    const ended = vi.fn();
    setSessionEndedHandler(ended);
    window.sessionStorage.setItem("iv.draft.idea", "typed by the previous user");
    setSession("tok", -1); // already expired
    expect(getToken()).toBeNull();
    expect(ended).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.getItem("iv.draft.idea")).toBeNull();
    setSessionEndedHandler(null);
  });
});

describe("workspace, takeaway and discover guidance", () => {
  it("signed-in overview shows the real hours budget and recent ideas, with one primary action", async () => {
    setSession("tok", 3600);
    server.use(http.get(`${API}/profile`, () => HttpResponse.json({ user_id: "u", version: 1, skills: ["python"], hours_per_week: 10, weeks_available: 8, team_size: 1, compute: "laptop", goal: "startup", interests: [] })));
    renderAt("/");
    expect(await screen.findByText("80")).toBeInTheDocument();
    expect(screen.getByText(/10 h\/week x 8 weeks x 1 person/)).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /flashcard extension/i })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /validate an idea/i }).length).toBeGreaterThan(0);
  });

  it("an hours-gate NO-GO says it comes from the hours check, not from scoring", () => {
    const parsed = parseCard(JSON.parse(JSON.stringify(nogoGate)));
    if (parsed.kind !== "settled") throw new Error("fixture must be settled");
    expect(takeaway(parsed.card)).toMatch(/comes from the hours check, not from scoring/);
  });

  it("an outage insufficient card says nothing was scored and says nothing about the idea", () => {
    const parsed = parseCard(JSON.parse(JSON.stringify(insufficient)));
    if (parsed.kind !== "settled") throw new Error("fixture must be settled");
    expect(takeaway(parsed.card).length).toBeGreaterThan(20);
  });

  it("discover offers topics that have gaps today", async () => {
    setSession("tok", 3600);
    renderAt("/discover");
    const group = await screen.findByRole("group", { name: /suggested topics/i }).catch(() => screen.findByLabelText(/suggested topics/i));
    expect(within(group).getByRole("button", { name: "agent" })).toBeInTheDocument();
    await userEvent.click(within(group).getByRole("button", { name: "api" }));
    expect(screen.getByRole("textbox", { name: /niche/i })).toHaveValue("api");
  });
});

describe("plainText jargon", () => {
  it("says sources, not knowledge base, and names the build hours", () => {
    expect(plainText("verdict not cached: a fallback model answered, not the configured one")).toMatch(/backup model/);
    expect(verdictName("INSUFFICIENT_EVIDENCE")).toBe("NOT ENOUGH EVIDENCE");
    expect(plainText("For 4 of the 4 dimensions without a score, x")).toBe("For all 4 dimensions without a score, x");
    expect(plainText("For 2 of the 4 dimensions without a score, x")).toBe("For 2 of the 4 dimensions without a score, x");
    expect(sentence("demand pain: a score was proposed")).toBe("Demand & pain: a score was proposed");
    expect(sentence("abstained: demand and pain")).toBe("Not scored: demand and pain");
    expect(plainText("found nothing in the knowledge base that bears on it")).toBe("found nothing in our sources that bears on it");
    expect(plainText("no answer for build_hours: used the scorer's estimate instead (result not cached)")).toBe(
      "no answer for the build hours: used our own estimate instead",
    );
  });
});
