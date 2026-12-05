# Completion plan: from this hand-over to a finished, defensible submission (and beyond)

Companion to `HANDOVER.md` (read that first; section numbers below refer to it). Owner from 2026-12-06: **Bilal**. Written 2026-12-05 by Claude Code for Taimoor.
Tags as in the handover: **VERIFIED / REPORTED / UNTESTED / ESTIMATE**. Effort numbers are ESTIMATEs. "Evidence" means a file committed under `docs/report/evidence/` or `docs/screenshots/`.

Ground rules that apply to every phase: the verdict comes only from M11; evidence or abstain; only M5 reaches the internet; **no rule, threshold, gate or prompt change under the freeze** unless you lift it in writing on #279; one issue per PR; small PRs with CI green; never print a key; never `--admin`; every figure in the report carries a date and an image tag.

---

## Phase 0: stabilise the situation (first 1-2 hours; no quota needed)
| # | Step | How | Done when |
|---|---|---|---|
| 0.1 | Read the handover sections 0, 1, 3, 4, 9 | `docs/handover/HANDOVER.md` | you can say what is true today in 5 lines |
| 0.2 | Decide the experimental scorer on Taimoor's cluster | revert commands in 3.3 (or ignore it if you host your own cluster first) | `kubectl -n idea-validator get deploy/scorer -o yaml` shows `LOCAL_LLM_URL: ''` |
| 0.3 | **Rotate the leaked OpenRouter key** | `openrouter.ai/workspaces/default/keys` -> new key -> your own `.env` -> `make secrets` -> `rollout restart deploy/tools` | old key revoked, new key never pasted anywhere |
| 0.4 | Reassign the ten open issues to yourself | GitHub UI or `gh issue edit N --add-assignee IfBilal --remove-assignee T361` | #259 #268 #269 #272 #274 #277 #279 #281 #285 #287 show you |
| 0.5 | Merge PR #359 (this handover) after reading it | review, `gh pr merge --merge` | `docs/handover/` on main |
Risks: none of this changes behaviour except 0.2. Stop condition: if 0.2 is skipped, any validation on Taimoor's cluster may run through the unvalidated v1 model.

## Phase 1: host the cluster yourself (half a day, mostly waiting on builds)
Goal: a cluster you control, at a clean main tag, that passes smoke. Detail: handover section 13 (memory arithmetic, WSL2, one-node config, bring-up commands).
1. `make setup`, `.env` with your own keys, `KIND_CONFIG=k8s/kind-config-1node.yaml make k8s-up` (UNTESTED) or the 3-node config on a Linux box with `fs.inotify.max_user_instances=512`.
2. `make images TAG=<sha>` (one hour and about 25 GB, ESTIMATE), `make deploy TAG=<sha>`, suspend `ingest-raw`, `make seed`, the policy-page ingest from `README.md`, `make smoke`.
3. Optional: pull and push the llama.cpp server image for `llm-local` (see `OPERATIONS_AND_TROUBLESHOOTING.md` 3.4); without it that one pod sits in `ImagePullBackOff` and **nothing else is affected** (`scripts/deploy.sh` does not wait for it and `LOCAL_LLM_URL` is empty).
Acceptance (evidence file `docs/report/evidence/final/outputs/cluster-<tag>-up.txt`): `kubectl get pods`, KB count 2,850, `make smoke` exit 0, `make netpol-test` pass, `make test-verdict` exit 0.
Risks: RAM (13.1), port 80 conflict, first-build downloads of the KB models into the image (needs internet at build time).

## Phase 2: the proof run on your cluster (one quota day; the heart of #279)
Goal: turn "unconfirmed" into results or keep the label. Detail: handover section 7.
1. Capacity: a paid key for one day is the cheapest reliability (a few dollars; `.env` only), or one Groq model per run (about 10 validations a day per model, resets 05:00 PKT).
2. 10 back-to-back validations (`docs/handover/scratch/ideas10.jsonl`, `run10_back_to_back.sh`): need 10 `ok` rows, zero `other_model`.
3. Two repeat runs on one pinned model for D021, D008, D022; then **hand read every quote** behind every scored dimension of any GO/PIVOT; keep the table (idea, dimension, score, quote, supported?, reason).
4. Prove the features with no live evidence: Discover (U2), approval (U4), clarifying questions (U5), challenge (U8). Each: a card or run id, a screenshot into `docs/report/evidence/final/screens/`, a row in `INDEX.md`.
5. Write the result honestly: a GO that does not repeat is a finding (the report already lists absence claims as a known limit decided with you).
Acceptance: `INDEX.md` has a tag line that matches the deployed tag, a pass/fail row per item and no "not tried" left for U2, U4, U5, U8 (or an explicit reason).
Effort: 1 day of wall clock plus 2-3 hours of reading. Risks: quota; `other_model` rows silently counted (the harness excludes them; keep it so).

