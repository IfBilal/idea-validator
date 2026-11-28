# Layman end-to-end browser test (Playwright MCP), 2026-11-29

Who: Claude, acting as a first-time user in a real browser against the kind cluster (http://127.0.0.1, ingress),
no API shortcuts. Account `layman-test-1129@example.com` (throwaway). Idea: "A pre-commit hook and CI check for student
projects that detects API keys and .env secrets before they are pushed." Screenshots: `docs/screenshots/`.

## What was done
Register, save a profile (skills python and react, 30 h/week x 8 weeks, solo, laptop, course project), Validate the
idea, watch the live run, answer the one clarifying question ("about how many hours": 120), read the verdict card,
open the trace. Two runs: the first (10 h/week) ended in a gate NO-GO (needs about 200 h, has 80 h); the second
(30 h/week) ended in **PIVOT, 60 / 100, STABLE, confidence 0.564**, all four gates pass, six dimensions each with
source links and quotes, "What would make this GO" (feasibility 3 to 4.5 or learning 2 to 4.5), 0 of 14 checks flip it.

## Defects found and what happened to them
| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | After a finished run the page said "The result could not be displayed". The orchestrator emitted the verdict event as `{card: ...}`; the contract (docs/harness/05) and the UI say the payload is the card. No test crossed that boundary. | high | fixed in #131, verified in the browser |
| 2 | While the run waited for the answer the heading stayed "Waiting for your answer" after "Thanks, continuing..." | low | open |
| 3 | The live panel labels every step "orchestrator finished" and tool calls use internal names (`m6.search`); a layman cannot tell what is happening | medium | open (proposal: human step names from the trace) |
| 4 | The question's "why we ask" shows the field name `estimated_effort_hours` | low | open |
| 5 | A degraded note shows an internal address: "could not suggest a change for feasibility (http://ideation:8000 returned HTTP 502)" | medium (leaks topology, unreadable) | open |
| 6 | Change suggestions (M8) made about 12 LLM calls per suggestion on a provider error, about a minute each, on a free tier | medium | cause fixed in #127 (a model with quota); the retry fan-out is open |
| 7 | Dimension reasons paste raw card text ("keyshade-xyz/keyshade Realtime secret and configuration management tool cli ... turborepo typescript") | medium (quality) | open; prompt v2 makes claims checkable, not readable |
| 8 | Console error for a new user on the profile page: `GET /api/profile` 404 before a profile exists (handled, but noisy) | low | open |
| 9 | The My ideas list shows `latest_verdict: null` for both ideas after finished runs | to check | open, re-check after #131 |

## Not covered
Discover, Challenge, what-if v2, compare, history, the INSUFFICIENT EVIDENCE view, the approval dialog, mobile width,
a keyboard-only and screen-reader pass, logout and session expiry. One idea, one browser (Chromium), one viewport.
