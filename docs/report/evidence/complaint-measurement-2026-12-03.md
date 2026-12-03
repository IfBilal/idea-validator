# Complaint measurement on the existing snapshot (issue #268, step 1)

Snapshot `cards-20261201` (2,836 cards). Rule (`complaint_measurement.py`): name plus the first 1,500
characters of the full `text` (p50 284, p90 2,138 characters), one strong pain phrase or two weak ones.
Result: **14 of 2,836 cards flagged** (hackernews/product 6, stackexchange/request 5,
stackexchange/complaint 2, github/repo 1).

Hand judgment of all 14 (is it a complaint a student could use as demand evidence for a product?):

| Card | Source and kind now | Complaint evidence? |
|---|---|---|
| VS Code update prompt | stackexchange, complaint | yes (already complaint) |
| Why is every new AI IDE forcing a minimalist chat-first UI | stackexchange, complaint | yes (already complaint) |
| React Native Expo + Firebase auth error | stackexchange, request | no: a support question |
| Flutter "Could not create an instance" | stackexchange, request | no: a support question |
| macOS passkey popup in Selenium | stackexchange, request | no: a support question |
| npm install version trouble | stackexchange, request | no: a support question |
| memory management "terrible things" | stackexchange, request | no: false match |
| Grind (office suite), Gpython, Claudia, Hubris, Scolast, GPT Plays Civilization | hackernews, product | no for kind complaint: a maker's motivation inside a Show HN post (a pain signal, but the card is a product) |
| yarlson/lnk "doesn't suck" | github, repo | no: marketing text |

**Precision as complaint: 2 of 14 (14 percent), and both are already classified complaint.** A body-aware
`classify_kind` would add 0 true complaints and relabel 12 products and support questions wrongly.

**Decision: `classify_kind` is not changed.** The existing sources hold almost no complaints; the lever is a
source that contains them (step 2 of the decision on #268: GitHub issues through the official REST API).
Not measured: recall (no human-labelled complaint set exists), and a precision estimate from 14 items is rough.
