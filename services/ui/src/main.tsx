import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { setUnauthorizedHandler } from "./lib/api";
import { clearSession, markSessionExpired, setSessionEndedHandler } from "./lib/auth";
import { loadConfig } from "./lib/config";
import { makeRouter } from "./router";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("#root missing");

try {
  loadConfig(); // fail loudly and visibly when /config.js is wrong
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
  });
  const router = makeRouter();
  // log out, an expired token and a rejected token all end the session: forget every account's cached data
  setSessionEndedHandler(() => queryClient.clear());
  // an expired or revoked session (401 on a request that carried a token) sends the user to /login
  setUnauthorizedHandler(() => {
    markSessionExpired();
    clearSession({ keepRuns: true }); // the run goes on server-side; it is shown again after the next log in
    queryClient.clear();
    const here = window.location.pathname + window.location.search;
    router.history.push(here.startsWith("/login") ? "/login" : `/login?redirect=${encodeURIComponent(here)}`);
  });
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </StrictMode>,
  );
} catch (error) {
  root.textContent = error instanceof Error ? error.message : "The app could not start.";
}
