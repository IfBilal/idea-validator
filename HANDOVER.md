# HANDOVER.md: Idea Generator with Go / No-Go (`idea-validator`)

**Date:** 2026-11-29  
**Session Author:** Taimoor (Dev A, Roll No. 24i-3015, GitHub: `T361`)  
**Teammate:** Bilal (Dev B, Roll No. 24i-3166, GitHub: `IfBilal`)  
**Repository:** `https://github.com/IfBilal/idea-validator` (Fork: `https://github.com/T361/idea-validator`)  
**Project:** Idea Generator with Go / No-Go (CS4032 Software Construction & Development, FAST-NUCES)  
**Handover Branch:** `gpu-session-handover`  
**Base Branch:** `feat/ui-discover` (branched from `origin/main` commit `ed51142`)  

---

## 1. Executive Summary & Purpose

This handover document accompanies the completion of the **UI Discover Workflow slice** (`feat/ui-discover`) for the Idea Generator with Go / No-Go platform.

### Core Architectural Principle of this System:
> **The Language Model NEVER outputs or adjusts the verdict.**  
> LLM agents act strictly as scouts, analysts, and evidence gatherers. Evidence-backed dimensional scores are fed into the deterministic, unit-tested **M11 Verdict Engine**, which computes the mathematically rigorous verdict: `GO`, `PIVOT`, `NO-GO`, or `INSUFFICIENT_EVIDENCE`.

### Scope of Changes in this Handover Branch:
The user interface had previously established the auth shell, profile management, live execution panel, and single-idea validation workflow (`/validate`). This handover implements the **end-to-end Discover UI workflow** (`/discover`), enabling students to input a niche and request multiple gap-driven startup concepts synthesized, debated, and evaluated by the multi-agent collective.

---

## 2. Multi-Agent System Architecture & The Discover Flow

The system comprises 13 containerized services orchestrated on Kubernetes:
- **M1 Gateway**: Entrypoint handling JWT authentication, Redis rate-limiting, and SSE stream proxying.
- **M2 Storage**: PostgreSQL repository storing ideas, versions, evidence items, and verdict cards.
- **M3 Orchestrator**: LangGraph / state-machine coordinator managing Validate and Discover workflows.
- **M4 Scouts**: Async workers scraping public sources (Hacker News, Reddit, GitHub, Product Hunt).
- **M5 LLM Proxy**: Rate-limited, cached, and sanitized gateway for all model invocations.
- **M6 Knowledge Base**: Qdrant vector store and relational index of validated startup evidence cards.
- **M7 Niche Analyst**: Clusters products and detects market gaps.
- **M8 Agents**: Multi-agent triad (Generator proposes, Skeptic attacks with evidence, Synthesizer refines).
- **M9 Scorer**: Evaluates survival and feature fit against rubric dimensions.
- **M10 Model Serving**: Local-first LLM inference and fine-tuned embeddings.
- **M11 Verdict Engine**: Deterministic rules engine computing GO/PIVOT/NO-GO thresholds.
- **M12 UI**: React, Vite, TypeScript, Tailwind, TanStack Query/Router frontend.
- **M13 AgenticOps / Eval**: Continuous evaluation, drift detection, and trace store.

### The Discover Lifecycle (Docs Harness 05 & 17):
1. **Request Submission**: User submits optional niche (e.g. `"devtools"`), candidate count ($1 \le N \le 10$), and deep-search toggle. The UI generates a unique UUIDv4 `Idempotency-Key`.
2. **Gateway Dispatch**: Gateway forwards `POST /discover` to M3 Orchestrator, returning HTTP 202 with `{ run_id }`.
3. **Real-time SSE Streaming**: The UI subscribes to `GET /runs/{run_id}/events`. As Generator, Skeptic, and Analyst collaborate, events (`run_started`, tool calls, agent questions, budget stops, `run_completed`) stream live to the browser.
4. **Result Settlement**: Upon completion, the UI queries `GET /runs/{run_id}` for the final `DiscoverResult` containing ranked surviving ideas and ideas dropped by the Skeptic.
5. **Deep-Dive Verification**: Users can expand any surviving idea to lazily fetch its complete historical verdict card from `GET /ideas/{id}/versions/{v}`.

---

## 3. Detailed Audit of Code Modifications

All modifications in this branch adhere to the harness specifications (`docs/harness/05_FLOWS_AND_STATE_MACHINES.md`, `08_VERDICT_ENGINE_SPEC.md`, `21_CODING_STANDARDS.md`).

### 3.1 Zod Schemas & Fail-Closed Verdict Logic (`services/ui/src/lib/discover.ts`)
Created the full data contract for the Discover pipeline:
- `Item`: Validates each ranked idea: `idea_id`, `version`, `title`, `summary`, `niche`, `verdict`, `stability`, `score`, `confidence`, `reason`, `gap_evidence_ids`, `partial`, and `needs_input`.
- `Dropped`: Validates ideas rejected by the skeptic: `idea_id`, `title`, `round`, `reason`, and `defeated_by_evidence_ids`.
- `DiscoverResult`: Root structure validating `ideas`, `dropped`, `rounds`, `notes`, `degraded`, `partial`, and `stop_reason`.
- **Fail-Closed Function `shownVerdict(item: DiscoverItem)`**:
  - Enforces that no speculative or incomplete idea ever masquerades as a positive verdict.
  - If `item.partial === true` or `item.verdict === null`, returns `null` ("No verdict yet" / "Needs your input").
  - If `item.verdict` is not in `["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]`, returns `null`.
  - If the verdict is `GO` or `PIVOT`, it **must possess a valid numerical score and stability classification**; otherwise, it fails closed to `null`.
  - `NO-GO` without a score is permitted (e.g., when a deterministic gate fails immediately).
