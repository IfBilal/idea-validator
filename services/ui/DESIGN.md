# Design system: Idea Validator UI

Direction: high-density precision tooling. Dark-first obsidian canvas, elevated panels, 1 px structural hairlines,
tabular numerals for anything measured. The interface exists to make an evidence-backed decision legible, so every
panel carries data, a control or a quote. Nothing decorative is added.

The tokens below are the source of truth. They live in `src/styles.css`; components read them as CSS custom
properties (`var(--panel)`), never as literals. `tests/contrast.test.ts` checks every text and verdict token against
its background in both themes (text at least 4.5:1, input borders at least 3:1).

## Colour

| Token | Dark (default) | Light | Use |
|---|---|---|---|
| `--bg` | `#090a0d` | `#f6f7f9` | page canvas |
| `--panel` | `#111318` | `#ffffff` | cards, dialogs, inputs |
| `--panel-2` | `#161922` | `#eef0f4` | nested panels, hover, skeleton base |
| `--fg` | `#e8eaf0` | `#0b0d12` | text |
| `--muted` | `#9aa2b2` | `#475066` | secondary text (7.7:1 and 7.5:1 on `--bg`) |
| `--border` | `rgba(255,255,255,.08)` | `#d5d9e2` | 1 px hairlines |
| `--border-input` | `#626a7c` | `#6b7385` | control borders (3:1 or better) |
| `--accent` | `#5b94f5` | `#1d4ed8` | the single signal colour: primary action, active route, focus ring, progress |
| `--accent-fg` | `#05070c` | `#ffffff` | text on `--accent` |
| `--go` | `#34d399` | `#047857` | verdict GO only |
| `--pivot` | `#fbbf24` | `#92400e` | verdict PIVOT, warnings |
| `--nogo` | `#fca5a5` | `#b91c1c` | verdict NO-GO, errors |
| `--insufficient` | `#9aa2b2` | `#475066` | verdict NOT ENOUGH EVIDENCE |

Rules: one accent. Semantic colours mark deterministic verdicts and errors only, never decoration. No purple,
magenta or pink, no gradient text, no glass blur. A verdict is never conveyed by colour alone: it is always written.

## Type

- UI: **Geist Variable** (geometric neo-grotesque), self-hosted through `@fontsource-variable/geist` (the CSP allows
  `'self'` only, so no font CDN).
- Measured values: **Geist Mono Variable** with tabular numerals, via the `.mono` class: scores, weights, confidence,
  run ids, latencies, elapsed time, verdict badges, evidence counts.
- Scale: 12 / 14 (body) / 16 / 20 / 24 / 30. Headings `font-semibold tracking-tight`. Never Inter.

## Space, radius, borders

- 4 px grid: all padding, margin and gap are multiples of 4 px (Tailwind steps 1, 2, 3, 4, 6, 8).
- One corner radius: **6 px** (`rounded-md`). `--radius-xs..3xl` are all 6 px in `@theme`, so a stray `rounded-lg`
  cannot introduce a second radius. No pill buttons or pill chips.
- Surfaces are separated by 1 px hairlines, not shadows. The only shadow is on floating layers (dialogs, drawers).

## Icons and motion

- Icons: `lucide-react` only, `strokeWidth` 1.5 (`ICON_STROKE` in `src/lib/utils.ts`), 14 to 18 px, decorative icons
  `aria-hidden`. No emoji anywhere.
- Motion is short and weighted: 150 to 220 ms, `cubic-bezier(.2, 0, 0, 1)`. Only `rise` (a 6 px settle) and the
  skeleton sweep animate by themselves. No bounce, no elastic, no looping decoration.
- `prefers-reduced-motion: reduce` removes transitions and animations, and replaces the WebGL view with a static SVG.

## Components

| Component | File | Notes |
|---|---|---|
| Button | `components/ui/button.tsx` | `primary` (one per view), `outline`, `ghost`, `danger` |
| Field, Input, PasswordInput, TagInput, Select, Alert | `components/ui/form.tsx` | label, hint and error wired with `aria-describedby`; password visibility toggle |
| Modal | `components/ui/modal.tsx` | focus trap, Esc, scrim, focus returns to the opener; `center`, `right`, `left`, `top` |
| ConfirmDialog | `components/ui/confirm.tsx` | the safe choice (Cancel) has the focus |
| CopyButton | `components/ui/copy-button.tsx` | says "Copied" for 1.6 s, or "Copy failed" |
| Skeleton | `components/ui/skeleton.tsx` | sized like the content it replaces |
| Shell | `components/shell/Shell.tsx` | sticky header, route state, engine status, theme, drawer, palette, methodology |
| CommandPalette | `components/shell/CommandPalette.tsx` | Ctrl/Cmd+K: pages, actions, saved ideas |
| Methodology | `components/shell/Methodology.tsx` | how the verdict is decided |
| VerdictCard | `components/VerdictCard.tsx` | the dossier: verdict, gates, six dimensions with quotes, counterfactuals |
| Topology | `components/topology/*` | signal-to-verdict pipeline (Three.js, SVG fallback) |

## Verdict dossier rules

- The UI never computes, rounds or ranks a verdict (`tests/verdictcard.test.tsx` forbids threshold literals).
- A dimension without a score shows `ABSTAINED` with its cause (no evidence, claim not supported, quota or model
  limit), taken from `abstention_causes`. A score is never shown next to "not enough evidence".
- Gate text claims only what was checked ("no automatic blocker was detected; risk itself was not assessed").
- Quotes are shown verbatim and openable; sources link out with `rel="noopener noreferrer"`.
- Copy actions: run id and a markdown summary. Print: `@media print` hides chrome and the canvas and prints the card.

## Accessibility

Skip link first (`#main-content`), one `h1` per page, document title follows it, focus moves to `main` on navigation,
44 px touch targets on small or coarse-pointer screens, visible focus ring in the accent, all dialogs labelled.

## Performance budget

Three.js loads on demand (`import("three")`) only on the overview, renders at most DPR 2, pauses off-screen
(`IntersectionObserver`) and in hidden tabs, disposes every geometry, material and the renderer on unmount.
Targets: LCP 2.5 s, INP 200 ms, CLS 0.1.
