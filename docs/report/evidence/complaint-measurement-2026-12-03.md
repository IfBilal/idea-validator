# Complaint measurement on the existing snapshot (issue #268, step 1; corrected)

**Correction.** The first version of this note and script measured the 300-character summary, not the
body, although the note said "full text" (found by Bilal's review of #303). The script now reads
`text` (the full body, p50 284, p90 2,138 characters): name plus the first 1,500 characters.

Snapshot `cards-20261201` (2,836 cards). Rule (`complaint_measurement.py`): one strong pain phrase or two
weak ones. Result: **70 of 2,836 flagged** (stackexchange/request 47, hackernews/product 19,
stackexchange/complaint 3, github/repo 1). All 70 were read and judged by me alone.

Criterion: the card states a problem with an existing tool or process that a product could address
(not a support question, not a how-to, not a maker's motivation inside a Show HN product post).

| Group | n | Judged a complaint | Precision |
|---|---|---|---|
| stackexchange, already `complaint` (VS Code update prompt, Android Drawable Importer broken, AI IDE chat-first UI) | 3 | 3 | 100% |
| stackexchange, now `request` | 47 | 9 | 19% |
| hackernews, `product` | 19 | 0 (pain is the maker's motivation inside a product post) | 0% |
| github, `repo` ("doesn't suck") | 1 | 0 | 0% |
| **all** | **70** | **12** | **17%** |

The 9 request cards judged real complaints (indices in the rule's order): Chrome tab focus behaviour,
Chrome localhost site data not retained, Overleaf Git backend with online editors, Azure Automation
outdated PowerShell, CI/CD pipeline maintainability, PhpStorm spamming /tmp over SFTP, local SQL Server
schemas out of sync across branches, LaTeX source highlighting limits, WCF service reference recreated
on every reopen. Borderline calls are mine and could go either way.

**Decision: `classify_kind` is not changed.** A body-aware relabel of the stackexchange requests would
turn 9 true complaints into the right kind and 38 support questions and how-tos into the wrong one (19%
precision); the existing sources hold about a dozen complaint-like cards in 2,836. Not measured: recall
(no human-labelled complaint set), and judgments are from one reader.
