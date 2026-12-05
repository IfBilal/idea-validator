**Status: measurement only. Bilal decided on PR #346 to leave `classify_kind` unchanged: the candidate rule had 24% precision on the 17 cards it changed (13 of 17 would become false 'complaints' and feed false demand evidence). The classifier change is NOT in the repository; complaint data remains the main data limit.**

# classify_kind with title and body (issue #268, measure and classifier step)

Reproduce: `uv run python docs/report/evidence/classify_kind_measurement.py --show` (offline, read-only;
snapshot `cards-20261201` is not changed, nothing is ingested). Earlier measurement of the snapshot with a
looser rule: `complaint-measurement-2026-12-03.md` (70 flagged, 12 true, 17%). That one is a measurement
only; this PR changes the classifier.

## Before: kind counts (snapshot)

| kind | n |
|---|---|
| product | 1,039 (all hackernews) |
| repo | 1,007 (all github) |
| request | 784 (all stackexchange) |
| complaint | 6 (all stackexchange) |

## The rule (`ingestion.mappers.classify_kind`)

Order: github and producthunt/yc unchanged; product title or flair unchanged; title request, then title
complaint, as before. New: for the rest, the first 1,500 characters of the body: a pain phrase (frustrat,
annoying, fed up, waste of time, nightmare, sucks, terrible, pain point, painful, 'keeps <verb>ing',
stopped working, 'since the last update', regression) gives `complaint`, unless the title is a question
or how-to or is a support title (error, exception, fail, cannot, warning, not working, problem with,
trouble, stuck). A wish or tool ask in the body ('I wish there', 'is there a tool', 'looking for a tool',
'alternative to') gives `request`. Stackexchange default stays `request`. Only the kind changes: id, name,
text and hash are untouched (tests in `jobs/ingestion/tests/test_ingest_mappers.py`, written first).

## After: what the rule assigns over the snapshot

| source | kind before | kind after | n |
|---|---|---|---|
| github | repo | repo | 1,007 |
| hackernews | product | product | 1,039 |
| stackexchange | complaint | complaint | 6 |
| stackexchange | request | complaint | 17 |
| stackexchange | request | request | 767 |

Limit of this measurement: the snapshot dropped the 'Show HN:' prefix, so hackernews cards are kept
`product` by construction here; in real ingestion the title guard keeps them products. Complaints go from
6 to 23. No new platform, so the issue's target (300 cards from 2 platforms) is not touched.

## Hand read (me alone, one reader)

Criterion: the card states a problem with an existing tool or process that a product could address (not
a support question, not a how-to, not a maker's motivation).

Stage 1, first version of the rule (no support-title guard, plus 'no longer <word>'): 33 cards changed,
fewer than the 40 asked for, so I read all 33. Judged real complaints: 5 (Chrome localhost data, Chrome
tab focus, Overleaf Git, PhpStorm /tmp spam, Visual Studio naming customizations ignored) = 15%. 28 were
wrong: build errors, a Python how-to, a community wiki, workplace questions. That is why the guard was
added; it was designed after reading these 33, so stage 2 is in-sample.

Stage 2, final rule: 17 cards changed, all read. Real complaints: 4 (Chrome localhost, Overleaf, PhpStorm,
Chrome tab focus) = 24% precision. 13 wrong, for example: 'Strategies for merging 1 year of development',
the cloud run job question, Next.js params and Flutter build errors whose body says 'I keep getting', the
li(x) numerics question, 'My boss has NIH', a latex-tables wiki, 'Alternatives for returning multiple
values', the father-database question. Lost against stage 1: the Visual Studio naming case.

## Honest reading

The rule is deterministic and cheap, but at 24% precision it relabels 13 non-complaints for 4 real ones;
recall is not measured (no human-labelled complaint set). It does not fix the shortage of complaints: the
existing three sources hold roughly a dozen. The data part of #268 (300 complaint cards from 2 platforms)
needs new sources, which need Bilal's yes and a token that does not exist; Stack Exchange softwarerecs was
tried and rejected by the retrieval gate (#338, #343). Decision for Bilal: keep the rule (it only matters
for new ingestion) or leave `classify_kind` as it was.
