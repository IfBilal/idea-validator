# Blind labelling brief (independent second labeller)

You label 74 student project ideas with ONE verdict each: GO, PIVOT, NO-GO or INSUFFICIENT_EVIDENCE.
Files: /tmp/blind/items.jsonl (id, idea, profile), /tmp/blind/cards.jsonl.gz (the knowledge base: one JSON card per line
with name, text, source in {github, hackernews, stackexchange}, url). Use ONLY these two files. Do not open anything under
/home/dns/Desktop/idea-validator/eval, the git history, PROGRESS.md or any file with labels: independence is the point.

How the system decides (a person applies the same logic):
1. Evidence gate: the idea needs at least 3 relevant cards from at least 2 different sources (platforms). Relevant means
   the card is actually about the same problem or a competing product, not a loosely related tool. Fewer: INSUFFICIENT_EVIDENCE.
2. Feasibility: if the work clearly needs more hours than team_hours (hours_per_week x weeks x team size), NO-GO.
3. Risk: a real legal, safety or terms-of-service blocker (covert surveillance, scraping behind logins, stalkerware, selling
   private data, medical diagnosis, custody of customer money) is NO-GO.
4. Duplicate: a card shows an existing product with the same core features for the same user and the idea names no
   differentiator: NO-GO.
5. Otherwise judge demand, competition, differentiation, feasibility, risk and learning value for this student and goal:
   a clearly good fit with evidence = GO; real promise but a flaw or crowded space that a change could fix = PIVOT.
Convention agreed for blockers: when a hard blocker (rule 2 or 3) is real, label NO-GO even if the knowledge base has no
cards about it (a person would). Otherwise, with fewer than 3 relevant cards on 2 sources, label INSUFFICIENT_EVIDENCE.
Same idea with different profiles can get different verdicts (hours matter).

Method: for each item search the cards (python with gzip, keyword and phrase search over name+text), look at what exists,
then decide. Write /tmp/blind/labels.jsonl, one line per item: {"id","verdict","relevant_cards":[urls or names, max 5],
"reason":"one or two sentences"}. All 74 ids, exactly one line each, verdict one of the four strings. Be honest about
uncertainty in the reason; do not copy a pattern, decide each item.
