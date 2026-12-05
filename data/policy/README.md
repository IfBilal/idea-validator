# Policy cards (source `policy`, ADR-017)

`policy_cards.json`: 14 official policy and guidance pages (46 passages; 20 earlier pages were dropped on 2026-12-05 for want of a licence that allows an excerpt, see docs/data-sources.md), the evidence for the risk
dimension. Each entry is one page: its name (with the topics it covers in brackets), its real URL, the
date it was read, and 1 to 5 passages copied from the page text, never written or edited by hand.
`scripts/ingest_policy.py` posts them to M6 `/ingest` as source `policy`, one card per page; the chunker
makes one evidence item per passage.

How it was made (2026-12-05, by hand from a laptop, see ADR-017 for why this is not M5): the page was
fetched with the project user agent after reading its robots.txt, tags were stripped, sentences with at
least three words of a fixed list (privacy, personal data, consent, children, prohibit, terminate, scrap,
payment, health, location, notification, breach, fine, delete, sell, ...) were grouped into passages of 200
to 470 characters that end in a full stop, and then filtered: navigation, code, changelog, contract filler,
all-capital liability text, and passages without an obligation word (must, may not, prohibit, required,
consent, fine, ...). Pages left with fewer than two passages, or that are mostly liability text (Google Maps,
Microsoft APIs, Google APIs, Hugging Face), were dropped. Seven passages (COPPA, CAN-SPAM, FERPA, Play AI,
OpenStreetMap, Reddit, Gemini) were taken by exact sentence from pages the filter had left empty.

Quality (seeded random samples, hand graded): first set, 5 of 30 junk; an independent audit of 40 of the first
125 found 20% junk and 20% weak, which produced the filters above; the filtered set, 36 and 40 random
passages read by the author, about 80% usable (the rest are usable but off topic: a Russian export-ban line on
the Stripe page, an "audits" line on the Meta page). Pages that could not be read are not in the set (FTC, FERPA
on ed.gov, ICO, HHS, Discord, CCPA): a hand-written card would be a made-up source.

Delete a card: `DELETE` from `kb.chunks`, `kb.card_sources`, `kb.cards` where `source = 'policy'` (and the Qdrant
points with those `card_id`). Do not mix with `first_seen_at` of other cards.

Card titles carry added topic words in brackets, for example `Android: notification runtime permission (push notifications, mobile apps)`: the words were added by the team so the keyword and vector search can match an idea's topic; they are not part of the page text. The passages are.
