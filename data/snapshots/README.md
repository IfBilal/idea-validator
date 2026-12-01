# Card snapshots

`cards-YYYYMMDD.jsonl.gz` is the restorable card corpus (`python -m ingestion snapshot` / `restore`, `make seed`), with a
manifest holding counts per source and the sha256. Only public card fields are stored: no author-name field and e-mail addresses masked (a GitHub card name is `owner/repo`, so it
contains the repository owner's login by construction).

Two snapshots are committed. `cards-20261201` (2,836 cards: Hacker News 1,039, GitHub 1,007, Stack Exchange 790) is the corpus, exported from the live KB and containing every card of `cards-20261127` (1,387). The older one stays because the retrieval labels (`eval/retrieval/queries.yaml`) were pooled on it and `eval/retrieval/baseline.json` names it; `make seed` restores the newest.

Licences and terms, per source (see `docs/data-sources.md`):
- Hacker News: public Algolia/Firebase API; titles and text of public posts. A "Show HN" card links the **project** URL the
  post points to, not the HN item (in cards-20261127: 155 cards point at github.com, 12 at news.ycombinator.com, the rest at
  project sites), so the link is the project's, and the HN origin is the card's `source`, not its URL.
- GitHub: public repository metadata through the official REST API (name, description, topics, stars).
- Stack Exchange: content is CC BY-SA, and **the version depends on the post date**: 2.5 before 2011-04-08, 3.0 from 2011-04-08
  to 2018-05-01, 4.0 from 2018-05-02. In cards-20261127 that is 134 cards under 2.5, 233 under 3.0 and 23 under 4.0; in cards-20261201 it is 135, 233 and 422. Every card
  keeps its question URL, which is the attribution link; the author name is intentionally not stored, so the credit is the
  link, not a name (see `NOTICE`). The snapshot rows of this source stay under the licence of their post date.
- Lobsters is not in the corpus: its robots.txt disallows crawlers (`User-agent: *  Disallow: /`) and says
  `ai-train=no`, so M5 refuses it and the connector is off.
- Nothing from Reddit is stored; Reddit-derived data must never be used for training anyway.
