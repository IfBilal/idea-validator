import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { VerdictCard } from "@/components/VerdictCard";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { makeRouter } from "@/router";
import noEvidence from "../../../docs/report/evidence/final/screens-fixtures/card-no_evidence.json";
import claimRemoved from "../../../docs/report/evidence/final/screens-fixtures/card-claim_removed.json";
import scoringFailed from "../../../docs/report/evidence/final/screens-fixtures/card-scoring_failed.json";
import busy from "../../../docs/report/evidence/final/screens-fixtures/validate-busy-429.json";

// Issue #274 acceptance: each cause of an unscored dimension, as the student reads it. The same fixtures
// are rendered for the screenshots in docs/report/evidence/final/screens.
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

function nextSteps(raw: unknown) {
  render(<VerdictCard raw={raw} />);
  return screen.getByRole("list", { name: "What to do next" });
}

describe("the four causes of an unscored dimension (#274)", () => {
  it("no_evidence: says nothing was found and gives the dimension's next step", () => {
    const list = nextSteps(noEvidence);
    const risk = within(list).getByText("Risk.").closest("li") as HTMLElement;
    expect(risk).toHaveTextContent("We found nothing in our sources that bears on this.");
    expect(risk).toHaveTextContent("Read the terms of each platform you depend on");
    expect(screen.getByText(/deeper search was not offered/i)).toBeInTheDocument();
  });

  it("claim_removed: says the evidence did not support the score and gives the next step", () => {
    const list = nextSteps(claimRemoved);
    const comp = within(list).getByText("Competition.").closest("li") as HTMLElement;
    expect(comp).toHaveTextContent("Evidence was found but did not support the score.");
    expect(comp).toHaveTextContent("Search for 3 tools that do the same job");
  });

  it("scoring_failed: blames the model, not the idea, and says to run again", () => {
    const list = nextSteps(scoringFailed);
    const learning = within(list).getByText("Learning value.").closest("li") as HTMLElement;
    expect(learning).toHaveTextContent("The scoring model failed (limit or outage), not your idea. Run it again later.");
    expect(learning).not.toHaveTextContent("Name 2 skills");
    expect(screen.getByText(/scoring model was unavailable/i)).toBeInTheDocument();
  });

  it("busy or out of quota: the run cannot start, the validate page says so in the service's sentence", async () => {
    server.use(http.post(`${API}/validate`, () => HttpResponse.json(busy, { status: 429, headers: { "Retry-After": "30" } })));
    const router = makeRouter(createMemoryHistory({ initialEntries: ["/validate"] }));
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    await userEvent.type(await screen.findByLabelText("Title"), "Study buddy");
    await userEvent.type(screen.getByLabelText("Your idea"), "An app that matches students for study sessions.");
    await userEvent.click(screen.getByRole("button", { name: /^validate$/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The service is busy: other validations are running right now. Please try again in a minute.",
    );
    expect(screen.getByLabelText("Title")).toHaveValue("Study buddy"); // the form is kept: the student can retry
  });
});
