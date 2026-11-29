# ADR-014: gaps need 2 platforms by default, 1 on the dev cluster

Status: accepted by Bilal (Dev B, owner of M7), 2026-11-29. Owner: Dev B (M7).

## Context
`docs/harness/10` section 8 defines a gap as a cluster of at least 3 complaint/request cards from at least 2 platforms
with no matching product. The legally usable free sources give request cards from one platform only: Stack Exchange
(388 request cards in the snapshot). Hacker News Ask HN titles are about 5 percent need-shaped (measured on 200 real titles),
GitHub has no issue connector, Reddit is forbidden. Measured on `cards-20261127` with the real M7 code: **0 gaps with 2
platforms, 15 gaps with 1**. With 0 gaps Discover returns no ideas at all (found live, audit finding E1/B).

## Decision
`GAP_MIN_PLATFORMS` is a setting (`services/analyst/src/svc_analyst/config.py`). The code default stays **2** (the spec).
The dev cluster sets **1** in `scripts/gen_k8s.py`. A gap found this way is evidence from one community, and the card text says
how many platforms mentioned it (`description` already states "from N platforms"), so a reader can see it.

## Consequences
- Discover works on the free corpus. Its ideas rest on one platform: the report must say so.
- The decision is reversible by changing one env var; no schema or verdict code changes.
- If a second request/complaint source is added (a GitHub issues connector or Reddit with permission), set the value back to 2.
- Alternative not chosen: keep 2 and ship a Discover that returns nothing.

## Check against the assignment
Neither of the instructor's PDFs sets a platform count for gaps (M7 only "finds gaps"). The 2-platform rule the instructor
does set is the verdict evidence gate (at least 3 independent sources on at least 2 platforms), which this ADR does not
touch. The gap rule "at least 3 complaints from at least 2 sources" is our own harness doc (`docs/harness/10`, section 8,
which says sources, not platforms), so relaxing it on the dev cluster does not relax an assignment requirement.
