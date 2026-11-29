# Retrieval label review (AI only)

Reviewed 2026-11-29 by a Claude session that did not write the labels, reading every labelled card
against its query, at Taimoor's instruction (the human spot-check of #89 / #92 is replaced by this
AI review; `reviewed_by` stays empty because no human did it). Recall is therefore still a
lower-bound proxy biased towards the system. No label was changed, so `baseline.json` is unchanged.

All 24 queries and their ~90 labelled cards were read. 14 queries hold up. These labels are weak
(loosely related, grade 1 unless stated) and are listed so the numbers are read with them in mind:

| query | weak or wrong label | why |
|---|---|---|
| q01 | card_2b6c6b51, card_dd92e50a | note apps; nothing about slow export |
| q06 | card_c8dcf856 (g2), card_dbb2dafd, card_87c74fa7 | hosted or status-page tools, not self-hosted uptime |
| q07 | card_f8c4ff61 (g2), card_67cc9def (g2) | language practice with no spaced repetition; only Olumino has it |
| q09 | all three | none is aimed at students |
| q11 | card_74e1e738, card_3c7b6f9c, card_4c45a7ab | testing or safety tools, not LLM prompt evaluation |
| q13 | all three | static-site, AI-agent and app builders, not internal-tool builders |
| q15 | card_d737400d | Edge documentation, not AI documentation search |
| q21 | card_24786af0, card_10342496 | code-based scrapers, query says without code |
| q23 | card_b3114d40, card_7e136c0a | R-only tool; an opinion thread |

Not done: hand-written unpooled and unanswerable queries (need a model run and a new baseline), and
the two residual PII cards (need a new snapshot). A human review can still be added to `reviewed_by`.