## Phase 3: make the repository tell the truth (2-3 hours; do it the same day)
Fix, in this order, then rebuild the PDF once:
1. `docs/report/MARKS_TABLE.md` (row 3 and any row the proof changes; keep the one-word status PARTIAL unless the numbers earn more).
2. `docs/report/evidence/final/INDEX.md` (tag, results of Phase 2).
3. `PROGRESS.md` (the stale "Last green main commit" and the 2026-12-05 paragraph; the handover banner stays until it is merged and read).
4. `docs/report/REPORT.md` figures that depend on the proof; then `python3 scripts/build_report_pdf.py` (must say 10 pages; cut before you add; the page limit is the tightest constraint in the project).
5. `docs/HANDOVER_FINAL.md` (2026-11-30): put a one-line "superseded by docs/handover/HANDOVER.md" at the top rather than deleting history.
6. `docs/ai-usage-log.md`: one row per AI-assisted PR.
Acceptance: `grep -rn "\[MEASURE\]" docs/report` is empty; every status word in `MARKS_TABLE.md` has a file that shows it; `pdfinfo docs/report/REPORT.pdf | grep Pages` is 10.

## Phase 4: submission package (1-2 hours)
Use the checklist in handover section 8. Then: CI green on main (all of commitlint, lint-type, unit, integration, ui, manifests, retrieval-gate, registry), a fresh-clone run on the final main (`scripts/fresh_clone_check.sh`), signatures in `docs/contribution.md`, screenshots complete (`docs/screenshots/CHECKLIST.md`), and a short note in the PR description of what is known not to work. Do not tag anything as "done" that has no file behind it.

---

## Phase 5: after submission, or in parallel if you have a second pair of hands
| Track | Issues | Steps | Gate | Effort |
|---|---|---|---|---|
| **Valid 74-idea tuning run** | #259 | `docs/TUNING_RUNBOOK.md` Option B with `--concurrency 1 --resume`; or a paid key and Option A; `make tune` (refuses AI labels); fill the before column; only then think about ADR-013's thresholds (they need a rule change: lift the freeze first) | `eval/results/<ts>.json` + `cases.jsonl`, confusion matrix in the report | 1-2 days wall clock |
| **Fine-tuned model v5** | #277, #281 | handover section 6 phases 1-5 with gates G1-G5; teacher via a paid hosted model (about 1 USD per pass) or a local 7B Q4 | G5 passes on held-out ideas **with a human column** | 2-4 days, real chance of failing the gate |
| **Human hand checks** | #287 | `python -m finetune.review --reviewer bilal ...` for items 31-60; record whose judgement it is | reviews file committed; report names the reviewer | 90 minutes |
| **Corpus for demand/competition** | #268 | choose sources with a licence and robots record per host (`docs/data-sources.md`), read 30 cards by hand, hygiene tests, new snapshot, re-measure retrieval baseline | your own D conditions | multi-day |
| **Retrieval queries for feasibility/learning** | #269 | a rule change (query plan): needs the freeze lifted and an ADR | before/after relevance share (was 0.112) | 1 day |
| **Effort estimate gate** | #272 | rule change; leave as a stated limit unless you lift the freeze | n/a | n/a |

## Phase 6: hardening backlog (not required for the course, listed so nothing is forgotten)
1. A Jenkins run on the final tag (last green: run 44 on 2026-11-29); the Eval stage stays off (it burns a day's quota).
2. A screen-reader pass on the verdict card and the trace page (accessibility is asserted by tests only).
3. A real layman session after the latest UI changes (the last was 2026-11-29).
4. The validate-time Skeptic (spec Fig 3.2 step 6, M8-05/M12-05): never runs for typed ideas because `structured_idea` is never set (`services/orchestrator/.../validate_nodes.py`), from `HANDOVER_FINAL.md`; needs the orchestrator to ask M8 to structure the idea first.
5. Dev overlay forces 1 replica of everything (NFR-04): gateway and verdict could run 2 where memory allows.
6. Absence-claim handling in the critic (a rule change): the largest accuracy risk (10.3).

## A sensible calendar (ESTIMATE; day 0 = the day you take over)
- **Day 0, morning:** Phase 0, then start Phase 1 builds (they run unattended).
- **Day 0, afternoon:** Phase 1 verification; if the quota has reset, start the 10-validation run.
- **Day 1:** Phase 2 repeats and hand read; Phase 3 documents; Phase 4 package; submit.
- **Days 2-4 (optional):** Phase 5 tracks in the order #259, #287, #277/#281, #268.

## Stop conditions (write the reason down and tell the owner)
A step fails twice for the same reason; a number in the report cannot be tied to a file; a fix requires a rule, threshold, gate or prompt change; a key or token has been exposed; disk is under 2 GB free; a PR check you do not understand is red.
