# Contribution table (Guide 11.2): must match git history

Verify with: `git shortlog -sne main`, `gh pr list --state merged --author <user> --json number | jq length`,
`gh api "search/issues?q=repo:IfBilal/idea-validator+type:pr+reviewed-by:<user>" --jq .total_count`.
Counts below were taken on 2026-11-30 from `main` and the GitHub PR history.

| Area | Member 1 = Dev A (Taimoor Shaukat, 24i-3015, `T361`) | Member 2 = Dev B (Bilal, 24i-3166, `IfBilal`) |
|---|---|---|
| Modules owned | M14 Platform, M5 Tool Layer, M4 Scouts, M6i Ingestion, M6 Knowledge Base, M1 UI, M10t fine-tuning pipeline, M10 serving, M13 operations (traces, drift, dashboard, Jenkins) | M11 Verdict Engine, M2 Profile/Session/Cache, M1 Gateway, M3 Orchestrator, M9 Validation agents, M8 Idea Generator agents, M7 Niche and Trend Analyst, M12 Critic and Guardrails, M13 evaluation harness and verdict tuning |
| Main work | Kubernetes (kind, Calico, Kustomize, NetworkPolicies), Jenkins CD and GitHub Actions CI, the React UI, scouts and ingestion, the knowledge base and retrieval evaluation, the fine-tune run on Kaggle, screenshots, the judgment-day audits and handovers | The deterministic verdict engine (gates, thresholds, sensitivity, what-if, golden vectors), the Validate and Discover graphs, scoring agents and rubrics, the critic and injection rail, the evaluation and tuning pipeline, the labelled verdict set, the report text, review and merge of the partner's PRs |
| Pull requests authored (merged) | 104 | 66 |
| Pull requests reviewed (the other member's PRs) | 64 | 107 |
| Commits on `main` | 235 (three git identities of the same person) | 317 (two git identities: the author and the GitHub merge identity) |
| Approximate hours | about 46 h (4 working days, 8 long sessions; estimated from commit timestamps, a lower bound) | about 30 h (5 working days, 11 sessions; estimated from commit timestamps, a lower bound) |
| AI assistance | Claude Code throughout; every AI-written change is logged in `docs/ai-usage-log.md` | Claude Code throughout; every AI-written change is logged in `docs/ai-usage-log.md` |
| Signature | Taimoor Shaukat (typed name, to be replaced by a signature) | Bilal (typed name, to be replaced by a signature) |

Notes for the reader:
- PR counts include PRs that were opened by one member for the other's content (for example the rebuilt handover and the
  replacement PRs after GitHub closed a stacked PR); the commit author is the one who wrote it.
- Hours are an estimate from commit sessions (gaps over 90 minutes split a session, plus 30 minutes per session). They
  exclude reading, discussion and cluster waiting time, so they under-count; the members may replace them with their own figures.
- The verdict labels were written by Bilal as a human; the second labeller of that set and the fine-tune teacher are AIs
  (see `eval/labelled/LABELLING_RECORD.md` and the report). The 60 hand-checked fine-tune examples are still to be done by both members.
