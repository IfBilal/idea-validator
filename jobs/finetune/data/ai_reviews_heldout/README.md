# AI review of the 60 held-out rows (not a hand check)

Two AI agents, each started with no earlier context, reviewed `../drafts_heldout.jsonl`: reviewer a items
(file lines) 1 to 30, reviewer b items 31 to 60. Each was given only the rubric, the idea, the evidence and
the draft, and told to read nothing else. Neither wrote the drafts. Each row was seen by one agent only.

These are **not human labels**. They do not make any row `hand_checked`, they are deliberately outside
`../reviews_heldout/`, and they do not meet the Guide 6.1 requirement to check at least 60 examples by hand.
The agents were told that a score needs at least one relevant passage, also for feasibility and learning.
