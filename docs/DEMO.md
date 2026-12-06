# Demo script

Written 2026-12-06. Every outcome listed here was seen on a running cluster; free-tier models make runs differ, so
say what the card shows, not what you hoped for.

## Before the demo (30 minutes)
1. `make k8s-up`, `make images TAG=<sha>`, `make deploy TAG=<sha>`, `make seed`, then the policy-page ingest in
   `README.md`. Check the knowledge base holds 2,850 cards.
2. Suspend ingestion: `kubectl -n idea-validator patch cronjob ingest-raw -p '{"spec":{"suspend":true}}'`.
3. Put at least one model key in `.env`, then `make secrets`. A validation uses about 25,000 tokens of a free daily
   allowance of 200,000 per Groq model: **do not rehearse on the day**.
4. `make smoke` and `make netpol-test`.

## Walk-through (about 15 minutes; each live run takes about 4 minutes)
| Step | Do | What to point at |
|---|---|---|
| 1 | Register, save a profile (10 h a week, 12 weeks) | profile version number |
| 2 | Validate: "Build a search engine that crawls and indexes the whole web, with my own crawler, index and ranking, as an alternative to Google for students." | live steps and spend; **NO-GO** from the hours gate (about 4,000 h needed, 240 h available): code decides, no model |
| 3 | On that card: quotes per scored dimension, "What to do next", related items | every score has a quote; unscored dimensions say why |
| 4 | Press **Try this change** (what-if) or **Challenge** a claim | a new version; the engine recomputes |
| 5 | Validate: "A flashcard app that builds cards from the highlights a student makes in an e-book." | seen as PIVOT 58.6 once and INSUFFICIENT_EVIDENCE once: explain why the product abstains |
| 6 | My ideas, History, Compare | saved versions side by side |
| 7 | View trace | every agent step, tool call and model call under one run id |
| 8 | `make test-verdict`; show `config/verdict.yaml` | the verdict is plain code with golden vectors |

## If something fails
| You see | It means | Say or do |
|---|---|---|
| "The scoring model failed (limit or outage)" | free-tier quota | the card refuses to guess; show a saved card |
| "The AI models are out of free quota" | daily cap | show saved cards and screenshots in `docs/report/evidence/final/` |
| INSUFFICIENT_EVIDENCE | thin evidence for this kind of idea | the corpus is developer-centric; this is the intended behaviour |

## What not to claim
- No GO or PIVOT has repeated on a second run.
- The fine-tuned model is not the live scorer.
- The deeper-search approval is built and tested but practically never triggers on this corpus.
