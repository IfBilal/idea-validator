# Handover: Chrome test-and-fix loop for Idea Validator (2026-12-07)

For the next Claude Code session. Read this first, then continue the loop. Use **Claude in Chrome** only (`mcp__claude-in-chrome__*`). The user has ruled out Playwright and Selenium. Run `/chrome` first; if the tools are missing, say so and stop.

## The user's request (standing)
Use the running product in the real Chrome as an actual user, test every feature end to end, fix every bug and every bad-UX / unclear-message / unexplained-flow issue found, redeploy, then run the full Chrome test again. Repeat autonomously until a full pass finds nothing left. Show the product working in the browser, not just tests.

## Environment
- App: http://localhost/ (kind cluster, namespace `idea-validator`). `export KUBECONFIG=~/.kube/idea-validator.kubeconfig`.
- Test login (local test account, created by us): `e2e.fresh@example.com` / `FreshStack-2026!z`. It has a profile and ideas, including "FT model test flashcards 2" (id `837aa670-e591-4dc3-bf76-6d2aa1c43395`, v1 PIVOT 62, v2 NOT ENOUGH EVIDENCE).
- Repo working copy: `/tmp/iv-live` (branch `fix/ux-e2e-pass`, PR #384, stacked on #383 `fix/ui-result-width`). Jenkins (127.0.0.1:8085) polls `main` of `~/ci/idea-validator` and can overwrite hand-deployed images.
- Cluster images now: `ui:ux2`, `orchestrator:ux1`, other services `df9110d`.
- Deploy UI: `docker build --network host -q -t localhost:5001/ui:<tag> services/ui && docker push -q localhost:5001/ui:<tag>` then `kubectl -n idea-validator set image deploy/ui '*=localhost:5001/ui:<tag>'` (one deploy per command; wait with `rollout status`). Orchestrator: same, with `-f services/orchestrator/Dockerfile .` from the repo root.
- Tests: UI `cd services/ui && npx tsc --noEmit -p . && npx vitest run` (343 pass). Orchestrator `uv run --offline pytest services/orchestrator/tests/unit services/orchestrator/tests/component -p no:cacheprovider -q` (all pass except `test_a_paused_run_survives_a_restart_on_postgres_and_redis`, which needs Docker containers).

## Hard constraints
- One agent only; no subagents. Conventional commits (types: build chore ci docs feat fix perf refactor revert style test); end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Add a row to `docs/ai-usage-log.md` per PR.
- Never use or store the exposed GitHub PAT (user must revoke it). Never print keys. Never `pkill -f`. No force-push without the user's approval.
- Scorer timeouts/config are a frozen area (needs Bilal's yes). Do not change scoring rules without asking.
- Browser gotchas: a full page navigation keeps the session (sessionStorage) but sessions expire after 1 hour. Background-tab clocks run slow, so judge run time by the server (`GET /api/runs/{id}`), not the on-screen timer. `sleep` in foreground Bash is blocked; use `run_in_background`. Window resize does not change the viewport; the browser window can itself be phone-width, which is a real mobile check. The app refuses to be framed.
- A validate run takes 11 to 16 min (local fine-tuned model `scorer-lora@v1` on CPU); Discover about 20 min; what-if about 10 min, and it asks an optional build-hours question after about 10 min (answer or skip it, or the run times out and fails).

## Done and live (PR #384 / #383)
Session-expiry notice and return-to-page; readable durations; Ideas list with "Open result" / "All versions" in two columns; one-time display of repeated quotes; removed-claim wording; "Defended: the claim holds up" outcome; run notes without "HTTP 429" / "M11" / "skeptic step"; hours question names verdicts in words; "Duplicate issue grouper" example removed; verdict result full width with no half-empty tiles.

## Verified in Chrome so far
Landing, register validation and register, profile validation/save/persist, validate with live progress and the hours question, NOT ENOUGH EVIDENCE dossier (copy, print), login redirect and return, wrong password, command palette, light theme, methodology drawer, Discover run to completion, Ideas list, idea card, challenge ("Defended"), what-if empty validation, what-if full run (API: v1 PIVOT to v2 NOT ENOUGH EVIDENCE), Compare (validation messages and a real compare), account menu, log-out confirmation and log out, phone-width Ideas list.

## NOT yet verified in Chrome (do these first)
1. Session-expiry notice on the login page (expire by waiting an hour, or clear `sessionStorage` key `iv.session` after editing `expiresAt` to the past, then navigate).
2. "Open result" and "All versions" links; the two-column Ideas list at desktop width.
3. Reworded run notes and "Backed by the same quote as above" on a freshly produced result (old cards keep their stored note text).
4. Answering the optional hours question in a what-if and in a validate; the Skip path.
5. A fresh validate end to end on ux2/ux1 images, and a fresh Discover, then "Validate this idea" from a Discover result (prefill).
6. Phone-width pass on every page (Validate, run view, card, Compare, Discover, login, register, profile, trace page `/runs/<id>/trace`).
7. Trace page, Ideas versions page, dashboard (Workspace home) when signed in, keyboard-only pass (tab order, focus ring), console errors on each page (`read_console_messages`).
8. Light and dark theme on the verdict card; print preview.

## Known open issues (need a decision, do not silently change)
- Tag-list quotes (`ai-tutor anki-alternative canvas-lms ...`) are accepted as evidence quotes and back several dimensions. Backend claim check (critic "quote is not about this idea" rule) should reject keyword lists; needs Bilal's rule.
- Competitor false positives: "UI", "LLM", "MDCAT", "SMS" are flagged as competitors and can erase scores.
- Scoring step takes 11 to 16 min; one Discover idea showed a scoring step of 1,000,000 ms (about the 1000 s validator timeout).
- Discover returned only NOT ENOUGH EVIDENCE ideas in the last run; consider telling the user why on the Discover result header.
- Student cannot override the build-hours estimate without a gateway change.
- `/api/profile` 404 for a user with no profile logs a console error (cosmetic).
- Hosted model quota: Groq/OpenRouter daily caps; resets about 05:00 PKT.

## Corrections to earlier claims
- The "stuck what-if" (`run_4c972beee14c`) was not a bug. It asked its optional hours question at about 11 min, nobody answered, and it timed out as `failed`. The earlier screenshots missed it because the background tab clock runs slow.

## Loop procedure
1. Confirm Chrome tools load; `tabs_context_mcp` with `createIfEmpty`, log in.
2. Walk every story in the "NOT yet verified" list, then re-walk the verified list quickly for regressions. Note every bug, confusing message, dead end, or jargon.
3. Fix at the root (grep every caller), add or update a test, run UI and orchestrator tests, build and deploy the images, commit, push to `fix/ux-e2e-pass` (new branch from it if #384 has merged), update PR #384 or open a new PR with a one-line ai-usage-log row.
4. Re-run the Chrome pass. Stop only when a full pass finds nothing new. Then report: what was tested, what was fixed, what remains and needs a person.
