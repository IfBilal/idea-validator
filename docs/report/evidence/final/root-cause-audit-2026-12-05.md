# Why the product gave no GO or PIVOT: root-cause audit (2026-12-05)

Method: three independent read-only audits (separate agents given the files and questions, not my conclusions), then my own measurements on the live cluster. Numbers marked (verified) I re-checked against the saved data; the rest are the auditors' counts from the files named.

## Findings, in the order they block a GO

1. **Risk had no citable evidence.** Live KB searches for risk topics returned repositories and titles; keyword counts over the 2,836 real cards: HIPAA 0, "terms of service" 0, GDPR 2. 160 Stack Exchange law/security cards (run 3) gave one false positive. (verified)
2. **Demand had no evidence for any dev idea.** 0 of 26 ideas had a card showing people with the problem; 103 of 2,836 cards had demand wording; 676 of 1,039 Hacker News cards are title-only, median text 68 characters; 790 Stack Exchange cards are mostly programming how-to questions. (verified: 676/1,039, 103, 147 cards with HTML entities)
3. **The critic and relevance judge removed true claims.** Of 95 removed claims in the saved cards: 53 correct, 24 borderline, 16 clear false negatives (17%). 9 of the 16 were the name rule firing on a technology or a noun. Two more found in the live D021 and D009 cards: a title with a comma ("Kept, a local-first habit tracker") was not known as "Kept"; "FERPA" was not accepted in a claim about the FERPA policy page. (verified on the live cards)
4. **The hosted model chain.** gpt-oss-120b answered "no evidence" on 21 of 24 dimension calls; qwen scored 5 of 21, gemini flash 5 of 15 (hosted-chain run of 10 ideas, 12 of 60 dimensions scored). Not tested: why (Groq limits or max_tokens).
5. **Engine reachability.** GO needs the five required dimensions scored, a weighted mean of at least 3.5 (T_go 70), every required dimension at or above 1.5, confidence at or above 0.5. With every removed claim restored, 8 dev ideas reach PIVOT and none reaches GO (best 66.7). Confidence is knife-edge: mean 0.30 against a floor near 0.286, because validators/blend.py:35-36 divides the model confidence by 3 for a one-card citation (the spec, docs/harness/09 section 5). NO-GO has only ever come from the hours gate.
6. **Everything else was not the cause:** retrieval reached the evidence gate on every saved card (20 to 30 cards, 2 to 3 platforms); only 5 of 95 removals were "quote not in the card".

## What was changed (no rule, threshold, gate or prompt changed)

- PR #331: `policy` source (34 official pages, 118 passages), risk query sent only to it and led by the idea's data topics, critic fixes (stem alias, comma title, policy title may name the law, risk "such as" word, plural acronyms).
- PR #332: Stack Exchange `softwarerecs` (821 request cards) for demand.
- Result on 8 ideas, hosted chain, one pass: 26 of 48 dimensions scored (54%) against 17% before; D021 reached GO 73.1 from evidence (docs/report/evidence/final/outputs/).

## What the audit could not show

KB recall (the saved cards keep only cited evidence); why gpt-oss-120b abstains; the real confidence of removed claims; the effort of D025 and D026.
