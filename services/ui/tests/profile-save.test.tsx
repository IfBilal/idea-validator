import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { clearSession, resetAuthForTests, setSession } from "@/lib/auth";
import { makeRouter } from "@/router";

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

describe("saving a profile with a tag typed but not confirmed", () => {
  it("Save keeps focus on mouse down, adds the typed tag and sends it once", async () => {
    const bodies: { interests: string[] }[] = [];
    server.use(
      http.get(`${API}/profile`, () => HttpResponse.json({ error: { code: "NOT_FOUND", message: "no profile" } }, { status: 404 })),
      http.put(`${API}/profile`, async ({ request }) => {
        const body = (await request.json()) as { interests: string[] };
        bodies.push(body);
        return HttpResponse.json({ user_id: "u", version: 1, ...body });
      }),
    );
    const router = makeRouter(createMemoryHistory({ initialEntries: ["/profile"] }));
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    await user.type(await screen.findByRole("textbox", { name: "Skills" }), "python{Enter}");
    const interests = await screen.findByRole("textbox", { name: "Interests" });
    await user.type(interests, "education");
    const save = screen.getByRole("button", { name: "Save profile" });
    // the default action of mouse down (moving focus, which adds the chip and moves the button) is cancelled
    expect(fireEvent.mouseDown(save)).toBe(false);
    expect(interests).toHaveFocus();
    await user.click(save);
    await waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]?.interests).toEqual(["education"]);
    await screen.findByText(/Saved as version 1/);
    expect(bodies).toHaveLength(1);
  });
});
