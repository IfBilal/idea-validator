# Relevance of a cited card: which signal separates relevant from irrelevant (#271)

Data: `relevance-signals-2026-12-04.json` (270 query/card pairs: the top 10 cards of hybrid+rerank
search for each of the 27 hand-labelled retrieval queries, labelled snapshot `cards-20261127`),
made by `relevance_signals.py`. 66 pairs are labelled relevant, 204 are not (pooled labels: an
unlabelled relevant card counts as not relevant, for every signal alike, so precision is understated).

**Correction of an earlier statement of mine.** I wrote that the reranker score was close to
useless (AUC 0.625). That measurement defined "relevant" as a word overlap with the idea, so it
measured the reranker against another lexical signal, not against labels. Against the retrieval
labels the figures are:

| Signal | AUC (relevant above not relevant) |
|---|---|
| reranker score | **0.78** |
| share of the query's content words in the card text | 0.64 |
| share of the query's content words in the card name | 0.56 |

Reranker score as a filter (keep cards at or above the threshold):

| threshold | relevant kept | not relevant kept | precision of what is kept |
|---|---|---|---|
| -5 | 46 of 66 (70%) | 61 of 204 (30%) | 43% |
| -3 | 36 (55%) | 30 (15%) | 55% |
| 0 | 29 (44%) | 12 (6%) | 71% |
| 2 | 19 (29%) | 3 (1%) | 86% |

What this does and does not show. It shows that a relevance gate on cited cards can be built from
the reranker score, and what it would cost: at -5 the scorer would lose 30% of the relevant cards
to drop 70% of the irrelevant ones. It does **not** show that such a gate improves the product:
the labels are for short topical queries, not for the seven queries the orchestrator derives from an
idea, and a filter that removes evidence can only lower the scored share. No threshold is applied;
changing which cards a scorer may cite changes verdicts, so it needs Bilal's written yes and a
before/after on the development set (scored share, and 30 citations read by hand).
