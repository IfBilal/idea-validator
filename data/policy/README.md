# Policy cards (source `policy`, ADR-017)

`policy_cards.json`: official policy and guidance pages, the evidence for the risk dimension.
Each entry is one page: its name, its real URL, the date it was read, and up to six passages copied
from the page text (never written or edited by hand). `scripts/ingest_policy.py` posts them to M6
`/ingest` as source `policy`, one card per page; the chunker makes one evidence item per passage.

How it was made (2026-12-05): the page was fetched with the project user agent after reading its
robots.txt, tags were stripped, sentences with at least three words of a fixed list (privacy, personal
data, consent, children, prohibit, terminate, suspend, scrap, payment, health, financial, breach, fine,
liable, delete, sell, ...) were grouped into passages of 200 to 470 characters, navigation and boilerplate
were dropped by a fixed pattern list, and the best six per page kept. Hand read: 30 random passages of the
first pass (5 were navigation or form-letter text, the patterns were added) and 24 random passages of the
second pass (all 24 are policy text). Hosts without a readable page (FERPA, FTC, ICO, HHS, Discord, CCPA)
are not in the set: a hand-written card would be a made-up source.

Delete a card: `DELETE FROM kb.chunks/card_sources/cards WHERE url = '<page url>'` and the Qdrant points
with that `card_id` (the same two steps as `docs/report/evidence/final/outputs/` cleanup notes).