- `DROP_REASON`: Maps raw agent reason codes (`fatal_objection`, `multiple_objections`, `no_gap_evidence`) into human-readable plain language.

### 3.2 The Discover Page & Components (`services/ui/src/routes/discover.tsx`)
- **`DiscoverPage`**:
  - Form validation: Enforces single-line niche $\le 80$ characters; enforces integer idea count between 1 and 10.
  - Idempotency: Uses `useRef(crypto.randomUUID())` ensuring rapid double-clicks never spawn redundant backend workflows.
- **`DiscoverRun`**:
  - Hooks into `useRun(runId)` to render the existing shared `RunPanel`, displaying live agent activities, token budgets, and current status.
  - Handles terminal states (`succeeded`, `failed`, `budget_stopped`) seamlessly.
- **`Results`**:
  - Displays user alerts if the run was terminated prematurely due to token budget caps.
  - Renders the ordered list of surviving candidate ideas.
  - Implements an accessible `<details>` / `<summary>` accordion for ideas eliminated by the Skeptic, displaying the defeating evidence IDs (`defeated_by_evidence_ids`).
- **`IdeaCard`**:
  - Prominently displays verdict badge (`GO`, `PIVOT`, `NO-GO`, `INSUFFICIENT_EVIDENCE`), stability pill, composite score out of 100, and confidence rating.
  - Hides the score for `INSUFFICIENT_EVIDENCE` (per spec: scores based on insufficient evidence must not mislead the user).
  - Contains a "Show details" toggle that queries `getIdeaCard(ideaId, version)` on demand, embedding the rich `VerdictCard` component inside the idea card.

### 3.3 API Client & Route Registration
- **`services/ui/src/lib/endpoints.ts`**:
  - Added `startDiscover(body, key)` targeting `POST /discover`.
  - Added `getIdeaCard(ideaId, version)` targeting `GET /ideas/{ideaId}/versions/{version}`.
- **`services/ui/src/lib/schemas.ts`**:
  - Added `DiscoverAccepted`: `{ run_id: z.string() }`.
  - Added `IdeaVersion`: `{ card: z.unknown().nullable().optional() }`.
- **`services/ui/src/router.tsx`**:
  - Replaced `<Placeholder title="Discover ideas" />` with `protectedRoute("/discover", DiscoverPage)`.

---

## 4. Test Suite Audit (`services/ui/tests/discover.test.tsx`)

Implemented 26 comprehensive unit and integration tests covering all critical paths:

```
✓ tests/discover.test.tsx (26 tests) 2559ms
  ✓ discover form (9)
    ✓ sends null niche, the count and deep_search, with an idempotency key
    ✓ sends a trimmed niche and the deep-search choice
    ✓ rejects a count of "0" without calling the gateway
    ✓ rejects a count of "11" without calling the gateway
    ✓ rejects a count of "abc" without calling the gateway
    ✓ rejects a count of "2.5" without calling the gateway
    ✓ rejects a count of "" without calling the gateway
    ✓ rejects a niche over 80 characters
    ✓ shows a plain message when the gateway refuses
  ✓ discover run and results (8)
    ✓ shows progress as ideas are validated and skeptic drops
    ✓ lists ideas in the server's order with verdicts, exact scores and gap evidence
    ✓ hides the score of a not-enough-evidence idea and never gives a partial idea a verdict
    ✓ lists the dropped ideas with readable reasons
    ✓ explains an empty result and a stopped run
    ✓ an unreadable result is an error, not an empty list
    ✓ loads the stored card on demand and renders it with the verdict card
    ✓ says so when an idea has no stored result
  ✓ shownVerdict fails closed (9)
    ✓ GO with score and stability -> GO
    ✓ a partial item -> null
    ✓ a null verdict -> null
    ✓ an unknown label -> null
    ✓ GO without a score -> null
    ✓ PIVOT without stability -> null
    ✓ NO-GO without a score is allowed (gate failure) -> NO-GO
    ✓ INSUFFICIENT_EVIDENCE -> INSUFFICIENT_EVIDENCE
    ✓ parseDiscoverResult rejects non-results
```

**Verification:** Run with `npx vitest run tests/discover.test.tsx` inside `services/ui` — 100% pass rate.

---

## 5. Security & Harness Compliance Checklist

- [x] **No Secrets**: No API keys, credentials, or JWT tokens are committed.
- [x] **Fail-Closed Verdicts**: Partial, corrupted, or unvalidated ideas never render as `GO`.
- [x] **Idempotency**: All run launches supply a unique `Idempotency-Key` header.
- [x] **Sanitized Inputs**: Form inputs validate length and character types before dispatching network calls.
- [x] **Safe Rendering**: All evidence strings and LLM summaries are escaped via standard React DOM bindings; no `dangerouslySetInnerHTML` is used.
- [x] **Accessibility**: ARIA labels, alert roles, and expandable states comply with WCAG 2.1 AA.

---

## 6. Handover Instructions for Dev B (Bilal)

1. **Pull the Handover Branch**:
   ```bash
   git fetch origin
   git checkout -b gpu-session-handover origin/gpu-session-handover
   ```
2. **Gateway & Orchestrator Integration**:
   - The UI expects `POST /discover` to accept `{ niche: string | null, count: number, deep_search: boolean }` and return HTTP 202 with `{ run_id: string }`.
   - The UI expects `GET /ideas/{idea_id}/versions/{version}` to return `{ card: VerdictCardPayload | null }`.
   - Ensure the M3 Discover state graph publishes SSE events matching `docs/harness/05_FLOWS_AND_STATE_MACHINES.md`.
3. **Running the UI Locally**:
   ```bash
   cd services/ui
   npm install
   npm run dev       # Starts Vite dev server at http://localhost:5173
   npm test          # Runs full Vitest suite
   ```
